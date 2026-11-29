"""S1 internal SDK service binding; never exposed as a client-supplied grant.

Builds references from authenticated task records and approved semantics, not
runner text or browser history. No result access, model calls or budget changes.
"""
from dataclasses import dataclass
import hashlib
import json

from .agent_v2_contracts import (
    Binding, SourceBinding, RequestIntent, ContextEnvelope, ContextGrant,
    ContextReference, FieldRef, PlanBudget, TaskPlan, TaskNode, OutputContract,
    S1Denied, contract_hash, model_context_payload,
)
from .auth import PublicError
from .model_routes import resolve_bound_model


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def opaque(kind, value):
    return kind + ":" + digest(value)


@dataclass(frozen=True)
class S1Bundle:
    intent: RequestIntent
    context: ContextEnvelope
    plan: TaskPlan


def current_grant(service, record, schema=None):
    service.auth(record.auth)
    if service._owner(record.auth) != record.owner:
        raise S1Denied("S1_OWNER_DENIED")
    if (record.terminal or record.invalidated or record.cancelled or record.cancel_event.is_set()
            or record.task.phase in ("SUCCEEDED", "FAILED", "UNKNOWN", "EXPIRED", "CANCELLED")):
        raise S1Denied("S1_CONTEXT_EXPIRED")
    if record.task.execution_generation != service.generation:
        raise S1Denied("S1_BINDING_EXPIRED")
    valid, _ = service._binding_valid(record)
    if not valid:
        raise S1Denied("S1_BINDING_EXPIRED")
    if record.body.accept_model_egress is not True or not record.s1_consent_active:
        raise S1Denied("S1_CONSENT_DENIED")
    if record.task.conversation_id != record.body.conversation_id:
        raise S1Denied("S1_BINDING_EXPIRED")
    provider = resolve_bound_model(service.app, record.task.model_ref)
    value = service.app.state.semantics.version(record.auth, record.task.semantic_version_id)
    source = service.app.state.sources.get(record.auth, value.contract.source_id)
    if source['id'] != record.source_id:
        raise S1Denied("S1_CONTEXT_SCOPE_DENIED")
    # D086: a question-first task carries no preselected sources; the bound
    # semantic still defines the only authorized source for this task.
    if record.body.selected_source_refs and record.source_id not in record.body.selected_source_refs:
        raise S1Denied("S1_CONTEXT_SCOPE_DENIED")
    if value.contract.model_dump(mode='json') != record.semantic.contract.model_dump(mode='json'):
        raise S1Denied("S1_BINDING_EXPIRED")
    actual = schema or value.schema_snapshot
    if (actual.rows_read is not False or actual.fingerprint != record.semantic_fingerprint
            or actual.source_id != record.source_id or actual.source_version != record.source_version):
        raise S1Denied("S1_BINDING_EXPIRED")
    # Answers never leave this function. Hashes and opaque consented references
    # invalidate prior bundles even when model/source versions remain unchanged.
    answers = sorted((cid, rid, digest(answer)) for cid, (rid, answer) in record.clarification_answers.items())
    request_hash = digest([record.body.model_dump(mode='json'), answers])
    version = digest([request_hash, service.generation])
    semantic_hash = digest(value.contract.model_dump(mode='json'))
    binding = Binding(
        owner=record.owner, conversation_id=record.body.conversation_id or 'task:' + record.task.id,
        task_id=record.task.id, execution_generation=service.generation,
        model_ref=record.task.model_ref, model_version=provider.configuration.version,
        semantic_version=value.id, semantic_revision=value.state_revision,
        semantic_hash=semantic_hash,
        # A development authorization fingerprint, not an enterprise policy version.
        authorization_version=digest([record.owner, source['id'], source['version'], source['enabled'],
                                      provider.configuration.version, semantic_hash, value.state_revision]),
        sources=(SourceBinding(source_ref=record.source_id, source_version=source['version'],
                               schema_hash=record.warehouse_schema_hash),),
    )
    names = set(value.contract.grain)
    if value.contract.time:
        names.add(value.contract.time.column)
    for metric in value.contract.metrics:
        names.update(x for x in (metric.column, metric.numerator, metric.denominator) if x)
    if not names <= {c.name for c in actual.columns}:
        raise S1Denied("S1_CONTEXT_SCOPE_DENIED")
    fields = tuple(FieldRef(source_ref=record.source_id, field_ref=opaque('field', name)) for name in sorted(names))
    references = (ContextReference(kind='semantic', ref=opaque('semantic', value.id), version=semantic_hash),)
    references += tuple(ContextReference(kind='clarification', ref=opaque('clarification', cid), version=digest([rid, h]))
                        for cid, rid, h in answers)
    return ContextGrant(
        binding=binding, request_id=record.body.request_id, request_hash=request_hash,
        purpose='query_planning', consent_ref='consent:' + version, consent_active=True,
        allowed_fields=fields, references=references,
        candidate_refs=tuple(opaque('metric', m.id) for m in value.contract.metrics),
        evidence_refs=(opaque('semantic', value.id),),
        budget=PlanBudget(max_nodes=1, model_tokens=200_000, tool_calls=20, model_turns=16),
    )


def assemble(service, record):
    grant = current_grant(service, record)
    intent = RequestIntent(task_id=record.task.id, request_id=grant.request_id,
                           request_hash=grant.request_hash, task_type='query',
                           unresolved_slots=('semantic_resolution',), provenance='user_request')
    context = ContextEnvelope(binding=grant.binding, purpose=grant.purpose, accept_model_egress=True,
                              consent_ref=grant.consent_ref, allowed_fields=grant.allowed_fields,
                              references=grant.references, token_budget=8192)
    # One nonexecuting context-contract node; no claim of parsed query/coverage/unit.
    node = TaskNode(id='context', operation='explain', source_refs=(record.source_id,),
                    required_fields=grant.allowed_fields, model_tokens=0, tool_calls=0, model_turns=0,
                    output=OutputContract(artifact_ref=opaque('contract', record.task.id),
                                          grain=('unresolved',), unit_ref='unresolved', coverage_ref='unresolved',
                                          schema_ref=record.warehouse_schema_hash))
    plan = TaskPlan(binding=grant.binding, intent_hash=contract_hash(intent), context_hash=contract_hash(context),
                    budget=grant.budget, nodes=(node,))
    bundle = S1Bundle(intent, context, plan)
    model_context_payload(intent, context, plan, grant)
    return bundle


def validate_current(service, record, bundle, schema=None):
    grant = current_grant(service, record, schema)
    return model_context_payload(bundle.intent, bundle.context, bundle.plan, grant)
