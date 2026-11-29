"""S3 applicability contracts, scoped route receipts and failure policy.

No executor, network, retries, model or permissions are created by this module.
Only a trusted caller supplies current authorization, loaded skills and budget.
"""
import hashlib
import json
import secrets
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .agent_v2_contracts import S1Contract, Ref, Digest

Layer=Literal['L1','L2','L3','L4']
Task=Literal['query','explain']


class CapabilityManifest(S1Contract):
    id: Ref
    version: Ref
    layer: Layer
    description: Annotated[str,Field(min_length=1,max_length=300)]
    tasks: Annotated[tuple[Task,...],Field(min_length=1,max_length=2)]
    source_kind: Literal['local_snapshot','approved_document']
    dialect: Literal['duckdb','none']
    skill_id: Ref
    skill_version: Ref
    skill_hash: Digest
    required_tools: Annotated[tuple[Ref,...],Field(min_length=1,max_length=12)]
    max_tool_calls: Annotated[int,Field(ge=1,le=20)]
    requires_metric: bool = False
    requires_no_l1_match: bool = False
    requires_no_l2: bool = False
    implemented: bool
    approval: Literal['reviewed','experimental','unreviewed']

    @model_validator(mode='after')
    def distinct(self):
        if len(set(self.tasks))!=len(self.tasks) or len(set(self.required_tools))!=len(self.required_tools):
            raise ValueError('duplicate capability contract')
        if self.max_tool_calls<len(self.required_tools):raise ValueError('inconsistent capability budget')
        return self


class RouteContext(S1Contract):
    owner: Ref
    task_id: Ref
    binding_hash: Digest
    authorization_version: Ref
    request_hash: Digest
    source_kind: Literal['local_snapshot','approved_document']
    dialect: Literal['duckdb','none']
    task_type: Task
    permission_active: bool
    metric_available: bool
    l1_match: bool
    canonical_contract: bool
    l2_applicable: bool
    available_tools: Annotated[tuple[Ref,...],Field(max_length=20)]
    loaded_skill_id: Ref | None = None
    loaded_skill_version: Ref | None = None
    loaded_skill_hash: Digest | None = None
    remaining_tool_calls: Annotated[int,Field(ge=0,le=20)]
    submitted: bool = False
    execution_unknown: bool = False
    qa_failed: bool = False
    @model_validator(mode='after')
    def distinct_tools(self):
        if len(set(self.available_tools))!=len(self.available_tools):raise ValueError('duplicate authorized tool')
        return self


class Applicability(S1Contract):
    capability_id: Ref
    version: Ref
    applicable: bool
    reason: Literal['APPLICABLE','PERMISSION_DENIED','UNKNOWN_RECEIPT_ONLY','QA_REMEDIATION_ONLY',
                    'ALREADY_SUBMITTED','NOT_IMPLEMENTED','NOT_REVIEWED','TASK_NOT_SUPPORTED',
                    'SOURCE_NOT_SUPPORTED','DIALECT_NOT_SUPPORTED','METRIC_REQUIRED',
                    'L1_MATCH_REQUIRED','L1_PRIORITY','L2_PRIORITY','CANONICAL_CONTRACT_REQUIRED',
                    'TOOLS_NOT_AUTHORIZED','SKILL_NOT_LOADED','BUDGET_INSUFFICIENT']


def fingerprint(value):
    data=value.model_dump(mode='json') if hasattr(value,'model_dump') else value
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


def applicability(manifest, context):
    m=CapabilityManifest.model_validate_json(manifest.model_dump_json())
    c=RouteContext.model_validate_json(context.model_dump_json())
    reason='APPLICABLE'
    if not c.permission_active:reason='PERMISSION_DENIED'
    elif c.execution_unknown:reason='UNKNOWN_RECEIPT_ONLY'
    elif c.qa_failed:reason='QA_REMEDIATION_ONLY'
    elif c.submitted:reason='ALREADY_SUBMITTED'
    elif not m.implemented:reason='NOT_IMPLEMENTED'
    elif m.approval!='reviewed':reason='NOT_REVIEWED'
    elif c.task_type not in m.tasks:reason='TASK_NOT_SUPPORTED'
    elif m.source_kind!=c.source_kind:reason='SOURCE_NOT_SUPPORTED'
    elif m.dialect!=c.dialect:reason='DIALECT_NOT_SUPPORTED'
    elif m.requires_metric and not c.metric_available:reason='METRIC_REQUIRED'
    elif m.layer=='L1' and not c.l1_match:reason='L1_MATCH_REQUIRED'
    elif m.requires_no_l1_match and c.l1_match:reason='L1_PRIORITY'
    elif m.requires_no_l2 and c.l2_applicable:reason='L2_PRIORITY'
    elif m.layer in ('L2','L3') and not c.canonical_contract:reason='CANONICAL_CONTRACT_REQUIRED'
    elif not set(m.required_tools)<=set(c.available_tools):reason='TOOLS_NOT_AUTHORIZED'
    elif (m.skill_id,m.skill_version,m.skill_hash)!=(c.loaded_skill_id,c.loaded_skill_version,c.loaded_skill_hash):reason='SKILL_NOT_LOADED'
    elif c.remaining_tool_calls<m.max_tool_calls:reason='BUDGET_INSUFFICIENT'
    return Applicability(capability_id=m.id,version=m.version,applicable=reason=='APPLICABLE',reason=reason)


class RouteDecision(S1Contract):
    token: Ref
    capability_id: Ref
    capability_version: Ref
    layer: Layer
    reason: Literal['applicable_published_metric','applicable_canonical_template','applicable_governed_sql','explicit_knowledge_task']
    manifest_hash: Digest
    context_hash: Digest
    rejected_layers: tuple[Layer,...]
    # Rejected layers are explanations only, never fallback authorization.


class RouteDenied(ValueError):pass


class CapabilityDirectory:
    """Bounded backend-only registry; tokens are opaque server receipts, not hashes a model can sign."""
    def __init__(self, manifests):
        self.manifests={};self.receipts={}
        if len(manifests)>8:raise ValueError('capability directory limit')
        for manifest in manifests:
            m=CapabilityManifest.model_validate_json(manifest.model_dump_json())
            if m.id in self.manifests:raise ValueError('duplicate capability')
            self.manifests[m.id]=m

    def descriptions(self,context):
        # Does not return Skill bodies; no arbitrary filesystem paths are loaded.
        return tuple(dict(id=m.id,version=m.version,layer=m.layer,description=m.description,
                          applicability=applicability(m,context).model_dump(mode='json')) for m in self.manifests.values())

    def select(self, capability_id, context):
        m=self.manifests.get(capability_id)
        if m is None:raise RouteDenied('CAPABILITY_NOT_IN_DIRECTORY')
        result=applicability(m,context)
        if not result.applicable:raise RouteDenied(result.reason)
        if len(self.receipts)>=60:raise RouteDenied('ROUTE_CAPACITY')
        rejected=tuple(dict.fromkeys(x.layer for x in self.manifests.values() if not applicability(x,context).applicable))
        reasons={'L1':'applicable_published_metric','L2':'applicable_canonical_template','L3':'applicable_governed_sql','L4':'explicit_knowledge_task'}
        decision=RouteDecision(token='route:'+secrets.token_hex(24),capability_id=m.id,capability_version=m.version,
            layer=m.layer,reason=reasons[m.layer],manifest_hash=fingerprint(m),context_hash=fingerprint(context),rejected_layers=rejected)
        self.receipts[decision.token]=decision
        return decision

    def validate(self,token,context):
        decision=self.receipts.get(token)
        if decision is None:raise RouteDenied('ROUTE_UNKNOWN')
        m=self.manifests.get(decision.capability_id)
        if m is None or fingerprint(m)!=decision.manifest_hash:raise RouteDenied('CAPABILITY_VERSION_EXPIRED')
        if fingerprint(context)!=decision.context_hash:raise RouteDenied('ROUTE_CONTEXT_EXPIRED')
        outcome=applicability(m,context)
        if not outcome.applicable:raise RouteDenied(outcome.reason)
        return decision


class FailureFacts(S1Contract):
    kind: Literal['no_match','unsupported','permission_denied','read_transport','execution_unknown','qa_failed','cancelled']
    read_only: bool = False
    definitely_not_submitted: bool = False
    submitted: bool = False
    remaining_retries: Annotated[int,Field(ge=0,le=1)] = 0
    remaining_tool_calls: Annotated[int,Field(ge=0,le=20)] = 0
    permission_active: bool = True
    @model_validator(mode='after')
    def consistent(self):
        if self.submitted and self.definitely_not_submitted:raise ValueError('conflicting submission evidence')
        return self


class FailureDisposition(S1Contract):
    action: Literal['reselect_applicable','stop_request_access','retry_read_once','stop_read_error',
                    'read_existing_receipt_only','preserve_qa_evidence','stop_cancelled']
    may_retry_read: bool = False
    may_resubmit: Literal[False] = False
    may_publish_success: Literal[False] = False


def classify_failure(facts):
    f=FailureFacts.model_validate_json(facts.model_dump_json())
    if f.kind=='permission_denied' or not f.permission_active:action='stop_request_access'
    elif f.kind=='execution_unknown':action='read_existing_receipt_only'
    elif f.kind=='qa_failed':action='preserve_qa_evidence'
    elif f.submitted:action='read_existing_receipt_only'
    elif f.kind=='cancelled':action='stop_cancelled'
    elif f.kind in ('no_match','unsupported'):action='reselect_applicable'
    elif f.read_only and f.definitely_not_submitted and f.remaining_retries==1 and f.remaining_tool_calls>0:action='retry_read_once'
    else:action='stop_read_error'
    return FailureDisposition(action=action,may_retry_read=action=='retry_read_once')


def query_manifests(skill_hash,skill_version):
    """Current single-table capabilities only; L4 stays unimplemented, not a fake RAG service."""
    common=dict(version='s3.1',tasks=('query',),source_kind='local_snapshot',dialect='duckdb',
                skill_id='governed:data-query',skill_version=skill_version,skill_hash=skill_hash,
                max_tool_calls=3,requires_metric=True,approval='reviewed')
    return (
        CapabilityManifest(id='published_metric',layer='L1',description='当前批准且匹配的单表标准指标',
            required_tools=('propose_metric_query','request_confirmation','execute_approved_query'),implemented=True,**common),
        CapabilityManifest(id='canonical_topic',layer='L2',description='无L1匹配时的批准口径派生单表模板',
            required_tools=('load_topic_sql_template','propose_topic_query','request_confirmation','execute_approved_query'),
            requires_no_l1_match=True,implemented=True,**{**common,'max_tool_calls':4}),
        CapabilityManifest(id='canonical_sql',layer='L3',description='无前层适用合同的受限单表结构SQL；非自由SQL',
            required_tools=('propose_sql_query','request_confirmation','execute_approved_query'),requires_no_l1_match=True,requires_no_l2=True,implemented=True,**common),
        CapabilityManifest(id='knowledge_consultation',version='s3.1',layer='L4',description='批准知识咨询；实际检索尚未接入',tasks=('explain',),
            source_kind='approved_document',dialect='none',skill_id='governed:data-query',skill_version=skill_version,skill_hash=skill_hash,
            required_tools=('search_authorized_knowledge',),max_tool_calls=1,implemented=False,approval='unreviewed'),
    )


# Only exact known error codes are classified; unknown details never become authority.
def disposition_for_error(code):
    if code in {'SDK_SOURCE_DENIED','SDK_METRIC_DENIED','SDK_SKILL_DENIED','SDK_ROUTE_DENIED','SDK_SLOT_DENIED','SDK_CAPABILITY_DENIED','SDK_CAPABILITY_EXPIRED','SDK_CAPABILITY_ROUTE_REQUIRED','SDK_CAPABILITY_TOOL_DENIED','SDK_SKILL_CATALOG_REQUIRED','SDK_SKILL_CATALOG_DENIED'}:
        kind='permission_denied'
    elif code in {'SDK_ALREADY_SUBMITTED','SDK_QUERY_FAILED','AGENT_RESULT_UNKNOWN'}:
        kind='execution_unknown'
    elif code in {'SDK_QUALITY_FAILED','SDK_QUERY_RECEIPT_REQUIRED','SDK_QUALITY_RECEIPT_REQUIRED'}:
        kind='qa_failed'
    elif code in {'SDK_METRIC_NOT_MATCHED','SDK_SQL_UNSUPPORTED','SDK_TIME_UNSUPPORTED'}:
        kind='unsupported'
    elif code in {'SDK_CANCELLED','AGENT_CANCELLED'}:
        kind='cancelled'
    else:kind='read_transport'
    # Generic tool exceptions have no trustworthy non-submission evidence.
    # No retry is approved here, even when a transport error might be recoverable.
    return classify_failure(FailureFacts(kind=kind)).model_dump(mode='json')
