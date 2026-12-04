import pytest
import rules as R
from conftest import ROOT, load

V = lambda n: load(ROOT / f"conformance/vectors/{n}.json")
name = lambda c: c["name"]

def raises(code, fn):
    with pytest.raises(R.RuleViolation) as e:
        fn()
    assert e.value.code == code

@pytest.mark.parametrize("c", V("ledger-balance")["cases"], ids=name)
def test_ledger(c):
    run = lambda: R.check_journal(c["lines"], V("ledger-balance")["accounts"])
    raises(c["error"], run) if c["error"] else run()

@pytest.mark.parametrize("c", V("fee-and-allocation")["fees"], ids=name)
def test_fees(c):
    run = lambda: R.leg_fees(c["release_grosses"], c["rule"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() == c["fees"]

@pytest.mark.parametrize("c", V("fee-and-allocation")["provider_fees"], ids=name)
def test_provider_fees(c):
    run = lambda: R.provider_fee_legs(c["provider_fee"], c["funded"], c["release_grosses"], c["platform_fees"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() == c["shares"]

@pytest.mark.parametrize("c", V("fee-and-allocation")["allocations"], ids=name)
def test_allocation(c):
    out = R.allocate(c["total"], c["weights"])
    assert out == c["shares"] and sum(out.values()) == c["total"]

@pytest.mark.parametrize("c", V("escrow-scenarios")["scenarios"], ids=name)
def test_escrow(c):
    escrow = R.Escrow()
    steps = c["steps"]
    bad = c.get("final_step_error")
    for step in steps[:-1] if bad else steps:
        escrow.apply(step)
        escrow.check_invariant()
    if bad:
        raises(bad, lambda: escrow.apply(steps[-1]))
        escrow.check_invariant()
    expect = c["expect"]
    assert escrow.state == expect["state"]
    assert escrow.a == {k: int(v) for k, v in expect["amounts"].items()}
    assert escrow.unallocated == int(expect.get("unallocated", 0))

def test_scenario_state_changes_exist_in_machine():
    allowed = {(t["from"], t["to"]) for t in load(ROOT / "state-machines/escrow.v1.yaml")["transitions"]}
    for c in V("escrow-scenarios")["scenarios"]:
        escrow = R.Escrow()
        for step in c["steps"]:
            before = escrow.state
            try:
                escrow.apply(step)
            except R.RuleViolation:
                break
            if escrow.state != before:
                assert (before, escrow.state) in allowed, (c["name"], before, escrow.state)

@pytest.mark.parametrize("c", V("canonical-hash")["cases"], ids=name)
def test_hash(c):
    value = {k: c[k] for k in ("operation", "path_params", "body")}
    assert R.canonical(value) == c["canonical"]
    assert R.request_hash(**value) == c["hash"]

def test_hash_rejects_floats():
    for body in V("canonical-hash")["rejected_bodies"]:
        raises("VALIDATION_FAILED", lambda: R.canonical(body))

@pytest.mark.parametrize("c", V("idempotency")["cases"], ids=name)
def test_idempotency(c):
    assert R.idempotency_outcome(c["existing"], c["incoming_hash"]) == c["outcome"]

@pytest.mark.parametrize("c", V("policy-evaluation")["cases"], ids=name)
def test_policy(c):
    assert R.evaluate_policy(V("policy-evaluation")["rules"], c["request"]) == c["effect"]

@pytest.mark.parametrize("c", V("audit-chain")["cases"], ids=name)
def test_audit_chain(c):
    assert R.verify_chain(c["records"], V("audit-chain")["checkpoint"]) == c["valid"]
