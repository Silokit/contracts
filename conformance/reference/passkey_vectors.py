"""Makes the passkey vectors in conformance/vectors/authentication.json (D65, rules authentication.passkey-*).

A software authenticator with fixed test keys answers WebAuthn ceremonies the way a browser hands them to the
relying party (RegistrationResponseJSON, AuthenticationResponseJSON). Each case changes one thing a §7.1 or §7.2
check looks at. ES256 and RS256 signatures are not deterministic, so running this again gives other bytes for the
same outcomes; the committed file is the reference. Run from the repository root:

    python conformance/reference/passkey_vectors.py

The private keys below are test keys, published on purpose. Never use them for anything else.
"""
import base64
import hashlib
import json
import pathlib
import sys

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import rules as R  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
VECTORS = ROOT / "conformance/vectors/authentication.json"

ES256_D = 0x6C1382765AEC5358F117733D281C1C7BDC39884D04A45A1E6C67C858BC206C19  # test key
ED25519_SEED = bytes(range(32))                                                # test key
RP_ID, ORIGIN = "rankini.example", "https://admin.rankini.example"


def b64u(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def cbor(value):
    """Canonical CBOR for what WebAuthn uses (no floats, definite lengths)."""
    def head(major, n):
        if n < 24:
            return bytes([major << 5 | n])
        for info, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
            if n < 1 << (8 * size):
                return bytes([major << 5 | info]) + n.to_bytes(size, "big")
        raise ValueError(n)
    if value is False or value is True or value is None:
        return bytes([0xF4 if value is False else 0xF5 if value is True else 0xF6])
    if isinstance(value, int):
        return head(0, value) if value >= 0 else head(1, -1 - value)
    if isinstance(value, bytes):
        return head(2, len(value)) + value
    if isinstance(value, str):
        raw = value.encode()
        return head(3, len(raw)) + raw
    if isinstance(value, list):
        return head(4, len(value)) + b"".join(cbor(v) for v in value)
    if isinstance(value, dict):
        return head(5, len(value)) + b"".join(cbor(k) + cbor(v) for k, v in value.items())
    raise TypeError(value)


class SoftAuthenticator:
    def __init__(self, algorithm, private, credential_id):
        self.algorithm, self.private, self.credential_id = algorithm, private, credential_id

    def cose(self):
        public = self.private.public_key()
        if self.algorithm == -8:
            return {1: 1, 3: -8, -1: 6, -2: public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)}
        if self.algorithm in (-7, -35):
            n = public.public_numbers()
            size = 32 if self.algorithm == -7 else 48
            return {1: 2, 3: self.algorithm, -1: 1 if size == 32 else 2, -2: n.x.to_bytes(size, "big"), -3: n.y.to_bytes(size, "big")}
        n = public.public_numbers()
        return {1: 3, 3: -257, -1: n.n.to_bytes((n.n.bit_length() + 7) // 8, "big"), -2: n.e.to_bytes(3, "big")}

    def sign(self, message):
        if self.algorithm == -8:
            return self.private.sign(message)
        if self.algorithm in (-7, -35):
            return self.private.sign(message, ec.ECDSA(hashes.SHA256() if self.algorithm == -7 else hashes.SHA384()))
        return self.private.sign(message, padding.PKCS1v15(), hashes.SHA256())

    @staticmethod
    def flags(up=True, uv=True, be=False, bs=False, at=False):
        return (0x01 if up else 0) | (0x04 if uv else 0) | (0x08 if be else 0) | (0x10 if bs else 0) | (0x40 if at else 0)

    def register(self, challenge, *, rp_id=RP_ID, origin=ORIGIN, ceremony="webauthn.create", cross_origin=None, count=0,
                 fmt="none", att_stmt=None, trailing=b"", raw_id=None, **flags):
        client = {"type": ceremony, "challenge": challenge, "origin": origin}
        if cross_origin is not None:
            client["crossOrigin"] = cross_origin
        client_json = json.dumps(client, separators=(",", ":")).encode()
        attested = bytes(16) + len(self.credential_id).to_bytes(2, "big") + self.credential_id + cbor(self.cose())
        auth = hashlib.sha256(rp_id.encode()).digest() + bytes([self.flags(at=True, **flags)]) + count.to_bytes(4, "big") + attested
        obj = cbor({"fmt": fmt, "attStmt": att_stmt or {}, "authData": auth}) + trailing
        cid = b64u(self.credential_id)
        return {"id": cid, "rawId": raw_id or cid, "type": "public-key",
                "response": {"clientDataJSON": b64u(client_json), "attestationObject": b64u(obj), "transports": ["internal", "hybrid"]}}

    def get(self, challenge, *, rp_id=RP_ID, origin=ORIGIN, ceremony="webauthn.get", count=1, user_handle=None, tamper=False,
            credential_id=None, **flags):
        client_json = json.dumps({"type": ceremony, "challenge": challenge, "origin": origin}, separators=(",", ":")).encode()
        auth = hashlib.sha256(rp_id.encode()).digest() + bytes([self.flags(**flags)]) + count.to_bytes(4, "big")
        signature = self.sign(auth + hashlib.sha256(client_json).digest() + (b"x" if tamper else b""))
        cid = b64u(credential_id or self.credential_id)
        return {"id": cid, "rawId": cid, "type": "public-key",
                "response": {"clientDataJSON": b64u(client_json), "authenticatorData": b64u(auth), "signature": b64u(signature),
                             "userHandle": user_handle}}

    def stored(self, sign_count):
        return {"credential_id": b64u(self.credential_id), "public_key": b64u(cbor(self.cose())), "algorithm": self.algorithm, "sign_count": sign_count}


def challenge(n):
    return b64u(hashlib.sha256(f"passkey challenge {n}".encode()).digest())


def main():
    es = SoftAuthenticator(-7, ec.derive_private_key(ES256_D, ec.SECP256R1()), bytes.fromhex("e5" * 32))
    ed = SoftAuthenticator(-8, ed25519.Ed25519PrivateKey.from_private_bytes(ED25519_SEED), bytes.fromhex("ed" * 16))
    rs = SoftAuthenticator(-257, rsa.generate_private_key(65537, 2048), bytes.fromhex("25" * 20))
    weak = SoftAuthenticator(-257, rsa.generate_private_key(65537, 1024), bytes.fromhex("10" * 20))
    p384 = SoftAuthenticator(-35, ec.generate_private_key(ec.SECP384R1()), bytes.fromhex("38" * 20))
    c = challenge(1)
    expected = {"challenge": c, "rp_id": RP_ID, "origins": [ORIGIN], "known_credential_ids": [b64u(bytes.fromhex("aa" * 16))]}
    handle = b64u(hashlib.sha256(b"user handle of the test PERSON").digest())

    registrations = [
        ("ES256, device-bound", es.register(c), {}),
        ("EdDSA", ed.register(c), {}),
        ("RS256, 2048 bits", rs.register(c), {}),
        ("a synced passkey (backup eligible and backed up)", es.register(c, be=True, bs=True), {}),
        ("a packed statement is not evaluated (attestation none)", es.register(c, fmt="packed", att_stmt={"alg": -7, "sig": b"\0"}), {}),
        ("the type is webauthn.get", es.register(c, ceremony="webauthn.get"), {"error": "UNAUTHENTICATED"}),
        ("another challenge", es.register(challenge(2)), {"error": "UNAUTHENTICATED"}),
        ("an origin not configured", es.register(c, origin="https://admin.rankini.example.evil.test"), {"error": "UNAUTHENTICATED"}),
        ("a cross-origin iframe", es.register(c, cross_origin=True), {"error": "UNAUTHENTICATED"}),
        ("made for another relying party", es.register(c, rp_id="evil.test"), {"error": "UNAUTHENTICATED"}),
        ("no user verification", es.register(c, uv=False), {"error": "UNAUTHENTICATED"}),
        ("no user presence", es.register(c, up=False), {"error": "UNAUTHENTICATED"}),
        ("backed up but not backup eligible", es.register(c, bs=True), {"error": "UNAUTHENTICATED"}),
        ("ES384 is not allowed", p384.register(c), {"error": "UNAUTHENTICATED"}),
        ("RSA under 2048 bits", weak.register(c), {"error": "UNAUTHENTICATED"}),
        ("id is not rawId", es.register(c, raw_id=b64u(b"another credential")), {"error": "UNAUTHENTICATED"}),
        ("bytes after the attestation object", es.register(c, trailing=b"\0"), {"error": "UNAUTHENTICATED"}),
    ]
    known = dict(expected, known_credential_ids=expected["known_credential_ids"] + [b64u(es.credential_id)])
    out_reg = []
    for name, response, outcome in registrations:
        case = {"name": name, "response": response, "expected": expected}
        try:
            case["result"] = R.passkey_registration(response, expected)
            assert "error" not in outcome, name
        except R.RuleViolation as e:
            assert outcome.get("error") == e.code, (name, e.code)
            case["error"] = e.code
        out_reg.append(case)
    out_reg.append({"name": "a credential this relying party already holds", "response": es.register(c), "expected": known, "error": "UNAUTHENTICATED"})
    try:
        R.passkey_registration(out_reg[-1]["response"], known)
        raise AssertionError("known credential accepted")
    except R.RuleViolation:
        pass

    a = challenge(3)
    base = lambda auth, count, **more: dict({"challenge": a, "rp_id": RP_ID, "origins": [ORIGIN], "credential": auth.stored(count), "user_handle": handle}, **more)
    assertions = [
        ("ES256, the counter goes up", es.get(a, count=8, user_handle=handle), base(es, 7)),
        ("EdDSA, a synced passkey counting 0", ed.get(a, count=0, be=True, bs=True), base(ed, 0)),
        ("RS256", rs.get(a, count=1), base(rs, 0)),
        ("the counter went back: a clone?", es.get(a, count=3), base(es, 7)),
        ("the counter did not move: a clone?", es.get(a, count=7), base(es, 7)),
        ("a counter starting after 0", es.get(a, count=5), base(es, 0)),
        ("the signature is not over this data", es.get(a, tamper=True), base(es, 0)),
        ("signed by another key", ed.get(a, credential_id=es.credential_id), base(es, 0)),
        ("another credential", ed.get(a), base(es, 0)),
        ("the type is webauthn.create", es.get(a, ceremony="webauthn.create"), base(es, 0)),
        ("another challenge", es.get(challenge(4)), base(es, 0)),
        ("an origin not configured", es.get(a, origin="https://rankini.example.evil.test"), base(es, 0)),
        ("for another relying party", es.get(a, rp_id="evil.test"), base(es, 0)),
        ("no user verification", es.get(a, uv=False), base(es, 0)),
        ("another PERSON's user handle", es.get(a, user_handle=b64u(b"someone else")), base(es, 0)),
    ]
    out_get = []
    for name, response, exp in assertions:
        case = {"name": name, "response": response, "expected": exp}
        try:
            case["result"] = R.passkey_assertion(response, exp)
        except R.RuleViolation as e:
            case["error"] = e.code
        out_get.append(case)

    v = json.loads(VECTORS.read_text())
    v["passkeys"] = {
        "description": "Rules authentication.passkey-* (D65). Responses come from passkey_vectors.py's software authenticator with "
                       "published test keys; each case changes one thing a WebAuthn L3 §7.1 or §7.2 check looks at.",
        "rp_id": RP_ID, "origin": ORIGIN,
        "registrations": out_reg,
        "assertions": out_get,
        "counters": [
            {"name": "both zero: a synced passkey", "stored": 0, "received": 0, "outcome": "ok"},
            {"name": "up from zero", "stored": 0, "received": 1, "outcome": "ok"},
            {"name": "up", "stored": 41, "received": 42, "outcome": "ok"},
            {"name": "equal and non-zero", "stored": 42, "received": 42, "outcome": "clone_suspected"},
            {"name": "back to zero", "stored": 42, "received": 0, "outcome": "clone_suspected"},
            {"name": "lower", "stored": 42, "received": 7, "outcome": "clone_suspected"},
        ],
        "additions": [
            {"name": "the first: enrollment grant and a fresh sign-in", "active_passkeys": 0, "enrollment": "valid", "signed_in_seconds_ago": 120, "passkey_grant": None, "result": "enrollment"},
            {"name": "the first: a phone code alone", "active_passkeys": 0, "enrollment": None, "signed_in_seconds_ago": 5, "passkey_grant": None, "error": "UNAUTHENTICATED"},
            {"name": "the first: a spent or expired enrollment grant", "active_passkeys": 0, "enrollment": "invalid", "signed_in_seconds_ago": 5, "passkey_grant": None, "error": "UNAUTHENTICATED"},
            {"name": "the first: sign-in 10 minutes old", "active_passkeys": 0, "enrollment": "valid", "signed_in_seconds_ago": 600, "passkey_grant": None, "result": "enrollment"},
            {"name": "the first: sign-in older than 10 minutes", "active_passkeys": 0, "enrollment": "valid", "signed_in_seconds_ago": 601, "passkey_grant": None, "error": "UNAUTHENTICATED"},
            {"name": "the first: a passkey grant cannot exist", "active_passkeys": 0, "enrollment": None, "signed_in_seconds_ago": 5, "passkey_grant": "valid", "error": "UNAUTHENTICATED"},
            {"name": "another: a fresh passkey assertion", "active_passkeys": 1, "enrollment": None, "signed_in_seconds_ago": 5000, "passkey_grant": "valid", "result": "assertion"},
            {"name": "another: an enrollment grant is not enough", "active_passkeys": 2, "enrollment": "valid", "signed_in_seconds_ago": 5, "passkey_grant": None, "error": "UNAUTHENTICATED"},
            {"name": "another: a spent passkey grant", "active_passkeys": 1, "enrollment": None, "signed_in_seconds_ago": 5, "passkey_grant": "invalid", "error": "UNAUTHENTICATED"},
            {"name": "lost them all: a new enrollment grant", "active_passkeys": 0, "enrollment": "valid", "signed_in_seconds_ago": 30, "passkey_grant": None, "result": "enrollment"},
        ],
        "assurance": [
            {"name": "no requirement", "required": None, "method": "code", "admits": True},
            {"name": "phishing resistant required, code only", "required": "phishing_resistant", "method": "code", "error": "ASSURANCE_REQUIRED"},
            {"name": "phishing resistant required, a channel assertion", "required": "phishing_resistant", "method": "channel_assertion", "error": "ASSURANCE_REQUIRED"},
            {"name": "phishing resistant required, code and passkey", "required": "phishing_resistant", "method": "code_and_passkey", "admits": True},
            {"name": "single factor required, code and passkey", "required": "single_factor", "method": "code_and_passkey", "admits": True},
        ],
        "configs": [
            {"name": "Rankini's portal", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://admin.rankini.co.za"]},
             "result": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://admin.rankini.co.za"], "enrollment_ttl": 86400}},
            {"name": "the RP id itself, with a port", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://rankini.co.za:8443"], "enrollment_ttl": 3600},
             "result": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://rankini.co.za:8443"], "enrollment_ttl": 3600}},
            {"name": "an origin under another domain", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://rankini.co.za.evil.test"]}, "error": "VALIDATION_FAILED"},
            {"name": "a look-alike suffix", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://notrankini.co.za"]}, "error": "VALIDATION_FAILED"},
            {"name": "http outside test mode", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["http://admin.rankini.co.za"]}, "error": "VALIDATION_FAILED"},
            {"name": "localhost in test mode", "test_mode": True, "config": {"rp_id": "localhost", "rp_name": "Rankini (test)", "origins": ["http://localhost:8000"]},
             "result": {"rp_id": "localhost", "rp_name": "Rankini (test)", "origins": ["http://localhost:8000"], "enrollment_ttl": 86400}},
            {"name": "localhost outside test mode", "test_mode": False, "config": {"rp_id": "localhost", "rp_name": "Rankini", "origins": ["http://localhost:8000"]}, "error": "VALIDATION_FAILED"},
            {"name": "http for another host in test mode", "test_mode": True, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["http://admin.rankini.co.za"]}, "error": "VALIDATION_FAILED"},
            {"name": "an IP address", "test_mode": False, "config": {"rp_id": "10.0.0.1", "rp_name": "Rankini", "origins": ["https://10.0.0.1"]}, "error": "VALIDATION_FAILED"},
            {"name": "no origins", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": []}, "error": "VALIDATION_FAILED"},
            {"name": "an enrollment grant living a month", "test_mode": False, "config": {"rp_id": "rankini.co.za", "rp_name": "Rankini", "origins": ["https://admin.rankini.co.za"], "enrollment_ttl": 2592000}, "error": "VALIDATION_FAILED"},
        ],
    }
    VECTORS.write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(out_reg)} registrations, {len(out_get)} assertions")


if __name__ == "__main__":
    main()
