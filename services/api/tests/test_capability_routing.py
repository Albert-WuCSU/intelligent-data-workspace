"""Industry-neutral S3 gold scenarios. No rows, providers, or private catalog names."""
import pytest
from pydantic import ValidationError
from data_workspace.capability_routing import (
    CapabilityManifest,RouteContext,CapabilityDirectory,RouteDenied,FailureFacts,
    classify_failure,applicability,query_manifests,
)


def context(**updates):
    return RouteContext(owner='synthetic-owner',task_id='synthetic-task',binding_hash='a'*64,
        authorization_version='synthetic-auth-v1',request_hash='a'*64,source_kind='local_snapshot',dialect='duckdb',
        task_type='query',permission_active=True,metric_available=True,l1_match=True,canonical_contract=True,l2_applicable=True,
        available_tools=('propose_metric_query','load_topic_sql_template','propose_topic_query','propose_sql_query','request_confirmation','execute_approved_query'),
        loaded_skill_id='governed:data-query',loaded_skill_version='1.0.7',loaded_skill_hash='a'*64,remaining_tool_calls=20).model_copy(update=updates)


def directory():return CapabilityDirectory(query_manifests('a'*64,'1.0.7'))


def test_manifest_descriptions_only_no_skill_body_or_authority():
    result=directory().descriptions(context())
    assert len(result)==4 and result[0]['applicability']['applicable']
    assert result[1]['applicability']['reason']=='L1_PRIORITY'
    assert result[3]['applicability']['reason']=='NOT_IMPLEMENTED'
    assert all(set(row)=={'id','version','layer','description','applicability'} for row in result)


@pytest.mark.parametrize('updates,code',[
    ({'permission_active':False},'PERMISSION_DENIED'),({'execution_unknown':True},'UNKNOWN_RECEIPT_ONLY'),
    ({'qa_failed':True},'QA_REMEDIATION_ONLY'),({'submitted':True},'ALREADY_SUBMITTED'),
    ({'task_type':'explain'},'TASK_NOT_SUPPORTED'),({'source_kind':'approved_document'},'SOURCE_NOT_SUPPORTED'),
    ({'dialect':'none'},'DIALECT_NOT_SUPPORTED'),({'metric_available':False},'METRIC_REQUIRED'),
    ({'l1_match':False},'L1_MATCH_REQUIRED'),({'available_tools':()},'TOOLS_NOT_AUTHORIZED'),
    ({'loaded_skill_version':'v2'},'SKILL_NOT_LOADED'),({'loaded_skill_hash':'b'*64},'SKILL_NOT_LOADED'),
    ({'remaining_tool_calls':2},'BUDGET_INSUFFICIENT'),
])
def test_applicability_reasons_and_selection_denial(updates,code):
    d=directory();c=context(**updates)
    assert applicability(d.manifests['published_metric'],c).reason==code
    with pytest.raises(RouteDenied,match=code):d.select('published_metric',c)


def test_explicit_route_priority_and_no_unavailable_rag():
    d=directory()
    assert d.select('published_metric',context()).reason=='applicable_published_metric'
    with pytest.raises(RouteDenied,match='L1_PRIORITY'):d.select('canonical_topic',context())
    c=context(l1_match=False)
    assert d.select('canonical_topic',c).layer=='L2'
    with pytest.raises(RouteDenied,match='L2_PRIORITY'):d.select('canonical_sql',c)
    c=context(l1_match=False,l2_applicable=False)
    assert d.select('canonical_sql',c).layer=='L3'
    with pytest.raises(RouteDenied,match='CANONICAL_CONTRACT_REQUIRED'):d.select('canonical_sql',context(l1_match=False,l2_applicable=False,canonical_contract=False))
    with pytest.raises(RouteDenied,match='NOT_IMPLEMENTED'):d.select('knowledge_consultation',context(task_type='explain'))


@pytest.mark.parametrize('field,value',[
    ('owner','other'),('task_id','other'),('binding_hash','b'*64),('authorization_version','v2'),
    ('request_hash','b'*64),('loaded_skill_version','v2'),('remaining_tool_calls',19),('permission_active',False),
])
def test_token_bound_to_current_context_not_signed_by_proposal(field,value):
    d=directory();c=context();r=d.select('published_metric',c)
    assert d.validate(r.token,c)==r
    with pytest.raises(RouteDenied,match='ROUTE_CONTEXT_EXPIRED'):d.validate(r.token,c.model_copy(update={field:value}))
    with pytest.raises(RouteDenied,match='ROUTE_UNKNOWN'):d.validate('route:invented',c)


def test_manifest_change_invalidates_and_receipt_capacity_bounded():
    d=directory();c=context();r=d.select('published_metric',c)
    d.manifests['published_metric']=d.manifests['published_metric'].model_copy(update={'version':'v2'})
    with pytest.raises(RouteDenied,match='CAPABILITY_VERSION_EXPIRED'):d.validate(r.token,c)
    d=directory()
    for _ in range(60):d.select('published_metric',c)
    with pytest.raises(RouteDenied,match='ROUTE_CAPACITY'):d.select('published_metric',c)
    m=d.manifests['published_metric']
    with pytest.raises(ValueError):CapabilityDirectory([m,m])
    with pytest.raises(ValueError):CapabilityDirectory([m]*9)


@pytest.mark.parametrize('state',['experimental','unreviewed'])
def test_unreviewed_skill_capability_not_executable(state):
    m=directory().manifests['published_metric'].model_copy(update={'approval':state})
    assert applicability(m,context()).reason=='NOT_REVIEWED'


@pytest.mark.parametrize('kind,action',[
    ('no_match','reselect_applicable'),('unsupported','reselect_applicable'),('permission_denied','stop_request_access'),
    ('execution_unknown','read_existing_receipt_only'),('qa_failed','preserve_qa_evidence'),
    ('cancelled','stop_cancelled'),('read_transport','stop_read_error')])
def test_failure_gold_actions_never_success_or_resubmission(kind,action):
    outcome=classify_failure(FailureFacts(kind=kind))
    assert outcome.action==action and not outcome.may_publish_success and not outcome.may_resubmit


@pytest.mark.parametrize('updates',[
    {'read_only':False},{'definitely_not_submitted':False},{'remaining_retries':0},
    {'remaining_tool_calls':0},{'permission_active':False},
])
def test_read_retry_requires_all_current_evidence(updates):
    f=FailureFacts(kind='read_transport',read_only=True,definitely_not_submitted=True,remaining_retries=1,remaining_tool_calls=1)
    assert classify_failure(f).may_retry_read
    assert not classify_failure(f.model_copy(update=updates)).may_retry_read


def test_submission_unknown_and_permissions_never_rerouted():
    for kind in ('no_match','unsupported','read_transport'):
        assert classify_failure(FailureFacts(kind=kind,submitted=True)).action=='read_existing_receipt_only'
    assert classify_failure(FailureFacts(kind='execution_unknown',permission_active=False)).action=='stop_request_access'
    with pytest.raises(ValidationError):FailureFacts(kind='read_transport',submitted=True,definitely_not_submitted=True)
    with pytest.raises(ValidationError):FailureFacts(kind='read_transport',remaining_retries=2)


@pytest.mark.parametrize('key',['sql','rows','api_key','path','history','grant'])
def test_unknown_inline_or_authority_fields_rejected(key):
    data=context().model_dump(mode='json');data[key]='synthetic'
    with pytest.raises(ValidationError):RouteContext.model_validate_json(__import__('json').dumps(data))


def test_model_copy_does_not_bypass_strict_context_validation():
    with pytest.raises(ValidationError):directory().select('published_metric',context(permission_active=1))


@pytest.mark.parametrize('code,action',[
    ('SDK_SOURCE_DENIED','stop_request_access'),('SDK_ALREADY_SUBMITTED','read_existing_receipt_only'),
    ('SDK_QUERY_FAILED','read_existing_receipt_only'),('SDK_QUALITY_FAILED','preserve_qa_evidence'),
    ('SDK_METRIC_NOT_MATCHED','reselect_applicable'),('SDK_TOOL_FAILED','stop_read_error')])
def test_actual_safe_tool_errors_have_conservative_machine_recovery(code,action):
    import asyncio,json
    from data_workspace.sdk_agent_backend import _safe
    from data_workspace.auth import PublicError
    async def denied(args):raise PublicError(409,code,'fixed synthetic message')
    result=asyncio.run(_safe(denied)({}))
    data=json.loads(result['content'][0]['text'])
    assert result['is_error'] and data['recovery']['action']==action
    assert not data['recovery']['may_resubmit'] and not data['recovery']['may_publish_success']


def test_unexpected_exception_does_not_disclose_secret_or_assume_no_submission():
    import asyncio,json
    from data_workspace.sdk_agent_backend import _safe
    async def fault(args):raise RuntimeError('SYNTHETIC_PRIVATE_SENTINEL')
    result=asyncio.run(_safe(fault)({}));data=json.loads(result['content'][0]['text'])
    assert data['error']=='SDK_TOOL_FAILED' and not data['recovery']['may_retry_read']
    assert 'SYNTHETIC_PRIVATE_SENTINEL' not in json.dumps(result)


def test_qa_failure_after_known_execution_preserves_evidence_not_reroutes():
    r=classify_failure(FailureFacts(kind='qa_failed',submitted=True))
    assert r.action=='preserve_qa_evidence' and not r.may_resubmit


def test_duplicate_contracts_and_inconsistent_budget_are_rejected():
    m=directory().manifests['published_metric']
    with pytest.raises(ValidationError):CapabilityManifest.model_validate_json(m.model_copy(update={'required_tools':('execute_approved_query',)*2}).model_dump_json())
    with pytest.raises(ValidationError):CapabilityManifest.model_validate_json(m.model_copy(update={'max_tool_calls':1}).model_dump_json())
    with pytest.raises(ValidationError):directory().select('published_metric',context(available_tools=('execute_approved_query',)*2))
