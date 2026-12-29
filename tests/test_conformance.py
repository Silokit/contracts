import json
import re
import pytest
import rules as R
from conftest import ROOT, load, validator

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


@pytest.mark.parametrize("c", V("idempotency")["atomic_cases"], ids=name)
def test_idempotency_atomic(c):
    assert R.atomic_attempt(c["existing"], c["incoming_hash"], c["work_succeeds"]) == {
        "outcome": c["outcome"], "work_runs": c["work_runs"], "record_after": c["record_after"]}

@pytest.mark.parametrize("c", V("policy-evaluation")["cases"], ids=name)
def test_policy(c):
    assert R.evaluate_policy(V("policy-evaluation")["rules"], c["request"]) == c["effect"]
    d = R.decide_policy(V("policy-evaluation")["rules"], c["request"])
    for k in ("fields", "withheld", "reason"):  # D71, rule policy.field-disclosure
        if k in c:
            assert d[k] == c[k], k


@pytest.mark.parametrize("c", V("policy-evaluation")["disclosures"], ids=name)
def test_policy_disclosure(c):
    case = next(x for x in V("policy-evaluation")["cases"] if x["name"] == c["case"])
    decision = R.decide_policy(V("policy-evaluation")["rules"], case["request"])
    run = lambda: R.disclose(decision, c["record"], c.get("required", ()))
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() == c["result"]


@pytest.mark.parametrize("c", V("policy-evaluation")["rule_validity"], ids=name)
def test_policy_rule_validity(c):
    assert R.policy_rule_valid(c["rule"]) == c["valid"]
    assert all(R.policy_rule_valid(r) for r in V("policy-evaluation")["rules"])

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
        if c["channel"] not in ("email", "sms", "whatsapp"):
            continue
        content = {"subject": "s", "text": "t", "html": None} if c["channel"] == "email" else {"text": "t"}
        body = {"channel": c["channel"], "category": "transactional", "purpose": "test", "recipient": c.get("normalised", c["recipient"]), "content": content}
        if c["channel"] == "whatsapp":
            body.update(content={"type": "text", "text": "t"}, connection_id="chn_01JW0000000000000000000001")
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

@pytest.mark.parametrize("c", V("communications")["persons"], ids=name)
def test_communications_person(c):
    run = lambda: R.person_reachable(c["channel"], c["bound_phone"], c["holds_persona"], c["has_written"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() is True

@pytest.mark.parametrize("c", V("communications")["retries"], ids=name)
def test_communications_retry(c):
    if "error" in c:
        raises(c["error"], lambda: R.retry_delay(c["failures"]))
    else:
        assert R.retry_delay(c["failures"]) == c["delay_seconds"]

CH = lambda: V("channels")

def _outcome(c, fn):
    if "error" in c:
        raises(c["error"], fn)
        return None
    return fn()

@pytest.mark.parametrize("c", V("channels")["meta_signatures"], ids=name)
def test_channels_meta_signature(c):
    assert R.meta_signature(c["app_secret"], c["raw_body"]) == c["signature"]

@pytest.mark.parametrize("c", V("channels")["twilio_signatures"], ids=name)
def test_channels_twilio_signature(c):
    assert R.twilio_signature(c["auth_token"], c["url"], c["params"]) == c["signature"]

@pytest.mark.parametrize("c", V("channels")["verifications"], ids=name)
def test_channels_verification(c):
    extra = {k: c[k] for k in ("raw_body", "url", "params") if k in c}
    assert _outcome(c, lambda: R.verify_signature(c["provider"], c["secret"], c["header"], **extra)) == (True if c.get("valid") else None)

@pytest.mark.parametrize("c", V("channels")["handshakes"], ids=name)
def test_channels_handshake(c):
    assert _outcome(c, lambda: R.meta_handshake(c["verify_token"], c["query"])) == c.get("answer")

@pytest.mark.parametrize("c", V("channels")["senders"], ids=name)
def test_channels_sender(c):
    assert _outcome(c, lambda: R.normalise_sender(c["provider"], c["raw"])) == c.get("sender")

@pytest.mark.parametrize("c", V("channels")["meta_payloads"], ids=name)
def test_channels_meta_payload(c):
    assert _outcome(c, lambda: R.normalise_meta(c["payload"], c["phone_number_id"])) == c.get("normalised")

@pytest.mark.parametrize("c", V("channels")["twilio_posts"], ids=name)
def test_channels_twilio_post(c):
    assert _outcome(c, lambda: R.normalise_twilio(c["params"], c["number"], c["received_at"])) == c.get("normalised")

def test_channels_normalised_content_agrees_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/channels/inbound-content.schema.json")
    for c in CH()["meta_payloads"] + CH()["twilio_posts"]:
        for m in c.get("normalised", {}).get("messages", []):
            assert v.is_valid(m["content"]), c["name"]

@pytest.mark.parametrize("c", V("channels")["flood"], ids=name)
def test_channels_flood_cap(c):
    assert R.flood_admits(c["received_at"], c["now"], c["cap"]) == c["admits"]

@pytest.mark.parametrize("c", V("channels")["sender_order"], ids=name)
def test_channels_sender_order(c):
    assert R.next_for_sender(c["messages"]) == c["next"]

@pytest.mark.parametrize("c", V("channels")["handler_retries"], ids=name)
def test_channels_handler_retry(c):
    assert R.handler_retry_delay(c["failures"]) == c["delay_seconds"]

@pytest.mark.parametrize("c", V("channels")["assertions"], ids=name)
def test_channels_assertion(c):
    assert R.assertion_allowed(c["mode"], c["live_money_enabled"]) == c["allowed"]

@pytest.mark.parametrize("c", V("channels")["sends"], ids=name)
def test_communications_whatsapp_send(c):
    assert _outcome(c, lambda: R.whatsapp_send_allowed(c["content"], c["last_inbound_at"], c["now"], CH()["templates"])) == (True if c.get("allowed") else None)

def test_communications_whatsapp_send_content_agrees_with_the_schema():
    from conftest import validator
    v = validator(ROOT / "schemas/communications/whatsapp-content.schema.json")
    for c in CH()["sends"]:
        assert v.is_valid(c["content"]), c["name"]

@pytest.mark.parametrize("c", V("channels")["numbered"], ids=name)
def test_communications_whatsapp_numbered_text(c):
    assert R.numbered_text(c["content"]) == c["text"]

@pytest.mark.parametrize("c", V("channels")["numbered_replies"], ids=name)
def test_communications_whatsapp_numbered_reply(c):
    assert R.numbered_reply(c["content"], c["reply"]) == c["reply_id"]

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


# ---- authentication (D52) ----
AV = V("authentication")
AKEY = lambda use: R.auth_key(AV["master_key"], use)

@pytest.mark.parametrize("c", AV["keys"], ids=name)
def test_auth_key(c):
    out = _outcome(c, lambda: R.auth_key(AV["master_key"], c["use"]))
    assert "error" in c or out == c["key"]

@pytest.mark.parametrize("c", AV["fingerprints"], ids=name)
def test_auth_fingerprint(c):
    out = _outcome(c, lambda: R.auth_fingerprint(AKEY("fingerprint"), c["kind"], c["value"]))
    assert "error" in c or out == c["fingerprint"]

@pytest.mark.parametrize("c", AV["code_hashes"], ids=name)
def test_auth_code_hash(c):
    assert R.code_hash(AKEY("code"), c["challenge_id"], c["code"]) == c["hash"]

@pytest.mark.parametrize("c", AV["token_hashes"], ids=name)
def test_auth_token_hash(c):
    assert R.token_hash(AKEY("token"), c["token"]) == c["hash"]

@pytest.mark.parametrize("c", AV["codes"], ids=name)
def test_auth_code_from_bytes(c):
    out = _outcome(c, lambda: R.code_from_bytes(c["random"], c["length"]))
    assert "error" in c or out == c["code"]

@pytest.mark.parametrize("c", AV["bindings"], ids=name)
def test_auth_binding(c):
    out = _outcome(c, lambda: R.binding_digest(c["purpose"], c["binding"]))
    assert "error" in c or out == c["digest"]

def test_auth_binding_vectors_agree_with_the_schemas():
    from conftest import validator
    purpose, binding = validator(ROOT / "schemas/authentication/purpose.schema.json"), validator(ROOT / "schemas/authentication/binding.schema.json")
    for c in AV["bindings"]:
        if "error" not in c:
            assert purpose.is_valid(c["purpose"]) and binding.is_valid(c["binding"]), c["name"]

@pytest.mark.parametrize("c", AV["targets"], ids=name)
def test_auth_challenge_target(c):
    _outcome(c, lambda: R.check_challenge_target(c["purpose"], c["target"], c["delivery"], c["recovery_status"]))

@pytest.mark.parametrize("c", AV["attempts"], ids=name)
def test_auth_attempt(c):
    out = _outcome(c, lambda: R.challenge_after_attempt(c["challenge"], c["correct"], c["now"]))
    assert "error" in c or out == c["result"]

@pytest.mark.parametrize("c", AV["target_states"], ids=name)
def test_auth_target_state(c):
    assert R.target_state(c["failures"], c["now"], AV["policy"]) == c["result"]

@pytest.mark.parametrize("c", AV["windows"], ids=name)
def test_auth_window(c):
    assert R.window_admits(c["admitted_at"], c["now"], c["window_seconds"], c["limit"]) == c["admits"]

def test_auth_limit_windows_name_every_rate_limit():
    from conftest import load as _load
    limits = _load(ROOT / "schemas/authentication/limits.schema.json")["properties"]
    assert set(AV["limit_windows"]) == set(limits) - {"persons_per_device"} and AV["limit_windows"] == R.LIMIT_WINDOWS

@pytest.mark.parametrize("c", AV["code_policies"], ids=name)
def test_auth_code_policy(c):
    from conftest import validator
    _outcome(c, lambda: R.check_code_policy(c["policy"]))
    assert validator(ROOT / "schemas/authentication/code-policy.schema.json").is_valid(c["policy"]) == ("error" not in c)

@pytest.mark.parametrize("c", AV["recovery_email_changes"], ids=name)
def test_auth_recovery_email_change(c):
    out = _outcome(c, lambda: R.recovery_email_change(c["operation"], c["has_email"], c["step_up"]))
    assert "error" in c or out == c["result"]

def test_auth_recovery_email_is_masked_in_every_answer():
    from conftest import validator
    shown = validator(ROOT / "schemas/authentication/recovery-email.schema.json")
    sample = {"masked_email": R.mask_recipient("email", "thandi@example.com"), "email_fingerprint": "hmac-sha256:" + "a" * 64,
              "verified_at": "2026-12-11T10:00:00Z"}
    assert shown.is_valid(sample) and "thandi@example.com" not in json.dumps(sample)
    assert not shown.is_valid(dict(sample, email="thandi@example.com")), "no field carries the email itself"

@pytest.mark.parametrize("c", AV["grants"], ids=name)
def test_auth_grant(c):
    out = _outcome(c, lambda: R.consume_grant(c["grant"], c["purpose"], c["binding"], c["now"]))
    assert "error" in c or out["binding_digest"] == c["grant"]["binding_digest"]

def test_auth_access_token_is_reproducible_and_its_claims_match_the_schema():
    from conftest import validator
    t = AV["access_tokens"]
    assert R.access_token(AKEY("access"), t["kid"], t["claims"]) == t["token"]
    assert validator(ROOT / "schemas/authentication/access-claims.schema.json").is_valid(t["claims"])

@pytest.mark.parametrize("c", AV["access_tokens"]["verifications"], ids=name)
def test_auth_access_verification(c):
    run = lambda: R.verify_access(AKEY("access"), c["token"], c["audience"], c["now"])
    if c["valid"]:
        assert run()["sub"] == AV["access_tokens"]["claims"]["sub"]
    else:
        raises("UNAUTHENTICATED", run)

@pytest.mark.parametrize("c", AV["refreshes"], ids=name)
def test_auth_refresh(c):
    out = _outcome(c, lambda: R.refresh_outcome(c["session_status"], c["current_generation"], c["presented_generation"], c["now"], c["expires_at"]))
    assert "error" in c or out == c["outcome"]

@pytest.mark.parametrize("c", AV["session_starts"], ids=name)
def test_auth_session_start(c):
    assert R.session_start(c["mode"], c["device_status"], c["has_other_trusted_device"], c["suspicious"]) == c["result"]

@pytest.mark.parametrize("c", AV["suspicious"], ids=name)
def test_auth_suspicious(c):
    assert R.suspicious(c["device_status"], c["ip_country"], c["recent_countries"]) == c["suspicious"]

@pytest.mark.parametrize("c", AV["answers"], ids=name)
def test_auth_answer(c):
    _outcome(c, lambda: R.answer_allowed(c["answering"], c["target"]))

@pytest.mark.parametrize("c", AV["recovery_decisions"], ids=name)
def test_auth_recovery_decision(c):
    _outcome(c, lambda: R.recovery_decide(c["recovery"], c["decided_by"], c["now"]))

@pytest.mark.parametrize("c", AV["auth_refs"], ids=name)
def test_auth_phone_auth_ref(c):
    out = _outcome(c, lambda: R.phone_auth_ref(c["subject"]))
    assert "error" in c or out == c["auth_ref"]

def test_auth_codes_grants_and_tokens_never_appear_in_events():
    from conftest import load as _load
    never = _load(ROOT / "security/never-log.json")["forbidden_field_name_patterns"]
    for e in _load(ROOT / "events/catalog.yaml")["events"]:
        if e["domain"] == "authentication":
            props = set(_load(ROOT / "events" / e["schema"])["properties"])
            assert not props & {"code", "grant", "phone", "email", "token", "device_id", "refresh", "access"}, e["type"]
            assert not [p for p in props for pat in never if re.search(pat, p)], e["type"]


# ---- passkeys (D65) ----
PK = AV["passkeys"]

@pytest.mark.parametrize("c", PK["registrations"], ids=name)
def test_passkey_registration(c):
    out = _outcome(c, lambda: R.passkey_registration(c["response"], c["expected"]))
    assert "error" in c or out == c["result"]

@pytest.mark.parametrize("c", PK["assertions"], ids=name)
def test_passkey_assertion(c):
    out = _outcome(c, lambda: R.passkey_assertion(c["response"], c["expected"]))
    assert "error" in c or out == c["result"]

def test_passkey_responses_match_the_browser_json_schemas():
    from conftest import validator
    reg = validator(ROOT / "schemas/authentication/passkey-registration-response.schema.json")
    get = validator(ROOT / "schemas/authentication/passkey-assertion-response.schema.json")
    for c in PK["registrations"]:
        assert reg.is_valid({"challenge_id": "pkc_01JF0000000000000000000001", "session_id": "ses_01JF0000000000000000000001", "name": "Work laptop",
                             "credential": c["response"], "enrollment": "pke_" + "A" * 43}), c["name"]
    for c in PK["assertions"]:
        assert get.is_valid({"challenge_id": "pkc_01JF0000000000000000000001", "credential": c["response"]}), c["name"]

def test_a_registered_passkey_verifies_its_own_assertion():
    """What registration keeps is exactly what assertion needs: the stored key and counter round-trip."""
    stored = next(c for c in PK["assertions"] if c["name"].startswith("ES256"))["expected"]["credential"]
    kept = next(c for c in PK["registrations"] if c["name"].startswith("ES256"))["result"]
    assert (kept["credential_id"], kept["public_key"], kept["algorithm"]) == (stored["credential_id"], stored["public_key"], stored["algorithm"])

@pytest.mark.parametrize("c", PK["counters"], ids=name)
def test_passkey_counter(c):
    assert R.passkey_counter(c["stored"], c["received"]) == c["outcome"]

@pytest.mark.parametrize("c", PK["additions"], ids=name)
def test_passkey_addition(c):
    out = _outcome(c, lambda: R.passkey_addition(c["active_passkeys"], c["enrollment"], c["signed_in_seconds_ago"], c["passkey_grant"]))
    assert "error" in c or out == c["result"]

@pytest.mark.parametrize("c", PK["assurance"], ids=name)
def test_session_assurance(c):
    _outcome(c, lambda: R.assurance_admits(c["required"], R.session_assurance(c["method"])))

@pytest.mark.parametrize("c", PK["configs"], ids=name)
def test_passkey_config(c):
    from conftest import validator
    out = _outcome(c, lambda: R.check_passkey_config(c["config"], c["test_mode"]))
    assert "error" in c or out == c["result"]
    if "error" not in c:
        assert validator(ROOT / "schemas/authentication/passkey-config.schema.json").is_valid(c["config"])

def test_passkey_answers_carry_no_key_material():
    from conftest import load as _load
    shown = set(_load(ROOT / "schemas/authentication/passkey.schema.json")["properties"])
    assert not shown & {"credential_id", "public_key", "sign_count", "user_handle"}
    for event in ("PasskeyRegistered", "PasskeyRevoked", "PasskeySuspended"):
        props = set(_load(ROOT / f"events/{event}.v1.schema.json")["properties"])
        assert not props & {"credential_id", "public_key", "sign_count", "user_handle", "grant", "enrollment"}, event

def test_the_session_method_and_assurance_agree():
    from conftest import load as _load
    methods = _load(ROOT / "schemas/authentication/session.schema.json")["properties"]["method"]["enum"]
    assert set(methods) == set(R.SESSION_ASSURANCE)
    started = _load(ROOT / "events/SessionStarted.v1.schema.json")["properties"]["method"]["enum"]
    assert started == methods, "SessionStarted names every session method"
    assert set(_load(ROOT / "schemas/authentication/assurance.schema.json")["enum"]) == set(R.ASSURANCE_RANK)


# ---- application tables (D53) ----
APV = V("application")
CATALOG_TYPES = {e["type"] for e in load(ROOT / "events/catalog.yaml")["events"]}

@pytest.mark.parametrize("c", APV["ids"], ids=name)
def test_application_id(c):
    if c["valid"]:
        assert R.check_application_id(c["id"]) == c["id"]
    else:
        raises("VALIDATION_FAILED", lambda: R.check_application_id(c["id"]))

@pytest.mark.parametrize("c", APV["statements"], ids=name)
def test_application_statements(c):
    out = _outcome(c, lambda: R.application_statement_violations(c["id"], c["sql"]))
    assert "error" in c or out == c["violations"]

@pytest.mark.parametrize("c", APV["tables"], ids=name)
def test_application_tables(c):
    assert R.application_table_violations(c["id"], c["tables"]) == c["violations"]

@pytest.mark.parametrize("c", APV["events"], ids=name)
def test_application_events(c):
    run = lambda: R.check_application_event(c["id"], c["event_type"], c["producer"], CATALOG_TYPES)
    run() if c["valid"] else raises("VALIDATION_FAILED", run)

@pytest.mark.parametrize("c", APV["keep_changes"], ids=name)
def test_append_only_keep_change(c):
    run = lambda: R.append_only_keep_change(c["old"], c["new"])
    if c["valid"]:
        assert run() == c["new"]
    else:
        raises("VALIDATION_FAILED", run)

@pytest.mark.parametrize("c", APV["expiry_deletes"], ids=name)
def test_append_only_delete_allowed(c):
    assert R.append_only_delete_allowed(c["marked"], c["expiring"], c["table"], c["row_age"], c["keep"]) is c["allowed"]

def test_reserved_application_ids_cover_every_module_with_tables():
    # A module's table prefix can never be an application's: every Silo or Hub migration's tables start with a reserved name.
    import pathlib
    sdk = ROOT.parent / "sdk" / "php"
    if not sdk.is_dir():
        pytest.skip("SDK checkout not beside contracts")
    for sql in sdk.glob("module-*/database/migrations/*/*.sql"):
        for t in re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+)", sql.read_text(), re.I):
            assert t.split("_")[0] in R.RESERVED_APPLICATION_IDS, f"{sql.name}: {t}"


# ---- split collections (D56) ----
@pytest.mark.parametrize("c", V("split")["plans"], ids=name)
def test_split_plan(c):
    run = lambda: R.split_plan(c["amount"], c["shares"], V("split")["accounts"], c["declaration"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() == {"platform_share": c["platform_share"], "states": c["states"]}

@pytest.mark.parametrize("c", V("split")["netting"], ids=name)
def test_receivable_netting(c):
    out = R.net_receivables(c["shares"], c["receivables"], c["payees"])
    assert out == c["out"]
    assert sum(s["amount"] for s in out["shares"]) + out["platform_extra"] == sum(s["amount"] for s in c["shares"])

@pytest.mark.parametrize("c", V("split")["refunds"], ids=name)
def test_split_refund(c):
    run = lambda: R.split_refund(c["refund"], c["refunded_before"], c["intent_amount"], c["platform_left"], c["shares"], c["allocation"], c["refund_from_settled_share"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() == c["out"]

@pytest.mark.parametrize("c", V("split")["overdue"], ids=name)
def test_receivable_overdue(c):
    assert R.receivable_overdue(c["due_at"], c["grace_days"], c["now"]) is c["overdue"]

# ---- supplier payouts (D58) ----
@pytest.mark.parametrize("c", V("payout")["basis"], ids=name)
def test_payout_basis_once(c):
    run = lambda: R.payout_basis_allowed(c["existing"], c["basis"], c["payee_account_id"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() is True

@pytest.mark.parametrize("c", V("payout")["netting"], ids=name)
def test_payout_netting(c):
    out = R.net_payout(c["amount"], c["receivables"], c["persona_id"])
    assert out == c["out"]
    assert out["send"] + sum(n["amount"] for n in out["netted"]) == c["amount"]

@pytest.mark.parametrize("c", V("payout")["funds"], ids=name)
def test_payout_platform_funds(c):
    run = lambda: R.platform_funds(c["custody"], c["in_flight"], c["send"])
    if "error" in c:
        raises(c["error"], run)
    else:
        assert run() is True


# ---- phone match (D66) ----
PM = AV["phone_matches"]

@pytest.mark.parametrize("c", PM["requests"], ids=name)
def test_phone_match_request(c):
    from conftest import validator
    schema = validator(ROOT / "schemas/authentication/phone-match-request.schema.json")
    if c["valid"]:
        R.check_phone_match(c["request"])
    else:
        raises("VALIDATION_FAILED", lambda: R.check_phone_match(c["request"]))
    assert schema.is_valid(c["request"]) == c["valid"]

@pytest.mark.parametrize("c", PM["limits"], ids=name)
def test_phone_match_limit(c):
    assert R.phone_match_limit(c["counts"], PM["defaults"], c["has_asker"]) == c["result"]

@pytest.mark.parametrize("c", PM["answers"], ids=name)
def test_phone_match_answer(c):
    from conftest import validator
    out = R.phone_match(c["phone"], c["candidates"], PM["bindings"], PM["personas"])
    assert out == c["result"]
    assert validator(ROOT / "schemas/authentication/phone-match.schema.json").is_valid({"matched_person_id": out})

def test_phone_match_defaults_are_within_the_limits_schema():
    from conftest import validator
    from conftest import load as _load
    limits = _load(ROOT / "schemas/authentication/limits.schema.json")["properties"]
    for k, v in PM["defaults"].items():
        assert limits[k]["minimum"] <= v <= limits[k]["maximum"]
    assert set(PM["defaults"]) == set(R.PHONE_MATCH_LIMITS)



# ---- images in over WhatsApp (D67) ----
@pytest.mark.parametrize("c", V("channels")["media_fetches"], ids=name)
def test_channels_media_fetch(c):
    assert _outcome(c, lambda: R.media_fetch_allowed(c["caller_is_handler"], c["content_type"], c["status"], c["ref_present"])) == c.get("allowed")

@pytest.mark.parametrize("c", V("channels")["media_hosts"], ids=name)
def test_channels_media_host(c):
    assert R.media_url_allowed(c["provider"], c["url"]) is c["allowed"]

@pytest.mark.parametrize("c", V("channels")["media_redirects"], ids=name)
def test_channels_media_redirects(c):
    assert _outcome(c, lambda: R.media_redirects_allowed(c["provider"], c["chain"])) == c.get("allowed")

@pytest.mark.parametrize("c", V("channels")["media_checks"], ids=name)
def test_channels_media_check(c):
    from conftest import validator
    run = lambda: R.media_check(c["claimed"], bytes.fromhex(c["head_hex"]), c["size"], c["cap"], c["sha256"], c["expected_sha256"])
    out = _outcome(c, run)
    assert out == c.get("result")
    if out:
        assert validator(ROOT / "schemas/channels/inbound-media.schema.json").is_valid({"inbound_id": "inb_01JW0000000000000000000001", **out})

@pytest.mark.parametrize("c", V("channels")["media_settings"], ids=name)
def test_channels_media_setting(c):
    from conftest import validator
    if c["valid"]:
        assert R.check_max_image_bytes(c["max_image_bytes"]) is True
    else:
        raises("VALIDATION_FAILED", lambda: R.check_max_image_bytes(c["max_image_bytes"]))
    doc = {"flood_cap_per_minute": 30, "retention_days": 90, "max_image_bytes": c["max_image_bytes"], "reason": "r"}
    assert validator(ROOT / "schemas/channels/settings.schema.json").is_valid(doc) == c["valid"]

def test_channels_media_defaults():
    from conftest import load as _load
    prop = _load(ROOT / "schemas/channels/settings.schema.json")["properties"]["max_image_bytes"]
    assert (prop["minimum"], prop["maximum"]) == R.MAX_IMAGE_BYTES_RANGE
    assert prop["default"] == R.MAX_IMAGE_BYTES_DEFAULT
    assert tuple(_load(ROOT / "schemas/channels/inbound-media.schema.json")["properties"]["content_type"]["enum"]) == R.IMAGE_TYPES

def test_channels_media_reference_never_reaches_the_handoff():
    """The sealed media part stays beside the content: the hand-off content never carries the provider's reference."""
    for c in CH()["meta_payloads"] + CH()["twilio_posts"]:
        for m in c.get("normalised", {}).get("messages", []):
            assert ("media" in m) == (m["content"]["type"] == "image"), c["name"]
            if "media" in m:
                assert m["media"]["ref"] not in json.dumps(m["content"]), c["name"]

# ---------------------------------------------------------------- identity.erasure (D68)
IV = V("identity")

@pytest.mark.parametrize("c", IV["erasure_orders"], ids=name)
def test_person_erasure_order(c):
    assert R.person_erasure_order(c) == c["result"]
    if "tombstones" in c["result"]:
        from conftest import validator
        tombstones = [dict(t, tombstone_id="tmb_01JFVR8Z" + "0" * 13 + "%04dE" % i, applied_at=None) for i, t in enumerate(c["result"]["tombstones"])]
        doc = {"person_id": "per_01JFVR8Z00000000000000001E", "status": "ordered", "tombstone_ids": [t["tombstone_id"] for t in tombstones],
               "tombstones": tombstones, "retention_plan_ref": c["retention_plan_ref"], "ordered_at": "2026-12-17T10:00:00Z", "applied_at": None}
        assert validator(ROOT / "schemas/identity/erasure.schema.json").is_valid(doc)

@pytest.mark.parametrize("c", IV["erasure_statuses"], ids=name)
def test_erasure_status(c):
    assert R.erasure_status(c["tombstones"]) == c["result"]

@pytest.mark.parametrize("c", IV["erasure_overdue"], ids=name)
def test_erasure_overdue(c):
    assert R.erasure_overdue(c["ordered_at"], c["now"], c["status"]) == c["result"]

def test_every_erasure_guard_and_funds_case_has_a_vector():
    refused = {c["result"].get("guard") for c in IV["erasure_orders"]}
    assert set(R.ERASURE_GUARDS) <= refused
    funds = {k for c in IV["erasure_orders"] if c["result"].get("guard") == "no_unsettled_funds"
             for s in c["silos"] for p in s["personas"] for k, v in p["position"].items() if v}
    assert funds == set(R.ERASURE_FUNDS)

def test_erasure_events_and_error():
    catalog = {e["type"]: e for e in load(ROOT / "events/catalog.yaml")["events"]}
    for event in ("PersonErasureOrdered", "PersonErased"):
        assert catalog[event]["scope"] == "hub" and catalog[event]["domain"] == "identity"
    assert "ERASURE_UNAVAILABLE" in load(ROOT / "schemas/common/error-code.schema.json")["enum"]


# ---- agents acting for a person, and MCP (D73) ----
@pytest.mark.parametrize("c", V("agents")["never_delegable"], ids=name)
def test_never_delegable(c):
    assert R.never_delegable(c["action"], c["resource_type"]) is c["never"]

@pytest.mark.parametrize("c", V("agents")["scope_validity"], ids=name)
def test_delegation_scope(c):
    assert R.delegation_scope_valid(c["scope"]) is c["valid"]

@pytest.mark.parametrize("c", V("agents")["delegation_window"], ids=name)
def test_delegation_window(c):
    assert R.delegation_window_valid(c["created_at"], c["expires_at"]) is c["valid"]

@pytest.mark.parametrize("c", V("agents")["delegation_active"], ids=name)
def test_delegation_active(c):
    assert R.delegation_active({"revoked_at": c["revoked_at"], "expires_at": c["expires_at"]}, c["client_status"], c["now"]) is c["active"]

@pytest.mark.parametrize("c", V("agents")["tool_registration"], ids=name)
def test_tool_registration(c):
    assert R.tool_registration_valid(c["tool"], V("agents")["scopes"]) is c["valid"]

@pytest.mark.parametrize("c", V("agents")["refusal_codes"], ids=name)
def test_agent_refusal_codes(c):
    assert R.policy_refusal_code({"effect": "DENY", "reason": c["reason"]}) == c["code"]

def test_agent_vectors_agree_with_the_schemas():
    scope = validator(ROOT / "schemas/authentication/delegation-scope.schema.json")
    for c in V("agents")["scope_validity"] + [{"scope": s} for s in V("agents")["scopes"]]:
        assert not list(scope.iter_errors(c["scope"])), c
    request = validator(ROOT / "schemas/policy/request.schema.json")
    for c in V("policy-evaluation")["cases"]:
        if "delegation" in c["request"]:
            assert not list(request.iter_errors({"subject": json.loads((ROOT / "fixtures/valid/policy__request__agent.json").read_text())["subject"],
                "resource": json.loads((ROOT / "fixtures/valid/policy__request__agent.json").read_text())["resource"], "action": c["request"]["action"],
                "context": {"request_id": "req_01JX0000000000000000000001", "correlation_id": "cor_01JX0000000000000000000001", "time": "2026-12-29T10:00:00Z",
                            "security": {"ip": None, "device_id": None, "authentication_assurance": "delegated", "risk_level": "low", "initiated_via": "agent",
                                         "agent_client_id": c["request"]["delegation"]["agent_client_id"], "delegation_id": c["request"]["delegation"]["delegation_id"]},
                            "business_state": {}},
                "delegation": c["request"]["delegation"]})), c["name"]

def test_never_delegable_list_names_real_codes():
    nd = load(ROOT / "security/never-delegable.json")
    assert nd["version"] and nd["allowed"] == [{"resource_type": "consent", "action": "WITHDRAW"}]
    action = validator(ROOT / "schemas/policy/action.schema.json")
    assert all(not list(action.iter_errors(a)) for a in nd["actions"])

@pytest.mark.parametrize("c", V("agents")["assurance"], ids=name)
def test_agent_assurance(c):
    _outcome(c, lambda: R.assurance_admits(c["required"], c["actual"]))
