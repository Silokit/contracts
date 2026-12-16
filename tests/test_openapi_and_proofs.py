import re
from openapi_spec_validator import validate
from conftest import ROOT, load

PATH = ROOT / "openapi/v1/silokit.openapi.yaml"
API = load(PATH)
OPS = [(p, m, o) for p, item in API["paths"].items() for m, o in item.items()]

def test_openapi_is_valid():
    validate(API, base_uri=PATH.resolve().as_uri())

def test_external_refs_exist():
    for ref in re.findall(r"\$ref: '?([^'\s}]+)", PATH.read_text()):
        if not ref.startswith("#"):
            assert (PATH.parent / ref).resolve().is_file(), ref

def refs(op):
    return {p.get("$ref", "").rsplit("/", 1)[-1] for p in op["parameters"]}

def test_every_mutation_requires_idempotency():
    for path, method, op in OPS:
        if method == "post" and not path.startswith("/webhooks"):
            assert "IdempotencyKey" in refs(op), path

def test_operation_ids_unique_and_auth_required():
    ids = [o["operationId"] for *_, o in OPS]
    assert len(ids) == len(set(ids))
    assert sorted({p for p, _, o in OPS if o.get("security") == []}) == ["/webhooks/channels/{connection_id}", "/webhooks/{endpoint_ref}"]

def test_no_public_journal_posting():
    assert not [p for p, m, _ in OPS if p.startswith("/ledger") and m != "get"]

def test_proof_matrix_is_complete_and_honest():
    proofs = load(ROOT / "conformance/proof-tests.yaml")["proof_tests"]
    assert len(proofs) == 26
    for p in proofs:
        assert p["status"] == "implementation_required"
        for artefact in p["contract_artifacts"]:
            assert (ROOT / artefact).exists(), artefact
