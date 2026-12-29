"""Reference evaluation of contract rules that JSON Schema cannot express.

This exists to keep the test vectors self-consistent. It is NOT an
implementation of Silo Kit: no storage, concurrency, authorization or I/O.
"""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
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


def atomic_attempt(existing, incoming_hash, work_succeeds):
    """D55: an idempotent unit of work whose record commits in the same transaction as its effect.

    `existing` is the committed record for the key, if any (a concurrent duplicate waits on the record's key
    until the first commits or rolls back, so it only ever sees a committed record or none). A failed or
    refused attempt rolls back with its claim and leaves no record, so the same key runs again.
    """
    if existing is not None:
        return {"outcome": idempotency_outcome(existing, incoming_hash), "work_runs": False,
                "record_after": existing["status"]}
    return {"outcome": "execute", "work_runs": True,
            "record_after": "completed" if work_succeeds else None}


# ---- policy ----
def policy_rule_valid(rule):
    """D71: a rule with `fields` may only list READ, so a decision on anything else always discloses every field."""
    return "fields" not in rule or rule["actions"] == ["READ"]


# ---- agents acting for a person (D73) ----
NEVER_DELEGABLE = json.loads((Path(__file__).resolve().parents[2] / "security/never-delegable.json").read_text(encoding="utf-8"))
DELEGATION_MAX_SECONDS = 30 * 24 * 3600


def never_delegable(action, resource_type):
    """D73 AG5: refused to every agent, SiloKit-wide, whatever the application's scopes say."""
    if {"action": action, "resource_type": resource_type} in NEVER_DELEGABLE["allowed"]:
        return False
    return action in NEVER_DELEGABLE["actions"] or resource_type in NEVER_DELEGABLE["resource_types"]


def delegation_scope_valid(scope):
    """D73 AG4/AG5: an application may not declare a scope covering a never-delegable action (rule authentication.delegation)."""
    return not any(never_delegable(c["action"], c["resource_type"]) for c in scope["covers"])


def delegation_window_valid(created_at, expires_at):
    """D73 AG3: a delegation lasts at most 30 days, and ends after it starts."""
    span = (_ts(expires_at) - _ts(created_at)).total_seconds()
    return 0 < span <= DELEGATION_MAX_SECONDS


def delegation_active(delegation, client_status, now):
    """D73 AG3/AG7: resolved live on every request: not revoked, not expired, its client not blocked."""
    return delegation["revoked_at"] is None and _ts(now) < _ts(delegation["expires_at"]) and client_status != "blocked"


def tool_registration_valid(tool, scopes):
    """D73 MC1 (rule mcp.tool-registration): never-delegable actions are refused when registered; a tool with a scope needs a
    declared scope covering its action; a public tool (scope null) only reads."""
    if never_delegable(tool["action"], tool["resource_type"]):
        return False
    if tool["scope"] is None:
        return tool["effect"] == "read"
    declared = {s["scope"]: s for s in scopes}
    pair = {"action": tool["action"], "resource_type": tool["resource_type"]}
    return tool["scope"] in declared and pair in declared[tool["scope"]]["covers"]


def policy_refusal_code(decision):
    """D73 AG4: outside the granted scopes refuses with SCOPE_NOT_GRANTED; every other denial is POLICY_DENIED."""
    if decision["effect"] == "ALLOW":
        return None
    return "SCOPE_NOT_GRANTED" if decision["reason"] == "scope_not_granted" else "POLICY_DENIED"


def _ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def decide_policy(rules, request):
    """Rules policy.initiated-via (D64, D73), policy.agent-client (D73) and policy.field-disclosure (D71). Returns effect, fields and reason."""
    # `security.*`, `viewer.*` and `agent.*` attributes come from the request only; a caller's own attributes of those names are dropped.
    attributes = {k: v for k, v in request.get("attributes", {}).items() if not k.startswith(("security.", "viewer.", "agent."))}
    via = request.get("security", {}).get("initiated_via", "direct")
    attributes["security.initiated_via"] = via
    if via == "agent":  # D73: before any rule, Core's own checks on the delegation
        d = request.get("delegation")
        if d is None:
            return {"effect": "DENY", "fields": None, "withheld": [], "reason": "delegation_missing"}
        if d["client_status"] == "blocked":
            return {"effect": "DENY", "fields": None, "withheld": [], "reason": "agent_client_blocked"}
        if never_delegable(request["action"], request["resource_type"]):
            return {"effect": "DENY", "fields": None, "withheld": [], "reason": "never_delegable"}
        if {"action": request["action"], "resource_type": request["resource_type"]} not in d["covers"]:
            return {"effect": "DENY", "fields": None, "withheld": [], "reason": "scope_not_granted"}
        attributes["agent.client_status"] = d["client_status"]
    viewer = request.get("viewer")
    if viewer is not None:
        attributes["viewer.relation"] = viewer["relation"]

    def holds(c):
        actual = attributes.get(c["attribute"])
        if actual is None:
            return False
        op, v = c["operator"], c.get("value")
        return {"eq": lambda: actual == v, "neq": lambda: actual != v, "in": lambda: actual in v,
                "lte": lambda: actual <= v, "gte": lambda: actual >= v,
                "is_true": lambda: actual is True, "is_false": lambda: actual is False}[op]()

    def matches(r):
        who = (request.get("role") in r.get("roles", [])
               or request.get("service_principal_id") in r.get("service_principal_ids", []) and request.get("service_principal_id") is not None)
        # D71: a rule with viewers matches only a request whose viewer's relation is listed; one without, only a request without a viewer.
        seen = (viewer is not None and viewer["relation"] in r["viewers"]) if "viewers" in r else viewer is None
        return (who and seen and request["action"] in r["actions"] and request["resource_type"] in r["resource_types"]
                and all(holds(c) for c in r.get("conditions", [])))

    matched = [r for r in rules if matches(r)]
    if any(r["effect"] == "DENY" and "fields" not in r for r in matched):
        return {"effect": "DENY", "fields": None, "withheld": [], "reason": "deny_rule_matched"}
    allows = [r for r in matched if r["effect"] == "ALLOW"]
    if not allows:
        return {"effect": "DENY", "fields": None, "withheld": [], "reason": "no_matching_allow"}
    withheld = sorted({f for r in matched if r["effect"] == "DENY" for f in r["fields"]})
    if any("fields" not in r for r in allows):
        return {"effect": "ALLOW", "fields": None, "withheld": withheld, "reason": "allow_rule_matched"}
    disclosed = sorted({f for r in allows for f in r["fields"]} - set(withheld))
    if not disclosed:
        return {"effect": "DENY", "fields": None, "withheld": [], "reason": "no_fields_disclosed"}
    return {"effect": "ALLOW", "fields": disclosed, "withheld": [], "reason": "allow_rule_matched"}


def evaluate_policy(rules, request):
    return decide_policy(rules, request)["effect"]


def disclose(decision, record, required=()):
    """D71 Disclosure: withheld fields are removed, never blanked; a required withheld field refuses with FIELD_WITHHELD."""
    if decision["effect"] != "ALLOW":
        raise RuleViolation("POLICY_DENIED")
    shown = lambda f: (decision["fields"] is None or f in decision["fields"]) and f not in decision["withheld"]
    if not all(shown(f) for f in required):
        raise RuleViolation("FIELD_WITHHELD")
    return {k: v for k, v in record.items() if shown(k)}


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
    if channel in ("sms", "whatsapp") and E164.match(value):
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


def person_reachable(channel, bound_phone, holds_persona, has_written):
    """Rule communications.person (D62): a PERSON named as a recipient is reached at their active bound phone,
    from a Silo where they hold a PERSONA or, for WhatsApp, on a connection they have written to. One code for
    every refusal, so it says nothing about the PERSON."""
    if channel not in ("sms", "whatsapp"):
        raise RuleViolation("VALIDATION_FAILED")
    if not bound_phone or not (holds_persona or (channel == "whatsapp" and has_written)):
        raise RuleViolation("RECIPIENT_UNAVAILABLE")
    return True


def retry_delay(failures):
    """Seconds until the next attempt after this many failed attempts, or None: give up."""
    if failures < 1:
        raise RuleViolation("VALIDATION_FAILED")
    return None if failures >= MAX_ATTEMPTS else BACKOFF_BASE_SECONDS * 2 ** (failures - 1)


# ---- channels (D60, rules channels.* and communications.whatsapp-*) ----
import base64 as _b64
from datetime import datetime as _dt, timezone as _tz

WINDOW_SECONDS = 24 * 3600
HANDLER_MAX_ATTEMPTS = 5
HANDLER_BACKOFF_BASE_SECONDS = 30
FLOOD_WINDOW_SECONDS = 60


def _ch_micros(ts):
    """A common/timestamp (whole seconds or up to six decimals, Z) as integer microseconds since the epoch."""
    whole, _, fraction = ts[:-1].partition(".")
    seconds = int(_dt.strptime(whole, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=_tz.utc).timestamp())
    return seconds * 1_000_000 + int((fraction + "000000")[:6])


def _ch_iso(epoch):
    return _dt.fromtimestamp(int(epoch), _tz.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def meta_signature(app_secret, raw_body):
    """X-Hub-Signature-256: sha256= and the hex HMAC-SHA256 of the raw body under the app secret."""
    if not app_secret:
        raise RuleViolation("WEBHOOK_REJECTED")
    return "sha256=" + _hmac.new(app_secret.encode(), raw_body.encode(), hashlib.sha256).hexdigest()


def twilio_signature(auth_token, url, params):
    """X-Twilio-Signature: Base64 HMAC-SHA1 of the configured URL followed by each POST name and value, sorted by name."""
    if not auth_token:
        raise RuleViolation("WEBHOOK_REJECTED")
    data = url + "".join(k + params[k] for k in sorted(params))
    return _b64.b64encode(_hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()).decode()


def verify_signature(provider, secret, header, raw_body=None, url=None, params=None):
    """Constant-time; a missing secret or header refuses (rule channels.signature-*)."""
    if not secret or not header:
        raise RuleViolation("WEBHOOK_REJECTED")
    expected = meta_signature(secret, raw_body) if provider == "meta" else twilio_signature(secret, url, params)
    if not _hmac.compare_digest(expected.encode(), header.encode()):
        raise RuleViolation("WEBHOOK_REJECTED")
    return True


def meta_handshake(verify_token, query):
    """Meta's subscription check: answer hub.challenge only for mode subscribe and the configured token."""
    if not verify_token or query.get("hub.mode") != "subscribe" or not query.get("hub.challenge"):
        raise RuleViolation("WEBHOOK_REJECTED")
    if not _hmac.compare_digest(verify_token.encode(), query.get("hub.verify_token", "").encode()):
        raise RuleViolation("WEBHOOK_REJECTED")
    return query["hub.challenge"]


def normalise_sender(provider, raw):
    """Meta sends digits without +; Twilio sends whatsapp:+E164. Both become E.164 or are refused."""
    value = raw
    if provider == "twilio":
        if not value.startswith("whatsapp:"):
            raise RuleViolation("VALIDATION_FAILED")
        value = value[len("whatsapp:"):]
    elif provider == "meta":
        if not value.isdigit():
            raise RuleViolation("VALIDATION_FAILED")
        value = "+" + value
    if not E164.match(value):
        raise RuleViolation("VALIDATION_FAILED")
    return value


def _meta_content(m):
    t = m.get("type")
    if t == "text":
        return {"type": "text", "text": m["text"]["body"]}
    if t == "interactive":
        i = m["interactive"]
        r = i.get(i.get("type"), {})
        if i.get("type") in ("button_reply", "list_reply"):
            return {"type": "reply", "reply_id": r["id"], "title": r.get("title", "")}
    if t == "button":
        return {"type": "reply", "reply_id": m["button"]["payload"], "title": m["button"].get("text", "")}
    if t == "location":
        loc = m["location"]
        return {"type": "location", "latitude": loc["latitude"], "longitude": loc["longitude"], "name": loc.get("name")}
    if t == "image" and _meta_image(m.get("image")) is not None:
        img = m["image"]
        return {"type": "image", "content_type": img["mime_type"], "size": None, "caption": img.get("caption") or None}
    return {"type": "unsupported", "provider_type": t if isinstance(t, str) and re.match(r"^[a-z_]{1,32}$", t) else "unknown"}


def normalise_meta(payload, phone_number_id):
    """Messages and failures for this connection's number; anything addressed to another number is refused."""
    if payload.get("object") != "whatsapp_business_account":
        raise RuleViolation("WEBHOOK_REJECTED")
    messages, failures = [], []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue
            v = change["value"]
            if v.get("metadata", {}).get("phone_number_id") != phone_number_id:
                raise RuleViolation("WEBHOOK_REJECTED")
            for m in v.get("messages", []):
                message = {"provider_message_ref": m["id"], "sender": normalise_sender("meta", m["from"]),
                           "provider_sent_at": _ch_iso(m["timestamp"]), "content": _meta_content(m)}
                if message["content"]["type"] == "image":
                    message["media"] = _meta_image(m["image"])
                messages.append(message)
            for s in v.get("statuses", []):
                if s.get("status") == "failed":
                    code = str((s.get("errors") or [{}])[0].get("code", "unknown"))
                    failures.append({"provider_message_id": s["id"], "code": code, "failed_at": _ch_iso(s["timestamp"])})
    return {"messages": messages, "failures": failures}


def normalise_twilio(params, number, received_at):
    """A Twilio form post: one message or one status callback. Twilio sends no message time: received_at is used."""
    if params.get("To") != "whatsapp:" + number:
        raise RuleViolation("WEBHOOK_REJECTED")
    if "MessageStatus" in params:
        if params["MessageStatus"] in ("failed", "undelivered"):
            return {"messages": [], "failures": [{"provider_message_id": params["MessageSid"], "code": params.get("ErrorCode") or "unknown", "failed_at": received_at}]}
        return {"messages": [], "failures": []}
    media = None
    if int(params.get("NumMedia", "0") or 0) > 0:
        media = _twilio_image(params)
        content = ({"type": "image", "content_type": params["MediaContentType0"], "size": None, "caption": params.get("Body") or None}
                   if media else {"type": "unsupported", "provider_type": "media"})
    elif params.get("ButtonPayload"):
        content = {"type": "reply", "reply_id": params["ButtonPayload"], "title": params.get("ButtonText", "")}
    elif params.get("Latitude") and params.get("Longitude"):
        content = {"type": "location", "latitude": float(params["Latitude"]), "longitude": float(params["Longitude"]), "name": params.get("Label") or None}
    elif params.get("Body"):
        content = {"type": "text", "text": params["Body"]}
    else:
        content = {"type": "unsupported", "provider_type": "unknown"}
    message = {"provider_message_ref": params["MessageSid"], "sender": normalise_sender("twilio", params["From"]),
               "provider_sent_at": received_at, "content": content}
    if media:
        message["media"] = media
    return {"messages": [message], "failures": []}


def flood_admits(received_at, now, cap):
    """Messages already admitted from one sender in the 60 seconds before now, now excluded."""
    n = _ch_micros(now)
    return sum(1 for t in received_at if n - FLOOD_WINDOW_SECONDS * 1_000_000 < _ch_micros(t) <= n) < cap


def next_for_sender(messages):
    """The one message a worker may hand on for a sender: none while one is handed_on; else the earliest open one."""
    if any(m["status"] == "handed_on" for m in messages):
        return None
    open_ = [m for m in messages if m["status"] in ("received", "retrying")]
    if not open_:
        return None
    return sorted(open_, key=lambda m: (_ch_micros(m["provider_sent_at"]), _ch_micros(m["received_at"]), m["inbound_id"]))[0]["inbound_id"]


def handler_retry_delay(failures):
    if failures < 1:
        raise RuleViolation("VALIDATION_FAILED")
    return None if failures >= HANDLER_MAX_ATTEMPTS else HANDLER_BACKOFF_BASE_SECONDS * 2 ** (failures - 1)


def assertion_allowed(mode, live_money_enabled):
    """A test connection never asserts in a Silo where live money is on."""
    return mode == "live" or not live_money_enabled


def window_open(last_inbound_at, now):
    return last_inbound_at is not None and 0 <= _ch_micros(now) - _ch_micros(last_inbound_at) < WINDOW_SECONDS * 1_000_000


def whatsapp_send_allowed(content, last_inbound_at, now, templates):
    """Free-form needs an open window; a template must be registered with that many parameters."""
    if content["type"] == "template":
        t = next((t for t in templates if t["name"] == content["name"] and t["language"] == content["language"]), None)
        if t is None or t["category"] not in ("utility", "authentication") or t["parameter_count"] != len(content["parameters"]):
            raise RuleViolation("VALIDATION_FAILED")
        return True
    ids = [b["id"] for b in content.get("buttons", content.get("rows", []))]
    if len(ids) != len(set(ids)):
        raise RuleViolation("VALIDATION_FAILED")
    if not window_open(last_inbound_at, now):
        raise RuleViolation("WHATSAPP_WINDOW_CLOSED")
    return True


def numbered_text(content):
    """How buttons and lists are sent where the provider cannot render them (rule communications.whatsapp-fallback)."""
    if content["type"] == "text":
        return content["text"]
    items = content["buttons"] if content["type"] == "buttons" else content["rows"]
    lines = [content["body"], ""]
    for n, item in enumerate(items, 1):
        lines.append(f"{n}. {item['title']}" + (f" - {item['description']}" if item.get("description") else ""))
    return "\n".join(lines)


def numbered_reply(content, text):
    """The id a typed number stands for, or None."""
    items = content["buttons"] if content["type"] == "buttons" else content["rows"]
    t = text.strip()
    if t.isdigit() and 1 <= int(t) <= len(items):
        return items[int(t) - 1]["id"]
    return None


# ---- channels media in (D67, rules channels.normalise, channels.media-fetch and channels.media-sniff) ----
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")
MAX_IMAGE_BYTES_DEFAULT = 5 * 1024 * 1024
MAX_IMAGE_BYTES_RANGE = (1024, 16 * 1024 * 1024)
MEDIA_MAX_REDIRECTS = 3
MEDIA_TIMEOUT_SECONDS = 15
# Exact hosts, or a leading dot for any host under that domain. To be confirmed against each provider when built.
MEDIA_HOSTS = {"meta": ("graph.facebook.com", "lookaside.fbsbx.com"), "twilio": ("api.twilio.com", ".twiliocdn.com")}
MEDIA_FETCH_STATUSES = ("handed_on",)
_TWILIO_MEDIA_URL = re.compile(r"^https://api\.twilio\.com/2010-04-01/Accounts/(AC[0-9a-f]{32})/Messages/([A-Z]{2}[0-9a-f]{32})/Media/(ME[0-9a-f]{32})$")


def _meta_image(img):
    """The sealed part of a Meta image: its media id and Meta's SHA-256 as lowercase hex (Meta may send Base64), or None."""
    if not isinstance(img, dict) or img.get("mime_type") not in IMAGE_TYPES:
        return None
    ref = img.get("id")
    if not isinstance(ref, str) or not re.match(r"^[0-9]{1,32}$", ref):
        return None
    digest = img.get("sha256")
    if digest is None:
        return {"ref": ref, "sha256": None}
    if isinstance(digest, str) and re.match(r"^[0-9a-fA-F]{64}$", digest):
        return {"ref": ref, "sha256": digest.lower()}
    try:
        raw = _b64.b64decode(digest, validate=True)
    except (ValueError, TypeError):
        return None
    return {"ref": ref, "sha256": raw.hex()} if len(raw) == 32 else None


def _twilio_image(params):
    """The sealed part of a Twilio image: its media URL, which must be this account's and this message's, or None."""
    if params.get("NumMedia") != "1" or params.get("MediaContentType0") not in IMAGE_TYPES:
        return None
    m = _TWILIO_MEDIA_URL.match(params.get("MediaUrl0", ""))
    if not m or m.group(1) != params.get("AccountSid") or m.group(2) != params.get("MessageSid"):
        return None
    return {"ref": params["MediaUrl0"], "sha256": None}


def check_max_image_bytes(value):
    lo, hi = MAX_IMAGE_BYTES_RANGE
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise RuleViolation("VALIDATION_FAILED")
    return True


def media_fetch_allowed(caller_is_handler, content_type, status, ref_present):
    """fetchMedia: Policy FETCH_MEDIA on inbound_message, by the handler's principal, for an image, while handed on."""
    if not caller_is_handler:
        raise RuleViolation("POLICY_DENIED")
    if content_type != "image":
        raise RuleViolation("VALIDATION_FAILED")
    if status not in MEDIA_FETCH_STATUSES or not ref_present:
        raise RuleViolation("MEDIA_UNAVAILABLE")
    return True


def media_url_allowed(provider, url):
    """https only, port 443, no user info, and a host on the provider's list."""
    from urllib.parse import urlsplit
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        return False
    if u.scheme != "https" or u.username is not None or u.password is not None or port not in (None, 443) or not u.hostname:
        return False
    host = u.hostname.lower().rstrip(".")
    return any(host == h if not h.startswith(".") else host.endswith(h) and len(host) > len(h) for h in MEDIA_HOSTS[provider])


def media_redirects_allowed(provider, chain):
    """The first URL and each redirect it leads to; at most three redirects, each on the same list."""
    if len(chain) - 1 > MEDIA_MAX_REDIRECTS or not all(media_url_allowed(provider, u) for u in chain):
        raise RuleViolation("MEDIA_REFUSED")
    return True


def sniff_image(head):
    """The image type the first bytes show, or None. JPEG FF D8 FF; PNG's 8-byte signature; WebP RIFF....WEBP."""
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def media_check(claimed, head, size, cap, sha256, expected_sha256=None):
    """After reading in full: the sniffed type must be the claimed one, the size within the cap, and Meta's hash equal."""
    if size < 1 or size > cap:
        raise RuleViolation("MEDIA_REFUSED")
    sniffed = sniff_image(head)
    if sniffed is None or sniffed != claimed:
        raise RuleViolation("MEDIA_REFUSED")
    if expected_sha256 is not None and not _hmac.compare_digest(expected_sha256, sha256):
        raise RuleViolation("MEDIA_REFUSED")
    return {"content_type": sniffed, "size": size, "sha256": sha256}


# ---- configuration (D48, rules configuration.*) ----
SETTING_KEY = re.compile(r"^[a-z][a-z0-9_]{0,31}(\.[a-z][a-z0-9_]{0,47}){1,3}$")
RESERVED_OWNERS = ("silokit", "core", "security", "ledger", "payment")
VAULT_REF = re.compile(r"^vault://[A-Za-z0-9/_.-]+$")
SETTING_TYPES = ("integer", "boolean", "string", "string_list", "money", "duration_seconds", "secret_ref")
LAYERS = ("default", "application", "silo", "scope")
OVERRIDE_LAYERS = ("application", "silo", "scope")
SCOPE_TYPE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
SCOPE_REF = re.compile(r"^([a-z][a-z0-9_]{0,31}):([a-z0-9][a-z0-9-]{0,63})$")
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
    if t not in SETTING_TYPES or any(l not in OVERRIDE_LAYERS for l in d["overridable_at"]):
        raise RuleViolation("VALIDATION_FAILED")
    # D51: `scope` is overridable exactly when the definition names a scope type; secret_ref is never scoped.
    scoped = "scope" in d["overridable_at"]
    if scoped != ("scope_type" in d):
        raise RuleViolation("VALIDATION_FAILED")
    if scoped and (t == "secret_ref" or not isinstance(d["scope_type"], str) or not SCOPE_TYPE.match(d["scope_type"])):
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


def scope_ref(ref):
    """(scope_type, id) of a valid scope reference `<type>:<id>` (D51); never a wildcard."""
    m = SCOPE_REF.match(ref) if isinstance(ref, str) else None
    if m is None:
        raise RuleViolation("VALIDATION_FAILED")
    return m.group(1), m.group(2)


def applies_to(d, scope):
    """Whether a read naming `scope` sees the definition's scope layer: only a place of its own scope type."""
    if scope is None:
        return False
    return "scope" in d["overridable_at"] and scope_ref(scope)[0] == d.get("scope_type")


def change_layer(d, scope=None):
    """The layer a set, clear or rollback changes: `silo` without a scope, `scope` with a place of the
    definition's scope type. Anything else is refused."""
    if scope is None:
        if "silo" not in d["overridable_at"]:
            raise RuleViolation("VALIDATION_FAILED")
        return "silo"
    if not applies_to(d, scope):
        raise RuleViolation("VALIDATION_FAILED")
    return "scope"


def next_setting_version(history, key, scope=None):
    """Versions count per (key, scope): 1 for the first change, then one more than the last."""
    return 1 + max((h["version"] for h in history if h["key"] == key and h.get("scope") == scope), default=0)


def resolve_setting(d, layers, scope=None):
    """(value, source): the most specific layer the definition lets override and whose value still fits it;
    otherwise the default. layers maps application/silo/scope to a value or None; the scope layer counts only
    when the read names a place of the definition's scope type (D51)."""
    order = (("scope",) if applies_to(d, scope) else ()) + ("silo", "application")
    for layer in order:
        v = layers.get(layer)
        if v is None or layer not in d["overridable_at"]:
            continue
        try:
            return check_value(d, v), layer
        except RuleViolation:
            continue
    return d["default"], "default"


def setting_change_digest(silo_id, key, value, scope=None):
    """The proposal digest an approved change of type `configuration` is bound to. A place's change also
    binds its scope (D51), so approving a value for one place never approves it for another; a Silo-layer
    digest is unchanged."""
    body = {"key": key, "silo_id": silo_id, "value": value}
    if scope is not None:
        scope_ref(scope)
        body["scope"] = scope
    return digest(body)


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


# ---- localization (D50, rules localization.*) ----
import unicodedata as _ud
from datetime import timezone as _utc_tz
from zoneinfo import ZoneInfo as _Zone

_TAG = re.compile(r"([A-Za-z]{2,3})(?:-([A-Za-z]{4}))?(?:-([A-Za-z]{2}|[0-9]{3}))?")
_NAMESPACE = re.compile(r"silokit\.[a-z0-9_]+|[a-z0-9_]+")
_MESSAGE_KEY = re.compile(r"[a-z0-9_]+(\.[a-z0-9_]+)+")
_Q = re.compile(r"q=(0(\.[0-9]{0,3})?|1(\.0{0,3})?)")
RTL_SCRIPTS = {"Adlm", "Arab", "Hebr", "Mand", "Nkoo", "Rohg", "Samr", "Syrc", "Thaa"}
RTL_LANGUAGES = {"ar", "ckb", "dv", "fa", "he", "ks", "lrc", "mzn", "ps", "sd", "syr", "ug", "ur", "yi"}
PLURAL_KEYWORDS = {"zero", "one", "two", "few", "many", "other"}
NUMBER_STYLES = {"integer", "percent"}
DATE_STYLES = {"short", "medium", "long", "full"}
FSI, PDI, NBSP = "⁨", "⁩", " "


def canonical_locale(tag):
    """language[-Script][-REGION] in canonical case; anything else is refused."""
    m = _TAG.fullmatch(tag) if isinstance(tag, str) else None
    if not m:
        raise RuleViolation("VALIDATION_FAILED")
    language, script, region = m.groups()
    return language.lower() + (f"-{script.title()}" if script else "") + (f"-{region.upper()}" if region else "")


def _base(tag):
    """The tag without its region: zu-ZA -> zu, sr-Latn-RS -> sr-Latn."""
    parts = tag.split("-")
    return "-".join(p for p in parts if not (p.isupper() or p.isdigit()))


def check_supported(default, supported):
    if not 1 <= len(supported) <= 50 or len(set(supported)) != len(supported):
        raise RuleViolation("VALIDATION_FAILED")
    if any(canonical_locale(t) != t for t in supported + [default]) or default not in supported:
        raise RuleViolation("VALIDATION_FAILED")
    return supported


def parse_accept_language(header):
    """Language ranges in order of preference; malformed ranges, * and q=0 are skipped."""
    if header is None or len(header) > 1000:
        return []
    ranges = []
    for position, item in enumerate(header.split(",")):
        parts = [p.strip() for p in item.split(";")]
        weight = 1.0
        if len(parts) > 2 or not parts[0] or parts[0] == "*":
            continue
        if len(parts) == 2:
            if not _Q.fullmatch(parts[1]):
                continue
            weight = float(parts[1][2:])
        try:
            tag = canonical_locale(parts[0])
        except RuleViolation:
            continue
        if weight > 0:
            ranges.append((-weight, position, tag))
    return [tag for _, _, tag in sorted(ranges)]


def negotiate(tag, supported):
    """The exact tag; else the same language (and script) with a region, first in the supported list; else the bare language."""
    if tag in supported:
        return tag
    base = _base(tag)
    for candidate in supported:
        if _base(candidate) == base and candidate != base:
            return candidate
    return base if base in supported else None


def locale_direction(tag):
    parts = tag.split("-")
    script = next((p for p in parts[1:] if len(p) == 4), None)
    return "rtl" if (script in RTL_SCRIPTS if script else parts[0] in RTL_LANGUAGES) else "ltr"


def resolve_locale(explicit, preference, accept_language, default, supported):
    """Explicit choice, preference, Accept-Language, Silo default. Never country, IP address or currency."""
    check_supported(default, supported)

    def result(locale, source):
        return {"locale": locale, "source": source, "direction": locale_direction(locale)}

    for source, candidate in (("explicit", explicit), ("preference", preference)):
        if candidate is None:
            continue
        try:
            tag = canonical_locale(candidate)
        except RuleViolation:
            continue
        if tag in supported:
            return result(tag, source)
    for tag in parse_accept_language(accept_language):
        found = negotiate(tag, supported)
        if found:
            return result(found, "negotiated")
    return result(default, "default")


def fallback_chain(locale, silo_default, application_default):
    chain = [locale, _base(locale), silo_default, application_default]
    return [t for i, t in enumerate(chain) if t not in chain[:i]]


def message_key(namespace, key):
    if not _NAMESPACE.fullmatch(namespace) or namespace == "silokit" or len(namespace) > 64:
        raise RuleViolation("VALIDATION_FAILED")
    if len(key) > 200 or not _MESSAGE_KEY.fullmatch(key) or not key.startswith(namespace + "."):
        raise RuleViolation("VALIDATION_FAILED")
    return key


def catalogue_file_name(namespace, locale):
    message_key(namespace, namespace + ".x")
    if canonical_locale(locale) != locale:
        raise RuleViolation("VALIDATION_FAILED")
    return f"{namespace}.{locale}.json"


class _MessageParser:
    """The ICU MessageFormat subset SiloKit allows: simple, number, date and time arguments; plural, selectordinal and
    select with an `other` case; apostrophe quoting. No markup, no HTML entities, no skeletons, no numbered arguments."""

    def __init__(self, text):
        self.s, self.args = text, {}

    def fail(self):
        raise RuleViolation("VALIDATION_FAILED")

    def ws(self, i):
        while i < len(self.s) and self.s[i].isspace():
            i += 1
        return i

    def word(self, i, pattern=r"[a-z][a-z0-9_]*"):
        m = re.compile(pattern).match(self.s, i)
        if not m:
            self.fail()
        return m.group(0), m.end()

    def text(self, i, nested, plural, out=None):
        s = self.s
        while i < len(s):
            c = s[i]
            if c == "'":
                if s[i + 1:i + 2] == "'":
                    out is not None and out.append("'")
                    i += 2
                elif s[i + 1:i + 2] in ("{", "}") or (plural and s[i + 1:i + 2] == "#"):
                    j = s.find("'", i + 1)
                    if j < 0:
                        self.fail()
                    out is not None and out.append(s[i + 1:j])
                    i = j + 1
                else:
                    out is not None and out.append(c)
                    i += 1
            elif c == "{":
                i = self.argument(i + 1, out)
            elif c == "}":
                if not nested:
                    self.fail()
                return i
            elif c == "<" and re.match(r"<[A-Za-z/!?]", s[i:i + 2]):
                self.fail()
            elif c == "&" and re.match(r"&(#[0-9]+|#x[0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]*);", s[i:]):
                self.fail()
            else:
                out is not None and out.append(c)
                i += 1
        if nested:
            self.fail()
        return i

    def record(self, name, kind):
        if self.args.setdefault(name, kind) != kind or len(self.args) > 20:
            self.fail()

    def argument(self, i, out):
        name, i = self.word(self.ws(i))
        i = self.ws(i)
        if self.s[i:i + 1] == "}":
            self.record(name, "simple")
            if out is not None:
                out.append(("arg", name))
            return i + 1
        if self.s[i:i + 1] != ",":
            self.fail()
        if out is not None:
            raise RuleViolation("UNSUPPORTED_BY_REFERENCE")
        kind, i = self.word(self.ws(i + 1), r"[a-z]+")
        i = self.ws(i)
        if kind in ("number", "date", "time"):
            self.record(name, kind)
            if self.s[i:i + 1] == ",":
                style, i = self.word(self.ws(i + 1), r"[a-z]+")
                if style not in (NUMBER_STYLES if kind == "number" else DATE_STYLES):
                    self.fail()
                i = self.ws(i)
            if self.s[i:i + 1] != "}":
                self.fail()
            return i + 1
        if kind not in ("plural", "selectordinal", "select") or self.s[i:i + 1] != ",":
            self.fail()
        self.record(name, kind)
        i = self.ws(i + 1)
        plural = kind != "select"
        if plural and self.s.startswith("offset:", i):
            _, i = self.word(i + 7, r"[0-9]+")
        cases = set()
        while True:
            i = self.ws(i)
            if self.s[i:i + 1] == "}":
                break
            if plural:
                case, i = self.word(i, r"=[0-9]+|[a-z]+")
                if not case.startswith("=") and case not in PLURAL_KEYWORDS:
                    self.fail()
            else:
                case, i = self.word(i, r"[a-z0-9_]+")
            if case in cases:
                self.fail()
            cases.add(case)
            i = self.ws(i)
            if self.s[i:i + 1] != "{":
                self.fail()
            i = self.text(i + 1, True, plural) + 1
        if "other" not in cases:
            self.fail()
        return i + 1


def message_arguments(text):
    """The argument names and kinds a message uses; raises for anything outside the allowed subset."""
    if not isinstance(text, str) or not 1 <= len(text) <= 2000:
        raise RuleViolation("VALIDATION_FAILED")
    parser = _MessageParser(text)
    parser.text(0, False, False)
    return parser.args


def check_catalogues(namespace, default_locale, catalogues):
    """CI check for one namespace: the default-locale catalogue is the complete set; other locales use only its keys,
    with the same argument names. Returns the keys each other locale lacks (they fall back at run time)."""
    if default_locale not in catalogues:
        raise RuleViolation("VALIDATION_FAILED")
    arguments = {}
    for locale, messages in catalogues.items():
        if canonical_locale(locale) != locale:
            raise RuleViolation("VALIDATION_FAILED")
        arguments[locale] = {message_key(namespace, k): set(message_arguments(v)) for k, v in messages.items()}
    default = arguments[default_locale]
    missing = {}
    for locale, args in arguments.items():
        if locale == default_locale:
            continue
        if not set(args) <= set(default) or any(args[k] != default[k] for k in args):
            raise RuleViolation("VALIDATION_FAILED")
        missing[locale] = sorted(set(default) - set(args))
    return missing


def lookup(key, chain, catalogues):
    for locale in chain:
        if key in catalogues.get(locale, {}):
            return {"locale": locale, "message": catalogues[locale][key]}
    raise RuleViolation("VALIDATION_FAILED")


def render_simple(text, params):
    """Renders a message whose arguments are all simple; each value is wrapped in directional isolates. Plural,
    select and typed arguments are ICU's (the reference refuses them with UNSUPPORTED_BY_REFERENCE)."""
    message_arguments(text)
    out = []
    _MessageParser(text).text(0, False, False, out)
    rendered = []
    for part in out:
        if isinstance(part, tuple):
            if part[1] not in params:
                raise RuleViolation("VALIDATION_FAILED")
            rendered.append(FSI + str(params[part[1]]) + PDI)
        else:
            rendered.append(part)
    return "".join(rendered)


# Formatting from CLDR data (rule localization.format). The data is read from the pinned CLDR version; the
# digits always come from integers, never floating point.
def _split_number_pattern(pattern):
    positive = pattern.split(";")[0]
    start = min(i for i, ch in enumerate(positive) if ch in "#0")
    end = max(i for i, ch in enumerate(positive) if ch in "#0") + 1
    while start > 0 and positive[start - 1] in "#0,":
        start -= 1
    if end < len(positive) and positive[end] == ".":
        end += 1
        while end < len(positive) and positive[end] in "#0":
            end += 1
    return positive[:start], positive[start:end], positive[end:]


def _group_sizes(number_pattern):
    parts = number_pattern.split(".")[0].split(",")
    if len(parts) == 1:
        return 0, 0
    return len(parts[-1]), len(parts[-2]) if len(parts) > 2 else len(parts[-1])


def _group_digits(digits, primary, secondary):
    if not primary or len(digits) <= primary:
        return [digits]
    head, groups = digits[:-primary], [digits[-primary:]]
    while len(head) > secondary:
        groups.insert(0, head[-secondary:])
        head = head[:-secondary]
    return ([head] if head else []) + groups


def _digits(text, zero):
    return "".join(chr(ord(zero) + ord(c) - 48) if "0" <= c <= "9" else c for c in text)


def format_integer(value, data):
    if not re.fullmatch(r"0|[1-9][0-9]{0,17}", value):
        raise RuleViolation("VALIDATION_FAILED")
    prefix, number, suffix = _split_number_pattern(data["decimal_pattern"])
    groups = [_digits(g, data["zero"]) for g in _group_digits(value, *_group_sizes(number))]
    return prefix + data["group"].join(groups) + suffix


def format_money(amount, currency, data, registry):
    """Integer minor units with the SiloKit currency registry's scale (not CLDR's fraction digits). CLDR currency
    spacing: a no-break space between the symbol and the digits when the symbol's adjacent character is not a symbol."""
    if not re.fullmatch(r"0|[1-9][0-9]{0,17}", amount) or currency not in registry:
        raise RuleViolation("VALIDATION_FAILED")
    scale, symbol = registry[currency]["minor_unit_scale"], data["currency_symbols"][currency]
    prefix, number, suffix = _split_number_pattern(data["currency_pattern"])
    digits = amount.rjust(scale + 1, "0")
    integer, fraction = (digits[:-scale], digits[-scale:]) if scale else (digits, "")
    body = data["group"].join(_digits(g, data["zero"]) for g in _group_digits(integer, *_group_sizes(number)))
    if scale:
        body += data["decimal"] + _digits(fraction, data["zero"])
    if prefix.endswith("¤") and not _ud.category(symbol[-1]).startswith("S"):
        prefix += NBSP
    if suffix.startswith("¤") and not _ud.category(symbol[0]).startswith("S"):
        suffix = NBSP + suffix
    return prefix.replace("¤", symbol) + body + suffix.replace("¤", symbol)


def _date_tokens(pattern):
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "'":
            j = pattern.index("'", i + 1)
            yield "literal", pattern[i + 1:j] or "'"
            i = j + 1
        elif ch.isascii() and ch.isalpha():
            j = i
            while j < len(pattern) and pattern[j] == ch:
                j += 1
            yield "field", pattern[i:j]
            i = j
        else:
            yield "literal", ch
            i += 1


def format_datetime(at, time_zone, style, data):
    """The locale's short date or short time pattern, in an explicit IANA time zone (never the server's)."""
    t = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_utc_tz.utc).astimezone(_Zone(time_zone))
    fields = {"y": lambda n: str(t.year % 100).zfill(2) if n == 2 else str(t.year).zfill(n),
              "M": lambda n: str(t.month).zfill(n), "d": lambda n: str(t.day).zfill(n),
              "H": lambda n: str(t.hour).zfill(n), "h": lambda n: str(t.hour % 12 or 12).zfill(n),
              "m": lambda n: str(t.minute).zfill(n)}
    out = []
    for kind, token in _date_tokens(data[style]):
        if kind == "literal":
            out.append(token)
        elif token[0] == "a":
            out.append(data["am_pm"][t.hour >= 12])
        elif token[0] in fields:
            out.append(_digits(fields[token[0]](len(token)), data["zero"]))
        else:
            raise RuleViolation("UNSUPPORTED_BY_REFERENCE")
    return "".join(out)


# ---- authentication (D52, rules authentication.*) ----
import base64 as _b64
from datetime import timedelta

AUTH_PURPOSE = re.compile(r"^(sign_in|step_up|new_device|recovery|guardian_consent|[a-z][a-z0-9_]{0,31}:[a-z][a-z0-9_]{0,47})$")
AUTH_BUILTIN = ("sign_in", "step_up", "new_device", "recovery", "guardian_consent")
AUTH_KEY_USES = ("fingerprint", "code", "token", "access", "seal")
PHONE_PROVIDER = "silokit.phone"
# Actions reserved to module-auth's own flows, and the purposes each may use (D54: replacing a recovery email
# also takes a `step_up` code to the phone; removing it takes only that).
AUTH_ACTIONS = {"auth.sign_in": ("sign_in",), "auth.recovery_email.set": ("recovery", "step_up"),
                "auth.recovery_email.remove": ("step_up",), "auth.recovery.email": ("recovery",),
                "auth.recovery.complete": ("recovery",), "auth.passkey.register": ("step_up",),
                "auth.passkey.revoke": ("step_up",)}
LIMIT_WINDOWS = {"per_target_hour": 3600, "per_target_day": 86400, "per_ip_minute": 60, "per_scope_minute": 60,
                 "global_minute": 60, "phone_match_per_asker_hour": 3600, "phone_match_per_phone_hour": 3600,
                 "phone_match_per_silo_hour": 3600}
CODE_POLICY_BOUNDS = {"code_length": (4, 10), "code_ttl_seconds": (60, 600), "max_attempts": (1, 5),
                      "failed_block_seconds": (60, 86400), "lock_after_failed_challenges": (1, 20),
                      "lock_window_seconds": (60, 86400), "lock_seconds": (60, 86400), "grant_ttl_seconds": (30, 600),
                      "access_ttl_seconds": (60, 900), "suspicious_lock_seconds": (60, 86400),
                      "retired_phone_block_seconds": (86400, 31536000), "recovery_deadline_seconds": (3600, 604800)}


def auth_key(master_hex, use):
    """module-auth's Hub keys, one per use: HKDF-SHA256, empty salt, 32 bytes. Never per Silo: sign-in is Hub-wide."""
    if use not in AUTH_KEY_USES:
        raise RuleViolation("VALIDATION_FAILED")
    return _hkdf32(master_hex, f"silokit.auth.{use}.v1").hex()


def _hmac_tag(key_hex, message):
    return "hmac-sha256:" + _hmac.new(bytes.fromhex(key_hex), message.encode("utf-8"), hashlib.sha256).hexdigest()


def auth_fingerprint(key_hex, kind, value):
    """Phones are E.164 and emails lower-cased (the communications normalisation); device identifiers are opaque."""
    if kind == "phone":
        value = normalise_recipient("sms", value)
    elif kind == "email":
        value = normalise_recipient("email", value)
    elif kind != "device" or not 8 <= len(value) <= 256:
        raise RuleViolation("VALIDATION_FAILED")
    return _hmac_tag(key_hex, f"{kind}:{value}")


def code_hash(key_hex, challenge_id, code):
    """Bound to its challenge, so one stored hash never verifies a code for another challenge."""
    return _hmac_tag(key_hex, f"{challenge_id}:{code}")


def token_hash(key_hex, token):
    """Grants and refresh tokens are stored only as this."""
    return _hmac_tag(key_hex, token)


def code_from_bytes(random_hex, length):
    """A uniform code from CSPRNG output: big-endian uint32 words, rejecting words at or above the largest multiple
    of 10**length, so no digit is more likely than another. None: more random bytes are needed."""
    if not 4 <= length <= 10:
        raise RuleViolation("VALIDATION_FAILED")
    modulus = 10 ** length
    data = bytes.fromhex(random_hex)
    if length > 9:  # 10 digits need two words
        limit = (2 ** 64 // modulus) * modulus
        words = [int.from_bytes(data[i:i + 8], "big") for i in range(0, len(data) - 7, 8)]
    else:
        limit = (2 ** 32 // modulus) * modulus
        words = [int.from_bytes(data[i:i + 4], "big") for i in range(0, len(data) - 3, 4)]
    for w in words:
        if w < limit:
            return str(w % modulus).zfill(length)
    return None


def check_binding(purpose, binding):
    if not isinstance(purpose, str) or not AUTH_PURPOSE.match(purpose):
        raise RuleViolation("VALIDATION_FAILED")
    action = binding.get("action")
    if not isinstance(action, str) or not SETTING_KEY.match(action):
        raise RuleViolation("VALIDATION_FAILED")
    if action in AUTH_ACTIONS and purpose not in AUTH_ACTIONS[action]:
        raise RuleViolation("VALIDATION_FAILED")
    if action.startswith("auth.") and action not in AUTH_ACTIONS:
        raise RuleViolation("VALIDATION_FAILED")
    if purpose == "sign_in" and (action != "auth.sign_in" or "channel" not in binding or "audience" not in binding):
        raise RuleViolation("VALIDATION_FAILED")
    if action.startswith("auth.recovery.") and "resource_ref" not in binding:  # a recovery's own steps name it
        raise RuleViolation("VALIDATION_FAILED")
    if action.startswith("auth.passkey.") and ("session_id" not in binding or (action == "auth.passkey.revoke") != ("resource_ref" in binding)):
        raise RuleViolation("VALIDATION_FAILED")  # D65: a passkey change names its session; a revocation, its passkey



def recovery_email_change(operation, has_email, step_up):
    """Rule authentication.recovery-email-change (D54). operation: `set` or `remove`; has_email: the PERSON
    already has a recovery email; step_up: None when no step_up grant came, else `valid` or `invalid` (as
    consume_grant would find it, bound to the same action and session). The grant is judged first, so a
    caller without one learns nothing about whether an email exists."""
    if operation not in ("set", "remove"):
        raise RuleViolation("VALIDATION_FAILED")
    if operation == "set" and not has_email:
        return {"step_up_required": False, "notice_to_old": False}  # the first email: its own code only
    if step_up != "valid":
        raise RuleViolation("UNAUTHENTICATED")
    if not has_email:
        raise RuleViolation("RESOURCE_NOT_FOUND")
    return {"step_up_required": True, "notice_to_old": True}

def binding_digest(purpose, binding):
    check_binding(purpose, binding)
    return digest({"purpose": purpose, "binding": binding})


def check_challenge_target(purpose, target_kind, delivery, recovery_status=None):
    """Which target and delivery each purpose takes. A recovery_id target follows the recovery's stage."""
    if purpose == "sign_in":
        ok = target_kind == "phone" and delivery == "sms"
    elif purpose in ("step_up", "new_device"):
        ok = target_kind == "session_id" and delivery == "sms"
    elif purpose == "guardian_consent":
        ok = target_kind == "person_id" and delivery == "sms"
    elif purpose == "recovery":
        if target_kind == "recovery_id":
            expected = {"awaiting_email": "email", "ready": "sms"}.get(recovery_status)
            if expected is None:
                raise RuleViolation("INVALID_TRANSITION")
            ok = delivery == expected
        else:
            ok = target_kind == "email" and delivery == "email"
    else:
        ok = target_kind in ("session_id", "person_id") and delivery == "sms"
    if not ok:
        raise RuleViolation("VALIDATION_FAILED")


def challenge_after_attempt(challenge, correct, now):
    """One verification attempt. An expired challenge expires without its code being checked."""
    if challenge["status"] != "issued":
        raise RuleViolation("INVALID_TRANSITION")
    if _ts(now) >= _ts(challenge["expires_at"]):
        return {"status": "expired", "attempts_left": challenge["attempts_left"]}
    if correct:
        return {"status": "verified", "attempts_left": challenge["attempts_left"]}
    left = challenge["attempts_left"] - 1
    return {"status": "failed" if left == 0 else "issued", "attempts_left": left}


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def target_state(failures, now, policy):
    """failures: when each failed challenge for one target ended. Locked beats blocked."""
    t_now = _ts(now)
    times = sorted(_ts(f) for f in failures)
    recent = [t for t in times if (t_now - t).total_seconds() < policy["lock_window_seconds"]]
    if len(recent) >= policy["lock_after_failed_challenges"]:
        until = recent[-1] + timedelta(seconds=policy["lock_seconds"])
        if until > t_now:
            return {"state": "locked", "until": _iso(until)}
    if times:
        until = times[-1] + timedelta(seconds=policy["failed_block_seconds"])
        if until > t_now:
            return {"state": "blocked", "until": _iso(until)}
    return {"state": "open", "until": None}


def window_admits(admitted_at, now, window_seconds, limit):
    """Sliding window: issues in (now - window, now] stay under the limit."""
    t_now = _ts(now)
    return sum(1 for t in admitted_at if 0 <= (t_now - _ts(t)).total_seconds() < window_seconds) < limit


def check_code_policy(policy):
    if set(policy) != set(CODE_POLICY_BOUNDS) | {"new_device_mode"}:
        raise RuleViolation("VALIDATION_FAILED")
    for name, (lo, hi) in CODE_POLICY_BOUNDS.items():
        v = policy[name]
        if not _is_int(v) or not lo <= v <= hi:
            raise RuleViolation("VALIDATION_FAILED")
    if policy["new_device_mode"] not in ("notify", "hold"):
        raise RuleViolation("VALIDATION_FAILED")


def consume_grant(grant, purpose, binding, now):
    """grant: the stored record. Every refusal is the same error, so a caller learns nothing about why."""
    if (grant["consumed"] or _ts(now) >= _ts(grant["expires_at"]) or grant["purpose"] != purpose
            or grant["binding_digest"] != binding_digest(purpose, binding)):
        raise RuleViolation("UNAUTHENTICATED")
    return {"purpose": purpose, "binding_digest": grant["binding_digest"], "consumed_at": now}


def _b64url(data):
    return _b64.urlsafe_b64encode(data).rstrip(b"=").decode()


def access_token(key_hex, kid, claims):
    """HS256 JWS, compact. Header and claims are canonical JSON, so the token is reproducible."""
    head = _b64url(canonical({"alg": "HS256", "kid": kid, "typ": "JWT"}).encode())
    body = _b64url(canonical(claims).encode())
    sig = _hmac.new(bytes.fromhex(key_hex), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64url(sig)}"


def verify_access(key_hex, token, audience, now_unix):
    """Signature in constant time, then issuer, audience, expiry and an active session status."""
    try:
        head, body, sig = token.split(".")
        expected = _hmac.new(bytes.fromhex(key_hex), f"{head}.{body}".encode(), hashlib.sha256).digest()
        pad = lambda s: s + "=" * (-len(s) % 4)
        if not _hmac.compare_digest(_b64.urlsafe_b64decode(pad(sig)), expected):
            raise ValueError
        header = json.loads(_b64.urlsafe_b64decode(pad(head)))
        claims = json.loads(_b64.urlsafe_b64decode(pad(body)))
    except (ValueError, TypeError):
        raise RuleViolation("UNAUTHENTICATED")
    if (header.get("alg") != "HS256" or claims.get("iss") != "silokit" or claims.get("aud") != audience
            or not now_unix < claims.get("exp", 0) or claims.get("sst") != "active"):
        raise RuleViolation("UNAUTHENTICATED")
    return claims


def refresh_outcome(session_status, current_generation, presented_generation, now, expires_at):
    """rotate: issue generation + 1. reuse: an already-rotated token came back, so the family is revoked."""
    if session_status not in ("active", "pending_confirmation") or _ts(now) >= _ts(expires_at):
        raise RuleViolation("UNAUTHENTICATED")
    if presented_generation == current_generation:
        return "rotate"
    if presented_generation < current_generation:
        return "reuse"
    raise RuleViolation("UNAUTHENTICATED")


def suspicious(device_status, ip_country, recent_countries):
    """A new device signing in from a country unlike the person's recent sign-ins."""
    return device_status != "trusted" and bool(ip_country) and bool(recent_countries) and ip_country not in recent_countries


def session_start(mode, device_status, has_other_trusted_device, is_suspicious):
    """device_status: None for a device never seen with this PERSON."""
    if device_status == "disowned" or is_suspicious:
        return {"outcome": "blocked"}
    if device_status == "trusted":
        return {"outcome": "started", "status": "active", "device_status": "trusted", "alert": False}
    if not has_other_trusted_device:  # the first device: there is nobody else to ask
        return {"outcome": "started", "status": "active", "device_status": "trusted", "alert": False}
    status = "active" if mode == "notify" else "pending_confirmation"
    return {"outcome": "started", "status": status, "device_status": "pending", "alert": True}


def answer_allowed(answering, target):
    """Sessions as {session_id, person_id, status, device_status}."""
    if (answering["session_id"] == target["session_id"] or answering["person_id"] != target["person_id"]
            or answering["status"] != "active" or answering["device_status"] != "trusted"
            or target["status"] not in ("active", "pending_confirmation") or target["device_status"] != "pending"):
        raise RuleViolation("POLICY_DENIED")


def recovery_decide(recovery, decided_by, now):
    if recovery["status"] != "awaiting_approval":
        raise RuleViolation("INVALID_TRANSITION")
    if decided_by == recovery["requested_by"]:
        raise RuleViolation("POLICY_DENIED")
    if _ts(now) >= _ts(recovery["deadline"]):
        raise RuleViolation("INVALID_TRANSITION")


def phone_auth_ref(subject):
    if not re.match(r"^aus_[0-9A-HJKMNP-TV-Z]{26}$", subject):
        raise RuleViolation("VALIDATION_FAILED")
    return {"provider": PHONE_PROVIDER, "subject": subject}


# ---- application tables (D53, rules application.*) ----

APPLICATION_ID = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
# Names an application id may not take, nor start with followed by "_": SiloKit's own prefix and its modules'
# names, so that `<id>_` can never reach a SiloKit or module table.
RESERVED_APPLICATION_IDS = frozenset([
    "silokit", "app", "pg", "core", "agent", "auth", "backup", "cache", "channels", "communication", "communications",
    "configuration", "content", "context", "conversation", "database", "deploy", "disaster", "domain", "ecommerce",
    "evidence", "gateway", "gigs", "infrastructure", "launch", "localization", "memory", "networking", "observability",
    "platform", "security", "storage", "workflow",
])
# Core functions an application migration may call; their table argument must still be its own.
APPLICATION_CORE_FUNCTIONS = frozenset(["silokit_current_silo", "silokit_protect_table", "silokit_append_only",
                                        "silokit_append_only_expires"])

_APP_NAME = r'((?:"[^"]+"|[A-Za-z_][\w$]*)(?:\.(?:"[^"]+"|[A-Za-z_][\w$]*))*)'
_APP_CREATE = re.compile(r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:UNIQUE\s+)?(?:TEMP(?:ORARY)?\s+)?"
                         r"(MATERIALIZED\s+VIEW|TABLE|SEQUENCE|TYPE|DOMAIN|FUNCTION|PROCEDURE|TRIGGER|INDEX|VIEW|POLICY|SCHEMA|EXTENSION|ROLE)\s+"
                         r"(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?" + _APP_NAME, re.I)
_APP_FORBIDDEN_KINDS = {"SCHEMA", "EXTENSION", "ROLE"}
_APP_REFERENCE = re.compile(r"(?=\b(ALTER\s+(?:TABLE|SEQUENCE|TYPE|FUNCTION|INDEX|VIEW)(?:\s+ONLY)?(?:\s+IF\s+EXISTS)?|INSERT\s+INTO|UPDATE|REFERENCES|ON|FROM|JOIN|INTO|EXECUTE\s+(?:FUNCTION|PROCEDURE))\s+"
                            + _APP_NAME + ")", re.I)
_APP_KEYWORDS = {"DELETE", "UPDATE", "INSERT", "CONFLICT", "COMMIT", "TABLE", "ONLY", "EACH", "LATERAL", "SELECT", "ROW", "STATEMENT",
                 "CASCADE", "SET", "TRUNCATE", "IF", "COLUMN", "SEQUENCE", "TYPE", "FUNCTION", "ALL", "NOT", "ON", "NULL", "RESTRICT",
                 "NO", "ACTION", "DEFAULT", "VALUES", "SCHEMA", "INDEX", "VIEW"}
_APP_CORE_CALL = re.compile(r"\b(silokit_protect_table|silokit_append_only_expires|silokit_append_only)\s*\(\s*'([^']*)'", re.I)
_APP_GRANT = re.compile(r"^\s*(GRANT|REVOKE)\b", re.I | re.M)
_APP_SILOKIT_CALL = re.compile(r"\b(silokit_\w+)\s*\(", re.I)
_APP_SILO_SETTING = re.compile(r"\bset_config\s*\(\s*'silokit\.|\bSET\s+(?:LOCAL\s+|SESSION\s+)?silokit\.|\bRESET\s+silokit\.", re.I)


def check_application_id(app_id):
    """Rule application.tables: the application's id names its namespace (`app:<id>`) and its prefix (`<id>_`)."""
    if not isinstance(app_id, str) or not APPLICATION_ID.match(app_id):
        raise RuleViolation("VALIDATION_FAILED")
    if app_id in RESERVED_APPLICATION_IDS or any(app_id.startswith(r + "_") for r in RESERVED_APPLICATION_IDS):
        raise RuleViolation("VALIDATION_FAILED")
    return app_id


def _app_object(name):
    """The object a (possibly qualified, possibly quoted) name points at, lower-cased: `public.x` is `x`;
    `t.col` (a column) is `t`; any other schema stays as written, so it fails the prefix."""
    parts = [p.strip('"').lower() for p in re.findall(r'"[^"]+"|[^.]+', name)]
    if len(parts) > 1 and parts[0] == "public":
        parts = parts[1:]
    return parts[0]


def application_statement_violations(app_id, sql):
    """Rule application.tables, on a migration's text, beyond Core's additive rules: every object it creates
    starts with `<id>_`; it names no object outside that prefix (other than Core's isolation functions), calls
    no other `silokit_` function and never sets the Silo itself; no schemas, extensions, roles or grants. Returns sorted `reason:object` strings; empty when it conforms."""
    check_application_id(app_id)
    prefix = app_id + "_"
    text = re.sub(r"^\s*--.*$", "", sql, flags=re.M)
    found = set()
    for m in _APP_CREATE.finditer(text):
        kind = re.sub(r"\s+", " ", m.group(1).upper())
        name = _app_object(m.group(2))
        if kind in _APP_FORBIDDEN_KINDS:
            found.add("forbidden:" + kind.lower())
        elif not (kind == "INDEX" and name.upper() == "ON") and not name.startswith(prefix):
            found.add("prefix:" + name)
    for m in _APP_REFERENCE.finditer(text):
        name = _app_object(m.group(2))
        if name.upper() in _APP_KEYWORDS or name in APPLICATION_CORE_FUNCTIONS or name.startswith(prefix):
            continue
        found.add("outside:" + name)
    for m in _APP_CORE_CALL.finditer(text):
        if not _app_object(m.group(2)).startswith(prefix):
            found.add("outside:" + _app_object(m.group(2)))
    for m in _APP_SILOKIT_CALL.finditer(text):
        if m.group(1).lower() not in APPLICATION_CORE_FUNCTIONS:
            found.add("outside:" + m.group(1).lower())
    if _APP_SILO_SETTING.search(text):
        found.add("outside:silokit.silo_id")
    if _APP_GRANT.search(text):
        found.add("grant")
    return sorted(found)


# Rule application.append-only, expiry (D70, amendment v12.1.35).
APPEND_ONLY_MIN_KEEP = 7 * 86400


def append_only_keep_change(old_keep, new_keep):
    """`silokit_append_only_expires` on a table: `keep` (seconds) is at least 7 days, and a table already marked
    may only lengthen it (`old_keep` None when not yet marked). Returns the period kept; else VALIDATION_FAILED."""
    if not isinstance(new_keep, int) or isinstance(new_keep, bool) or new_keep < APPEND_ONLY_MIN_KEEP:
        raise RuleViolation("VALIDATION_FAILED")
    if old_keep is not None and new_keep < old_keep:
        raise RuleViolation("VALIDATION_FAILED")
    return new_keep


def append_only_delete_allowed(table_marked, expiring_table, table, row_age, keep):
    """The append-only guard on DELETE: only a row of a marked table, while Core's `AppendOnlyExpiry` has set
    `silokit.expiring` to that table for the transaction, and older than `keep` seconds. UPDATE and TRUNCATE
    are always refused."""
    return bool(table_marked) and expiring_table == table and keep is not None and row_age > keep


def application_table_violations(app_id, tables):
    """Rule application.tables, on the database after a migration: every table with the application's prefix
    has `silo_id` and Core's forced isolation. `tables`: [{table, silo_id, protected}]."""
    check_application_id(app_id)
    found = set()
    for t in tables:
        if not t["table"].startswith(app_id + "_"):
            continue
        if not t["silo_id"]:
            found.add("silo_id:" + t["table"])
        elif not t["protected"]:
            found.add("unprotected:" + t["table"])
    return sorted(found)


def check_application_event(app_id, event_type, producer, catalog_types):
    """Rule application.events: an application's event names it as producer (`app:<id>`) and is not one of
    SiloKit's catalogued types."""
    check_application_id(app_id)
    if producer != "app:" + app_id or event_type in catalog_types or not re.match(r"^[A-Z][A-Za-z0-9]+$", event_type):
        raise RuleViolation("VALIDATION_FAILED")


# ---- split collections (D56) ----
def split_plan(amount, shares, accounts, declaration):
    """Rule split.plan. `amount`: the intent's amount in minor units. `shares`: [{payee_account_id, amount, hold}].
    `accounts`: {payee_account_id: {status, provider_account_id, persona_id}}. `declaration`: the adapter's
    split_collection (or None) with the intent's provider account under `provider_account_id`.
    Returns the platform share and each share's first state. No shares: all of it is the platform's (D59)."""
    if not isinstance(amount, int) or amount <= 0 or len(shares) > 10:
        raise RuleViolation("VALIDATION_FAILED")
    if not shares:  # a platform-only collection (D59): nothing is split, so any provider that collects may take it
        return {"platform_share": amount, "states": []}
    if not declaration or not declaration.get("supported") or len(shares) > declaration["max_payees"]:
        raise RuleViolation("SPLIT_NOT_SUPPORTED")
    seen, total = set(), 0
    for s in shares:
        if not isinstance(s["amount"], int) or s["amount"] <= 0 or s["payee_account_id"] in seen:
            raise RuleViolation("VALIDATION_FAILED")
        seen.add(s["payee_account_id"])
        a = accounts.get(s["payee_account_id"])
        if a is None or a["status"] != "verified" or a["provider_account_id"] != declaration["provider_account_id"]:
            raise RuleViolation("PAYEE_ACCOUNT_REQUIRED")
        total += s["amount"]
    if total > amount:
        raise RuleViolation("VALIDATION_FAILED")
    return {"platform_share": amount - total,
            "states": [share_initial(s["hold"], declaration["hold_and_release"]) for s in shares]}


def share_initial(hold, hold_and_release):
    """Rule split.share-state: a share waits for a release only if it asks to and the provider can hold it and
    release it by API; otherwise it settles on the provider's schedule."""
    return "held" if hold and hold_and_release == "api" else "settling"


def net_receivables(shares, receivables, payees):
    """Rule receivable.netting. When a split intent is created, each payee's open receivables (oldest due first,
    as given) take up to the share's amount; what they take moves to the platform share. `payees`:
    {payee_account_id: persona_id}. `receivables`: [{receivable_id, payee_persona_id, outstanding}]. Returns the
    netted shares, the platform's extra and the collections. A share netted to zero is dropped."""
    left = {r["receivable_id"]: r["outstanding"] for r in receivables}
    out, netted, extra = [], [], 0
    for s in shares:
        amount = s["amount"]
        for r in receivables:
            if r["payee_persona_id"] != payees[s["payee_account_id"]] or amount == 0 or left[r["receivable_id"]] == 0:
                continue
            take = min(amount, left[r["receivable_id"]])
            left[r["receivable_id"]] -= take
            amount -= take
            extra += take
            netted.append({"receivable_id": r["receivable_id"], "payee_account_id": s["payee_account_id"], "amount": take})
        if amount > 0:
            out.append(dict(s, amount=amount))
    return {"shares": out, "platform_extra": extra, "netted": netted}


def split_refund(refund, refunded_before, intent_amount, platform_left, shares, allocation, refund_from_settled_share):
    """Rule split.refund. `shares`: {share_id: {status, left}} where `left` is the share not yet refunded.
    `allocation`: {platform, shares: {share_id: amount}}. Returns per share "reverse" (held: taken back at the
    provider) or "receivable" (already settling or settled: refunded from the platform's balance and owed by the
    payee). The payer always gets the whole refund."""
    if refund <= 0 or refunded_before + refund > intent_amount:
        raise RuleViolation("VALIDATION_FAILED")
    if allocation["platform"] < 0 or allocation["platform"] + sum(allocation["shares"].values()) != refund or allocation["platform"] > platform_left:
        raise RuleViolation("VALIDATION_FAILED")
    out = {}
    for sid, amt in allocation["shares"].items():
        s = shares.get(sid)
        if s is None or amt <= 0 or amt > s["left"]:
            raise RuleViolation("VALIDATION_FAILED")
        if s["status"] in ("releasing", "reversing"):
            raise RuleViolation("PROVIDER_OUTCOME_UNKNOWN")
        if s["status"] == "held":
            out[sid] = "reverse"
        elif s["status"] in ("settling", "settled"):
            if refund_from_settled_share != "platform_balance":
                raise RuleViolation("SPLIT_NOT_SUPPORTED")
            out[sid] = "receivable"
        else:
            raise RuleViolation("INVALID_TRANSITION")
    return out


def receivable_overdue(due_at, grace_days, now):
    """Rule receivable.overdue: past due_at plus the Silo's grace days, an open receivable blocks the payee's
    payouts (RECEIVABLE_OVERDUE). Collections to the payee still run: that is how it is paid."""
    from datetime import timedelta as _td
    return _ts(now) >= _ts(due_at) + _td(days=grace_days)


# ---- supplier payouts (D58) ----
LIVE_PAYOUT_STATES = {"requested", "reserved", "submitted", "unknown", "succeeded"}


def payout_basis_allowed(existing, basis, payee_account_id):
    """Rule payout.basis-once. `existing`: the Silo's platform payouts [{basis, payee_account_id, status}]. A new
    request for a basis and payee account is refused while one is live or done; failed and cancelled ones may be
    replaced. Idempotency keys are separate: a retried request returns its own payout before this check."""
    for p in existing:
        if p["basis"] == basis and p["payee_account_id"] == payee_account_id and p["status"] in LIVE_PAYOUT_STATES:
            raise RuleViolation("PAYOUT_BASIS_PAID")
    return True


def net_payout(amount, receivables, persona_id):
    """Rule payout.netting. The payee PERSONA's open receivables, oldest due first (as given), take up to the
    payout's amount. Returns what is sent to the provider, the collections, and whether the provider is called
    at all (netted to nothing: the payout succeeds without a call)."""
    left, netted = amount, []
    for r in receivables:
        if r["payee_persona_id"] != persona_id or left == 0 or r["outstanding"] == 0:
            continue
        take = min(left, r["outstanding"])
        left -= take
        netted.append({"receivable_id": r["receivable_id"], "amount": take})
    return {"send": left, "netted": netted, "provider_call": left > 0}


def platform_funds(custody, in_flight, send):
    """Rule payout.platform-funds. The platform's `custody` balance less what platform payouts not yet ended will
    send must cover what this payout sends (`INSUFFICIENT_FUNDS`)."""
    if send < 0 or custody - in_flight < send:
        raise RuleViolation("INSUFFICIENT_FUNDS")
    return True


# ---- passkeys (D65, amendment v12.1.28) ----
# WebAuthn Level 3 §7.1 (registering a credential) and §7.2 (verifying an assertion), attestation `none`.
# Inputs are the browser's JSON forms (RegistrationResponseJSON, AuthenticationResponseJSON): base64url, no padding.

PASSKEY_ALGORITHMS = (-8, -7, -257)          # EdDSA (Ed25519), ES256 (P-256), RS256 (RSA ≥ 2048 bits)
PASSKEY_CHALLENGE_BYTES = 32
PASSKEY_TIMEOUT_SECONDS = 300                # a ceremony's challenge lives 5 minutes
PASSKEY_GRANT_SECONDS = 120                  # a passkey grant lives 2 minutes, used once
PASSKEY_FIRST_SIGN_IN_SECONDS = 600          # the first passkey: a phone sign-in under 10 minutes old
ASSURANCE_RANK = {"delegated": 0, "single_factor": 1, "phishing_resistant": 2}  # D73 AG6: an agent never meets a step-up
SESSION_ASSURANCE = {"code": "single_factor", "channel_assertion": "single_factor", "code_and_passkey": "phishing_resistant"}
_B64URL = re.compile(r"^[A-Za-z0-9_-]*$")
_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$")


def _unb64url(text, error="UNAUTHENTICATED"):
    if not isinstance(text, str) or not _B64URL.match(text) or len(text) % 4 == 1:
        raise RuleViolation(error)
    return _b64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def cbor_decode(data, whole=True):
    """The CBOR WebAuthn needs (RFC 8949): unsigned and negative integers, byte and text strings, arrays, maps,
    false, true and null, definite lengths only. Anything else, or bytes left over when `whole`, is
    UNAUTHENTICATED. Returns the value, or (value, bytes used) when not `whole`."""
    def item(pos, depth):
        if depth > 16 or pos >= len(data):
            raise RuleViolation("UNAUTHENTICATED")
        major, info = data[pos] >> 5, data[pos] & 31
        pos += 1
        if info < 24:
            arg = info
        elif info in (24, 25, 26, 27):
            n = 1 << (info - 24)
            if pos + n > len(data):
                raise RuleViolation("UNAUTHENTICATED")
            arg, pos = int.from_bytes(data[pos:pos + n], "big"), pos + n
        else:
            raise RuleViolation("UNAUTHENTICATED")  # indefinite lengths and reserved values
        if major == 0:
            return arg, pos
        if major == 1:
            return -1 - arg, pos
        if major in (2, 3):
            if pos + arg > len(data):
                raise RuleViolation("UNAUTHENTICATED")
            raw = bytes(data[pos:pos + arg])
            if major == 3:
                try:
                    raw = raw.decode("utf-8")
                except UnicodeDecodeError:
                    raise RuleViolation("UNAUTHENTICATED")
            return raw, pos + arg
        if major == 4:
            out = []
            for _ in range(arg):
                v, pos = item(pos, depth + 1)
                out.append(v)
            return out, pos
        if major == 5:
            out = {}
            for _ in range(arg):
                k, pos = item(pos, depth + 1)
                if not isinstance(k, (int, str)) or k in out:
                    raise RuleViolation("UNAUTHENTICATED")
                out[k], pos = item(pos, depth + 1)
            return out, pos
        if major == 7 and info in (20, 21, 22):
            return {20: False, 21: True, 22: None}[info], pos
        raise RuleViolation("UNAUTHENTICATED")  # tags, floats, undefined
    value, used = item(0, 0)
    if whole:
        if used != len(data):
            raise RuleViolation("UNAUTHENTICATED")
        return value
    return value, used


def parse_authenticator_data(data):
    """WebAuthn §6.1: the RP id hash, the flags, the signature counter, and, with AT, the attested credential
    data (AAGUID, credential id, COSE public key as its own bytes). Extensions (ED) are skipped over."""
    if len(data) < 37:
        raise RuleViolation("UNAUTHENTICATED")
    flags = data[32]
    out = {"rp_id_hash": data[:32], "up": bool(flags & 0x01), "uv": bool(flags & 0x04), "be": bool(flags & 0x08),
           "bs": bool(flags & 0x10), "at": bool(flags & 0x40), "ed": bool(flags & 0x80),
           "sign_count": int.from_bytes(data[33:37], "big"), "credential": None}
    pos = 37
    if out["at"]:
        if len(data) < pos + 18:
            raise RuleViolation("UNAUTHENTICATED")
        length = int.from_bytes(data[pos + 16:pos + 18], "big")
        if length == 0 or length > 1023 or len(data) < pos + 18 + length:
            raise RuleViolation("UNAUTHENTICATED")
        credential_id = data[pos + 18:pos + 18 + length]
        pos += 18 + length
        key, used = cbor_decode(data[pos:], whole=False)
        if not isinstance(key, dict):
            raise RuleViolation("UNAUTHENTICATED")
        out["credential"] = {"aaguid": data[37:53], "credential_id": credential_id, "public_key": data[pos:pos + used], "key": key}
        pos += used
    if out["ed"]:
        extensions, used = cbor_decode(data[pos:], whole=False)
        if not isinstance(extensions, dict):
            raise RuleViolation("UNAUTHENTICATED")
        pos += used
    if pos != len(data):
        raise RuleViolation("UNAUTHENTICATED")
    return out


def check_client_data(client_data_json, ceremony, challenge, origins):
    """§7.1 steps 7–10 and §7.2 steps 11–14: the type, the challenge (compared in constant time), an allowed origin,
    and never a cross-origin iframe. `challenge` is the raw 32 bytes the relying party issued."""
    try:
        c = json.loads(client_data_json.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise RuleViolation("UNAUTHENTICATED")
    if not isinstance(c, dict) or c.get("type") != ceremony:
        raise RuleViolation("UNAUTHENTICATED")
    if not _hmac.compare_digest(_unb64url(c.get("challenge")), challenge):
        raise RuleViolation("UNAUTHENTICATED")
    if c.get("origin") not in origins or c.get("crossOrigin", False) is not False:
        raise RuleViolation("UNAUTHENTICATED")
    return c


def _cose_key(key, algorithm):
    """The COSE key (RFC 9053) must match its algorithm: OKP Ed25519 for -8, EC2 P-256 for -7, RSA ≥ 2048 bits
    for -257."""
    if key.get(3) != algorithm or algorithm not in PASSKEY_ALGORITHMS:
        raise RuleViolation("UNAUTHENTICATED")
    if algorithm == -8:
        ok = key.get(1) == 1 and key.get(-1) == 6 and isinstance(key.get(-2), bytes) and len(key[-2]) == 32
    elif algorithm == -7:
        ok = key.get(1) == 2 and key.get(-1) == 1 and all(isinstance(key.get(k), bytes) and len(key[k]) == 32 for k in (-2, -3))
    else:
        ok = key.get(1) == 3 and isinstance(key.get(-1), bytes) and isinstance(key.get(-2), bytes) and \
            int.from_bytes(key[-1], "big").bit_length() >= 2048
    if not ok:
        raise RuleViolation("UNAUTHENTICATED")
    return key


def _verify_signature(key, algorithm, signature, message):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
    try:
        if algorithm == -8:
            ed25519.Ed25519PublicKey.from_public_bytes(key[-2]).verify(signature, message)
        elif algorithm == -7:
            public = ec.EllipticCurvePublicNumbers(int.from_bytes(key[-2], "big"), int.from_bytes(key[-3], "big"), ec.SECP256R1()).public_key()
            public.verify(signature, message, ec.ECDSA(hashes.SHA256()))  # ASN.1 DER, as WebAuthn §6.5.6 says
        else:
            public = rsa.RSAPublicNumbers(int.from_bytes(key[-2], "big"), int.from_bytes(key[-1], "big")).public_key()
            public.verify(signature, message, padding.PKCS1v15(), hashes.SHA256())
    except (InvalidSignature, ValueError):
        raise RuleViolation("UNAUTHENTICATED")


def passkey_registration(response, expected):
    """Rule authentication.passkey-registration (§7.1). `expected`: challenge (base64url), rp_id, origins,
    known_credential_ids (base64url, every credential this RP holds). Returns what the relying party keeps."""
    if not isinstance(response, dict) or response.get("type") != "public-key" or response.get("id") != response.get("rawId"):
        raise RuleViolation("UNAUTHENTICATED")
    r = response.get("response") or {}
    check_client_data(_unb64url(r.get("clientDataJSON")), "webauthn.create", _unb64url(expected["challenge"]), expected["origins"])
    attestation = cbor_decode(_unb64url(r.get("attestationObject")))
    if not isinstance(attestation, dict) or not isinstance(attestation.get("fmt"), str) or not isinstance(attestation.get("attStmt"), dict) \
            or not isinstance(attestation.get("authData"), bytes):
        raise RuleViolation("UNAUTHENTICATED")
    data = parse_authenticator_data(attestation["authData"])  # attestation `none`: the statement is not evaluated
    if not _hmac.compare_digest(data["rp_id_hash"], hashlib.sha256(expected["rp_id"].encode()).digest()):
        raise RuleViolation("UNAUTHENTICATED")
    if not (data["up"] and data["uv"] and data["at"]) or (data["bs"] and not data["be"]):
        raise RuleViolation("UNAUTHENTICATED")
    credential = data["credential"]
    if _b64url(credential["credential_id"]) != response["id"]:
        raise RuleViolation("UNAUTHENTICATED")
    algorithm = credential["key"].get(3)
    _cose_key(credential["key"], algorithm)
    if response["id"] in expected["known_credential_ids"]:
        raise RuleViolation("UNAUTHENTICATED")
    transports = r.get("transports", [])
    return {"credential_id": response["id"], "public_key": _b64url(credential["public_key"]), "algorithm": algorithm,
            "sign_count": data["sign_count"], "backup_eligible": data["be"], "backed_up": data["bs"],
            "transports": sorted(t for t in transports if t in ("ble", "hybrid", "internal", "nfc", "smart-card", "usb"))}


def passkey_counter(stored, received):
    """§6.1.1: a counter that is not higher than the stored one, both non-zero, may mean a cloned authenticator."""
    if stored == 0 and received == 0:
        return "ok"
    return "ok" if received > stored else "clone_suspected"


def passkey_assertion(response, expected):
    """Rule authentication.passkey-assertion (§7.2). `expected`: challenge, rp_id, origins, credential
    {credential_id, public_key, algorithm, sign_count}, user_handle (base64url) or null. Returns the new counter,
    whether it suggests a clone, and the backup state."""
    credential = expected["credential"]
    if not isinstance(response, dict) or response.get("type") != "public-key" or response.get("id") != response.get("rawId") \
            or response.get("id") != credential["credential_id"]:
        raise RuleViolation("UNAUTHENTICATED")
    r = response.get("response") or {}
    client_data_json = _unb64url(r.get("clientDataJSON"))
    check_client_data(client_data_json, "webauthn.get", _unb64url(expected["challenge"]), expected["origins"])
    if r.get("userHandle") is not None and expected.get("user_handle") is not None and r["userHandle"] != expected["user_handle"]:
        raise RuleViolation("UNAUTHENTICATED")
    raw = _unb64url(r.get("authenticatorData"))
    data = parse_authenticator_data(raw)
    if not _hmac.compare_digest(data["rp_id_hash"], hashlib.sha256(expected["rp_id"].encode()).digest()):
        raise RuleViolation("UNAUTHENTICATED")
    if not (data["up"] and data["uv"]) or (data["bs"] and not data["be"]):
        raise RuleViolation("UNAUTHENTICATED")
    key = _cose_key(cbor_decode(_unb64url(credential["public_key"])), credential["algorithm"])
    _verify_signature(key, credential["algorithm"], _unb64url(r.get("signature")), raw + hashlib.sha256(client_data_json).digest())
    return {"sign_count": data["sign_count"], "counter": passkey_counter(credential["sign_count"], data["sign_count"]), "backed_up": data["bs"]}


def passkey_addition(active_passkeys, enrollment, signed_in_seconds_ago, passkey_grant):
    """Rule authentication.passkey-enrollment. The first passkey (none active: never had one, or lost them all)
    needs a valid enrollment grant for this PERSON and a phone sign-in under 10 minutes old; any further one a
    valid passkey grant. `enrollment` and `passkey_grant` are "valid", "invalid" or None. A phone code alone is
    never enough."""
    if active_passkeys == 0:
        if enrollment != "valid" or signed_in_seconds_ago is None or not 0 <= signed_in_seconds_ago <= PASSKEY_FIRST_SIGN_IN_SECONDS:
            raise RuleViolation("UNAUTHENTICATED")
        return "enrollment"
    if passkey_grant != "valid":
        raise RuleViolation("UNAUTHENTICATED")
    return "assertion"


def session_assurance(method):
    if method not in SESSION_ASSURANCE:
        raise RuleViolation("VALIDATION_FAILED")
    return SESSION_ASSURANCE[method]


def assurance_admits(required, actual):
    """Rule authentication.session-assurance: an audience and channel may require an assurance; a session below it
    is ASSURANCE_REQUIRED. No requirement admits every session."""
    if required is None:
        return True
    if required not in ASSURANCE_RANK or actual not in ASSURANCE_RANK:
        raise RuleViolation("VALIDATION_FAILED")
    if ASSURANCE_RANK[actual] < ASSURANCE_RANK[required]:
        raise RuleViolation("ASSURANCE_REQUIRED")
    return True


def check_passkey_config(config, test_mode=False):
    """Rule authentication.passkey-config, at boot: `rp_id` a lower-case host name (not an IP address); 1–10
    origins, each https://<host>[:port] whose host is `rp_id` or ends with `.<rp_id>`; http only for localhost in
    test mode; `rp_name` 1–64 characters; `enrollment_ttl` 3600–604800 seconds (default 86400)."""
    if not isinstance(config, dict) or set(config) - {"rp_id", "rp_name", "origins", "enrollment_ttl"}:
        raise RuleViolation("VALIDATION_FAILED")
    rp_id, name, origins = config.get("rp_id"), config.get("rp_name"), config.get("origins")
    if not isinstance(rp_id, str) or not _HOST.match(rp_id) or re.match(r"^[0-9.]+$", rp_id) or (rp_id == "localhost" and not test_mode):
        raise RuleViolation("VALIDATION_FAILED")
    if not isinstance(name, str) or not 1 <= len(name) <= 64:
        raise RuleViolation("VALIDATION_FAILED")
    ttl = config.get("enrollment_ttl", 86400)
    if not isinstance(ttl, int) or isinstance(ttl, bool) or not 3600 <= ttl <= 604800:
        raise RuleViolation("VALIDATION_FAILED")
    if not isinstance(origins, list) or not 1 <= len(origins) <= 10 or len(set(origins)) != len(origins):
        raise RuleViolation("VALIDATION_FAILED")
    for origin in origins:
        m = re.match(r"^(https|http)://([a-z0-9.-]+)(:[0-9]{1,5})?$", origin) if isinstance(origin, str) else None
        if m is None:
            raise RuleViolation("VALIDATION_FAILED")
        scheme, host = m.group(1), m.group(2)
        if scheme == "http" and not (test_mode and host == "localhost"):
            raise RuleViolation("VALIDATION_FAILED")
        if host != rp_id and not host.endswith("." + rp_id):
            raise RuleViolation("VALIDATION_FAILED")
    return {"rp_id": rp_id, "rp_name": name, "origins": list(origins), "enrollment_ttl": ttl}


# ---- Phone match (D66, amendment v12.1.32) ----

PHONE_MATCH_LIMITS = ("phone_match_per_asker_hour", "phone_match_per_phone_hour", "phone_match_per_silo_hour")
PHONE_MATCH_MAX_CANDIDATES = 1000
PHONE_MATCH_RETENTION_SECONDS = 172800
PHONE_MATCH_SIGNAL = "auth.phone_match_burst"
_PERSON_ID = re.compile(r"^per_[0-9A-HJKMNP-TV-Z]{26}$")
_APP_PURPOSE = re.compile(r"^[a-z][a-z0-9_]{0,31}:[a-z][a-z0-9_]{0,47}$")


def check_phone_match(request):
    """Rule authentication.phone-match, the request: an E.164 phone, 1-1,000 distinct PERSON ids (the candidates), an
    application purpose `<application>:<name>`, and optionally the asking PERSON."""
    if not isinstance(request, dict) or set(request) - {"phone", "candidates", "purpose", "asker_person_id"} \
            or not {"phone", "candidates", "purpose"} <= set(request):
        raise RuleViolation("VALIDATION_FAILED")
    phone, candidates, purpose = request["phone"], request["candidates"], request["purpose"]
    if not isinstance(phone, str) or not E164.match(phone):
        raise RuleViolation("VALIDATION_FAILED")
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= PHONE_MATCH_MAX_CANDIDATES \
            or not all(isinstance(c, str) and _PERSON_ID.match(c) for c in candidates) or len(set(candidates)) != len(candidates):
        raise RuleViolation("VALIDATION_FAILED")
    if not isinstance(purpose, str) or not _APP_PURPOSE.match(purpose):
        raise RuleViolation("VALIDATION_FAILED")
    asker = request.get("asker_person_id")
    if asker is not None and (not isinstance(asker, str) or not _PERSON_ID.match(asker)):
        raise RuleViolation("VALIDATION_FAILED")
    return {"phone": phone, "candidates": list(candidates), "purpose": purpose, "asker_person_id": asker}


def phone_match_limit(counts, limits, has_asker):
    """Rule authentication.phone-match, the limits: the first limit already reached by the matches admitted in the
    last hour (per asker when one is named, per phone fingerprint in the Silo, per Silo), or None. Any is RATE_LIMITED;
    the Silo's also signals `auth.phone_match_burst`. A refused match is not counted."""
    for name, key in (("phone_match_per_asker_hour", "asker"), ("phone_match_per_phone_hour", "phone"),
                      ("phone_match_per_silo_hour", "silo")):
        if key == "asker" and not has_asker:
            continue
        if counts[key] >= limits[name]:
            return name
    return None


def phone_match(phone, candidates, bindings, personas):
    """Rule authentication.phone-match, the answer: the candidate whose *active* binding is this phone and who holds
    a PERSONA (not erased) in the caller's Silo, else None. A phone bound to anyone else, pending, retired or unknown
    gives None alike."""
    for b in bindings:
        if b["status"] == "active" and b["phone"] == phone and b["person_id"] in candidates and b["person_id"] in personas:
            return b["person_id"]
    return None



# ---------------------------------------------------------------- identity.erasure (D68)

ERASURE_GUARDS = ("person_not_erased", "no_unsettled_funds", "no_open_disputes", "no_legal_holds", "retention_plan")
ERASURE_FUNDS = ("wallet_minor", "open_escrows", "unsettled_shares", "payouts_in_flight", "open_receivables")
ERASURE_OVERDUE_SECONDS = 86400
ERASURE_OVERDUE_SIGNAL = "identity.erasure_overdue"


def persona_has_unsettled_funds(position):
    """Rule identity.erasure, funds for one PERSONA in one Silo: a non-zero wallet balance, an escrow they are party to
    that is not final, a split share to their payee account not settled, reversed or cancelled, a supplier payout or
    withdrawal in flight, or a receivable they owe still open."""
    return any(position[k] != 0 for k in ERASURE_FUNDS)


def person_erasure_order(case):
    """Rule identity.erasure, the order (D68 E1, E2, E4, E5). Refusals, in this order: ERASURE_UNAVAILABLE when an
    installed module declares personal data and registers no eraser; FINANCIAL_ENFORCEMENT_UNAVAILABLE when a money
    module is installed and no financial position answers; INVALID_TRANSITION naming the first failed guard of
    ERASURE_GUARDS. Every PERSONA counts, whatever its status, and a Silo's own legal hold counts for the PERSON's
    PERSONAs there. Otherwise the tombstones: the Hub's first, then one per Silo where the PERSON holds or held a
    PERSONA, by Silo id, none applied."""
    if any(m["personal_data"] and not m["eraser"] for m in case["modules"]):
        return {"error": "ERASURE_UNAVAILABLE", "guard": None}
    if case["money_module_installed"] and not case["financial_position"]:
        return {"error": "FINANCIAL_ENFORCEMENT_UNAVAILABLE", "guard": None}
    silos = [s for s in case["silos"] if s["personas"]]
    personas = [p for s in silos for p in s["personas"]]
    checks = {
        "person_not_erased": case["person_status"] != "erased",
        "no_unsettled_funds": not any(persona_has_unsettled_funds(p["position"]) for p in personas),
        "no_open_disputes": not any(p["open_disputes"] > 0 for p in personas),
        "no_legal_holds": not any(h["released_at"] is None for h in case["person_holds"]) and not any(s["legal_hold"] for s in silos),
        "retention_plan": case["retention_plan_ref"].strip() != "",
    }
    for guard in ERASURE_GUARDS:
        if not checks[guard]:
            return {"error": "INVALID_TRANSITION", "guard": guard}
    return {"tombstones": [{"scope": "hub", "silo_id": None}] + [{"scope": "silo", "silo_id": s} for s in sorted({s["silo_id"] for s in silos})]}


def erasure_status(tombstones):
    """Rule identity.erasure, the status: `applied` once every tombstone is applied, else `ordered`."""
    return "applied" if all(t["applied_at"] is not None for t in tombstones) else "ordered"


def erasure_overdue(ordered_at_epoch, now_epoch, status):
    """Rule identity.erasure: an erasure still `ordered` 24 hours after its order signals ERASURE_OVERDUE_SIGNAL."""
    return status == "ordered" and now_epoch - ordered_at_epoch >= ERASURE_OVERDUE_SECONDS
