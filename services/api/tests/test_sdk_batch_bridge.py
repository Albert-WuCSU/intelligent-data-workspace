"""Actual SDK paused tool budget -> server NEWqueries -> explicit plan confirm -> QA/merge.
All provider traffic fake local Messages. Data from owned synthetic MCP only.
"""
import json,threading
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from data_workspace.auth import PublicError
from data_workspace.sdk_batch_bridge import ModelBatchSlots,RunnerBudgetSnapshot,BatchBridgePacket,BatchBridgeStatus
from test_sdk_agent import FakeHandler,FIXTURE_TOKEN
from test_sdk_slot_bridge import SlotsGateway
from test_sdk_s2_coordinator import setup_time,authority
from test_sdk_web_agent import wait_task
from test_agent import AUTH,H,BASE


class BatchHandler(FakeHandler):
    def do_POST(self):
        try:
            if self.path not in ('/v1/messages','/v1/messages?beta=true'):self.send_error(404);return
            assert self.headers.get('Authorization')=='Bearer '+FIXTURE_TOKEN
            size=int(self.headers['Content-Length']);assert size<2*1024*1024
            body=json.loads(self.rfile.read(size));self.server.requests.append(body)
            assert '11325' not in json.dumps(body)
            self.server.step+=1;s=self.server.step;self.server.response_model=body['model']
            if s==1:self.tool(s,'Skill',{'skill':'governed:data-query'})
            elif s==2:
                slots={'queries':[{'id':id,'slots':{'metric_candidates':['total'],'dimensions':[],
                    'temporal':{'kind':'explicit_range','start':start,'end_exclusive':end}}} for id,start,end in [
                    ('q1','2026-10-01','2026-10-11'),('q2','2026-10-11','2026-10-21')]],
                    'merge_inputs':['q1','q2'],'operation':'sum_disjoint'}
                self.tool(s,'mcp__governed__propose_query_batch',{'slots':slots})
            elif s==3:self.text(s,'各项查询与合并的口径及质量已核验，权威数值见后台结果。')
            else:raise AssertionError('unexpected model loop')
        except Exception as error:
            self.server.errors.append(type(error).__name__);self.send_response(500);self.send_header('Content-Length','0');self.end_headers()


def prepared(tmp_path,port,with_authority=True):
    app,sdk,body=setup_time(tmp_path)
    from data_workspace.sdk_web_service import SdkWebAgentService
    sdk._run=SdkWebAgentService._run.__get__(sdk)
    app.state.sdk_web_test_base_url=f'http://127.0.0.1:{port}'
    original=sdk._write_config
    if with_authority:
        def configure(r):sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r));original(r)
        sdk._write_config=configure
    body=body.model_copy(update={'request_id':str(uuid4()),'question':'Query the approved total separately for the two explicit periods and sum their results.'})
    return app,sdk,body


@pytest.mark.parametrize('action',['confirm','cancel','revoke','missing_calendar'])
def test_actual_sdk_budget_pause_and_two_new_queries_mcp_merge_receipt(tmp_path,action):
    server=SlotsGateway('batch');server.RequestHandlerClass=BatchHandler
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        app,sdk,body=prepared(tmp_path,server.server_port,action!='missing_calendar')
        with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
            response=client.post('/api/v1/agent/tasks',json=body.model_dump(mode='json'),headers=H)
            assert response.status_code==200,response.text;id=response.json()['id']
            if action=='missing_calendar':
                result=wait_task(client,id)
                assert result['phase']=='FAILED' and result['batch_result'] is None and not result['sql_executed']
                assert not sdk.query_batches.records
            else:
                waiting=wait_task(client,id,'AWAITING_CONFIRMATION')
                assert waiting['batch_task_id'] and not waiting['sql_executed'] and server.step==2
                batch_id=waiting['batch_task_id'];batch=client.get('/api/v1/agent/batches/'+batch_id).json()
                core=sdk.query_batches.records[batch_id]
                assert core.initial_tools==2 and core.initial_metadata==0 # actual Skill+proposal handler count, not model-supplied
                assert len(core.plan.nodes)==3 and core.task.submitted_children==()
                assert batch['merge_order']==['q1','q2']
                assert len(batch['query_scopes'])==2 and batch['query_scopes'][0]['start']=='2026-10-01'
                old=client.post(f'/api/v1/agent/tasks/{id}/confirm',json={'plan_hash':batch['plan_hash'],'execution_generation':waiting['execution_generation'],'confirm_execute':True},headers=H)
                assert old.status_code==409
                if action=='cancel':
                    client.post(f'/api/v1/agent/tasks/{id}/cancel',json={},headers=H)
                    assert core.task.phase=='CANCELLED' and not core.submitted
                elif action=='revoke':
                    sdk.records[id].s1_consent_active=False
                    reply=client.post(f'/api/v1/agent/batches/{batch_id}/confirm',json={'plan_hash':batch['plan_hash'],'generation':batch['generation'],'confirm_queries':True},headers=H)
                    assert reply.status_code==409 and not core.submitted
                else:
                    false=client.post(f'/api/v1/agent/batches/{batch_id}/confirm',json={'plan_hash':batch['plan_hash'],'generation':batch['generation'],'confirm_queries':1},headers=H)
                    assert false.status_code==422
                    reply=client.post(f'/api/v1/agent/batches/{batch_id}/confirm',json={'plan_hash':batch['plan_hash'],'generation':batch['generation'],'confirm_queries':True},headers=H)
                    assert reply.status_code==200,reply.text
                    assert reply.json()['rows']==[[[],'11325']]
                    result=wait_task(client,id,'SUCCEEDED')
                    assert result['batch_result']['rows']==[[[],'11325']]
                    assert result['batch_result']['receipt']['tool_calls']==9 #2 SDK tools +6 MCP +merge
                    assert result['sql_executed'] and result['result'] is None
                    assert set(core.submitted)=={'q1','q2'} and not any('11325' in json.dumps(r) for r in server.requests)
                    assert sdk.records[id].terminal
                    sdk.records[id].s1_consent_active=False
                    assert client.get(f'/api/v1/agent/tasks/{id}').json()['batch_result'] is None
                assert server.step<=3
            assert app.state.model_provider.budget.summary().reserved_requests==8 # one model task only
            assert not server.errors
    finally:server.shutdown();server.server_close();thread.join(10)


def test_model_tool_schema_cannot_supply_budget_owner_deadline_or_results():
    slots={'queries':[{'id':'q1','slots':{'metric_candidates':['total']}},{'id':'q2','slots':{'metric_candidates':['total']}}],
           'merge_inputs':['q1','q2'],'operation':'sum_disjoint'}
    for key in ('budget','owner','deadline','rows','sql'):
        with pytest.raises(ValueError):ModelBatchSlots.model_validate_json(json.dumps({**slots,key:'synthetic'}))
    with pytest.raises(ValueError):RunnerBudgetSnapshot(tool_calls=True,metadata_calls=0,model_steps=1,deadline_monotonic=1.,skill_hash='a'*64,scope_hash='b'*64,pause=True)
    with pytest.raises(ValueError):BatchBridgeStatus(batch_id='synthetic',binding_hash='a'*64,phase='SUCCEEDED',tool_calls=2,metadata_calls=0)


def test_fixture_mode_cannot_enable_new_batch_tool():
    from pathlib import Path
    from data_workspace.sdk_agent_runner import SdkRunnerConfig
    c=SdkRunnerConfig(database=Path('unused'),question='synthetic',base_url='unused',runtime_root=Path('unused'),task_id=str(uuid4()),batch_bridge=True)
    with pytest.raises(PublicError) as error:c.validate()
    assert error.value.code=='SDK_BATCH_MODE_DENIED'


def test_budget_snapshot_cannot_expand_deadline_or_cross_parent_scope(tmp_path):
    import asyncio,time
    from test_sdk_s1_context import start
    from test_sdk_s2_coordinator import setup_time
    from data_workspace.sdk_batch_bridge import BatchBridgePacket,ModelBatchSlots,RunnerBudgetSnapshot
    from data_workspace.sdk_slot_bridge import write_packet,read_packet
    from data_workspace.sdk_agent_runner import SKILL_VERSION
    import hashlib
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        sdk._write_config(r);(r.runtime_root/r.task.id).mkdir()
        slots=ModelBatchSlots.model_validate_json(json.dumps({'queries':[{'id':'q1','slots':{'metric_candidates':['total']}},{'id':'q2','slots':{'metric_candidates':['total']}}],'merge_inputs':['q1','q2'],'operation':'sum_disjoint'}))
        skill=__import__('pathlib').Path('services/api/src/data_workspace/sdk_skills/data-query/SKILL.md')
        snapshot=RunnerBudgetSnapshot(tool_calls=2,metadata_calls=0,model_steps=2,
            deadline_monotonic=r.model_deadline+1000,skill_hash=hashlib.sha256(skill.read_bytes()).hexdigest(),scope_hash=r.capability_scope_hash,pause=True)
        packet=BatchBridgePacket(id=str(uuid4()),binding_hash=r.binding_hash,slots=slots,budget=snapshot)
        write_packet(r.runtime_root/r.task.id/'batch-request.json',packet.model_dump(mode='json'))
        sdk._service_batches(r)
        assert read_packet(r.runtime_root/r.task.id/'batch-response.json')['status']=='denied'
        assert not sdk.query_batches.records and not r.batch_tool_paused
        await sdk.close()
    asyncio.run(case())


def test_submitted_query_loss_is_unknown_no_second_or_retry_sdk_core(tmp_path,monkeypatch):
    # The same core used by the paused SDK tool; real first MCP executes then reply loss.
    import asyncio
    from test_query_batch import setup,propose,confirm
    from data_workspace.warehouse.aggregate_client import AggregateMCPClient
    async def case():
        _,sdk,r=await setup(tmp_path);task=propose(sdk,r)
        original=AggregateMCPClient.call;submits=[]
        async def lost(client,name,args=None):
            result=await original(client,name,args)
            if name=='submit_aggregate':submits.append(args['idempotency_key']);raise RuntimeError('synthetic lost receipt')
            return result
        monkeypatch.setattr(AggregateMCPClient,'call',lost)
        unknown=await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert unknown.phase=='UNKNOWN' and unknown.rows==() and len(submits)==1
        with pytest.raises(PublicError):await sdk.query_batches.confirm(AUTH,task.id,confirm(task))
        assert len(submits)==1
        await sdk.close()
    asyncio.run(case())


def test_multiple_sdk_tool_blocks_cannot_spend_during_batch_pause():
    import asyncio,json
    from data_workspace.sdk_agent_backend import _safe,SdkBudget
    async def case():
        lock=asyncio.Lock();entered=asyncio.Event();release=asyncio.Event();order=[];budget=SdkBudget()
        async def batch(args):
            budget.tool('propose_query_batch');order.append('batch_start');entered.set()
            await release.wait();budget.tool_calls+=7;order.append('batch_done')
            return {'status':'published'}
        async def other(args):
            budget.tool('another_governed_tool');order.append('other');return {'status':'done'}
        first=asyncio.create_task(_safe(batch,lock)({}));await entered.wait()
        second=asyncio.create_task(_safe(other,lock)({}));await asyncio.sleep(.01)
        assert budget.tool_calls==1 and order==['batch_start']
        release.set();await asyncio.gather(first,second)
        assert order==['batch_start','batch_done','other'] and budget.tool_calls==9
    asyncio.run(case())
