"""S4 bounded, model-free arithmetic on caller-verified backend assets only.

No SQL, model, persistence, arbitrary formulas, cross-source JOIN, parallel agent
or publication. Receipts are trusted backend records, not browser proposals.
The eventual asset service must resolve handles/ACL/immutable fingerprints.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
import re
import hashlib
import json
from .auth import PublicError


@dataclass(frozen=True)
class VerifiedAggregateAsset:
    id: str
    owner: str
    authorization_version: str
    source_version: str
    semantic_version: str
    dimensions: tuple[str,...]
    grain: tuple[str,...]
    unit: str
    additive: bool
    start: date
    end_exclusive: date
    rows: tuple[tuple[tuple[str,...],str],...]
    execution_status: str
    quality_status: str
    truncated: bool
    execution_receipt: str
    quality_receipt: str
    fingerprint: str


def asset_fingerprint(asset):
    # All dimensions/values/coverage/provenance bound, not only the input ID.
    data={k:v for k,v in vars(asset).items() if k!='fingerprint'}
    return hashlib.sha256(json.dumps(data,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()


@dataclass(frozen=True)
class AssetMergeResult:
    operation: str
    rows: tuple[tuple[tuple[str,...],str | None],...]
    unit: str
    input_assets: tuple[str,...]
    quality: str
    limitations: tuple[str,...]
    storage: str = 'backend_only'
    causal_claim: bool = False


def _deny(code):raise PublicError(409,code,'数据工件权限、口径或质量证据不满足合并条件，未发布结果。')


def _validated(asset,owner,authorization_version):
    if not isinstance(asset,VerifiedAggregateAsset):_deny('MERGE_ASSET_REQUIRED')
    if asset.owner!=owner or asset.authorization_version!=authorization_version:_deny('MERGE_ACCESS_DENIED')
    if asset.execution_status!='SUCCEEDED' or asset.quality_status not in ('PASS','WARN') or asset.truncated:_deny('MERGE_RECEIPT_DENIED')
    if not asset.execution_receipt or not asset.quality_receipt or asset_fingerprint(asset)!=asset.fingerprint:_deny('MERGE_ASSET_STALE')
    if len(asset.rows)>100 or not asset.grain or not asset.unit or asset.start>=asset.end_exclusive:_deny('MERGE_CONTRACT_INVALID')
    rows={}
    for key,value in asset.rows:
        if not isinstance(key,tuple) or not all(isinstance(k,str) and len(k)<=100 for k in key) or not isinstance(value,str) or not re.fullmatch(r'[+-]?\d{1,20}(?:\.\d{1,12})?',value):_deny('MERGE_VALUE_INVALID')
        if len(key)!=len(asset.dimensions) or key in rows:_deny('MERGE_GRAIN_INVALID')
        try:d=Decimal(value)
        except (InvalidOperation,TypeError,ValueError):_deny('MERGE_VALUE_INVALID')
        if not d.is_finite():_deny('MERGE_VALUE_INVALID')
        rows[key]=d
    return rows


def merge_verified_assets(operation,assets,*,owner,authorization_version):
    if operation not in ('sum_disjoint','difference','ratio','relative_change'):_deny('MERGE_OPERATION_DENIED')
    if not isinstance(assets,tuple) or not 2<=len(assets)<=4:_deny('MERGE_BUDGET_DENIED')
    if operation!='sum_disjoint' and len(assets)!=2:_deny('MERGE_ARITY_INVALID')
    if len({a.id for a in assets if isinstance(a,VerifiedAggregateAsset)})!=len(assets):_deny('MERGE_DUPLICATE_ASSET')
    maps=[_validated(a,owner,authorization_version) for a in assets]
    first=assets[0]
    for a,m in zip(assets[1:],maps[1:]):
        if (a.source_version,a.semantic_version,a.dimensions,a.grain,a.unit)!=(first.source_version,first.semantic_version,first.dimensions,first.grain,first.unit):_deny('MERGE_SEMANTICS_MISMATCH')
        if set(m)!=set(maps[0]):_deny('MERGE_COVERAGE_KEYS_MISMATCH')
    if operation=='sum_disjoint':
        if not all(a.additive for a in assets):_deny('MERGE_NON_ADDITIVE')
        ordered=sorted(assets,key=lambda a:a.start)
        if any(a.end_exclusive!=b.start for a,b in zip(ordered,ordered[1:])):_deny('MERGE_COVERAGE_GAP_OR_OVERLAP')
    elif operation in ('difference','relative_change'):
        a,b=assets
        if not a.additive or not b.additive:_deny('MERGE_NON_ADDITIVE')
        if a.end_exclusive>b.start and b.end_exclusive>a.start:_deny('MERGE_PERIOD_OVERLAP')
        if a.end_exclusive-a.start!=b.end_exclusive-b.start:_deny('MERGE_PERIOD_LENGTH_MISMATCH')
    elif (assets[0].start,assets[0].end_exclusive)!=(assets[1].start,assets[1].end_exclusive):_deny('MERGE_RATIO_PERIOD_MISMATCH')
    warnings=[]
    if any(a.quality_status=='WARN' for a in assets):warnings.append('input_quality_warn')
    rows=[]
    for key in sorted(maps[0]):
        values=[m[key] for m in maps]
        if operation in ('sum_disjoint','difference'):
            with localcontext() as arithmetic:
                arithmetic.prec=64
                result=sum(values,Decimal(0)) if operation=='sum_disjoint' else values[0]-values[1]
        else:
            denominator=values[1]
            if denominator==0:
                rows.append((key,None));warnings.append('zero_denominator');continue
            if denominator<0:warnings.append('negative_denominator')
            with localcontext() as arithmetic:
                arithmetic.prec=28
                result=values[0]/denominator if operation=='ratio' else (values[0]-denominator)/denominator
        rows.append((key,str(result)))
    if not rows:warnings.append('empty_result')
    warnings.append('descriptive_not_causal')
    return AssetMergeResult(operation=operation,rows=tuple(rows),unit='dimensionless' if operation in ('ratio','relative_change') else first.unit,
        input_assets=tuple(a.id for a in assets),quality='WARN' if any(w!='descriptive_not_causal' for w in warnings) else 'PASS',
        limitations=tuple(dict.fromkeys(warnings)))
