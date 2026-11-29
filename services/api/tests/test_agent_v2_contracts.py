"""Independent, industry-neutral synthetic S1 gold cases. No rows or model calls."""
import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_workspace.agent_contracts import AgentRequest
from data_workspace.agent_v2_contracts import (
    Binding, ContextEnvelope, ContextGrant, RequestIntent, TaskPlan,
    S1Denied, contract_hash, intent_from_legacy, model_context_payload, validate_bundle,
)

GOLD = Path(__file__).parent / "fixtures" / "m04_s1_gold.json"


def bundle():
    raw = json.loads(GOLD.read_text(encoding="utf-8-sig"))
    binding = Binding.model_validate_json(json.dumps(raw["binding"]))
    intent = RequestIntent.model_validate_json(json.dumps(raw["intent"]))
    context = ContextEnvelope.model_validate_json(json.dumps({**raw["context"], "binding": raw["binding"]}))
    plan = TaskPlan.model_validate_json(json.dumps({**raw["plan"], "binding": raw["binding"],
        "intent_hash": contract_hash(intent), "context_hash": contract_hash(context)}))
    current = ContextGrant.model_validate_json(json.dumps({**raw["grant"], "binding": raw["binding"]}))
    return intent, context, plan, current


def replaced(model, **updates):
    return type(model).model_validate_json(json.dumps({**model.model_dump(mode="json"), **updates}))


def test_gold_projection_is_exact_and_no_business_results():
    intent, context, plan, current = bundle()
    validate_bundle(intent, context, plan, current)
    payload = model_context_payload(intent, context, plan, current)
    assert payload == json.loads(GOLD.read_text(encoding="utf-8-sig"))["expected_projection"]
    text = json.dumps(payload)
    for private in ("owner", "conversation_id", "task_id", "schema_hash", "request_hash", "rows", "question", "key", "endpoint"):
        assert private not in payload
    assert "synthetic-owner" not in text
    assert plan.execution_enabled is False and plan.scheduling == "serial"


@pytest.mark.parametrize("field,value", [
    ("owner", "other-owner"), ("conversation_id", "other-chat"), ("task_id", "other-task"),
    ("model_ref", "other-model"), ("model_version", "v2"), ("semantic_version", "sem-v2"),
    ("semantic_revision", 2), ("semantic_hash", "b" * 64),
    ("execution_generation", "g2"), ("authorization_version", "auth-v2"),
])
def test_current_binding_change_invalidates(field, value):
    i, c, p, g = bundle()
    binding = replaced(g.binding, **{field: value})
    with pytest.raises(S1Denied, match="S1_BINDING_EXPIRED"):
        validate_bundle(i, c, p, replaced(g, binding=binding.model_dump(mode="json")))


@pytest.mark.parametrize("field,value", [("source_ref", "source-other"), ("source_version", 2), ("schema_hash", "b" * 64)])
def test_source_binding_change_invalidates(field, value):
    i, c, p, g = bundle()
    source = {**g.binding.sources[0].model_dump(mode="json"), field: value}
    binding = replaced(g.binding, sources=[source])
    with pytest.raises(S1Denied, match="S1_BINDING_EXPIRED"):
        validate_bundle(i, c, p, replaced(g, binding=binding.model_dump(mode="json")))


@pytest.mark.parametrize("field,value,code", [
    ("consent_active", False, "S1_CONSENT_DENIED"), ("consent_ref", "new-consent", "S1_CONSENT_DENIED"),
    ("purpose", "explanation", "S1_CONSENT_DENIED"),
    ("allowed_fields", [], "S1_CONTEXT_SCOPE_DENIED"), ("references", [], "S1_CONTEXT_SCOPE_DENIED"),
    ("candidate_refs", [], "S1_CATALOG_SCOPE_DENIED"), ("evidence_refs", [], "S1_CATALOG_SCOPE_DENIED"),
])
def test_revocation_and_scope_change(field, value, code):
    i, c, p, g = bundle()
    with pytest.raises(S1Denied, match=code):
        model_context_payload(i, c, p, replaced(g, **{field: value}))


@pytest.mark.parametrize("value", [False, 1, 0, "true", None])
def test_only_explicit_boolean_consent(value):
    _, c, _, _ = bundle()
    with pytest.raises(ValidationError):
        replaced(c, accept_model_egress=value)


@pytest.mark.parametrize("target", ["intent", "context", "plan", "node", "reference", "output"])
@pytest.mark.parametrize("field", ["rows", "history", "api_key", "sql", "summary", "path"])
def test_unknown_inline_data_rejected_at_every_boundary(target, field):
    i, c, p, _ = bundle()
    obj = {"intent": i, "context": c, "plan": p, "node": p.nodes[0],
           "reference": c.references[0], "output": p.nodes[0].output}[target]
    with pytest.raises(ValidationError):
        replaced(obj, **{field: "synthetic-forbidden-value"})


@pytest.mark.parametrize("mutation", ["cycle", "self", "unknown", "duplicate_node", "duplicate_output", "input", "external", "arity", "source", "fields"])
def test_invalid_task_dag(mutation):
    _, _, p, _ = bundle()
    nodes = copy.deepcopy(p.model_dump(mode="json")["nodes"])
    a = nodes[0]
    b = {**copy.deepcopy(a), "id": "n2", "output": {**a["output"], "artifact_ref": "out2"}}
    if mutation == "cycle":
        a.update(depends_on=["n2"], input_refs=["out2"])
        b.update(depends_on=["n1"], input_refs=["out1"])
    elif mutation == "self": a.update(depends_on=["n1"], input_refs=["out1"])
    elif mutation == "unknown": a.update(depends_on=["missing"], input_refs=["missing-output"])
    elif mutation == "duplicate_node": b["id"] = "n1"
    elif mutation == "duplicate_output": b["output"]["artifact_ref"] = "out1"
    elif mutation == "input": b.update(depends_on=["n1"], input_refs=[])
    elif mutation == "external": a["input_refs"] = ["outside-result"]
    elif mutation == "arity": a["operation"] = "ratio"
    elif mutation == "source": a["source_refs"] = ["other-source"]
    elif mutation == "fields": a["required_fields"][0]["source_ref"] = "other-source"
    with pytest.raises(ValidationError): replaced(p, nodes=[a, b])


@pytest.mark.parametrize("resource", ["max_nodes", "model_tokens", "tool_calls", "model_turns"])
def test_grant_budget_not_expandable(resource):
    i, c, p, g = bundle()
    budget = g.budget.model_dump(mode="json")
    budget[resource] -= 1
    with pytest.raises(S1Denied, match="S1_BUDGET_DENIED"):
        validate_bundle(i, c, p, replaced(g, budget=budget))


@pytest.mark.parametrize("resource", ["model_tokens", "tool_calls", "model_turns"])
def test_node_sum_budget(resource):
    _, _, p, _ = bundle()
    node = p.nodes[0].model_dump(mode="json")
    node[resource] = getattr(p.budget, resource) + 1
    with pytest.raises(ValidationError): replaced(p, nodes=[node])


def test_task_count_and_model_construct_bypass_rejected():
    i, c, p, g = bundle()
    with pytest.raises(ValidationError): replaced(p, budget={**p.budget.model_dump(mode="json"), "max_nodes": 0})
    corrupted = c.model_copy(update={"accept_model_egress": False})
    with pytest.raises(ValidationError): validate_bundle(i, corrupted, p, g)


def test_hash_purpose_and_scope_gates():
    i, c, p, g = bundle()
    with pytest.raises(S1Denied, match="S1_PLAN_STALE"):
        validate_bundle(replaced(i, limit=1), c, p, g)
    with pytest.raises(S1Denied, match="S1_PURPOSE_MISMATCH"):
        validate_bundle(replaced(i, task_type="explain"), c, p, g)
    node = p.nodes[0].model_dump(mode="json")
    node["required_fields"] = [{"source_ref": "source-synthetic", "field_ref": "ungranted"}]
    with pytest.raises(S1Denied, match="S1_NODE_SCOPE_DENIED"):
        validate_bundle(i, c, replaced(p, nodes=[node]), g)


def test_capacity_guard_does_not_claim_actual_tokens_or_reserve_spend():
    i, c, p, g = bundle()
    c = replaced(c, token_budget=1)
    p = replaced(p, context_hash=contract_hash(c))
    with pytest.raises(S1Denied, match="S1_CONTEXT_CAPACITY_EXCEEDED"):
        model_context_payload(i, c, p, g)


def test_legacy_request_roundtrip_is_unchanged_and_bridge_has_no_raw_question():
    _, _, p, _ = bundle()
    request = AgentRequest(conversation_id=p.binding.conversation_id,
        request_id="00000000-0000-4000-8000-000000000003", question="Synthetic generic question",
        model_ref=p.binding.model_ref, semantic_version_id=p.binding.semantic_version,
        selected_source_refs=["source-synthetic"], accept_model_egress=True)
    before = request.model_dump_json()
    intent = intent_from_legacy(request, p.binding)
    assert intent.unresolved_slots == ("semantic_resolution",)
    assert "Synthetic generic question" not in intent.model_dump_json()
    assert request.model_dump_json() == before
    for field, value in [("conversation_id", ""), ("model_ref", "other"), ("selected_source_refs", ["other-source"])]:
        with pytest.raises(S1Denied, match="S1_LEGACY_BINDING_MISMATCH"):
            intent_from_legacy(request.model_copy(update={field: value}), p.binding)


def test_valid_binary_plan_contract_without_execution_or_arithmetic():
    i, c, p, g = bundle()
    a = p.nodes[0].model_dump(mode="json")
    b = {**copy.deepcopy(a), "id": "n2", "output": {**a["output"], "artifact_ref": "out2"}}
    d = {**copy.deepcopy(a), "id": "n3", "operation": "ratio", "depends_on": ["n1", "n2"],
         "input_refs": ["out1", "out2"], "output": {**a["output"], "artifact_ref": "out3", "unit_ref": "ratio-unit"}}
    plan = replaced(p, nodes=[d, b, a])  # Unordered valid DAG; not a fixed reasoning graph.
    validate_bundle(i, c, plan, g)
    assert plan.execution_enabled is False
