import json, re
from urllib.parse import urljoin
import pytest
from jsonschema import Draft202012Validator
from conftest import ROOT, SCHEMA_FILES, load, validator

DOMAINS = ["identity", "persona", "silo", "module", "policy", "audit", "idempotency", "event", "payment", "fee",
           "ledger", "wallet", "escrow", "order", "domain", "deployment", "gigs", "security", "frontend-connection", "readiness", "storage", "channels", "communications", "configuration", "localization", "authentication", "mcp"]
rel = lambda p: str(p.relative_to(ROOT))

@pytest.mark.parametrize("path", SCHEMA_FILES, ids=rel)
def test_schema_is_valid_and_refs_resolve(path):
    schema = load(path)
    Draft202012Validator.check_schema(schema)
    assert schema.get("x-silokit-version"), "every schema is versioned"
    for ref in re.findall(r'"\$ref": "([^"]+)"', json.dumps(schema)):
        assert (path.parent / ref).resolve().is_file(), ref

def test_all_domains_present_and_in_manifest():
    manifest = load(ROOT / "compatibility/manifest.yaml")["domains"]
    assert len(DOMAINS) == 27 and set(manifest) == set(DOMAINS)
    for name in DOMAINS:
        files = list((ROOT / "schemas" / name).glob("*.schema.json"))
        assert files, name
        assert {load(f)["x-silokit-version"] for f in files} == {manifest[name]["version"]}, name

def test_open_proposals_force_0x():
    for name, d in load(ROOT / "compatibility/manifest.yaml")["domains"].items():
        if d["open_proposals"] or not d["foundation_v1_required"]:
            assert d["version"].startswith("0."), name

def test_proposal_tags_are_declared_in_amendment():
    text = (ROOT / "docs/amendments/v12.1.2-proposed.md").read_text(encoding="utf-8")
    declared = set(re.findall(r"^## (F\d+)\.", text, re.M))
    used = set()
    for p in SCHEMA_FILES + list(ROOT.glob("state-machines/*.yaml")) + [ROOT / "compatibility/manifest.yaml", ROOT / "events/catalog.yaml"]:
        used |= set(re.findall(r"\bF(?:10|[1-9])\b", p.read_text(encoding="utf-8")))
    assert used <= declared, used - declared

def _decisions():
    text = (ROOT / "docs/amendments/v12.1.2-decisions.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (F\d+) [^|]*\| ([^|]+)\|", text, re.M)
    return {f for f, status in rows if status.strip() == "**Approved**"}, {f for f, _ in rows}

def _tags(pattern):
    found = set()
    for p in SCHEMA_FILES + list(ROOT.glob("state-machines/*.yaml")) + list(ROOT.glob("conformance/vectors/*.json")) + [ROOT / "events/catalog.yaml"]:
        found |= set(re.findall(pattern, p.read_text(encoding="utf-8")))
    return found

def test_amendments_are_approved_and_no_longer_open():
    approved, decided = _decisions()
    assert decided == set(re.findall(r"^## (F\d+)\.", (ROOT / "docs/amendments/v12.1.2-proposed.md").read_text(encoding="utf-8"), re.M))
    amended = _tags(r'"x-silokit-amendments?": (?:"(F\d+)"|\[\s*"(F\d+)")') | _tags(r"amended:(F\d+)") | _tags(r"amendment: (F\d+)")
    amended = {x for t in amended for x in (t if isinstance(t, tuple) else (t,)) if x}
    assert amended and amended <= approved, amended - approved
    still_open = _tags(r"proposed:(F\d+)") | _tags(r'"x-silokit-proposal": "(F\d+)"')
    open_in_manifest = {f for d in load(ROOT / "compatibility/manifest.yaml")["domains"].values() for f in d["open_proposals"]}
    assert not (still_open | open_in_manifest) & approved

INDEX = load(ROOT / "fixtures/index.yaml")["fixtures"]

@pytest.mark.parametrize("entry", INDEX, ids=lambda e: e["file"])
def test_fixture(entry):
    errors = list(validator(ROOT / entry["schema"]).iter_errors(load(ROOT / "fixtures" / entry["file"])))
    assert (not errors) == entry["valid"], [e.message for e in errors][:3]

@pytest.mark.parametrize("entry", [e for e in INDEX if not e["valid"]], ids=lambda e: e["file"])
def test_invalid_fixture_has_a_stated_rule(entry):
    assert entry.get("rule")

def test_every_fixture_file_is_indexed():
    on_disk = {p.relative_to(ROOT / "fixtures").as_posix() for p in (ROOT / "fixtures").rglob("*.json")}
    assert on_disk == {e["file"] for e in INDEX}

def test_every_domain_has_a_valid_fixture():
    covered = {e["schema"].split("/")[1] for e in INDEX if e["valid"]}
    assert set(DOMAINS) <= covered, set(DOMAINS) - covered

def test_event_catalog():
    catalog = load(ROOT / "events/catalog.yaml")["events"]
    spec = {"OrderCreated", "PaymentVerified", "EscrowFunded", "OrderDelivered", "OrderConfirmed", "EscrowReleased",
            "LedgerPosted", "PayoutRequested", "PayoutCompleted", "RefundIssued", "DisputeOpened"}
    assert spec == {e["type"] for e in catalog if e["name_origin"] == "spec"}
    assert {e["schema"] for e in catalog} == {p.name for p in ROOT.glob("events/*.schema.json")}
    envelope = load(ROOT / "fixtures/valid/event__envelope__order-created.json")
    validator(ROOT / "events/OrderCreated.v1.schema.json").validate(envelope["data"])

def test_currency_registry_matches_enum():
    assert set(load(ROOT / "schemas/common/currency-registry.json")["currencies"]) == set(load(ROOT / "schemas/common/currency.schema.json")["enum"])

def test_error_registry_matches_enum():
    codes = [e["code"] for e in load(ROOT / "schemas/common/error-codes.json")["errors"]]
    assert codes == load(ROOT / "schemas/common/error-code.schema.json")["enum"] and len(codes) == len(set(codes))


def test_mcp_revision_is_pinned():
    """D73 MC3: one MCP revision, pinned here; silokit/mcp serves exactly it."""
    revision = load(ROOT / "compatibility/manifest.yaml")["domains"]["mcp"]["protocol_revision"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", revision), revision

