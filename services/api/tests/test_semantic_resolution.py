"""Industry-neutral S2 gold cases: no model, business rows, or private calendars."""
import json
from datetime import date
import pytest
from pydantic import ValidationError
from data_workspace.semantic_resolution import (
    CalendarPolicy,TemporalIntent,resolve_time,ApprovedCatalog,SlotProposal,resolve_slot,
)


def intent(**updates):
    data=dict(kind='yesterday',reference_now='2026-11-05T20:00:00Z',timezone='Asia/Shanghai',
              calendar_version='synthetic-calendar-v1',data_cutoff_exclusive='2026-11-07')
    return TemporalIntent.model_validate_json(json.dumps({**data,**updates}))


def policy(zone='Asia/Shanghai'):
    return CalendarPolicy(version='synthetic-calendar-v1',timezone=zone,approved=True,data_cutoff_exclusive=date(2026,11,7))


@pytest.mark.parametrize('kind,days,start,end',[
    ('yesterday',None,'2026-11-05','2026-11-06'),('today',None,'2026-11-06','2026-11-07'),
    ('last_complete_days',3,'2026-11-03','2026-11-06')])
def test_local_date_gold_not_host_date(kind,days,start,end):
    r=resolve_time(intent(kind=kind,days=days),policy())
    assert r.status=='resolved' and r.start.isoformat()==start and r.end_exclusive.isoformat()==end
    assert r.timezone=='Asia/Shanghai' and r.start_utc.hour==16


@pytest.mark.parametrize('field,code', [('reference_now','REFERENCE_REQUIRED'),('timezone','TIMEZONE_REQUIRED'),
    ('calendar_version','CALENDAR_REQUIRED'),('data_cutoff_exclusive','CUTOFF_REQUIRED')])
def test_missing_contract_clarifies(field,code):
    assert resolve_time(intent(**{field:None}),policy()).code==code


@pytest.mark.parametrize('updates',[
    dict(reference_now='2026-11-05T00:00:00'),dict(kind='last_complete_days',days=True),
    dict(kind='last_complete_days',days=0),dict(kind='last_complete_days',days=367),
    dict(start='2026-01-01'),dict(kind='explicit_range',start='2026-02-02',end_exclusive='2026-02-01')])
def test_strict_invalid_temporal_intent(updates):
    with pytest.raises(ValidationError):intent(**updates)


def test_calendar_and_timezone_not_auto_approved_or_replaced():
    assert resolve_time(intent(calendar_version='other'),policy()).status=='denied'
    assert resolve_time(intent(timezone='UTC'),policy()).code=='TIMEZONE_NOT_APPROVED'
    assert resolve_time(intent(),policy().model_copy(update={'approved':False})).code=='CALENDAR_NOT_APPROVED'
    assert resolve_time(intent(timezone='invalid/zone'),policy('invalid/zone')).code=='TIMEZONE_UNAVAILABLE'


def test_cutoff_is_not_silently_clipped_and_missing_days_clarify():
    assert resolve_time(intent(data_cutoff_exclusive='2026-11-05'),policy()).code=='DATA_CUTOFF_EXCEEDED'
    assert resolve_time(intent(kind='last_complete_days'),policy()).code=='DAYS_REQUIRED'
    assert resolve_time(intent(kind='explicit_range'),policy()).code=='RANGE_REQUIRED'


@pytest.mark.parametrize('start,end,hours',[('2026-03-08','2026-03-09',23),('2026-11-01','2026-11-02',25)])
def test_dst_civil_day_not_assumed_24_hours(start,end,hours):
    r=resolve_time(intent(kind='explicit_range',start=start,end_exclusive=end,timezone='America/New_York'),policy('America/New_York'))
    assert r.status=='resolved' and (r.end_utc_exclusive-r.start_utc).total_seconds()==hours*3600


def test_leap_year_and_skipped_local_date():
    r=resolve_time(intent(kind='explicit_range',start='2024-02-29',end_exclusive='2024-03-01'),policy())
    assert r.status=='resolved'
    r=resolve_time(intent(kind='explicit_range',start='2011-12-30',end_exclusive='2011-12-31',timezone='Pacific/Apia'),policy('Pacific/Apia'))
    assert r.code=='TIME_BOUNDARY_AMBIGUOUS'


def catalog():
    return ApprovedCatalog.model_validate_json(json.dumps(dict(version='catalog-v1',approved=True,entries=[
        dict(ref='metric-a',kind='metric',evidence_ref='evidence-a'),
        dict(ref='metric-b',kind='metric',evidence_ref='evidence-b'),
        dict(ref='enum-a',kind='enum',parent_ref='dimension-a',evidence_ref='evidence-c')])) )


def proposal(**updates):
    return SlotProposal.model_validate_json(json.dumps(dict(kind='metric',catalog_version='catalog-v1',candidates=['metric-a'],**updates)))


def test_approved_catalog_gold_evidence_from_server_not_model():
    r=resolve_slot(proposal(),catalog())
    assert r.status=='resolved' and r.selected.evidence_ref=='evidence-a' and r.catalog_version=='catalog-v1'
    with pytest.raises(ValidationError):SlotProposal.model_validate_json('{"kind":"metric","catalog_version":"catalog-v1","candidates":["metric-a"],"evidence_ref":"forged"}')


@pytest.mark.parametrize('candidates,code', [([], 'SLOT_REQUIRED'),(['metric-a','metric-b'],'MULTIPLE_CANDIDATES'),
    (['outside'],'CANDIDATE_SCOPE_DENIED'),(['metric-a','outside'],'CANDIDATE_SCOPE_DENIED')])
def test_no_best_guess_or_permission_fallback(candidates,code):
    p=SlotProposal(kind='metric',catalog_version='catalog-v1',candidates=tuple(candidates))
    assert resolve_slot(p,catalog()).code==code


def test_catalog_version_approval_and_enum_parent():
    assert resolve_slot(SlotProposal(kind='metric',catalog_version='old',candidates=('metric-a',)),catalog()).status=='expired'
    assert resolve_slot(proposal(),catalog().model_copy(update={'approved':False})).code=='CATALOG_NOT_APPROVED'
    assert resolve_slot(SlotProposal(kind='enum',catalog_version='catalog-v1',candidates=('enum-a',)),catalog()).code=='PARENT_REQUIRED'
    p=SlotProposal(kind='enum',catalog_version='catalog-v1',candidates=('enum-a',),parent_ref='dimension-a')
    assert resolve_slot(p,catalog()).status=='resolved'
    assert resolve_slot(p.model_copy(update={'parent_ref':'other'}),catalog()).status=='denied'


@pytest.mark.parametrize('field', ['rows','sql','api_key','permission','history'])
def test_no_inline_data_or_authority_fields(field):
    with pytest.raises(ValidationError):TemporalIntent.model_validate_json(json.dumps({**intent().model_dump(mode='json'),field:'synthetic'}))
    with pytest.raises(ValidationError):SlotProposal.model_validate_json(json.dumps({**proposal().model_dump(mode='json'),field:'synthetic'}))


def test_cutoff_claim_cannot_exceed_trusted_policy():
    assert resolve_time(intent(data_cutoff_exclusive='2027-01-01'),policy()).code=='DATA_CUTOFF_NOT_APPROVED'


def test_complete_resolution_cannot_be_manufactured_with_no_evidence():
    from data_workspace.semantic_resolution import TemporalResolution,SlotResolution
    with pytest.raises(ValidationError):TemporalResolution(status='resolved',code='OK')
    with pytest.raises(ValidationError):SlotResolution(status='resolved',code='OK')


def test_reference_conversion_overflow_clarifies():
    assert resolve_time(intent(reference_now='9999-12-31T23:59:59Z'),policy()).code=='RANGE_OUT_OF_BOUNDS'


@pytest.mark.parametrize('zone',['/etc/passwd','../private','Asia/../../private'])
def test_timezone_is_not_a_filesystem_path(zone):
    with pytest.raises(ValidationError):intent(timezone=zone)
