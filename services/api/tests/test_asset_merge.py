"""Independent arithmetic/ACL/coverage gold cases, no business rows or models."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
import pytest
from data_workspace.asset_merge import VerifiedAggregateAsset,asset_fingerprint,merge_verified_assets
from data_workspace.auth import PublicError


def asset(id='synthetic-a',start=date(2026,1,1),end=date(2026,1,3),values=('10','20'),**updates):
    a=VerifiedAggregateAsset(id=id,owner='synthetic-owner',authorization_version='auth-v1',source_version='synthetic-source-v1',
        semantic_version='semantic-v1',dimensions=('group',),grain=('row-id',),unit='declared-test-unit',additive=True,
        start=start,end_exclusive=end,rows=tuple(((key,),v) for key,v in zip(('a','b'),values)),execution_status='SUCCEEDED',
        quality_status='PASS',truncated=False,execution_receipt='query-receipt',quality_receipt='qa-receipt',fingerprint='')
    a=replace(a,**updates)
    return replace(a,fingerprint=asset_fingerprint(a))


def merge(op,assets):return merge_verified_assets(op,assets,owner='synthetic-owner',authorization_version='auth-v1')


def test_sum_disjoint_gold_exact_decimal_and_no_average():
    a=asset(values=('0.1','0.2'));b=asset('synthetic-b',date(2026,1,3),date(2026,1,5),values=('0.2','0.3'))
    result=merge('sum_disjoint',(a,b))
    assert result.rows==((('a',),'0.3'),(('b',),'0.5')) and result.quality=='PASS'
    assert result.storage=='backend_only' and not result.causal_claim


@pytest.mark.parametrize('operation,expected',[('difference',('-20','-20')),('relative_change',('-0.6666666666666666666666666667','-0.5'))])
def test_equal_disjoint_period_comparison_gold(operation,expected):
    a=asset();b=asset('synthetic-b',date(2025,12,30),date(2026,1,1),values=('30','40'))
    result=merge(operation,(a,b))
    assert tuple(value for _,value in result.rows)==expected
    assert 'descriptive_not_causal' in result.limitations


def test_ratio_zero_denominator_preserves_partial_warning():
    a=asset();b=asset('synthetic-b',values=('0','10'))
    result=merge('ratio',(a,b))
    assert result.rows==((('a',),None),(('b',),'2')) and result.quality=='WARN'
    assert 'zero_denominator' in result.limitations and result.unit=='dimensionless'


@pytest.mark.parametrize('field,value',[
    ('owner','other'),('authorization_version','auth-v2'),('source_version','other-source'),
    ('semantic_version','other-semantic'),('unit','other-unit'),('dimensions',('other',)),
    ('grain',('other',)),('quality_status','FAIL'),('quality_status','UNKNOWN'),('execution_status','UNKNOWN'),
    ('truncated',True),('execution_receipt',''),('quality_receipt',''),
])
def test_acl_provenance_semantics_and_receipt_failure_no_merge(field,value):
    a=asset();b=asset('synthetic-b',**{field:value})
    with pytest.raises(PublicError):merge('ratio',(a,b))


def test_changed_rows_without_new_fingerprint_refused():
    a=asset();b=replace(asset('synthetic-b'),rows=((('a',),'999'),(('b',),'20')))
    with pytest.raises(PublicError):merge('ratio',(a,b))


@pytest.mark.parametrize('values',[('NaN','2'),('Infinity','2'),('bad','2')])
def test_nonfinite_invalid_values_never_published(values):
    with pytest.raises(PublicError):merge('ratio',(asset(),asset('synthetic-b',values=values)))


def test_key_coverage_or_duplicates_not_silently_zero_filled():
    for rows in (((('a',),'1'),),((('a',),'1'),(('a',),'2'))):
        with pytest.raises(PublicError):merge('ratio',(asset(),asset('synthetic-b',rows=rows)))


@pytest.mark.parametrize('start,end',[(date(2026,1,2),date(2026,1,4)),(date(2026,1,4),date(2026,1,6))])
def test_sum_overlap_or_gap_refused(start,end):
    with pytest.raises(PublicError):merge('sum_disjoint',(asset(),asset('synthetic-b',start,end)))


def test_nonadditive_metrics_cannot_sum_or_compare_naively():
    a=asset(additive=False);b=asset('synthetic-b',date(2026,1,3),date(2026,1,5),additive=False)
    for op in ('sum_disjoint','difference','relative_change'):
        with pytest.raises(PublicError):merge(op,(a,b))


def test_ratio_and_comparison_period_mismatch_refused():
    with pytest.raises(PublicError):merge('ratio',(asset(),asset('synthetic-b',date(2026,1,3),date(2026,1,5))))
    with pytest.raises(PublicError):merge('difference',(asset(),asset('synthetic-b',date(2025,12,29),date(2026,1,1))))


def test_bounded_assets_and_no_arbitrary_formula():
    a=asset()
    for op,assets in [('ratio',(a,)),('ratio',(a,a)),('arbitrary_python',(a,asset('b'))),('ratio',tuple(asset(str(i)) for i in range(5)))]:
        with pytest.raises(PublicError):merge(op,assets)


def test_input_warn_and_empty_result_propagated():
    r=merge('ratio',(asset(rows=(),quality_status='WARN'),asset('synthetic-b',rows=())))
    assert r.quality=='WARN' and r.rows==() and 'empty_result' in r.limitations and 'input_quality_warn' in r.limitations


def test_exponent_resource_budget_and_implicit_float_denied():
    for value in ('1e100000000','9'*100000,1.5):
        with pytest.raises(PublicError):merge('ratio',(asset(),asset('b',values=(value,'2'))))


def test_negative_denominator_warn_not_causal_success():
    result=merge('ratio',(asset(),asset('b',values=('-2','5'))))
    assert result.quality=='WARN' and 'negative_denominator' in result.limitations


def test_allowed_decimal_precision_not_lost_by_global_context():
    from decimal import localcontext
    a=asset(values=('12345678901234567890.123456789012','1'))
    b=asset('b',date(2026,1,3),date(2026,1,5),values=('0.000000000001','1'))
    with localcontext() as hostile:
        hostile.prec=3
        result=merge('sum_disjoint',(a,b))
    assert result.rows[0][1]=='12345678901234567890.123456789013'
