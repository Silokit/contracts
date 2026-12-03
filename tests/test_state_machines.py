import pytest
from conftest import ROOT, load

FILES = sorted(ROOT.glob("state-machines/*.yaml"))

@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_machine_is_well_formed(path):
    m = load(path)
    states, edges = set(m["states"]), m["transitions"]
    assert m["initial"] in states and set(m["terminal"]) <= states
    for t in edges:
        assert {t["from"], t["to"]} <= states
        assert t["source"] in ("approved", "contract-author") or t["source"].startswith(("proposed:F", "amended:F"))
    reached = {m["initial"]}
    while True:
        more = {t["to"] for t in edges if t["from"] in reached} - reached
        if not more:
            break
        reached |= more
    assert reached == states, states - reached
    for s in states:
        outgoing = [t for t in edges if t["from"] == s]
        assert bool(outgoing) != (s in m["terminal"]), s

def pairs(prefix):
    return {(t["from"], t["to"]) for t in load(ROOT / "state-machines/escrow.v1.yaml")["transitions"] if t["source"].startswith(prefix)}

def test_approved_escrow_table_is_exact():
    expected = set()
    for frm, to in [("CREATED", "FUNDING_PENDING"), ("CREATED FUNDING_PENDING FUNDING_FAILED", "CANCELLED EXPIRED"),
                    ("FUNDING_PENDING", "FUNDING_FAILED FUNDED"), ("FUNDING_FAILED", "FUNDING_PENDING"), ("FUNDED", "HELD"),
                    ("HELD", "RELEASE_PENDING REFUND_PENDING DISPUTED"), ("RELEASE_PENDING REFUND_PENDING", "DISPUTED"),
                    ("DISPUTED", "RESOLUTION_PENDING"), ("RESOLUTION_PENDING", "RELEASE_PENDING REFUND_PENDING"),
                    ("RELEASE_PENDING", "RELEASED HELD SETTLED_SPLIT"), ("REFUND_PENDING", "REFUNDED HELD SETTLED_SPLIT")]:
        expected |= {(f, t) for f in frm.split() for t in to.split()}
    assert pairs("approved") == expected

def test_unapproved_transitions_are_labelled():
    # v12.1.2 F3, approved by the BDFL on 2026-12-03: chargebacks.
    assert ("HELD", "REVERSED") in pairs("amended:F3")
    assert not pairs("proposed:F3")
    assert not pairs("contract-author")

def test_amended_transitions_are_labelled():
    # v12.1.2 F9, approved by the BDFL on 2026-12-01: withdrawn disputes return to HELD.
    assert ("DISPUTED", "HELD") in pairs("amended:F9")
    assert not pairs("proposed:F9")

def test_order_ships_optionally_and_never_stores_money_states():
    m = load(ROOT / "state-machines/order.v1.yaml")
    edges = {(t["from"], t["to"]) for t in m["transitions"]}
    assert {("paid", "shipped"), ("shipped", "delivered"), ("paid", "delivered")} <= edges
    # D17: disputes and refunds live on Escrow, Dispute and Refund records.
    assert not {"disputed", "refunded"} & set(m["states"])

def test_no_automatic_unfreeze():
    for t in load(ROOT / "state-machines/freeze.v1.yaml")["transitions"]:
        if t["to"] == "lifted":
            assert "reverser_has_authority" in t["guards"]
