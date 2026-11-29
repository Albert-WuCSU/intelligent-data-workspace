"""Real SourceStore/SemanticStore/service integration on owned synthetic data.

The runner is disabled here (zero model calls). Existing test_sdk_web_agent
continues to cover the actual isolated SDK CLI + fake gateway + synthetic MCP.
"""
import asyncio
import json
from uuid import uuid4

import pytest
from data_workspace.agent_contracts import AgentRequest, AgentClarify, AgentConfirm
from data_workspace.auth import PublicError
from data_workspace.contracts import AuthContext
from test_agent import AUTH
from test_sdk_web_agent import build_app, request_body


def setup(tmp_path):
    app, source, sem, model = build_app(tmp_path, 1)
    sdk = app.state.agent.sdk
    async def disabled_runner(task_id):
        pass
    sdk._run = disabled_runner
    body = AgentRequest.model_validate({**request_body(source, sem, model, 'Synthetic question'),
                                      'conversation_id':str(uuid4())})
    return app, sdk, body


async def start(sdk, body):
    task = await sdk.start(AUTH, body)
    await sdk.records[task.id].worker
    return sdk.records[task.id]


def test_actual_service_assembles_minimum_context_no_result_or_secret(tmp_path):
    async def case():
        app, sdk, body = await asyncio.to_thread(setup, tmp_path)
        r = await start(sdk, body)
        payload = sdk._validate_s1(r)
        text = json.dumps(payload)
        assert body.question not in text and r.provider_key not in text
        assert 'amount' not in text and 'rows' not in payload and 'history' not in payload
        assert r.s1_bundle.context.binding.owner == sdk._owner(AUTH)
        assert r.s1_bundle.context.binding.conversation_id == body.conversation_id
        assert len(r.s1_bundle.plan.nodes) == 1 and not r.s1_bundle.plan.execution_enabled
        assert all(f.field_ref.startswith('field:') for f in r.s1_bundle.context.allowed_fields)
        assert app.state.model_provider.budget.summary().reserved_requests == 8
        before = app.state.model_provider.budget.summary().model_dump_json()
        assert await sdk._live_binding_valid(r) == (True, None)  # Real MCP describe, no rows.
        assert before == app.state.model_provider.budget.summary().model_dump_json()
        assert r.task.result is None and not r.submitted
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('change', ['model', 'semantic', 'source', 'consent', 'generation', 'owner', 'conversation', 'cancel', 'terminal'])
def test_service_current_binding_and_revocation_fail_closed(tmp_path, change):
    async def case():
        app, sdk, body = await asyncio.to_thread(setup, tmp_path)
        r = await start(sdk, body)
        if change == 'model': app.state.model_enabled = False
        elif change == 'semantic': r.semantic_state_revision += 1
        elif change == 'source':
            with app.state.sources.db() as db:
                db.execute('UPDATE profiles SET enabled=0 WHERE id=?',[r.source_id])
        elif change == 'consent': r.s1_consent_active = False
        elif change == 'generation': sdk.generation = str(uuid4())
        elif change == 'owner': r.owner = 'other-owner'
        elif change == 'conversation': r.task.conversation_id = str(uuid4())
        elif change == 'cancel': await sdk.cancel(AUTH, r.task.id)
        elif change == 'terminal': r.terminal = True
        with pytest.raises(PublicError): sdk._validate_s1(r)
        assert not r.submitted and r.task.result is None
        await sdk.close()
    asyncio.run(case())


def test_clarification_refresh_tombstones_old_context_and_confirmation(tmp_path):
    async def case():
        app, sdk, body = await asyncio.to_thread(setup, tmp_path)
        r = await start(sdk, body)
        old = r.s1_bundle
        cid = str(uuid4());old_plan = 'a'*64
        sdk._read_state = lambda record: None
        r.task.phase = 'NEEDS_CLARIFICATION';r.task.clarification_id=cid
        r.task.plan_hash=old_plan;r.confirmation_id='old-confirmation'
        answer=AgentClarify(clarification_id=cid,request_id=str(uuid4()),execution_generation=sdk.generation,
                           answer='Synthetic scope clarification',accept_model_egress=True)
        (r.runtime_root/r.task.id).mkdir()
        before=app.state.model_provider.budget.summary().model_dump_json()
        await sdk.clarify(AUTH,r.task.id,answer)
        assert r.s1_bundle != old and r.task.plan_hash is None and r.confirmation_id is None
        assert r.s1_bundle.context.consent_ref != old.context.consent_ref
        with pytest.raises(PublicError): sdk._validate_s1(r,bundle=old)
        payload=sdk._validate_s1(r)
        assert answer.answer not in json.dumps(payload)
        assert any(ref['kind']=='clarification' for ref in payload['references'])
        sdk._read_state=lambda record:dict(binding_hash=r.binding_hash,phase='AWAITING_CONFIRMATION',
                                            plan_hash=old_plan,confirmation_id='old-confirmation')
        sdk._sync_state(r)
        assert r.task.plan_hash is None and r.confirmation_id is None and r.task.phase=='PLANNING'
        with pytest.raises(PublicError):
            await sdk.confirm(AUTH,r.task.id,AgentConfirm(plan_hash=old_plan,execution_generation=sdk.generation,confirm_execute=True))
        sdk._read_state=lambda record:None
        await sdk.clarify(AUTH,r.task.id,answer) # Idempotent answer doesn't create consent/budget again.
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        assert not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_private_grant_has_no_http_or_user_supplied_override(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        with pytest.raises(ValueError):
            AgentRequest.model_validate({**body.model_dump(), 'context_grant':{'consent_active':True}})
        r=await start(sdk,body)
        bad=AuthContext(mode='development',tenant_id='other',principal_id='other')
        with pytest.raises(PublicError): sdk._record(bad,r.task.id)
        with pytest.raises(PublicError): sdk.auth(bad)
        assert 's1_bundle' not in r.task.model_dump() and 'context_grant' not in r.task.model_dump()
        await sdk.close()
    asyncio.run(case())


def test_legacy_empty_conversation_is_task_local_not_shared_memory(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);body.conversation_id=''
        r=await start(sdk,body)
        assert r.task.conversation_id==''
        assert r.s1_bundle.context.binding.conversation_id=='task:'+r.task.id
        assert sdk._validate_s1(r)
        await sdk.close()
    asyncio.run(case())


def test_validation_failure_precedes_task_budget_and_worker(tmp_path):
    async def case():
        app,sdk,body=await asyncio.to_thread(setup,tmp_path)
        original=sdk._prepare_s1
        def reject(record):raise PublicError(409,'SDK_CONTEXT_INVALID','synthetic rejection')
        sdk._prepare_s1=reject
        before=app.state.model_provider.budget.summary().model_dump_json()
        with pytest.raises(PublicError): await sdk.start(AUTH,body)
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        assert not sdk.records and not sdk.tasks
        sdk._prepare_s1=original
        await sdk.close()
    asyncio.run(case())


def test_extra_selected_source_does_not_grant_unconsumed_data(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        extra=str(uuid4());body.selected_source_refs.append(extra)
        r=await start(sdk,body)
        assert [s.source_ref for s in r.s1_bundle.context.binding.sources]==[r.source_id]
        assert extra not in json.dumps(sdk._validate_s1(r))
        await sdk.close()
    asyncio.run(case())


def test_live_schema_drift_stops_confirmation_without_duplicate_metadata_call(tmp_path):
    async def case():
        app,sdk,body=await asyncio.to_thread(setup,tmp_path)
        r=await start(sdk,body)
        original=app.state.sources.call
        calls=[]
        async def drift(*args,**kwargs):
            calls.append(args[2])
            data=await original(*args,**kwargs)
            data['metadata']['fields'].append({'name':'synthetic_changed','type':'INTEGER'})
            return data
        app.state.sources.call=drift
        valid,code=await sdk._live_binding_valid(r)
        assert not valid and code=='SEMANTIC_MAPPING_STALE'
        assert calls==['describe_table'] and not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_no_context_grant_is_serialized_into_runner_config(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        r=await start(sdk,body);sdk._write_config(r)
        config=json.loads(r.config_path.read_text(encoding='utf-8'))
        assert 's1_bundle' not in config and 'context_grant' not in config
        assert config['question']==body.question # Existing explicitly-consented path only.
        r.s1_consent_active=False
        with pytest.raises(PublicError):sdk._write_config(r)
        assert not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_consent_revoked_during_clarification_recheck_writes_no_answer(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        r=await start(sdk,body);cid=str(uuid4())
        r.task.phase='NEEDS_CLARIFICATION';r.task.clarification_id=cid
        sdk._read_state=lambda record:None
        async def revoke_during_recheck(record):
            record.s1_consent_active=False
            return True,None
        sdk._live_binding_valid=revoke_during_recheck
        path=r.runtime_root/r.task.id/'clarification.json'
        with pytest.raises(PublicError):
            await sdk.clarify(AUTH,r.task.id,AgentClarify(clarification_id=cid,request_id=str(uuid4()),
                             execution_generation=sdk.generation,answer='Synthetic clarification',accept_model_egress=True))
        assert not path.exists() and not r.clarification_answers and not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_old_plan_publication_cannot_be_revived_after_clarification(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path)
        r=await start(sdk,body);old='a'*64
        r.s1_stale_plan_hashes.add(old)
        with pytest.raises(PublicError) as error:
            sdk._validated_publication(r,{'plan_hash':old})
        assert error.value.code=='AGENT_PLAN_EXPIRED' and r.task.result is None
        await sdk.close()
    asyncio.run(case())
