"""Actual SDK CLI + governed slots IPC + fake Messages gateway + synthetic MCP.
No genuine model/provider call, corporate input, inherited keys or new fees.
"""
import asyncio
import json
import threading
from http.server import ThreadingHTTPServer
from uuid import uuid4
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from data_workspace.auth import PublicError
from data_workspace.sdk_slot_bridge import StructuredSlots,SlotBridgeRequest,exchange,write_packet,read_packet
from data_workspace.sdk_agent_backend import WebGovernedBackend,SdkBudget
from data_workspace.warehouse.aggregate_contract import schema_hash
from data_workspace.warehouse.local_file import LocalFileWarehouse
from test_agent import AUTH,H,BASE
from test_sdk_agent import FakeHandler,values,FIXTURE_TOKEN
from test_sdk_web_agent import build_app,request_body,wait_task
from test_sdk_s1_context import setup,start
from test_sdk_s2_coordinator import setup_time,authority


class SlotsGateway(ThreadingHTTPServer):
    def __init__(self,scenario):
        super().__init__(('127.0.0.1',0),SlotsHandler)
        self.scenario=scenario;self.step=0;self.requests=[];self.errors=[]
        self.response_model='deepseek-v4.1-flash';self.public_intent_notes=False
        self.rows_leaked=False;self.host_context_leaked=False


class SlotsHandler(FakeHandler):
    def do_POST(self):
        try:
            if self.path not in ('/v1/messages','/v1/messages?beta=true'):
                self.send_error(404);return
            assert self.headers.get('Authorization')=='Bearer '+FIXTURE_TOKEN
            size=int(self.headers['Content-Length']);assert size<2*1024*1024
            body=json.loads(self.rfile.read(size));self.server.requests.append(body)
            raw=json.dumps(body)
            assert '11325' not in raw and 'SENTINEL_HOST_KEY' not in raw
            self.server.step+=1;step=self.server.step
            self.server.response_model=body['model']
            if step==1:self.tool(step,'Skill',{'skill':'governed:data-query'})
            elif step==2:self.tool(step,'mcp__governed__search_semantics',{'question':'total amount'})
            elif step==3:
                slots={'metric_candidates':[] if self.server.scenario in ('clarify','cancel') else ['total'],'dimensions':[]}
                if self.server.scenario=='time':slots['temporal']={'kind':'explicit_range','start':'2026-10-01','end_exclusive':'2026-10-11'}
                self.tool(step,'mcp__governed__propose_structured_query',{'route_receipt':values(body,'route_receipt'),'slots':slots})
            elif step==4 and self.server.scenario in ('clarify','cancel'):
                self.tool(step,'mcp__governed__propose_structured_query',{'route_receipt':values(body,'route_receipt'),
                    'slots':{'metric_candidates':['total'],'dimensions':[]}})
            else:
                offset=1 if self.server.scenario in ('clarify','cancel') else 0
                if step==4+offset:self.tool(step,'mcp__governed__request_confirmation',{'plan_hash':values(body,'plan_hash')})
                elif step==5+offset:self.tool(step,'mcp__governed__execute_approved_query',{'plan_hash':values(body,'plan_hash'),
                    'confirmation_id':values(body,'confirmation_id'),'idempotency_key':'00000000-0000-4000-8000-000000000001'})
                elif step==6+offset:self.text(step,'范围与来源已经核对，结果以执行和质量回执为准。')
                else:raise AssertionError('unexpected tool loop')
        except Exception as error:
            self.server.errors.append(type(error).__name__)
            self.send_response(500);self.send_header('Content-Length','0');self.end_headers()


@pytest.mark.parametrize('scenario',['clarify','time','cancel'])
def test_actual_sdk_slots_clarification_time_and_cancel(tmp_path,scenario):
    server=SlotsGateway(scenario);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        if scenario=='time':
            app,sdk,body=setup_time(tmp_path)
            # Restore genuine runner disabled by setup helper; only synthetic gate config changes.
            from data_workspace.sdk_web_service import SdkWebAgentService
            sdk._run=SdkWebAgentService._run.__get__(sdk)
            app.state.sdk_web_test_base_url=f'http://127.0.0.1:{server.server_port}'
            original=sdk._write_config
            def configure(r):
                sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r))
                original(r)
            sdk._write_config=configure
            body=body.model_dump(mode='json')
        else:
            app,source,sem,model=build_app(tmp_path,server.server_port);sdk=app.state.agent.sdk
            body={**request_body(source,sem,model),'conversation_id':str(uuid4())}
        with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
            response=client.post('/api/v1/agent/tasks',json=body,headers=H)
            assert response.status_code==200,response.text
            id=response.json()['id']
            if scenario in ('clarify','cancel'):
                waiting=wait_task(client,id,'NEEDS_CLARIFICATION')
                assert waiting['plan_hash'] is None and server.step==3
                if scenario=='cancel':
                    client.post(f'/api/v1/agent/tasks/{id}/cancel',json={},headers=H)
                    assert client.get(f'/api/v1/agent/tasks/{id}').json()['phase']=='CANCELLED'
                    assert not sdk.records[id].submitted
                    return
                answer={'clarification_id':waiting['clarification_id'],'request_id':str(uuid4()),
                        'execution_generation':waiting['execution_generation'],'answer':'Use the approved total metric without a date filter.',
                        'accept_model_egress':True}
                assert client.post(f'/api/v1/agent/tasks/{id}/clarify',json=answer,headers=H).status_code==200
            try:
                task=wait_task(client,id,'AWAITING_CONFIRMATION')
            except AssertionError:
                codes=[]
                def scan(value):
                    if isinstance(value,dict):
                        if isinstance(value.get('error'),str):codes.append(value['error'])
                        for item in value.values():scan(item)
                    elif isinstance(value,list):
                        for item in value:scan(item)
                    elif isinstance(value,str) and value.startswith('{'):
                        try:scan(json.loads(value))
                        except ValueError:pass
                for request in server.requests:scan(request)
                raise AssertionError('safe fixture diagnosis: '+json.dumps({'steps':server.step,'server_errors':server.errors,'tool_error_codes':codes})) from None
            assert id in sdk.s2.receipts and sdk.s2.receipts[id].status=='resolved'
            assert task['plan_hash'] and not task['sql_executed']
            confirm=client.post(f'/api/v1/agent/tasks/{id}/confirm',json={'plan_hash':task['plan_hash'],
                'execution_generation':task['execution_generation'],'confirm_execute':True},headers=H)
            assert confirm.status_code==200,confirm.text
            result=wait_task(client,id,'SUCCEEDED')
            assert result['execution_receipt']['quality_receipt']['status']=='PASS'
            assert result['sql_executed'] and result['result']['full_input_aggregate']
            assert app.state.model_provider.budget.summary().reserved_requests==8
            if scenario=='clarify':assert result['result']['rows']==[[11325]]
            else:assert result['plan']['time_filter']['start']=='2026-10-01' and result['result']['matched_rows']<150
            assert not server.errors
            assert any('mcp__governed__propose_structured_query' in json.dumps(b) for b in server.requests)
    finally:
        server.shutdown();server.server_close();thread.join(10)


def test_bridge_missing_channel_times_out_no_retry(tmp_path):
    async def case():
        with pytest.raises(PublicError) as error:
            await exchange(tmp_path,'a'*64,StructuredSlots(metric_candidates=('total',)),.15)
        assert error.value.code=='SDK_SLOT_TIMEOUT'
        packet=read_packet(tmp_path/'slots-request.json')
        assert packet['protocol']=='workspace_slots_v1' and packet['slots']['metric_candidates']==['total']
    asyncio.run(case())


@pytest.mark.parametrize('field',['owner','permission','rows','api_key','path'])
def test_slots_never_accept_model_grants_or_inline_data(field):
    with pytest.raises(ValueError):StructuredSlots.model_validate_json(json.dumps({'metric_candidates':['total'],field:'synthetic'}))


def test_packet_budget_and_task_binding_denial(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        (r.runtime_root/r.task.id).mkdir()
        packet=SlotBridgeRequest(id=str(uuid4()),binding_hash='a'*64,slots=StructuredSlots(metric_candidates=('total',)))
        write_packet(r.runtime_root/r.task.id/'slots-request.json',packet.model_dump(mode='json'))
        sdk._service_slots(r)
        assert read_packet(r.runtime_root/r.task.id/'slots-response.json')['status']=='denied'
        assert not r.submitted
        sdk._service_slots(r);assert len(r.slot_bridge_ids)==1
        await sdk.close()
    asyncio.run(case())


def test_response_binding_complete_contract_and_size_limits(tmp_path):
    from data_workspace.sdk_slot_bridge import SlotBridgeResponse
    with pytest.raises(ValueError):SlotBridgeResponse(protocol='workspace_slots_v1',id=str(uuid4()),binding_hash='a'*64,status='resolved')
    with pytest.raises(ValueError):SlotBridgeResponse(protocol='workspace_slots_v1',id=str(uuid4()),binding_hash='a'*64,status='needs_clarification',question='synthetic',metric_id='total')
    path=tmp_path/'oversize.json';path.write_text('x'*16385,encoding='utf-8')
    with pytest.raises(PublicError):read_packet(path)
    with pytest.raises(PublicError):write_packet(tmp_path/'too-large.json',{'data':'x'*16385})


def test_slot_tool_not_exposed_on_fixture_or_experiment():
    from data_workspace.sdk_agent_runner import SdkRunnerConfig
    from data_workspace.sdk_agent_backend import create_governed_server
    from test_sdk_agent import backend
    # Validate the mode guard before any process, model or host setting lookup.
    c=SdkRunnerConfig(database=Path('unused'),question='synthetic',base_url='unused',runtime_root=Path('unused'),task_id=str(uuid4()),structured_slot_bridge=True)
    with pytest.raises(PublicError) as error:c.validate()
    assert error.value.code=='SDK_SLOT_MODE_DENIED'


def test_late_wrong_task_reply_does_not_pass_exchange(tmp_path):
    async def case():
        async def responder():
            while not (tmp_path/'slots-request.json').exists():await asyncio.sleep(.01)
            packet=read_packet(tmp_path/'slots-request.json')
            write_packet(tmp_path/'slots-response.json',{'protocol':'workspace_slots_v1','id':packet['id'],'binding_hash':'b'*64,
                'status':'needs_clarification','question':'synthetic'})
        other=asyncio.create_task(responder())
        with pytest.raises(PublicError) as error:await exchange(tmp_path,'a'*64,StructuredSlots(),1)
        assert error.value.code=='SDK_SLOT_RESPONSE_INVALID'
        await other
    asyncio.run(case())
