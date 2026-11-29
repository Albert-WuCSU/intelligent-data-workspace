"""Actual SDK gate/Skill directory on independent synthetic source and reviewed text."""
import asyncio
import hashlib
import json
from pathlib import Path
import threading
import pytest
from fastapi.testclient import TestClient
from data_workspace.auth import PublicError
from data_workspace.sdk_capability_gate import SdkCapabilityGate
from test_sdk_agent import backend,FakeHandler,values,FIXTURE_TOKEN
from test_sdk_slot_bridge import SlotsGateway
from test_sdk_web_agent import build_app,request_body,wait_task
from test_agent import H,BASE


def ready(tmp_path):
    b=backend(tmp_path)
    path=tmp_path/'reviewed-skill.md';path.write_text('Skill version: 1.0.10\nSynthetic approved query guidance.',encoding='utf-8')
    b.skill_sha256=hashlib.sha256(path.read_bytes()).hexdigest()
    b.record_skill('governed:data-query',b.skill_sha256)
    b.capability_gate=SdkCapabilityGate(b,'a'*64,path,'1.0.10')
    route=b.search_semantics('total amount')['route_receipt']
    return b,route,path


def select_and_load(b,route,id='published_metric'):
    g=b.capability_gate;g.descriptions(route);selected=g.select(route,id)
    g.skill_descriptions(selected['route_token'])
    g.load_skill(selected['route_token'],'governed:data-query','1.0.10')
    return selected


def test_description_before_body_and_no_missing_selection_bypass(tmp_path):
    b,route,path=ready(tmp_path);g=b.capability_gate
    descriptions=g.descriptions(route)
    assert 'body' not in json.dumps(descriptions)
    with pytest.raises(PublicError):b.propose_metric_query(route,'total',[])
    selected=g.select(route,'published_metric')
    with pytest.raises(PublicError):g.load_skill(selected['route_token'],'governed:data-query','1.0.10')
    assert g.skill_descriptions(selected['route_token'])['skills'][0]['approval']=='reviewed'
    loaded=g.load_skill(selected['route_token'],'governed:data-query','1.0.10')
    assert loaded['body']==path.read_bytes().decode('utf-8')
    assert b.propose_metric_query(route,'total',[])['plan_hash']


@pytest.mark.parametrize('tamper',['binding','skill_hash','manifest','scope','clarification','body'])
def test_gate_and_body_versions_rechecked_on_dangerous_tool(tmp_path,tamper):
    b,route,path=ready(tmp_path);selected=select_and_load(b,route);g=b.capability_gate
    if tamper=='binding':b.binding_hash='other-task'
    elif tamper=='skill_hash':b.skill_sha256='b'*64
    elif tamper=='manifest':g.directory.manifests['published_metric']=g.directory.manifests['published_metric'].model_copy(update={'version':'v2'})
    elif tamper=='scope':g.scope_hash='b'*64
    elif tamper=='clarification':b.clarification_turns.append({'question':'scope','answer':'synthetic'})
    else:path.write_text('changed body',encoding='utf-8')
    with pytest.raises(PublicError):b.propose_metric_query(route,'total',[])
    assert not b.submitted


def test_selected_l1_cannot_use_l2_or_unimplemented_l4(tmp_path):
    b,route,_=ready(tmp_path);select_and_load(b,route)
    with pytest.raises(PublicError):b.load_topic_sql_template(route,'total')
    with pytest.raises(PublicError):b.capability_gate.select(route,'knowledge_consultation')
    with pytest.raises(PublicError):b.propose_metric_query(route,'total',[])
    assert not b.submitted


def test_route_change_invalidates_selection_and_budget_spend_does_not_change_identity(tmp_path):
    b,route,_=ready(tmp_path);select_and_load(b,route)
    b.budget.tool('propose_metric_query')
    plan=b.propose_metric_query(route,'total',[])
    assert plan['plan_hash']
    changed=b.search_semantics('another query')['route_receipt']
    with pytest.raises(PublicError):b.capability_gate.check()
    assert b.plan_hash is None


def test_directory_never_loads_unknown_experimental_version_or_path(tmp_path):
    b,route,_=ready(tmp_path);s=b.capability_gate.select(route,'published_metric');g=b.capability_gate
    g.skill_descriptions(s['route_token'])
    for id,version in [('../outside','1.0.10'),('governed:data-query','unreviewed'),('generated:skill','1.0.10')]:
        with pytest.raises(PublicError):g.load_skill(s['route_token'],id,version)
    with pytest.raises(PublicError):g.skill_descriptions('route:forged')


def test_execution_confirm_publication_gate_still_requires_current_selection(tmp_path):
    async def case():
        b,route,_=ready(tmp_path);select_and_load(b,route)
        plan=b.propose_metric_query(route,'total',[])
        async def user(name,id):b.approve_confirmation(id)
        b.event_handler=user
        confirmation=await b.request_confirmation(plan['plan_hash'])
        result=await b.execute_approved_query(plan['plan_hash'],confirmation['confirmation_id'],'00000000-0000-4000-8000-000000000001')
        assert result['publication_status']=='PUBLISHED'
        assert b.publication['quality_receipt']['status']=='PASS'
        with pytest.raises(PublicError):b.capability_gate.select(route,'published_metric')
    asyncio.run(case())


class CapabilityHandler(FakeHandler):
    def do_POST(self):
        try:
            if self.path not in ('/v1/messages','/v1/messages?beta=true'):self.send_error(404);return
            assert self.headers.get('Authorization')=='Bearer '+FIXTURE_TOKEN
            size=int(self.headers['Content-Length']);assert size<2*1024*1024
            body=json.loads(self.rfile.read(size));self.server.requests.append(body)
            assert '11325' not in json.dumps(body)
            self.server.step+=1;s=self.server.step;self.server.response_model=body['model']
            scenario=self.server.scenario
            if s==1:self.tool(s,'Skill',{'skill':'governed:data-query'})
            elif s==2:self.tool(s,'mcp__governed__search_semantics',{'question':'total amount' if scenario!='l2' else 'unmapped custom request'})
            elif s==3:self.tool(s,'mcp__governed__list_capabilities',{'route_receipt':values(body,'route_receipt')})
            elif s==4:self.tool(s,'mcp__governed__select_capability',{'route_receipt':values(body,'route_receipt'),
                'capability_id':'canonical_topic' if scenario=='l2' else 'knowledge_consultation' if scenario=='denied' else 'published_metric'})
            elif s==5 and scenario=='denied':self.text(s,'当前能力不可用，未执行；需要批准并接入知识来源。')
            elif s==5:self.tool(s,'mcp__governed__list_skill_descriptions',{'route_token':values(body,'route_token')})
            elif s==6:self.tool(s,'mcp__governed__load_approved_skill',{'route_token':values(body,'route_token'),'skill_id':'governed:data-query','version':'1.0.11'})
            elif s==7 and scenario=='l2':self.tool(s,'mcp__governed__load_topic_sql_template',{'route_receipt':values(body,'route_receipt'),'metric_id':'total'})
            elif s==7:self.tool(s,'mcp__governed__propose_metric_query',{'route_receipt':values(body,'route_receipt'),'metric_id':'total','dimensions':[]})
            elif s==8 and scenario=='l2':self.tool(s,'mcp__governed__propose_topic_query',{'route_receipt':values(body,'route_receipt'),'template_receipt':values(body,'template_receipt'),'dimensions':[]})
            else:
                offset=1 if scenario=='l2' else 0
                if s==8+offset:self.tool(s,'mcp__governed__request_confirmation',{'plan_hash':values(body,'plan_hash')})
                elif s==9+offset:self.tool(s,'mcp__governed__execute_approved_query',{'plan_hash':values(body,'plan_hash'),'confirmation_id':values(body,'confirmation_id'),'idempotency_key':'00000000-0000-4000-8000-000000000001'})
                elif s==10+offset:self.text(s,'已核对口径与来源，权威数据和质量回执请见报告。')
                else:raise AssertionError('unexpected loop')
        except Exception as error:
            self.server.errors.append(type(error).__name__);self.send_response(500);self.send_header('Content-Length','0');self.end_headers()


@pytest.mark.parametrize('scenario',['l1','l2','denied'])
def test_actual_sdk_capability_skill_directory_confirm_mcp_qa(tmp_path,scenario):
    server=SlotsGateway(scenario);server.RequestHandlerClass=CapabilityHandler
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        app,source,sem,model=build_app(tmp_path,server.server_port)
        with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
            response=client.post('/api/v1/agent/tasks',json=request_body(source,sem,model),headers=H)
            assert response.status_code==200,response.text;id=response.json()['id']
            if scenario=='denied':
                task=wait_task(client,id)
                assert task['phase']=='FAILED' and not task['sql_executed'] and task['result'] is None
            else:
                task=wait_task(client,id,'AWAITING_CONFIRMATION')
                assert task['query_path']==('L1' if scenario=='l1' else 'L2')
                confirmed=client.post(f'/api/v1/agent/tasks/{id}/confirm',json={'plan_hash':task['plan_hash'],
                    'execution_generation':task['execution_generation'],'confirm_execute':True},headers=H)
                assert confirmed.status_code==200,confirmed.text
                result=wait_task(client,id,'SUCCEEDED')
                assert result['result']['rows']==[[11325]] and result['execution_receipt']['quality_receipt']['status']=='PASS'
                assert app.state.agent.sdk.records[id].capability_gate_active
                assert not any('11325' in json.dumps(request) for request in server.requests)
                assert any('load_approved_skill' in json.dumps(request) for request in server.requests)
            assert not server.errors
            assert app.state.model_provider.budget.summary().reserved_requests==8
    finally:
        server.shutdown();server.server_close();thread.join(10)


def test_insufficient_selection_pipeline_budget_denied_before_plan(tmp_path):
    b,route,_=ready(tmp_path);b.budget.tool_calls=b.budget.max_tool_calls-4
    with pytest.raises(PublicError):b.capability_gate.select(route,'published_metric')
    assert not b.submitted


def test_failed_body_recheck_blocks_publication_receipt(tmp_path):
    b,route,path=ready(tmp_path);select_and_load(b,route);b.query_path='L1'
    assert b.capability_gate.publication_receipt()['skill_body_verified'] is True
    path.write_text('tampered body',encoding='utf-8')
    with pytest.raises(PublicError):b.capability_gate.publication_receipt()


def test_parent_publication_rejects_scope_or_skill_receipt_mismatch(tmp_path):
    from test_sdk_s1_context import setup,start
    from test_agent import AUTH
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        r=await start(sdk,body);sdk._write_config(r)
        r.task.plan_hash='a'*64;r.task.query_path='L1';r.capability_gate_active=True
        value={'model_ref':r.task.model_ref,'model_config_version':r.config_version,'plan_hash':r.task.plan_hash,
               'publication':{'plan_hash':r.task.plan_hash,'query_path':'L1','model_generated_numbers':False}}
        with pytest.raises(PublicError) as missing:sdk._validated_publication(r,value)
        assert missing.value.code=='SDK_CAPABILITY_RECEIPT_REQUIRED'
        value['publication']['capability_receipt']={'scope_hash':'b'*64,'capability_id':'published_metric'}
        with pytest.raises(PublicError) as mismatched:sdk._validated_publication(r,value)
        assert mismatched.value.code=='SDK_CAPABILITY_RECEIPT_INVALID'
        await sdk.close()
    asyncio.run(case())


def test_last_debited_tool_is_not_charged_again_for_automatic_publication(tmp_path):
    b,route,_=ready(tmp_path);select_and_load(b,route)
    b.budget.tool_calls=b.budget.max_tool_calls
    b.capability_gate.check('L1')
    b.budget.tool_calls+=1
    with pytest.raises(PublicError):b.capability_gate.check('L1')
