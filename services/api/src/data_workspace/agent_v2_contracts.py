"""M04-S1 offline contracts. No executor, model call, persistence or permission grant.

Only a trusted server caller may construct the current Binding/ContextGrant.
Model/browser proposals are never treated as grants. Revalidate at every future
use; successful validation does not authorize SQL, receipt publication or fees.
"""
import hashlib
import json
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, field_validator, model_validator

from .agent_contracts import AgentRequest
from .contracts import Contract

Ref = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.:-]+$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class S1Contract(Contract):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class SourceBinding(S1Contract):
    source_ref: Ref
    source_version: Annotated[int, Field(ge=1)]
    schema_hash: Digest


class Binding(S1Contract):
    owner: Ref
    conversation_id: Ref
    task_id: Ref
    execution_generation: Ref
    model_ref: Ref
    model_version: Ref
    semantic_version: Ref
    semantic_revision: Annotated[int, Field(ge=0)]
    semantic_hash: Digest
    authorization_version: Ref
    sources: Annotated[tuple[SourceBinding, ...], Field(min_length=1, max_length=8)]

    @model_validator(mode="after")
    def distinct_sources(self):
        refs = [s.source_ref for s in self.sources]
        if len(set(refs)) != len(refs):
            raise ValueError("duplicate source binding")
        return self


class IntentSlot(S1Contract):
    """References only; value/time/catalog resolution belongs to S2."""
    kind: Literal["topic", "metric", "modifier", "time", "dimension", "filter", "sort", "comparison"]
    candidate_ref: Ref
    evidence_ref: Ref


class RequestIntent(S1Contract):
    schema_version: Literal["m04-s1.1"] = "m04-s1.1"
    task_id: Ref
    request_id: Ref
    request_hash: Digest
    task_type: Literal["query", "explain", "analyze"]
    slots: Annotated[tuple[IntentSlot, ...], Field(max_length=24)] = ()
    unresolved_slots: Annotated[tuple[Literal["semantic_resolution", "topic", "metric", "modifier", "time", "dimension", "filter", "sort", "comparison"], ...], Field(max_length=12)] = ()
    limit: Annotated[int, Field(ge=1, le=100)] | None = None
    provenance: Literal["user_request", "model_proposal"]


class FieldRef(S1Contract):
    source_ref: Ref
    field_ref: Ref


class ContextReference(S1Contract):
    """Opaque references, never inline summaries/history/rows/credentials."""
    kind: Literal["confirmed_scope", "clarification", "semantic", "artifact_contract"]
    ref: Ref
    version: Ref


class ContextEnvelope(S1Contract):
    schema_version: Literal["m04-s1.1"] = "m04-s1.1"
    binding: Binding
    purpose: Literal["query_planning", "explanation", "analysis_planning"]
    accept_model_egress: Literal[True]
    consent_ref: Ref
    allowed_fields: Annotated[tuple[FieldRef, ...], Field(max_length=64)] = ()
    references: Annotated[tuple[ContextReference, ...], Field(max_length=16)] = ()
    token_budget: Annotated[int, Field(ge=1, le=200_000)]

    @field_validator("accept_model_egress", mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError("explicit boolean consent required")
        return value

    @model_validator(mode="after")
    def distinct_scopes(self):
        fields = [(f.source_ref, f.field_ref) for f in self.allowed_fields]
        refs = [(r.kind, r.ref, r.version) for r in self.references]
        if len(fields) != len(set(fields)) or len(refs) != len(set(refs)):
            raise ValueError("duplicate context scope")
        if not {f.source_ref for f in self.allowed_fields} <= {s.source_ref for s in self.binding.sources}:
            raise ValueError("unbound context source")
        return self


class PlanBudget(S1Contract):
    """Local schema ceilings, not approval/reservation of additional spend."""
    max_nodes: Annotated[int, Field(ge=1, le=4)]
    model_tokens: Annotated[int, Field(ge=1, le=200_000)]
    tool_calls: Annotated[int, Field(ge=0, le=20)]
    model_turns: Annotated[int, Field(ge=0, le=16)]


class OutputContract(S1Contract):
    artifact_ref: Ref
    dimensions: Annotated[tuple[Ref, ...], Field(max_length=3)] = ()
    grain: Annotated[tuple[Ref, ...], Field(min_length=1, max_length=8)]
    unit_ref: Ref
    coverage_ref: Ref
    schema_ref: Ref


class TaskNode(S1Contract):
    id: Ref
    operation: Literal["query", "explain", "compare", "ratio"]
    depends_on: Annotated[tuple[Ref, ...], Field(max_length=3)] = ()
    input_refs: Annotated[tuple[Ref, ...], Field(max_length=4)] = ()
    output: OutputContract
    source_refs: Annotated[tuple[Ref, ...], Field(max_length=8)] = ()
    required_fields: Annotated[tuple[FieldRef, ...], Field(max_length=64)] = ()
    model_tokens: Annotated[int, Field(ge=0, le=200_000)]
    tool_calls: Annotated[int, Field(ge=0, le=20)]
    model_turns: Annotated[int, Field(ge=0, le=16)]


class TaskPlan(S1Contract):
    schema_version: Literal["m04-s1.1"] = "m04-s1.1"
    binding: Binding
    intent_hash: Digest
    context_hash: Digest
    budget: PlanBudget
    nodes: Annotated[tuple[TaskNode, ...], Field(min_length=1, max_length=4)]
    scheduling: Literal["serial"] = "serial"
    execution_enabled: Literal[False] = False

    @field_validator("execution_enabled", mode="before")
    @classmethod
    def no_execution(cls, value):
        if value is not False:
            raise ValueError("S1 never enables execution")
        return value

    @model_validator(mode="after")
    def bounded_dag(self):
        nodes = {n.id: n for n in self.nodes}
        artifacts = {n.output.artifact_ref: n.id for n in self.nodes}
        if len(nodes) != len(self.nodes) or len(artifacts) != len(self.nodes):
            raise ValueError("duplicate node or output")
        if len(nodes) > self.budget.max_nodes:
            raise ValueError("task count budget exceeded")
        for name in ("model_tokens", "tool_calls", "model_turns"):
            if sum(getattr(n, name) for n in self.nodes) > getattr(self.budget, name):
                raise ValueError("plan resource budget exceeded")
        sources = {s.source_ref for s in self.binding.sources}
        for n in self.nodes:
            if len(set(n.depends_on)) != len(n.depends_on) or len(set(n.input_refs)) != len(n.input_refs):
                raise ValueError("duplicate dependency or input")
            if n.id in n.depends_on or not set(n.depends_on) <= nodes.keys():
                raise ValueError("invalid dependency")
            if not set(n.source_refs) <= sources or not {f.source_ref for f in n.required_fields} <= set(n.source_refs):
                raise ValueError("unbound node source")
            # Every input must be a declared dependency's output. No external row assets.
            if set(n.input_refs) != {nodes[d].output.artifact_ref for d in n.depends_on}:
                raise ValueError("input dependency mismatch")
            if n.operation in ("compare", "ratio") and len(n.depends_on) != 2:
                raise ValueError("binary operation requires two inputs")
            if n.operation == "query" and not n.source_refs:
                raise ValueError("query source required")
        pending = set(nodes)
        resolved = set()
        while pending:
            ready = {i for i in pending if set(nodes[i].depends_on) <= resolved}
            if not ready:
                raise ValueError("cyclic task dependencies")
            pending -= ready
            resolved |= ready
        return self


class ContextGrant(S1Contract):
    """SERVER ONLY: current authorization snapshot, never from proposal payloads.

    The caller must resolve catalog/context references under the actual owner.
    This S1 object does not implement production authentication or consent storage.
    """
    binding: Binding
    request_id: Ref
    request_hash: Digest
    purpose: Literal["query_planning", "explanation", "analysis_planning"]
    consent_ref: Ref
    consent_active: bool
    allowed_fields: tuple[FieldRef, ...]
    references: tuple[ContextReference, ...]
    candidate_refs: tuple[Ref, ...]
    evidence_refs: tuple[Ref, ...]
    budget: PlanBudget


class S1Denied(ValueError):
    """Fixed safe code only; no payload or credential in error text."""


def contract_hash(value: S1Contract) -> str:
    encoded = json.dumps(value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validate_bundle(intent: RequestIntent, context: ContextEnvelope, plan: TaskPlan, current: ContextGrant) -> None:
    # Reparse so model_construct/copy(update=...) cannot bypass strict validation.
    intent = RequestIntent.model_validate_json(intent.model_dump_json())
    context = ContextEnvelope.model_validate_json(context.model_dump_json())
    plan = TaskPlan.model_validate_json(plan.model_dump_json())
    current = ContextGrant.model_validate_json(current.model_dump_json())
    if context.binding != current.binding or plan.binding != current.binding or intent.task_id != current.binding.task_id:
        raise S1Denied("S1_BINDING_EXPIRED")
    if intent.request_id != current.request_id or intent.request_hash != current.request_hash:
        raise S1Denied("S1_REQUEST_STALE")
    if not current.consent_active or context.consent_ref != current.consent_ref or context.purpose != current.purpose:
        raise S1Denied("S1_CONSENT_DENIED")
    if {"query": "query_planning", "explain": "explanation", "analyze": "analysis_planning"}[intent.task_type] != context.purpose:
        raise S1Denied("S1_PURPOSE_MISMATCH")
    fields = set(current.allowed_fields)
    if not set(context.allowed_fields) <= fields or not set(context.references) <= set(current.references):
        raise S1Denied("S1_CONTEXT_SCOPE_DENIED")
    for slot in intent.slots:
        if slot.candidate_ref not in current.candidate_refs or slot.evidence_ref not in current.evidence_refs:
            raise S1Denied("S1_CATALOG_SCOPE_DENIED")
    for n in plan.nodes:
        if not set(n.required_fields) <= set(context.allowed_fields):
            raise S1Denied("S1_NODE_SCOPE_DENIED")
    if plan.intent_hash != contract_hash(intent) or plan.context_hash != contract_hash(context):
        raise S1Denied("S1_PLAN_STALE")
    for name in ("max_nodes", "model_tokens", "tool_calls", "model_turns"):
        if getattr(plan.budget, name) > getattr(current.budget, name):
            raise S1Denied("S1_BUDGET_DENIED")
    if context.token_budget > min(plan.budget.model_tokens, current.budget.model_tokens):
        raise S1Denied("S1_BUDGET_DENIED")


def model_context_payload(intent: RequestIntent, context: ContextEnvelope, plan: TaskPlan, current: ContextGrant) -> dict:
    """Allowlisted projection. No owner/source bindings, raw question or data rows.

    UTF-8 byte count is a deliberately conservative local capacity guard, NOT
    provider token usage or a charge guarantee. Future integration must reserve
    full prompt + tool loop budgets under the existing D053 ledger.
    """
    validate_bundle(intent, context, plan, current)
    payload = {
        "schema_version": "m04-s1.1",
        "purpose": context.purpose,
        "task_type": intent.task_type,
        "slots": [s.model_dump(mode="json") for s in intent.slots],
        "unresolved_slots": list(intent.unresolved_slots),
        "limit": intent.limit,
        "allowed_fields": [f.model_dump(mode="json") for f in context.allowed_fields],
        "references": [r.model_dump(mode="json") for r in context.references],
    }
    if len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > context.token_budget:
        raise S1Denied("S1_CONTEXT_CAPACITY_EXCEEDED")
    return payload


def intent_from_legacy(request: AgentRequest, binding: Binding) -> RequestIntent:
    """Server-side offline bridge; old API and execution paths remain unchanged.

    Empty legacy conversation IDs fail closed; do not synthesize cross-chat memory.
    No parsing, catalog match or successful query is asserted here.
    """
    request = AgentRequest.model_validate_json(request.model_dump_json())
    binding = Binding.model_validate_json(binding.model_dump_json())
    if (not request.conversation_id or request.conversation_id != binding.conversation_id
            or request.model_ref != binding.model_ref or request.semantic_version_id != binding.semantic_version
            or set(request.selected_source_refs) != {s.source_ref for s in binding.sources}):
        raise S1Denied("S1_LEGACY_BINDING_MISMATCH")
    return RequestIntent(
        task_id=binding.task_id, request_id=request.request_id,
        request_hash=hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest(),
        task_type="query", unresolved_slots=("semantic_resolution",), provenance="user_request",
    )
