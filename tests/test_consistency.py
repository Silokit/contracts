import random, re
import pytest
import rules as R
from conftest import ROOT, load, validator

PAIRS = {"escrow": ("escrow/state", None), "payment-intent": ("payment/intent", "status"), "refund": ("payment/refund", "status"),
    "payout": ("payment/payout", "status"), "escrow-leg": ("escrow/leg", "status"), "order": ("order/order", "status"),
    "idempotency-record": ("idempotency/record", "status"), "outbox-message": ("event/outbox-message", "status"),
    "silo": ("silo/silo", "status"), "freeze": ("security/freeze", "status"), "sensitive-change": ("deployment/change", "stage"),
    "module-installation": ("module/installation", "status"), "gig": ("gigs/gig", "status"), "domain": ("domain/domain", "status"),
    "deployment": ("deployment/deployment", "status"), "provider-reversal": ("escrow/provider-reversal", "status"),
    "dispute": ("escrow/dispute", "status"), "domain-connection": ("domain/connection", "status"), "gig-application": ("gigs/application", "status"),
    "policy-document": ("policy/installation", "status"), "storage-object": ("storage/status", None), "message": ("communications/status", None), "inbound-message": ("channels/inbound-status", None),
    "challenge": ("authentication/challenge-status", None), "session": ("authentication/session-status", None),
    "account-recovery": ("authentication/recovery-status", None), "split-share": ("payment/split-share", "status"), "payer-account": ("payment/payer-account", "status"),
    "passkey": ("authentication/passkey-status", None)}

@pytest.mark.parametrize("machine", PAIRS)
def test_status_enum_matches_state_machine(machine):
    schema, field = PAIRS[machine]
    s = load(ROOT / f"schemas/{schema}.schema.json")
    enum = (s["properties"][field] if field else s)["enum"]
    assert set(enum) == set(load(ROOT / f"state-machines/{machine}.v1.yaml")["states"])

@pytest.mark.parametrize("machine", PAIRS)
def test_state_machine_version_matches_its_domain(machine):
    domain = PAIRS[machine][0].split("/")[0]
    manifest = load(ROOT / "compatibility/manifest.yaml")["domains"]
    assert load(ROOT / f"state-machines/{machine}.v1.yaml")["version"] == manifest[domain]["version"]

# Callers must never supply what the server decides.
SERVER_OWNED = {"silo_id", "principal_id", "worker_persona_id", "buyer_persona_id", "status", "state", "stage", "total",
    "unit_price", "line_total", "fee", "beneficiary_ref", "before_state", "submitted_at", "created_at", "policy_decision_id",
    "authorization_decision_id", "audit_id", "preconditions", "initiated_by", "approver"}

def test_api_request_bodies_have_no_server_owned_fields():
    api = load(ROOT / "openapi/v1/silokit.openapi.yaml")
    for path, item in api["paths"].items():
        if path.startswith("/webhooks"):
            continue
        for op in item.values():
            if "requestBody" in op:
                content = op["requestBody"]["content"]
                # A file upload carries its metadata as a JSON part beside the bytes.
                body = content["application/json"]["schema"] if "application/json" in content                     else content["multipart/form-data"]["schema"]["properties"]["metadata"]
                schema = load(ROOT / "openapi/v1" / body["$ref"])
                # Provisioning is the one place an administrator names a new Silo.
                found = SERVER_OWNED & set(schema["properties"]) - ({"silo_id"} if path == "/silos" else set())
                assert not found, (path, found)

def test_escrow_command_rejects_caller_beneficiary():
    body = {"amount": {"amount": "1", "currency": "ZAR"}, "evidence_id": "evd_01J00000000000000000000001",
            "reason": "x", "expected_version": 1, "beneficiary_ref": "attacker"}
    assert list(validator(ROOT / "schemas/escrow/command-request.schema.json").iter_errors(body))

@pytest.mark.parametrize("seed", range(20))
def test_random_escrow_sequences_keep_invariant_and_follow_machine(seed):
    allowed = {(t["from"], t["to"]) for t in load(ROOT / "state-machines/escrow.v1.yaml")["transitions"]}
    rng = random.Random(seed)
    ops = ["initiate_funding", "funding_failed", "cancel", "funding_verified", "hold", "submit_leg", "leg_succeeded",
           "leg_failed", "leg_unknown", "dispute", "start_resolution", "withdraw_dispute", "reversal_notified",
           "reversal_confirmed", "reversal_rejected"]
    for _ in range(400):
        e = R.Escrow()
        n = 0
        for _ in range(60):
            op = rng.choice(ops)
            step = {"op": op, "case": rng.choice("abc"), "amount": rng.choice([1, 400, 1000])}
            if op == "funding_verified":
                step["amount"] = 1000
            if op == "submit_leg":
                n += 1
                step.update(leg=f"l{n}", kind=rng.choice(["release", "refund"]), gross=step.pop("amount"))
            if op.startswith("leg_"):
                if not e.legs:
                    continue
                step["leg"] = rng.choice(list(e.legs))
            if op == "dispute":
                step["non_submission_confirmed"] = rng.random() < 0.5
            before = e.state
            try:
                e.apply(step)
            except R.RuleViolation:
                assert e.state == before
            e.check_invariant()
            if e.state != before:
                assert (before, e.state) in allowed, (seed, before, e.state, step)
