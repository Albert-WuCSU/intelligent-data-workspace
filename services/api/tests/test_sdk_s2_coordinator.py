"""S2 task-bound integration with actual local stores/MCP and no model calls."""
import asyncio
from datetime import date,datetime,timezone
import json
from uuid import uuid4
import pytest
from data_workspace.agent_contracts import AgentConfirm
from data_workspace.auth import PublicError
from data_workspace.semantic_contracts import PublishInput,SemanticDraftInput,TimeMeaning
from data_workspace.semantic_metadata import read_schema
from data_workspace.semantic_resolution import CalendarPolicy,SlotProposal,TemporalIntent
from data_workspace.sdk_s2_coordinator import TemporalAuthority,ResolutionProposal
from data_workspace.sdk_s1_context import current_grant,opaque
from data_workspace.warehouse.aggregate_contract import AggregateRequest,AggregateTime
from data_workspace.warehouse.local_file import LocalFileWarehouse
from data_workspace.warehouse.aggregate_engine import execute_aggregate
from test_sdk_s1_context import setup,start
from test_agent import AUTH


def setup_time(tmp_path,zone='UTC'):
    app,sdk,body=setup(tmp_path)
    old=app.state.semantics.version(AUTH,body.semantic_version_id)
    data=old.contract.model_dump();data.update(pack_id=old.pack_id,expected_version=old.version,
        time={'column':'created_at','meaning':'synthetic calendar event date','timezone':zone})
    draft=app.state.semantics.draft(AUTH,SemanticDraftInput.model_validate(data))
    schema=asyncio.run(read_schema(app.state.sources,AUTH,old.contract.source_id,'t0'))
    sem=app.state.semantics.publish(AUTH,PublishInput(draft_id=draft.draft_id,validation_id=str(uuid4()),request_id=str(uuid4()),approve_definition=True),draft,schema)
    body.semantic_version_id=sem.id
    return app,sdk,body


def authority(sdk,r,zone='UTC'):
    g=current_grant(sdk,r);b=g.binding;s=b.sources[0]
    return TemporalAuthority(owner=b.owner,semantic_version=b.semantic_version,semantic_hash=b.semantic_hash,
        source_ref=s.source_ref,source_version=s.source_version,schema_hash=s.schema_hash,
        version='synthetic-cutoff-v1',evidence_ref='synthetic-owner-approved-coverage',
        reference_now=datetime(2026,10,11,tzinfo=timezone.utc),time_column='created_at',
        calendar=CalendarPolicy(version='synthetic-calendar-v1',timezone=zone,approved=True,data_cutoff_exclusive=date(2026,10,21)))


def proposal(sdk,r,temporal=True,candidates=None):
    grant=current_grant(sdk,r);catalog=sdk.s2.catalog(AUTH,r.task.id)
    return ResolutionProposal(request_id=grant.request_id,context_hash=grant.request_hash,
        metric=SlotProposal(kind='metric',catalog_version=catalog.version,candidates=tuple(candidates or [opaque('metric','total')])),
        temporal=TemporalIntent(kind='explicit_range',start=date(2026,10,1),end_exclusive=date(2026,10,11)) if temporal else None)


def plan(r,timed=True,dimensions=None):
    return AggregateRequest(table='t0',schema_hash=r.warehouse_schema_hash,metric=r.semantic.contract.metrics[0],
        grain=r.semantic.contract.grain,dimensions=dimensions or [],
        time_filter=AggregateTime(column='created_at',start=date(2026,10,1),end_exclusive=date(2026,10,11)) if timed else None)


def test_resolved_time_and_metric_actual_mcp_check_plan_confirm_and_qa(tmp_path):
    async def case():
        app,sdk,body=await asyncio.to_thread(setup_time,tmp_path)
        r=await start(sdk,body);before=app.state.model_provider.budget.summary().model_dump_json()
        sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r))
        receipt=sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r))
        assert receipt.status=='resolved' and receipt.temporal.start==date(2026,10,1)
        r.task.plan=plan(r);r.task.plan_hash='b'*64;r.confirmation_id='synthetic-confirmation';r.task.phase='AWAITING_CONFIRMATION'
        sdk._read_state=lambda record:None
        assert await sdk._live_binding_valid(r)==(True,None) # actual describe MCP
        sdk.s2.check_plan(r)
        (r.runtime_root/r.task.id).mkdir()
        await sdk.confirm(AUTH,r.task.id,AgentConfirm(plan_hash=r.task.plan_hash,execution_generation=sdk.generation,confirm_execute=True))
        assert r.task.phase=='VALIDATING'
        control=json.loads(r.confirmation_path.read_text(encoding='utf-8'))
        assert control['approved'] is True and control['binding']==r.binding_hash
        result=execute_aggregate(LocalFileWarehouse(r.database),r.task.plan)
        assert result.quality=='PASS' and result.input_rows==150 and result.matched_rows<150
        assert result.full_input_aggregate and not result.truncated # real synthetic execution/QA, not model output
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        assert 'rows' not in receipt.model_dump() and body.question not in receipt.model_dump_json()
        await sdk.close()
    asyncio.run(case())


def test_missing_authority_clarifies_and_cannot_confirm_old_plan(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        r.task.plan_hash='a'*64
        receipt=sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r))
        assert receipt.status=='needs_clarification' and receipt.code=='CALENDAR_REQUIRED'
        assert r.task.plan_hash is None and 'a'*64 in r.s1_stale_plan_hashes
        r.task.plan=plan(r)
        with pytest.raises(PublicError) as error:sdk.s2.check_plan(r)
        assert error.value.code=='SDK_S2_RESOLUTION_REQUIRED' and not r.submitted
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('field,value',[('owner','other'),('source_version',2),('schema_hash','a'*64),('semantic_hash','a'*64),('time_column','amount')])
def test_trusted_time_record_cannot_be_used_for_other_binding(tmp_path,field,value):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        bad=authority(sdk,r).model_copy(update={field:value})
        with pytest.raises(PublicError):sdk.s2.set_temporal_authority(AUTH,r.task.id,bad)
        assert r.task.id not in sdk.s2.authorities and not r.submitted
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('action',['consent','model','source','context','cutoff','clarification'])
def test_receipt_rechecks_current_scope_and_version(tmp_path,action):
    async def case():
        app,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r));sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r));r.task.plan=plan(r)
        if action=='consent':r.s1_consent_active=False
        elif action=='model':app.state.model_enabled=False
        elif action=='source':
            with app.state.sources.db() as db:db.execute('UPDATE profiles SET enabled=0 WHERE id=?',[r.source_id])
        elif action=='context':
            r.clarification_answers[str(uuid4())]=(str(uuid4()),'synthetic answer');sdk._prepare_s1(r)
        elif action=='cutoff':
            old=sdk.s2.authorities[r.task.id]
            sdk.s2.authorities[r.task.id]=old.model_copy(update={'version':'v2'})
        else:sdk.s2.clear_for_clarification(r)
        with pytest.raises(PublicError):sdk.s2.check_plan(r)
        assert not r.submitted
        await sdk.close()
    asyncio.run(case())


@pytest.mark.parametrize('tamper',['metric','range','dimension','table','schema','no-time'])
def test_plan_must_match_resolved_receipt(tmp_path,tamper):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r));sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r));r.task.plan=plan(r)
        if tamper=='metric':r.task.plan.metric.unit='other unit'
        elif tamper=='range':r.task.plan.time_filter.end_exclusive=date(2026,10,12)
        elif tamper=='dimension':r.task.plan.dimensions=['id']
        elif tamper=='table':r.task.plan.table='t1'
        elif tamper=='schema':r.task.plan.schema_hash='a'*64
        else:r.task.plan.time_filter=None
        with pytest.raises(PublicError):sdk.s2.check_plan(r)
        assert not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_candidate_denial_poisons_old_resolution_and_no_fallback(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r,False));r.task.plan=plan(r,False)
        sdk.s2.check_plan(r)
        with pytest.raises(PublicError):sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r,False,['outside-scope']))
        assert r.task.id not in sdk.s2.receipts
        with pytest.raises(PublicError):sdk.s2.check_plan(r)
        await sdk.close()
    asyncio.run(case())


def test_relative_day_uses_fixed_trusted_reference_not_proposal_clock(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path);r=await start(sdk,body)
        sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r))
        p=proposal(sdk,r).model_copy(update={'temporal':TemporalIntent(kind='yesterday')})
        receipt=sdk.s2.resolve(AUTH,r.task.id,p)
        assert receipt.temporal.start==date(2026,10,10) and receipt.temporal.end_exclusive==date(2026,10,11)
        p=p.model_copy(update={'temporal':TemporalIntent(kind='yesterday',reference_now=datetime(2027,1,1,tzinfo=timezone.utc))})
        with pytest.raises(PublicError):sdk.s2.resolve(AUTH,r.task.id,p)
        await sdk.close()
    asyncio.run(case())


def test_non_utc_parses_but_is_not_silently_executed_by_utc_compiler(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup_time,tmp_path,'Asia/Shanghai');r=await start(sdk,body)
        sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r,'Asia/Shanghai'))
        assert sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r)).status=='resolved'
        r.task.plan=plan(r)
        with pytest.raises(PublicError) as error:sdk.s2.check_plan(r)
        assert error.value.code=='SDK_S2_TIME_EXECUTION_UNSUPPORTED'
        await sdk.close()
    asyncio.run(case())


def test_no_time_query_keeps_legacy_flow_without_calendar_or_new_egress(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        r.task.plan=plan(r,False);sdk.s2.check_plan(r) # no S2 scope attached
        assert r.task.id not in sdk.s2.pending
        result=sdk.s2.resolve(AUTH,r.task.id,proposal(sdk,r,False));r.task.plan=plan(r,False)
        sdk.s2.check_plan(r);assert result.status=='resolved'
        sdk._write_config(r);config=json.loads(r.config_path.read_text(encoding='utf-8'))
        assert 'calendar' not in config and 's2_receipt' not in config
        await sdk.close()
    asyncio.run(case())


def test_resolution_repeat_is_idempotent_and_preserves_confirmation(tmp_path):
    async def case():
        app,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        p=proposal(sdk,r,False);receipt=sdk.s2.resolve(AUTH,r.task.id,p)
        r.task.plan=plan(r,False);r.task.plan_hash='a'*64;r.confirmation_id='synthetic-confirmation'
        before=app.state.model_provider.budget.summary().model_dump_json()
        assert sdk.s2.resolve(AUTH,r.task.id,p)==receipt
        assert r.task.plan_hash=='a'*64 and r.confirmation_id=='synthetic-confirmation'
        assert before==app.state.model_provider.budget.summary().model_dump_json()
        await sdk.close()
    asyncio.run(case())


def test_temporal_policy_requires_approved_time_meaning(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        with pytest.raises(PublicError):sdk.s2.set_temporal_authority(AUTH,r.task.id,authority(sdk,r))
        assert not r.submitted
        await sdk.close()
    asyncio.run(case())


def test_duplicate_dimensions_and_missing_enum_evidence_denied(tmp_path):
    from data_workspace.warehouse.aggregate_contract import AggregateFilter
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        p=proposal(sdk,r,False)
        d=SlotProposal(kind='dimension',catalog_version=p.metric.catalog_version,candidates=(opaque('dimension','id'),))
        with pytest.raises(PublicError):sdk.s2.resolve(AUTH,r.task.id,p.model_copy(update={'dimensions':(d,d)}))
        sdk.s2.resolve(AUTH,r.task.id,p)
        r.task.plan=plan(r,False);r.task.plan.filters=[AggregateFilter(column='amount',operator='gte',values=[1])]
        with pytest.raises(PublicError) as error:sdk.s2.check_plan(r)
        assert error.value.code=='SDK_S2_ENUM_EVIDENCE_REQUIRED'
        await sdk.close()
    asyncio.run(case())


def test_no_resolution_changes_after_submission_and_bad_context_rejected(tmp_path):
    async def case():
        _,sdk,body=await asyncio.to_thread(setup,tmp_path);r=await start(sdk,body)
        p=proposal(sdk,r,False)
        with pytest.raises(PublicError):sdk.s2.resolve(AUTH,r.task.id,p.model_copy(update={'context_hash':'a'*64}))
        r.submitted=True
        with pytest.raises(PublicError) as error:sdk.s2.resolve(AUTH,r.task.id,p)
        assert error.value.code=='SDK_S2_ALREADY_SUBMITTED'
        await sdk.close()
    asyncio.run(case())
