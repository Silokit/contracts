"""Reference evaluation of contract rules that JSON Schema cannot express.

This exists to keep the test vectors self-consistent. It is NOT an
implementation of Silo Kit: no storage, concurrency, authorization or I/O.
"""
import hashlib
import json
import re
from datetime import datetime
from collections import defaultdict


class RuleViolation(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---- canonical JSON (RFC 8785 subset: no floating point) ----
def canonical(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        if abs(value) > 2**53 - 1:
            raise RuleViolation("VALIDATION_FAILED")
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(canonical(v) for v in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(canonical(k) + ":" + canonical(value[k]) for k in keys) + "}"
    raise RuleViolation("VALIDATION_FAILED")  # floats and other types


def digest(value):
    return "sha256:" + hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def request_hash(operation, path_params, body):
    return digest({"operation": operation, "path_params": path_params, "body": body})


# ---- audit chain ----
def verify_chain(records, checkpoint=None):
    """A chain alone cannot reveal removal of its tail; a trusted checkpoint can."""
    previous, sequence = None, None
    for record in records:
        body = {k: v for k, v in record.items() if k != "hash"}
        if record["hash"] != digest(body) or record["previous_hash"] != previous:
            return False
        if sequence is not None and int(record["sequence"]) != sequence + 1:
            return False
        previous, sequence = record["hash"], int(record["sequence"])
    if checkpoint:
        found = [r for r in records if r["sequence"] == checkpoint["sequence"]]
        return bool(found) and found[0]["hash"] == checkpoint["head_hash"]
    return True


# ---- ledger ----
def check_journal(lines, accounts):
    if len(lines) < 2:
        raise RuleViolation("VALIDATION_FAILED")
    totals = defaultdict(int)
    for line in lines:
        amount = int(line["amount"]["amount"])
        if amount <= 0 or line["direction"] not in ("debit", "credit"):
            raise RuleViolation("VALIDATION_FAILED")
        currency = line["amount"]["currency"]
        if currency != accounts[line["account_id"]]:
            raise RuleViolation("CURRENCY_MISMATCH")
        totals[currency] += amount if line["direction"] == "debit" else -amount
    if any(totals.values()):
        raise RuleViolation("LEDGER_UNBALANCED")


# ---- money ----
def bps_half_up(amount, bps):
    return (amount * bps + 5000) // 10000


def total_fee(cumulative_gross, rule):
    if cumulative_gross == 0:
        return 0
    fee = bps_half_up(cumulative_gross, rule.get("basis_points", 0)) + int(rule.get("fixed", 0))
    if "minimum" in rule:
        fee = max(fee, int(rule["minimum"]))
    if "maximum" in rule:
        fee = min(fee, int(rule["maximum"]))
    return fee


def leg_fees(release_grosses, rule):
    """Fee per successful release leg, computed cumulatively to avoid drift."""
    cumulative, charged, out = 0, 0, []
    for gross in release_grosses:
        cumulative += gross
        fee = total_fee(cumulative, rule) - charged
        if fee >= gross:
            raise RuleViolation("VALIDATION_FAILED")
        charged += fee
        out.append(fee)
    return out


def provider_fee_legs(provider_fee, funded, release_grosses, platform_fees):
    """Provider fee per succeeded release leg when the payee bears it (D41). Cumulative and pro rata to
    what has been released of what was funded, half up, so split releases never drift and a full
    release carries exactly the whole fee. A leg whose platform fee plus provider fee is not below its
    gross is rejected."""
    if funded <= 0 or provider_fee < 0 or provider_fee >= funded or len(platform_fees) != len(release_grosses):
        raise RuleViolation("VALIDATION_FAILED")
    released, allocated, out = 0, 0, []
    for gross, fee in zip(release_grosses, platform_fees):
        released += gross
        if released > funded:
            raise RuleViolation("VALIDATION_FAILED")
        share = (provider_fee * released * 2 + funded) // (2 * funded) - allocated
        if fee + share >= gross:
            raise RuleViolation("VALIDATION_FAILED")
        allocated += share
        out.append(share)
    return out


def allocate(total, weights):
    """Largest remainder. Ties go to the bytewise-lowest allocation key."""
    weight_sum = sum(weights.values())
    if total < 0 or weight_sum <= 0 or any(w < 0 for w in weights.values()):
        raise RuleViolation("VALIDATION_FAILED")
    shares = {k: total * w // weight_sum for k, w in weights.items()}
    order = sorted(weights, key=lambda k: (-(total * weights[k] % weight_sum), k.encode()))
    for key in order[: total - sum(shares.values())]:
        shares[key] += 1
    return shares


# ---- escrow ----
TERMINAL = {"RELEASED", "REFUNDED", "SETTLED_SPLIT", "CANCELLED", "EXPIRED", "REVERSED"}
BUCKETS = ("held", "released", "refunded", "fee_allocated", "reversed")


class Escrow:
    def __init__(self):
        self.state = "CREATED"
        self.a = dict.fromkeys(("funded", "shortfall") + BUCKETS, 0)
        self.legs, self.blocks = {}, {}
        self.unallocated = 0
        self.disputed = False

    def need(self, *states):
        if self.state not in states:
            raise RuleViolation("INVALID_TRANSITION")

    def in_flight(self, kind=None):
        return sum(l["gross"] for l in self.legs.values()
                   if l["status"] in ("submitted", "unknown") and kind in (None, l["kind"]))

    def blocked(self):
        return sum(self.blocks.values())

    def spendable(self):
        return self.a["held"] - self.blocked() - self.in_flight()

    def terminal_state(self):
        if self.a["released"] and self.a["refunded"]:
            return "SETTLED_SPLIT"
        if self.a["released"]:
            return "RELEASED"
        return "REFUNDED" if self.a["refunded"] else "REVERSED"

    def settle_state(self):
        if self.a["held"] == 0:
            self.state = self.terminal_state()
        elif self.state in ("RELEASE_PENDING", "REFUND_PENDING"):
            self.state = "HELD"

    def apply(self, e):
        op = e["op"]
        amount = int(e.get("amount", e.get("gross", 0)))
        if op == "initiate_funding":
            self.need("CREATED", "FUNDING_FAILED")
            self.state = "FUNDING_PENDING"
        elif op == "funding_failed":
            self.need("FUNDING_PENDING")
            self.state = "FUNDING_FAILED"
        elif op in ("cancel", "expire"):
            self.need("CREATED", "FUNDING_PENDING", "FUNDING_FAILED")
            if e.get("funding_outcome_unknown"):
                raise RuleViolation("PROVIDER_OUTCOME_UNKNOWN")
            self.state = "CANCELLED" if op == "cancel" else "EXPIRED"
        elif op == "funding_verified":
            if self.state in ("CANCELLED", "EXPIRED"):
                self.unallocated += amount
                return
            self.need("FUNDING_PENDING")
            self.a["funded"] += amount
            self.a["held"] += amount
            self.state = "FUNDED"
        elif op == "hold":
            self.need("FUNDED")
            self.state = "HELD"
        elif op == "submit_leg":
            if any(l["status"] == "unknown" for l in self.legs.values()):
                raise RuleViolation("PROVIDER_OUTCOME_UNKNOWN")
            self.need("HELD", "RESOLUTION_PENDING")
            fee = int(e.get("fee", 0))
            if amount <= 0 or fee < 0 or fee >= amount or (e["kind"] == "refund" and fee):
                raise RuleViolation("VALIDATION_FAILED")
            if amount > self.spendable():
                raise RuleViolation("INSUFFICIENT_FUNDS")
            if e["leg"] in self.legs:
                raise RuleViolation("IDEMPOTENCY_CONFLICT")
            self.legs[e["leg"]] = {"kind": e["kind"], "gross": amount, "fee": fee, "status": "submitted"}
            self.state = "RELEASE_PENDING" if e["kind"] == "release" else "REFUND_PENDING"
        elif op in ("leg_succeeded", "leg_failed", "leg_unknown"):
            leg = self.legs[e["leg"]]
            if leg["status"] not in ("submitted", "unknown"):
                raise RuleViolation("INVALID_TRANSITION")
            self.need("RELEASE_PENDING", "REFUND_PENDING")
            if op == "leg_unknown":
                leg["status"] = "unknown"
                return
            if op == "leg_succeeded":
                leg["status"] = "succeeded"
                self.a["held"] -= leg["gross"]
                if leg["kind"] == "release":
                    self.a["released"] += leg["gross"] - leg["fee"]
                    self.a["fee_allocated"] += leg["fee"]
                else:
                    self.a["refunded"] += leg["gross"]
            else:
                leg["status"] = "failed"
                # Returned funds first cover any shortfall already recorded.
                recover = min(self.a["shortfall"], self.spendable())
                self.a["shortfall"] -= recover
                self.a["held"] -= recover
                self.a["reversed"] += recover
            self.settle_state()
        elif op == "dispute":
            self.need("HELD", "RELEASE_PENDING", "REFUND_PENDING")
            if self.in_flight():
                if not e.get("non_submission_confirmed"):
                    raise RuleViolation("PROVIDER_OUTCOME_UNKNOWN")
                for leg in self.legs.values():
                    if leg["status"] in ("submitted", "unknown"):
                        leg["status"] = "cancelled"
            self.state = "DISPUTED"
        elif op == "start_resolution":
            self.need("DISPUTED")
            self.state = "RESOLUTION_PENDING"
        elif op == "withdraw_dispute":
            self.need("DISPUTED", "RESOLUTION_PENDING")
            self.state = "HELD"
        elif op == "reversal_notified":
            if self.state not in TERMINAL:
                self.blocks[e["case"]] = max(0, min(amount, self.spendable()))
        elif op == "reversal_rejected":
            self.blocks.pop(e["case"], None)
        elif op == "reversal_confirmed":
            self.blocks.pop(e["case"], None)
            if self.state in TERMINAL:
                return  # recorded on the linked case; terminal history is not rewritten
            self.need("FUNDED", "HELD", "RELEASE_PENDING", "REFUND_PENDING", "DISPUTED", "RESOLUTION_PENDING")
            applied = max(0, min(amount, self.spendable()))
            self.a["held"] -= applied
            self.a["reversed"] += applied
            self.a["shortfall"] += amount - applied
            if self.a["held"] == 0:
                self.state = self.terminal_state()
        else:
            raise RuleViolation("VALIDATION_FAILED")

    def check_invariant(self):
        assert self.a["funded"] == sum(self.a[b] for b in BUCKETS), self.a
        assert all(v >= 0 for v in self.a.values()), self.a
        assert self.blocked() + self.in_flight() <= self.a["held"], self.a


# ---- idempotency ----
def idempotency_outcome(existing, incoming_hash):
    if existing is None:
        return "execute"
    if existing["request_hash"] != incoming_hash:
        return "IDEMPOTENCY_CONFLICT"
    return {"in_progress": "IDEMPOTENCY_IN_PROGRESS",
            "needs_reconciliation": "IDEMPOTENCY_IN_PROGRESS"}.get(existing["status"], "return_stored_result")


# ---- policy ----
def evaluate_policy(rules, request):
    def holds(c):
        actual = request.get("attributes", {}).get(c["attribute"])
        if actual is None:
            return False
        op, v = c["operator"], c.get("value")
        return {"eq": lambda: actual == v, "neq": lambda: actual != v, "in": lambda: actual in v,
                "lte": lambda: actual <= v, "gte": lambda: actual >= v,
                "is_true": lambda: actual is True, "is_false": lambda: actual is False}[op]()

    def matches(r):
        who = (request.get("role") in r.get("roles", [])
               or request.get("service_principal_id") in r.get("service_principal_ids", []) and request.get("service_principal_id") is not None)
        return (who and request["action"] in r["actions"] and request["resource_type"] in r["resource_types"]
                and all(holds(c) for c in r.get("conditions", [])))

    effects = {r["effect"] for r in rules if matches(r)}
    return "ALLOW" if effects == {"ALLOW"} else "DENY"


# ---- storage (D44, rules storage.*) ----
STORAGE_KEY = re.compile(r"^[a-z0-9_-]+(/[a-z0-9_-]+)*\.[a-z0-9]{2,5}$")
SILO_ID = re.compile(r"^SILO-[A-Z0-9]+(-[A-Z0-9]+)*$")
OBJECT_ID = re.compile(r"^obj_[0-9A-HJKMNP-TV-Z]{26}$")
# Types recognised from their first bytes (hex). WEBP is RIFF, any 4 size bytes, then WEBP.
SIGNATURES = [("image/png", re.compile(r"^89504e470d0a1a0a")), ("image/jpeg", re.compile(r"^ffd8ff")),
              ("image/gif", re.compile(r"^47494638[79]61")), ("image/webp", re.compile(r"^52494646[0-9a-f]{8}57454250")),
              ("application/pdf", re.compile(r"^255044462d"))]
SNIFFED = {t for t, _ in SIGNATURES}


def storage_key(key):
    if len(key) > 255 or not STORAGE_KEY.match(key):
        raise RuleViolation("VALIDATION_FAILED")
    return key


def storage_path(silo_id, object_id):
    """The provider path: built from ids only, never from the application's key."""
    if not SILO_ID.match(silo_id) or not OBJECT_ID.match(object_id):
        raise RuleViolation("VALIDATION_FAILED")
    return f"silos/{silo_id}/{object_id}"


def sniff(first_bytes_hex):
    for content_type, signature in SIGNATURES:
        if signature.match(first_bytes_hex.lower()):
            return content_type
    return None


def storage_write(declared, accepted, first_bytes_hex, size_bytes, limit_bytes):
    """Returns the content type stored, or raises."""
    if size_bytes > limit_bytes or declared not in accepted:
        raise RuleViolation("VALIDATION_FAILED")
    found = sniff(first_bytes_hex)
    if (declared in SNIFFED or found is not None) and found != declared:
        raise RuleViolation("VALIDATION_FAILED")
    return declared


def _ts(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def storage_delete(status, retain_until, now):
    """The state a delete moves the object to."""
    if status != "stored":
        raise RuleViolation("INVALID_TRANSITION")
    if retain_until is not None and _ts(retain_until) > _ts(now):
        raise RuleViolation("INVALID_TRANSITION")
    return "deleting"


def storage_retention(current, requested, now):
    """retain_until only ever moves later, and never into the past."""
    if _ts(requested) <= _ts(now) or (current is not None and _ts(requested) < _ts(current)):
        raise RuleViolation("VALIDATION_FAILED")
    return requested


# ---- communications (D46, rules communications.*) ----
import hmac as _hmac

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
E164 = re.compile(r"^\+[1-9][0-9]{6,14}$")
MAX_ATTEMPTS = 5
BACKOFF_BASE_SECONDS = 240


def normalise_recipient(channel, recipient):
    value = recipient.strip()
    if channel == "email":
        value = value.lower()
        if len(value) > 254 or not EMAIL.match(value):
            raise RuleViolation("VALIDATION_FAILED")
        return value
    if channel == "sms" and E164.match(value):
        return value
    raise RuleViolation("VALIDATION_FAILED")


def mask_recipient(channel, normalised):
    if channel == "email":
        local, domain = normalised.rsplit("@", 1)
        return f"{local[0]}***@{domain[0]}***.{domain.rsplit('.', 1)[1]}"
    digits = normalised[1:]
    return "+" + digits[:2] + "*" * (len(digits) - 4) + digits[-2:]


def recipient_fingerprint(key_hex, channel, normalised):
    mac = _hmac.new(bytes.fromhex(key_hex), f"{channel}:{normalised}".encode(), hashlib.sha256).hexdigest()
    return "hmac-sha256:" + mac


def seal_key(ikm_hex, silo_id):
    """HKDF-SHA256 (RFC 5869), empty salt, 32 bytes, per Silo."""
    prk = _hmac.new(b"\0" * 32, bytes.fromhex(ikm_hex), hashlib.sha256).digest()
    info = f"silokit.communications.seal.v1:{silo_id}".encode()
    return _hmac.new(prk, info + b"\x01", hashlib.sha256).hexdigest()


def seal_associated_data(message):
    """The message fields a sealed part is bound to."""
    return canonical({k: message[k] for k in ("message_id", "silo_id", "channel", "purpose", "expires_at", "key_id")})


def cap_admits(admitted_at, now, cap):
    """Messages already admitted for one fingerprint and channel; the cap counts the UTC day of now."""
    day = now[:10]
    return sum(1 for t in admitted_at if t[:10] == day) < cap


def retry_delay(failures):
    """Seconds until the next attempt after this many failed attempts, or None: give up."""
    if failures < 1:
        raise RuleViolation("VALIDATION_FAILED")
    return None if failures >= MAX_ATTEMPTS else BACKOFF_BASE_SECONDS * 2 ** (failures - 1)


# ---- configuration (D48, rules configuration.*) ----
SETTING_KEY = re.compile(r"^[a-z][a-z0-9_]{0,31}(\.[a-z][a-z0-9_]{0,47}){1,3}$")
RESERVED_OWNERS = ("silokit", "core", "security", "ledger", "payment")
VAULT_REF = re.compile(r"^vault://[A-Za-z0-9/_.-]+$")
SETTING_TYPES = ("integer", "boolean", "string", "string_list", "money", "duration_seconds", "secret_ref")
LAYERS = ("default", "application", "silo")
SAFE_PATTERN = re.compile(r"^(?!.*\(\?)(?!.*\\[1-9kpPbB])[^\n]{1,200}$")  # no lookaround, flags, backreferences or \b


def setting_key(key):
    """Returns the owner (first segment) of a valid key."""
    if not isinstance(key, str) or len(key) > 128 or not SETTING_KEY.match(key):
        raise RuleViolation("VALIDATION_FAILED")
    owner = key.split(".", 1)[0]
    if owner in RESERVED_OWNERS:
        raise RuleViolation("VALIDATION_FAILED")
    return owner


def _amount(v):
    if not isinstance(v, str) or not re.match(r"^(0|[1-9][0-9]{0,17})$", v):
        raise RuleViolation("VALIDATION_FAILED")
    return int(v)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_definition(d):
    """A definition is consistent: bounds in order, a usable pattern, and its default a valid value."""
    setting_key(d["key"])
    t = d["type"]
    if t not in SETTING_TYPES or any(l not in ("application", "silo") for l in d["overridable_at"]):
        raise RuleViolation("VALIDATION_FAILED")
    if t in ("integer", "duration_seconds"):
        if not (_is_int(d["min"]) and _is_int(d["max"]) and d["min"] <= d["max"]):
            raise RuleViolation("VALIDATION_FAILED")
        if t == "duration_seconds" and d["min"] < 0:
            raise RuleViolation("VALIDATION_FAILED")
    if t == "string" and "pattern" in d:
        if not SAFE_PATTERN.match(d["pattern"]):
            raise RuleViolation("VALIDATION_FAILED")
        try:
            re.compile(d["pattern"])
        except re.error:
            raise RuleViolation("VALIDATION_FAILED")
    if t == "string" and "enum" in d and any(len(e) > d["max_length"] for e in d["enum"]):
        raise RuleViolation("VALIDATION_FAILED")
    if t == "money" and _amount(d["min_amount"]) > _amount(d["max_amount"]):
        raise RuleViolation("VALIDATION_FAILED")
    if t == "secret_ref" and "ref_prefix" in d and not VAULT_REF.match(d["ref_prefix"]):
        raise RuleViolation("VALIDATION_FAILED")
    check_value(d, d["default"])
    return True


def check_value(d, v):
    """A value fits its definition exactly; nothing is coerced (a "3" is not 3)."""
    t = d["type"]
    ok = False
    if t in ("integer", "duration_seconds"):
        ok = _is_int(v) and d["min"] <= v <= d["max"]
    elif t == "boolean":
        ok = isinstance(v, bool)
    elif t == "string":
        ok = (isinstance(v, str) and len(v) <= d["max_length"]
              and ("enum" not in d or v in d["enum"])
              and ("pattern" not in d or re.fullmatch(d["pattern"], v) is not None))
    elif t == "string_list":
        ok = (isinstance(v, list) and len(v) <= d["max_items"] and len(set(v)) == len(v)
              and all(isinstance(i, str) and 1 <= len(i) <= d["item_max_length"] for i in v))
    elif t == "money":
        ok = (isinstance(v, dict) and set(v) == {"amount", "currency"} and v["currency"] == d["currency"]
              and _amount(d["min_amount"]) <= _amount(v["amount"]) <= _amount(d["max_amount"]))
    elif t == "secret_ref":
        prefix = d.get("ref_prefix")
        ok = (isinstance(v, str) and VAULT_REF.match(v) is not None and ".." not in v
              and (prefix is None or v == prefix or v.startswith(prefix.rstrip("/") + "/")))
    if not ok:
        raise RuleViolation("VALIDATION_FAILED")
    return v


def resolve_setting(d, layers):
    """(value, source): the most specific layer the definition lets override and whose value still fits it;
    otherwise the default. layers maps application/silo to a value or None."""
    for layer in ("silo", "application"):
        v = layers.get(layer)
        if v is None or layer not in d["overridable_at"]:
            continue
        try:
            return check_value(d, v), layer
        except RuleViolation:
            continue
    return d["default"], "default"


def setting_change_digest(silo_id, key, value):
    """The proposal digest an approved change of type `configuration` is bound to."""
    return digest({"key": key, "silo_id": silo_id, "value": value})


def _hkdf32(ikm_hex, info):
    prk = _hmac.new(b"\0" * 32, bytes.fromhex(ikm_hex), hashlib.sha256).digest()
    return _hmac.new(prk, info.encode() + b"\x01", hashlib.sha256).digest()


def secret_key(master_hex, silo_id):
    """The sealed store's key for one Silo: HKDF-SHA256, empty salt, 32 bytes."""
    return _hkdf32(master_hex, f"silokit.configuration.secret.v1:{silo_id}").hex()


def secret_associated_data(ref, silo_id, key_id):
    return canonical({"key_id": key_id, "ref": ref, "silo_id": silo_id})


def secret_fingerprint(master_hex, silo_id, value):
    """16 hex characters that tell two values apart without revealing either."""
    key = _hkdf32(master_hex, f"silokit.configuration.fingerprint.v1:{silo_id}")
    return _hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def reveal_allowed(declared, ref):
    """A module may reveal a reference only under a prefix its manifest declares (whole path segments)."""
    if not VAULT_REF.match(ref) or ".." in ref:
        return False
    return any(ref == p or ref.startswith(p.rstrip("/") + "/") for p in declared)
