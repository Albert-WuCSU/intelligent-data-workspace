"""SDK model-chosen existing artifacts -> parent DAG/ACL -> user confirm -> receipt.
All fixtures are independently synthetic and all model traffic is local fake HTTP.
"""
import asyncio
import json
import threading
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from data_workspace.auth import PublicError
from data_workspace.sdk_asset_bridge import AssetBridgeRequest,request_assets,wait_merge
from data_workspace.sdk_slot_bridge import write_packet,read_packet
from test_agent import AUTH,H,BASE
from test_sdk_agent import FakeHandler,values,FIXTURE_TOKEN
from test_sdk_slot_bridge import SlotsGateway
from test_merge_tasks import completed
from test_sdk_s2_coordinator import setup_time
from test_sdk_web_agent import wait_task
from test_sdk_s1_context import start


class AssetHandler(FakeHandler):
    def do_POST(self):
        try:
            if self.path not in ('/v1/messages','/v1/messages?beta=true'):self.send_error(404);return
            assert self.headers.get('Authorization')=='Bearer '+FIXTURE_TOKEN
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));self.server.requests.append(body)
            assert '11325' not in json.dumps(body)
            self.server.step+=1;s=self.server.step;self.server.response_model=body['model']
            if s==1:self.tool(s,'Skill',{'skill':'governed:data-query'})
            elif s==2:self.tool(s,'mcp__governed__list_existing_artifacts',{})
            elif s==3:
                refs=[]
                def find(value):
                    if isinstance(value,dict):
                        if 'task_id' in value and 'start' in value:refs.append(value['task_id'])
                        for v in value.values():find(v)
                    elif isinstance(value,list):
                        for v in value:find(v)
                    elif isinstance(value,str) and value.startswith('{'):
                        try:find(json.loads(value))
                        except ValueError:pass
                find(body)
                ids=list(dict.fromkeys(refs))[:2]
                assert len(ids)==2
                self.tool(s,'mcp__governed__propose_existing_merge',{'task_ids':ids,'operation':'sum_disjoint'})
            elif s==4:self.text(s,'合并口径与质量已核验，权威数值来自后台回执。')
            else:raise AssertionError('unexpected loop')
        except Exception as error:
            self.server.errors.append(type(error).__name__);self.send_response(500);self.send_header('Content-Length','0');self.end_headers()


def prepared(tmp_path,port):
    app,sdk,body=setup_time(tmp_path)
    async def data():
        a=await completed(sdk,body,'2026-10-01','2026-10-11')
        b=await completed(sdk,body,'2026-10-11','2026-10-21')
        return a,b
    a,b=asyncio.run(data())
    from data_workspace.sdk_web_service import SdkWebAgentService
    sdk._run=SdkWebAgentService._run.__get__(sdk)
    app.state.sdk_web_test_base_url=f'http://127.0.0.1:{port}'
    body=body.model_copy(update={'request_id':str(uuid4()),'question':'Combine the two published periods using their approved total metric.'})
    return app,sdk,body,a,b


@pytest.mark.parametrize('action',['confirm','cancel','revoke'])
def test_actual_sdk_model_selects_artifacts_parent_checks_and_publishes(tmp_path,action):
    server=SlotsGateway('assets');server.RequestHandlerClass=AssetHandler
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        app,sdk,body,a,b=prepared(tmp_path,server.server_port)
        with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
            task=client.post('/api/v1/agent/tasks',json=body.model_dump(mode='json'),headers=H)
            assert task.status_code==200,task.text;id=task.json()['id']
            try:waiting=wait_task(client,id,'AWAITING_CONFIRMATION')
            except AssertionError:
                codes=[]
                def scan(v):
                    if isinstance(v,dict):
                        if 'error' in v:codes.append(v['error'])
                        for x in v.values():scan(x)
                    elif isinstance(v,list):
                        for x in v:scan(x)
                    elif isinstance(v,str) and v.startswith('{'):
                        try:scan(json.loads(v))
                        except ValueError:pass
                for r in server.requests:scan(r)
                raise AssertionError(json.dumps({'step':server.step,'errors':server.errors,'tool_error_codes':codes,'phase':sdk.tasks[id].phase,'code':sdk.tasks[id].error_code})) from None
            assert waiting['merge_task_id'] and waiting['result'] is None and not waiting['sql_executed']
            merge_id=waiting['merge_task_id'];merge=client.get('/api/v1/agent/merges/'+merge_id).json()
            assert len(sdk.merges.plans[merge_id].nodes)==3 and server.step==3
            # SQL confirmation is never sufficient for a model merge proposal.
            assert client.post(f'/api/v1/agent/tasks/{id}/confirm',json={'plan_hash':waiting['plan_hash'],'execution_generation':waiting['execution_generation'],'confirm_execute':True},headers=H).status_code==409
            if action=='cancel':
                client.post(f'/api/v1/agent/tasks/{id}/cancel',json={},headers=H)
                assert sdk.merges.read(AUTH,merge_id).phase=='CANCELLED'
                assert not sdk.records[id].submitted
            elif action=='revoke':
                a.s1_consent_active=False
                result=client.post(f'/api/v1/agent/merges/{merge_id}/confirm',json={'plan_hash':merge['plan_hash'],'generation':merge['generation'],'confirm_merge':True},headers=H)
                assert result.status_code==409 and sdk.merges.read(AUTH,merge_id).phase=='EXPIRED'
            else:
                response=client.post(f'/api/v1/agent/merges/{merge_id}/confirm',json={'plan_hash':merge['plan_hash'],'generation':merge['generation'],'confirm_merge':True},headers=H)
                assert response.status_code==200, json.dumps({'http_status':response.status_code,'error':response.json().get('code'),
                    'parent_phase':sdk.records[id].task.phase,'parent_error':sdk.records[id].task.error_code,
                    'worker_done':sdk.records[id].worker.done(),'parent_terminal':sdk.records[id].terminal,
                    'merge_phase':sdk.merges.tasks[merge_id].phase,'gateway_step':server.step,
                    'input_bindings':[sdk._binding_valid(a),sdk._binding_valid(b)]})
                result=wait_task(client,id,'SUCCEEDED')
                assert result['merged_result']['rows']==[[[],'11325']]
                assert result['merged_result']['receipt']['model_generated_numbers'] is False
                assert result['result'] is None and not result['sql_executed']
                assert not any('11325' in json.dumps(r) for r in server.requests)
                a.s1_consent_active=False
                expired=client.get(f'/api/v1/agent/tasks/{id}').json()
                assert expired['phase']=='EXPIRED' and expired['merged_result'] is None
            assert app.state.model_provider.budget.summary().reserved_requests==24 # 2 explicit fixtures + current single SDK task; no hidden re-reserve
            assert not server.errors
    finally:
        server.shutdown();server.server_close();thread.join(10)


def test_untrusted_asset_packet_cannot_create_authority_or_inline_rows():
    for field in ('rows','owner','permission','path','api_key'):
        with pytest.raises(ValueError):AssetBridgeRequest.model_validate_json(json.dumps({'id':str(uuid4()),'binding_hash':'a'*64,'action':'propose',field:'synthetic'}))


def test_timeout_and_wrong_binding_receipt_never_resubmit(tmp_path):
    async def case():
        with pytest.raises(PublicError):await request_assets(tmp_path,'a'*64,'list',timeout=.1)
        write_packet(tmp_path/'assets-status.json',{'merge_id':'synthetic-merge','binding_hash':'b'*64,'phase':'SUCCEEDED','quality':'PASS','receipt_id':'fake'})
        with pytest.raises(PublicError):await wait_merge(tmp_path,'a'*64,'synthetic-merge',.1)
    asyncio.run(case())


def test_asset_mode_and_response_complete_contract_are_strict():
    from data_workspace.sdk_asset_bridge import AssetBridgeResponse,MergeBridgeStatus
    from data_workspace.sdk_agent_runner import SdkRunnerConfig
    with pytest.raises(ValueError):AssetBridgeResponse(protocol='workspace_assets_v1',id='synthetic',binding_hash='a'*64,status='AWAITING_CONFIRMATION')
    with pytest.raises(ValueError):MergeBridgeStatus(merge_id='synthetic',binding_hash='a'*64,phase='SUCCEEDED')
    c=SdkRunnerConfig.from_dict({'database':'unused','question':'synthetic','base_url':'unused','runtime_root':'unused','task_id':str(uuid4()),'asset_bridge':True})
    with pytest.raises(PublicError) as error:c.validate()
    assert error.value.code=='SDK_ASSET_MODE_DENIED'
    with pytest.raises(ValueError):AssetBridgeRequest(id=str(uuid4()),binding_hash='a'*64,action='list',operation='ratio')
    with pytest.raises(ValueError):AssetBridgeRequest(id=str(uuid4()),binding_hash='a'*64,action='propose',task_ids=('same','same'),operation='ratio')


def test_parent_scope_rejects_unowned_ids_without_publication(tmp_path):
    from test_sdk_s1_context import setup,start
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        (r.runtime_root/r.task.id).mkdir()
        packet=AssetBridgeRequest(id=str(uuid4()),binding_hash=r.binding_hash,action='propose',task_ids=(str(uuid4()),str(uuid4())),operation='sum_disjoint')
        write_packet(r.runtime_root/r.task.id/'assets-request.json',packet.model_dump(mode='json'))
        sdk._service_assets(r)
        reply=read_packet(r.runtime_root/r.task.id/'assets-response.json')
        assert reply['status']=='denied' and r.asset_merge_denied
        assert not sdk.merges.tasks and r.task.merge_task_id is None
        sdk._service_assets(r);assert len(r.asset_bridge_ids)==1
        await sdk.close()
    asyncio.run(case())


def test_existing_query_plan_cannot_switch_to_merge_without_new_task(tmp_path):
    from test_sdk_agent import backend
    async def case():
        b=backend(tmp_path);b.record_skill('governed:data-query','a'*64)
        route=b.search_semantics('total amount');b.propose_metric_query(route['route_receipt'],'total',[])
        b.asset_bridge=True
        with pytest.raises(PublicError):await b.propose_existing_merge(['synthetic-a','synthetic-b'],'sum_disjoint')
        assert b.plan is not None and not b.submitted
    asyncio.run(case())
