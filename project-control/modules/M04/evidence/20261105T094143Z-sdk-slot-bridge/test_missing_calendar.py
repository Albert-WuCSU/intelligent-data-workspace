"""Evidence-only real CLI check: absent calendar must wait without inventing authority."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[5]
sys.path[:0]=[str(ROOT/'services/api/src'),str(ROOT/'services/api/tests')]
from test_sdk_slot_bridge import SlotsGateway,AUTH,H,BASE
from test_sdk_web_agent import build_app,request_body,wait_task
from fastapi.testclient import TestClient
import threading
from uuid import uuid4


def test_absent_calendar_asks_only_missing_time_and_cancels_without_execution(tmp_path):
    server=SlotsGateway('time');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        app,source,sem,model=build_app(tmp_path,server.server_port)
        body={**request_body(source,sem,model),'conversation_id':str(uuid4())}
        with TestClient(app,base_url=BASE,client=('127.0.0.1',1)) as client:
            task=client.post('/api/v1/agent/tasks',json=body,headers=H).json();id=task['id']
            waiting=wait_task(client,id,'NEEDS_CLARIFICATION')
            assert server.step==3 and not waiting['sql_executed'] and waiting['result'] is None
            assert '指标已明确' in waiting['clarification']
            assert app.state.agent.sdk.s2.receipts[id].status=='needs_clarification'
            assert id not in app.state.agent.sdk.s2.authorities
            assert client.post(f'/api/v1/agent/tasks/{id}/confirm',json={'plan_hash':'a'*64,
                'execution_generation':waiting['execution_generation'],'confirm_execute':True},headers=H).status_code==409
            client.post(f'/api/v1/agent/tasks/{id}/cancel',json={},headers=H)
            assert not app.state.agent.sdk.records[id].submitted
            assert app.state.model_provider.budget.summary().reserved_requests==8
    finally:
        server.shutdown();server.server_close();thread.join(10)
