"""S4 session coordinator uses real MCP aggregate+QA records on independent data."""
import asyncio
from datetime import date
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from data_workspace.auth import PublicError
from data_workspace.merge_tasks import MergeRequest,MergeConfirm
from data_workspace.sdk_agent_backend import WebGovernedBackend,SdkBudget
from data_workspace.warehouse.aggregate_contract import AggregateTime,AggregateRequest
from test_agent import AUTH,H,BASE
from test_sdk_s2_coordinator import setup_time
from test_sdk_s1_context import start


async def completed(sdk,body,start_date,end_date):
    body=body.model_copy(update={'request_id':str(uuid4())})
    r=await start(sdk,body)
    # Genuine governed backend executes MCP and automatically QA/publication;
    # only its confirmation callback is explicit synthetic user action.
    from test_sdk_agent import SyntheticGovernedBackend
    backend=WebGovernedBackend(r.database,table='t0',metrics=r.semantic.contract.metrics,grain=r.semantic.contract.grain,
        time_meaning=r.semantic.contract.time.model_dump(),warehouse_schema_hash=r.warehouse_schema_hash,skill_sha256='a'*64,
        budget=SdkBudget(),confirmation_path=r.runtime_root/'synthetic-confirm.json',binding_hash=r.binding_hash,
        idempotency_key=r.body.request_id,confirmation_timeout_seconds=1,state_writer=None)
    backend.record_skill('governed:data-query','a'*64)
    route=backend.search_semantics('total amount')
    plan=backend.propose_metric_query(route['route_receipt'],'total',[],time_range={'start':start_date,'end_exclusive':end_date})
    backend.confirmation_mode='fixture'
    async def explicit_user(name,id):backend.approve_confirmation(id)
    backend.event_handler=explicit_user
    confirmation=await backend.request_confirmation(plan['plan_hash'])
    await backend.execute_approved_query(plan['plan_hash'],confirmation['confirmation_id'],r.body.request_id)
    publication=backend.publication
    r.task.plan=backend.plan;r.task.plan_hash=backend.plan_hash;r.task.result=backend.result
    r.task.execution_receipt={'publication_id':publication['publication_id'],'query_receipt':backend.query_receipt,'quality_receipt':backend.quality_receipt}
    r.task.phase='SUCCEEDED';r.task.sql_executed=True;r.terminal=True
    return r


async def pair(tmp_path):
    app,sdk,body=await asyncio.to_thread(setup_time,tmp_path)
    a=await completed(sdk,body,'2026-10-01','2026-10-11')
    b=await completed(sdk,body,'2026-10-11','2026-10-21')
    request=MergeRequest(request_id=str(uuid4()),conversation_id=body.conversation_id,task_ids=(a.task.id,b.task.id),operation='sum_disjoint')
    return app,sdk,a,b,request


def test_real_mcp_assets_taskplan_confirmation_and_merge_receipt(tmp_path):
    async def case():
        app,sdk,a,b,body=await pair(tmp_path);before=app.state.model_provider.budget.summary().model_dump_json()
        task=sdk.merges.propose(AUTH,body)
        assert task.phase=='AWAITING_CONFIRMATION' and task.rows==() and not task.model_called and not task.sql_executed
        plan=sdk.merges.plans[task.id];assert len(plan.nodes)==3 and not plan.execution_enabled
        result=await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))
        assert result.phase=='SUCCEEDED' and result.rows==(((),'11325'),) and result.quality=='PASS'
        assert result.receipt['model_generated_numbers'] is False and result.receipt['status']=='PUBLISHED'
        assert result.receipt['result_hash'] and len(result.receipt['input_fingerprints'])==2
        assert sdk.merges.propose(AUTH,body)==result
        assert await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))==result
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('tamper',['source','model','consent','result','receipts','owner','conversation','metric','time'])
def test_existing_or_changed_task_cannot_self_authorize_asset(tmp_path,tamper):
    async def case():
        app,sdk,a,b,body=await pair(tmp_path)
        if tamper=='source':
            with app.state.sources.db() as db:db.execute('UPDATE profiles SET enabled=0 WHERE id=?',[a.source_id])
        elif tamper=='model':app.state.model_enabled=False
        elif tamper=='consent':a.s1_consent_active=False
        elif tamper=='result':a.task.result.truncated=True
        elif tamper=='receipts':a.task.execution_receipt['quality_receipt']['status']='FAIL'
        elif tamper=='owner':a.owner='other-owner'
        elif tamper=='conversation':a.body.conversation_id=str(uuid4())
        elif tamper=='metric':a.task.plan.metric.unit='other'
        else:a.task.plan.time_filter=None
        with pytest.raises(PublicError):sdk.merges.propose(AUTH,body)
        await sdk.close()
    asyncio.run(case())


def test_revocation_after_merge_success_expires_read_data(tmp_path):
    async def case():
        app,sdk,a,b,body=await pair(tmp_path);task=sdk.merges.propose(AUTH,body)
        result=await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))
        assert result.rows
        a.s1_consent_active=False
        expired=sdk.merges.read(AUTH,task.id)
        assert expired.phase=='EXPIRED' and expired.rows==() and expired.receipt is None
        await sdk.close()
    asyncio.run(case())


def test_cancel_during_awaited_metadata_cannot_publish(tmp_path):
    async def case():
        import data_workspace.semantic_metadata as metadata
        app,sdk,a,b,body=await pair(tmp_path);task=sdk.merges.propose(AUTH,body)
        original=metadata.read_schema
        async def cancelled(*args,**kwargs):
            sdk.merges.cancel(AUTH,task.id)
            return await original(*args,**kwargs)
        metadata.read_schema=cancelled
        try:
            with pytest.raises(PublicError):await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))
            assert sdk.merges.read(AUTH,task.id).phase=='CANCELLED'
        finally:metadata.read_schema=original;await sdk.close()
    asyncio.run(case())


def test_duplicate_request_conflict_old_generation_and_implicit_confirm_rejected(tmp_path):
    async def case():
        _,sdk,a,b,body=await pair(tmp_path);task=sdk.merges.propose(AUTH,body)
        with pytest.raises(PublicError):sdk.merges.propose(AUTH,body.model_copy(update={'operation':'difference'}))
        with pytest.raises(PublicError):await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation='old',confirm_merge=True))
        for v in (1,'true',False):
            with pytest.raises(ValueError):MergeConfirm.model_validate_json(__import__('json').dumps({'plan_hash':task.plan_hash,'generation':task.generation,'confirm_merge':v}))
        with pytest.raises(ValueError):MergeRequest.model_validate_json(__import__('json').dumps({**body.model_dump(mode='json'),'rows':[[999]]}))
        await sdk.close()
    asyncio.run(case())


def test_changed_asset_after_registration_cannot_be_reused(tmp_path):
    async def case():
        _,sdk,a,b,body=await pair(tmp_path);task=sdk.merges.propose(AUTH,body)
        a.task.result.rows[0][0]=999
        expired=sdk.merges.read(AUTH,task.id)
        assert expired.phase=='EXPIRED'
        with pytest.raises(PublicError):await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))
        await sdk.close()
    asyncio.run(case())


def test_merge_http_routes_no_client_asset_or_secret(tmp_path):
    app,sdk,body=setup_time(tmp_path)
    a,b=asyncio.run(_http_records(sdk,body))
    with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
        payload={'request_id':str(uuid4()),'conversation_id':body.conversation_id,'task_ids':[a.task.id,b.task.id],'operation':'sum_disjoint'}
        response=client.post('/api/v1/agent/merges',json=payload,headers=H)
        assert response.status_code==200,response.text;task=response.json()
        assert not task['model_called'] and not task['sql_executed'] and task['rows']==[]
        assert client.post('/api/v1/agent/merges',json={**payload,'assets':[[999]]},headers=H).status_code==422
        confirmed=client.post(f"/api/v1/agent/merges/{task['id']}/confirm",json={'plan_hash':task['plan_hash'],'generation':task['generation'],'confirm_merge':True},headers=H)
        assert confirmed.status_code==200,confirmed.text
        assert confirmed.json()['rows']==[[[], '11325']]
        assert 'owner' not in confirmed.json() and 'database_path' not in confirmed.text

async def _http_records(sdk,body):
    return await completed(sdk,body,'2026-10-01','2026-10-11'),await completed(sdk,body,'2026-10-11','2026-10-21')


def test_mutated_dependency_plan_cannot_publish(tmp_path):
    async def case():
        _,sdk,a,b,body=await pair(tmp_path);task=sdk.merges.propose(AUTH,body)
        plan=sdk.merges.plans[task.id]
        sdk.merges.plans[task.id]=plan.model_copy(update={'execution_enabled':True})
        assert sdk.merges.read(AUTH,task.id).phase=='EXPIRED'
        with pytest.raises(PublicError):await sdk.merges.confirm(AUTH,task.id,MergeConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_merge=True))
        await sdk.close()
    asyncio.run(case())


def test_unknown_task_and_different_conversation_not_readable(tmp_path):
    async def case():
        _,sdk,a,b,body=await pair(tmp_path)
        with pytest.raises(PublicError):sdk.merges.propose(AUTH,body.model_copy(update={'conversation_id':str(uuid4())}))
        with pytest.raises(PublicError):sdk.merges.read(AUTH,str(uuid4()))
        with pytest.raises(PublicError):sdk.merges.propose(AUTH,body.model_copy(update={'task_ids':(a.task.id,a.task.id)}))
        await sdk.close()
    asyncio.run(case())
