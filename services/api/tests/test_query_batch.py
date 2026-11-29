"""Actual authorized NEW-query MCP coordinator; proposals contain no rows or SQL.
Tests use a disabled parent model runner and a trusted synthetic budget snapshot,
not the unfinished SDK model-tool/budget IPC adapter.
"""
import asyncio,json
from datetime import date
from uuid import uuid4
import pytest
from data_workspace.query_batch import BatchProposal,QueryChild,BatchConfirm
from data_workspace.sdk_slot_bridge import StructuredSlots
from data_workspace.semantic_resolution import TemporalIntent
from data_workspace.auth import PublicError
from data_workspace.sdk_s1_context import current_grant
from test_agent import AUTH
from test_sdk_s1_context import start
from test_sdk_s2_coordinator import setup_time,authority


async def setup(tmp_path):
    app,sdk,body=await asyncio.to_thread(setup_time,tmp_path);record=await start(sdk,body)
    sdk.s2.set_temporal_authority(AUTH,record.task.id,authority(sdk,record))
    return app,sdk,record


def proposal(sdk,record):
    g=current_grant(sdk,record)
    queries=tuple(QueryChild(id=id,slots=StructuredSlots(metric_candidates=('total',),
        temporal=TemporalIntent(kind='explicit_range',start=a,end_exclusive=b))) for id,a,b in [
        ('q1',date(2026,10,1),date(2026,10,11)),('q2',date(2026,10,11),date(2026,10,21))])
    return BatchProposal(request_id=str(uuid4()),context_hash=g.request_hash,queries=queries,merge_inputs=('q1','q2'),operation='sum_disjoint')


def propose(sdk,r,p=None,**budget):
    return sdk.query_batches.propose(AUTH,r.task.id,p or proposal(sdk,r),remaining_tool_calls=budget.get('tools',20),remaining_metadata_calls=budget.get('metadata',6),remaining_wall_seconds=budget.get('seconds',60))


def confirm(task):return BatchConfirm(plan_hash=task.plan_hash,generation=task.generation,confirm_queries=True)


def test_actual_two_new_queries_explicit_confirmation_merge_qa_and_no_model_or_extra_fees(tmp_path):
    async def case():
        app,sdk,r=await setup(tmp_path);before=app.state.model_provider.budget.summary().model_dump_json()
        p=proposal(sdk,r);task=propose(sdk,r,p)
        assert task.phase=='AWAITING_CONFIRMATION' and task.rows==() and task.submitted_children==()
        record=sdk.query_batches.records[task.id];assert len(record.plan.nodes)==3 and not record.plan.execution_enabled
        assert sdk.query_batches.propose(AUTH,r.task.id,p,remaining_tool_calls=20,remaining_metadata_calls=6,remaining_wall_seconds=60)==task
        done=await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert done.phase=='SUCCEEDED',done.model_dump_json()
        assert done.rows==(((),'11325'),) and done.quality=='PASS'
        assert done.receipt['status']=='PUBLISHED' and done.receipt['extra_budget_reservations']==0
        assert done.receipt['new_model_calls']==0 and done.receipt['tool_calls']==7
        assert len(done.receipt['input_receipts'])==2 and set(done.submitted_children)=={'q1','q2'}
        assert await sdk.query_batches.confirm(AUTH,task.id,confirm(task))==done
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('tools,seconds',[(6,60),(20,0),(True,60),(20,601)])
def test_trusted_remaining_budget_required_before_submission(tmp_path,tools,seconds):
    async def case():
        _,sdk,r=await setup(tmp_path)
        with pytest.raises(PublicError):propose(sdk,r,tools=tools,seconds=seconds)
        assert not sdk.query_batches.records and not r.submitted
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('tamper',['metric','dimension','time','context','missing_authority','override'])
def test_canonical_scope_and_fixed_calendar_cannot_be_forged(tmp_path,tamper):
    async def case():
        _,sdk,r=await setup(tmp_path);p=proposal(sdk,r)
        q=p.queries[0]
        if tamper=='metric':q=q.model_copy(update={'slots':q.slots.model_copy(update={'metric_candidates':('invented',)})})
        elif tamper=='dimension':q=q.model_copy(update={'slots':q.slots.model_copy(update={'dimensions':('amount',)})})
        elif tamper=='time':q=q.model_copy(update={'slots':q.slots.model_copy(update={'temporal':None})})
        elif tamper=='context':p=p.model_copy(update={'context_hash':'b'*64})
        elif tamper=='missing_authority':sdk.s2.authorities.clear()
        else:q=q.model_copy(update={'slots':q.slots.model_copy(update={'temporal':q.slots.temporal.model_copy(update={'timezone':'Asia/Shanghai'})})})
        p=p.model_copy(update={'queries':(q,p.queries[1])})
        with pytest.raises(PublicError):propose(sdk,r,p)
        assert not sdk.query_batches.records
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('bad', ['cycle','unknown_input','duplicate_query','extra_permission','four_queries'])
def test_dag_proposal_arity_and_no_inline_grants(tmp_path,bad):
    async def case():
        _,sdk,r=await setup(tmp_path);p=proposal(sdk,r);data=p.model_dump(mode='json')
        if bad=='cycle':data['queries'][0]['depends_on']=['merge']
        elif bad=='unknown_input':data['merge_inputs']=['q1','outside']
        elif bad=='duplicate_query':data['queries'][1]=data['queries'][0]
        elif bad=='extra_permission':data['owner']='forged'
        else:data['queries']=data['queries']*2
        with pytest.raises(ValueError):BatchProposal.model_validate_json(json.dumps(data))
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('tamper',['consent','model','source','plan','authority'])
def test_changes_after_proposal_expire_before_any_query(tmp_path,tamper):
    async def case():
        app,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        if tamper=='consent':r.s1_consent_active=False
        elif tamper=='model':app.state.model_enabled=False
        elif tamper=='source':
            with app.state.sources.db() as db:db.execute('UPDATE profiles SET enabled=0 WHERE id=?',[r.source_id])
        elif tamper=='plan':sdk.query_batches.records[task.id].plan=sdk.query_batches.records[task.id].plan.model_copy(update={'execution_enabled':True})
        else:sdk.s2.authorities[r.task.id]=authority(sdk,r).model_copy(update={'version':'changed'})
        assert sdk.query_batches.read(AUTH,task.id).phase=='EXPIRED'
        with pytest.raises(PublicError):await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert not sdk.query_batches.records[task.id].submitted
        await sdk.close()
    asyncio.run(case())


def test_cancel_before_query_and_during_submit_never_retries(tmp_path,monkeypatch):
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        assert sdk.query_batches.cancel(AUTH,task.id).phase=='CANCELLED'
        with pytest.raises(PublicError):await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        p=proposal(sdk,r);task=propose(sdk,r,p)
        from data_workspace.warehouse.aggregate_client import AggregateMCPClient
        original=AggregateMCPClient.call;submitted=[]
        async def lost(self,name,args=None):
            if name=='submit_aggregate':
                submitted.append(args['idempotency_key'])
                await original(self,name,args) # actual completed query, then lost receipt
                raise RuntimeError('synthetic-response-loss')
            return await original(self,name,args)
        monkeypatch.setattr(AggregateMCPClient,'call',lost)
        failed=await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert failed.phase=='UNKNOWN' and failed.rows==() and failed.receipt is None
        assert failed.submitted_children==('q1',) and len(submitted)==1
        assert sdk.query_batches.records[task.id].receipts['q1']['idempotency_key']==submitted[0]
        with pytest.raises(PublicError):await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        with pytest.raises(PublicError):propose(sdk,r)
        assert len(submitted)==1
        await sdk.close()
    asyncio.run(case())


def test_revocation_between_two_queries_stops_second_and_retains_first_receipt(tmp_path,monkeypatch):
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        from data_workspace.warehouse.aggregate_client import AggregateMCPClient
        original=AggregateMCPClient.call;submits=[]
        async def revoke(self,name,args=None):
            result=await original(self,name,args)
            if name=='submit_aggregate':submits.append(args['idempotency_key'])
            if name=='aggregate_result':r.s1_consent_active=False
            return result
        monkeypatch.setattr(AggregateMCPClient,'call',revoke)
        result=await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert result.phase=='UNKNOWN' and result.rows==() and len(submits)==1
        assert sdk.query_batches.records[task.id].receipts['q1']['result_hash']
        await sdk.close()
    asyncio.run(case())


def test_explicit_bool_old_generation_or_conflicting_request_never_grants_execution(tmp_path):
    async def case():
        _,sdk,r=await setup(tmp_path);p=proposal(sdk,r);task=propose(sdk,r,p)
        for value in (False,1,'true'):
            with pytest.raises(ValueError):BatchConfirm.model_validate_json(json.dumps({'plan_hash':task.plan_hash,'generation':task.generation,'confirm_queries':value}))
        with pytest.raises(PublicError):await sdk.query_batches.confirm(AUTH,task.id,confirm(task).model_copy(update={'generation':'other'}))
        with pytest.raises(PublicError):propose(sdk,r,p.model_copy(update={'operation':'difference'}))
        assert not sdk.query_batches.records[task.id].submitted
        await sdk.close()
    asyncio.run(case())


def test_actual_qacontract_failure_keeps_evidence_and_never_publishes(tmp_path,monkeypatch):
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        from data_workspace.warehouse.aggregate_client import AggregateMCPClient
        original=AggregateMCPClient.call
        async def altered(self,name,args=None):
            value=await original(self,name,args)
            if name=='aggregate_result':value['result']['unit']='synthetic-wrong-unit'
            return value
        monkeypatch.setattr(AggregateMCPClient,'call',altered)
        result=await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert result.phase=='FAILED' and result.error_code=='BATCH_QA_FAILED' and result.rows==() and result.receipt is None, (result.phase,result.error_code)
        assert 'result_hash' in sdk.query_batches.records[task.id].receipts['q1']
        with pytest.raises(PublicError):propose(sdk,r)
        await sdk.close()
    asyncio.run(case())


def test_duplicate_effective_slice_rejected_instead_of_extra_query(tmp_path):
    async def case():
        _,sdk,r=await setup(tmp_path);p=proposal(sdk,r)
        repeated=p.queries[0].model_copy(update={'id':'q2'})
        with pytest.raises(PublicError) as error:propose(sdk,r,p.model_copy(update={'queries':(p.queries[0],repeated)}))
        assert error.value.code=='BATCH_REDUNDANT_QUERY'
        await sdk.close()
    asyncio.run(case())


def test_parent_single_query_confirmation_cannot_bypass_batch_confirmation(tmp_path):
    from data_workspace.agent_contracts import AgentConfirm
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        with pytest.raises(PublicError) as error:await sdk.confirm(AUTH,r.task.id,AgentConfirm(plan_hash=task.plan_hash,execution_generation=sdk.generation,confirm_execute=True))
        assert error.value.code=='SDK_BATCH_CONFIRM_REQUIRED'
        assert not sdk.query_batches.records[task.id].submitted
        await sdk.close()
    asyncio.run(case())


def test_remaining_metadata_budget_never_expands_source_exploration(tmp_path):
    async def case():
        _,sdk,r=await setup(tmp_path)
        with pytest.raises(PublicError):propose(sdk,r,metadata=1)
        assert not sdk.query_batches.records
        await sdk.close()
    asyncio.run(case())


def test_live_model_loop_cannot_guess_budget_or_run_parallel_queries(tmp_path):
    async def case():
        _,sdk,r=await setup(tmp_path)
        wait=asyncio.Event()
        async def active():await wait.wait()
        r.worker=asyncio.create_task(active())
        try:
            with pytest.raises(PublicError) as error:propose(sdk,r)
            assert error.value.code=='BATCH_ACTIVE_MODEL_ADAPTER_REQUIRED'
            assert not sdk.query_batches.records
        finally:
            wait.set();await r.worker;await sdk.close()
    asyncio.run(case())


def test_mcp_taskgroup_failure_classification_does_not_hide_quality_or_transport():
    from data_workspace.query_batch import failure_code
    qa=PublicError(409,'BATCH_QA_FAILED','synthetic')
    assert failure_code(ExceptionGroup('synthetic',[qa]),True)=='BATCH_QA_FAILED'
    assert failure_code(ExceptionGroup('synthetic',[qa,RuntimeError('transport')]),True)=='BATCH_QUERY_UNKNOWN'


def test_service_shutdown_cancels_pending_owned_batches_without_queries(tmp_path):
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        await sdk.close()
        record=sdk.query_batches.records[task.id]
        assert record.task.phase=='CANCELLED' and not record.submitted
    asyncio.run(case())
