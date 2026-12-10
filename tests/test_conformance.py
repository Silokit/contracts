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

def _outcome(c, run):
    if "error" in c:
        raises(c["error"], run)
        return None
    return run()

@pytest.mark.parametrize("c", V("storage")["keys"], ids=name)
def test_storage_key(c):
    if c["valid"]:
        assert R.storage_key(c["key"]) == c["key"]
    else:
        raises("VALIDATION_FAILED", lambda: R.storage_key(c["key"]))

@pytest.mark.parametrize("c", V("storage")["paths"], ids=name)
def test_storage_path(c):
    out = _outcome(c, lambda: R.storage_path(c["silo_id"], c["object_id"]))
    assert "error" in c or out == c["path"]

@pytest.mark.parametrize("c", V("storage")["writes"], ids=name)
def test_storage_write(c):
    out = _outcome(c, lambda: R.storage_write(c["declared"], c["accepted"], c["first_bytes"], c["size_bytes"], c["limit_bytes"]))
    assert "error" in c or out == c["stored"]

@pytest.mark.parametrize("c", V("storage")["deletes"], ids=name)
def test_storage_delete(c):
    out = _outcome(c, lambda: R.storage_delete(c["status"], c["retain_until"], c["now"]))
    assert "error" in c or out == c["result"]

@pytest.mark.parametrize("c", V("storage")["retention"], ids=name)
def test_storage_retention(c):
    out = _outcome(c, lambda: R.storage_retention(c["current"], c["requested"], c["now"]))
    assert "error" in c or out == c["result"]

def test_storage_key_vectors_agree_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/storage/key.schema.json")
    for c in V("storage")["keys"]:
        assert v.is_valid(c["key"]) == c["valid"], c["name"]

@pytest.mark.parametrize("c", V("communications")["recipients"], ids=name)
def test_communications_recipient(c):
    if "error" in c:
        raises(c["error"], lambda: R.normalise_recipient(c["channel"], c["recipient"]))
        return
    n = R.normalise_recipient(c["channel"], c["recipient"])
    assert n == c["normalised"]
    assert R.mask_recipient(c["channel"], n) == c["masked"]
    assert R.recipient_fingerprint(V("communications")["fingerprint_key"], c["channel"], n) == c["fingerprint"]

def test_communications_recipient_vectors_agree_with_the_send_request_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/communications/send-request.schema.json")
    for c in V("communications")["recipients"]:
        if c["channel"] not in ("email", "sms"):
            continue
        content = {"subject": "s", "text": "t", "html": None} if c["channel"] == "email" else {"text": "t"}
        body = {"channel": c["channel"], "category": "transactional", "purpose": "test", "recipient": c.get("normalised", c["recipient"]), "content": content}
        assert v.is_valid(body) == ("error" not in c), c["name"]

@pytest.mark.parametrize("c", V("communications")["seal_keys"], ids=name)
def test_communications_seal_key(c):
    assert R.seal_key(c["ikm"], c["silo_id"]) == c["key"]

@pytest.mark.parametrize("c", V("communications")["associated_data"], ids=name)
def test_communications_associated_data(c):
    assert R.seal_associated_data(c["message"]) == c["associated_data"]

@pytest.mark.parametrize("c", V("communications")["caps"], ids=name)
def test_communications_cap(c):
    assert R.cap_admits(c["admitted_at"], c["now"], c["cap"]) == c["admits"]

@pytest.mark.parametrize("c", V("communications")["retries"], ids=name)
def test_communications_retry(c):
    if "error" in c:
        raises(c["error"], lambda: R.retry_delay(c["failures"]))
    else:
        assert R.retry_delay(c["failures"]) == c["delay_seconds"]

CFG = lambda: V("configuration")

@pytest.mark.parametrize("c", V("configuration")["keys"], ids=name)
def test_configuration_key(c):
    if c["valid"]:
        assert R.setting_key(c["key"]) == c["owner"]
    else:
        raises("VALIDATION_FAILED", lambda: R.setting_key(c["key"]))

def test_configuration_key_vectors_agree_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/configuration/key.schema.json")
    for c in CFG()["keys"]:
        assert v.is_valid(c["key"]) == c["valid"], c["name"]

@pytest.mark.parametrize("c", V("configuration")["definitions"], ids=name)
def test_configuration_definition(c):
    if c["valid"]:
        assert R.check_definition(c["definition"])
    else:
        raises("VALIDATION_FAILED", lambda: R.check_definition(c["definition"]))

def test_valid_definitions_validate_against_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/configuration/definition.schema.json")
    for c in CFG()["definitions"]:
        if c["valid"]:
            assert v.is_valid(c["definition"]), c["name"]

@pytest.mark.parametrize("c", V("configuration")["values"], ids=name)
def test_configuration_value(c):
    d = CFG()["definitions_by_key"][c["definition"]]
    if c["valid"]:
        assert R.check_value(d, c["value"]) == c["value"]
    else:
        raises("VALIDATION_FAILED", lambda: R.check_value(d, c["value"]))

@pytest.mark.parametrize("c", V("configuration")["resolutions"], ids=name)
def test_configuration_resolution(c):
    d = CFG()["definitions_by_key"][c["definition"]]
    assert R.resolve_setting(d, c["layers"], c.get("scope")) == (c["value"], c["source"])

@pytest.mark.parametrize("c", V("configuration")["scope_refs"], ids=name)
def test_configuration_scope_ref(c):
    if c["valid"]:
        assert R.scope_ref(c["ref"]) == (c["scope_type"], c["id"])
    else:
        raises("VALIDATION_FAILED", lambda: R.scope_ref(c["ref"]))

def test_configuration_scope_ref_vectors_agree_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/configuration/scope-ref.schema.json")
    for c in CFG()["scope_refs"]:
        assert v.is_valid(c["ref"]) == c["valid"], c["name"]

@pytest.mark.parametrize("c", V("configuration")["change_layers"], ids=name)
def test_configuration_change_layer(c):
    d = CFG()["definitions_by_key"][c["definition"]]
    out = _outcome(c, lambda: R.change_layer(d, c["scope"]))
    assert "error" in c or out == c["layer"]

@pytest.mark.parametrize("c", V("configuration")["next_versions"], ids=name)
def test_configuration_next_version(c):
    assert R.next_setting_version(c["history"], c["key"], c["scope"]) == c["version"]

@pytest.mark.parametrize("c", V("configuration")["change_digests"], ids=name)
def test_configuration_change_digest(c):
    assert R.setting_change_digest(c["silo_id"], c["key"], c["value"], c.get("scope")) == c["digest"]

@pytest.mark.parametrize("c", V("configuration")["secret_keys"], ids=name)
def test_configuration_secret_key(c):
    assert R.secret_key(c["master"], c["silo_id"]) == c["key"]

@pytest.mark.parametrize("c", V("configuration")["secret_associated_data"], ids=name)
def test_configuration_secret_associated_data(c):
    assert R.secret_associated_data(c["ref"], c["silo_id"], c["key_id"]) == c["associated_data"]

@pytest.mark.parametrize("c", V("configuration")["secret_fingerprints"], ids=name)
def test_configuration_secret_fingerprint(c):
    assert R.secret_fingerprint(c["master"], c["silo_id"], c["value"]) == c["fingerprint"]

@pytest.mark.parametrize("c", V("configuration")["reveals"], ids=name)
def test_configuration_reveal(c):
    assert R.reveal_allowed(c["declared"], c["ref"]) == c["allowed"]

# ---- localization (D50) ----
LV = V("localization")

@pytest.mark.parametrize("c", LV["tags"], ids=name)
def test_locale_tag(c):
    out = _outcome(c, lambda: R.canonical_locale(c["tag"]))
    assert "error" in c or out == c["canonical"]

def test_locale_tag_vectors_agree_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/common/locale.schema.json")
    for c in LV["tags"]:
        assert v.is_valid(c["tag"]) == (c.get("canonical") == c["tag"]), c["name"]

@pytest.mark.parametrize("c", LV["supported"], ids=name)
def test_supported_locales(c):
    out = _outcome(c, lambda: R.check_supported(c["default"], c["supported"]))
    assert "error" in c or out == c["supported"]

@pytest.mark.parametrize("c", LV["accept_language"], ids=name)
def test_accept_language(c):
    assert R.parse_accept_language(c["header"]) == c["ranges"]

@pytest.mark.parametrize("c", LV["resolve"], ids=name)
def test_resolve_locale(c):
    out = _outcome(c, lambda: R.resolve_locale(c["explicit"], c["preference"], c["accept_language"], c["default"], c["supported"]))
    assert "error" in c or out == c["result"]

def test_resolution_results_agree_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/localization/resolution.schema.json")
    for c in LV["resolve"]:
        if "result" in c:
            v.validate(c["result"])

@pytest.mark.parametrize("c", LV["direction"], ids=lambda c: c["tag"])
def test_locale_direction(c):
    assert R.locale_direction(c["tag"]) == c["direction"]

@pytest.mark.parametrize("c", LV["fallback"], ids=name)
def test_fallback_chain(c):
    assert R.fallback_chain(c["locale"], c["silo_default"], c["application_default"]) == c["chain"]

@pytest.mark.parametrize("c", LV["keys"], ids=name)
def test_message_key(c):
    if c["valid"]:
        assert R.message_key(c["namespace"], c["key"]) == c["key"]
    else:
        raises("VALIDATION_FAILED", lambda: R.message_key(c["namespace"], c["key"]))

def test_message_key_vectors_agree_with_the_schemas():
    from conftest import validator
    ns, key = validator(ROOT / "schemas/localization/namespace.schema.json"), validator(ROOT / "schemas/localization/message-key.schema.json")
    for c in LV["keys"]:
        schema_ok = ns.is_valid(c["namespace"]) and key.is_valid(c["key"]) and c["key"].startswith(c["namespace"] + ".")
        assert schema_ok == c["valid"], c["name"]

@pytest.mark.parametrize("c", LV["files"], ids=lambda c: c.get("file", c["locale"]))
def test_catalogue_file_name(c):
    out = _outcome(c, lambda: R.catalogue_file_name(c["namespace"], c["locale"]))
    assert "error" in c or out == c["file"]

@pytest.mark.parametrize("c", LV["messages"], ids=name)
def test_message_arguments(c):
    out = _outcome(c, lambda: R.message_arguments(c["message"]))
    assert "error" in c or out == c["arguments"]

@pytest.mark.parametrize("c", LV["catalogues"], ids=name)
def test_catalogues(c):
    out = _outcome(c, lambda: R.check_catalogues(c["namespace"], c["default_locale"], c["catalogues"]))
    assert "error" in c or out == c["missing"]

@pytest.mark.parametrize("c", LV["lookups"], ids=name)
def test_lookup(c):
    out = _outcome(c, lambda: R.lookup(c["key"], c["chain"], c["catalogues"]))
    assert "error" in c or out == c["result"]

@pytest.mark.parametrize("c", LV["render"], ids=name)
def test_render(c):
    out = _outcome(c, lambda: R.render_simple(c["message"], c["params"]))
    assert "error" in c or out == c["text"]

CLDR = LV["cldr"]
REGISTRY = load(ROOT / "schemas/common/currency-registry.json")["currencies"]
fmt_id = lambda c: f'{c["locale"]}-{c.get("currency", "")}{c.get("amount", c.get("value", ""))}{c.get("at", "")}{c.get("time_zone", "")}{c.get("style", "")}'

@pytest.mark.parametrize("c", CLDR["money"], ids=fmt_id)
def test_format_money(c):
    assert R.format_money(c["amount"], c["currency"], CLDR["locales"][c["locale"]], REGISTRY) == c["text"]

@pytest.mark.parametrize("c", CLDR["integers"], ids=fmt_id)
def test_format_integer(c):
    assert R.format_integer(c["value"], CLDR["locales"][c["locale"]]) == c["text"]

@pytest.mark.parametrize("c", CLDR["dates"], ids=fmt_id)
def test_format_datetime(c):
    assert R.format_datetime(c["at"], c["time_zone"], c["style"], CLDR["locales"][c["locale"]]) == c["text"]

def test_money_is_never_floating_point():
    raises("VALIDATION_FAILED", lambda: R.format_money("12.34", "ZAR", CLDR["locales"]["en-ZA"], REGISTRY))
    raises("VALIDATION_FAILED", lambda: R.format_money("100", "XXX", CLDR["locales"]["en-ZA"], REGISTRY))
