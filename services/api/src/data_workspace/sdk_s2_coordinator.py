"""S2 internal coordinator integration. No client/API supplied authority.

Resolution is task-bound and confirmed plans must match it. The Web SDK tool
bridge invokes this coordinator through bounded server-serviced slot packets.
Calendar/cutoff/enum records must be explicitly provided by a trusted server;
no defaults, result sampling, new authorization or egress are inferred here.
"""
from datetime import datetime
import json
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .agent_v2_contracts import S1Contract, Ref, Digest
from .semantic_resolution import (
    CalendarPolicy, TemporalIntent, TemporalResolution, ApprovedCatalog,
    CatalogEntry, SlotProposal, SlotResolution, resolve_time, resolve_slot,
)
from .sdk_s1_context import current_grant, opaque, digest
from .auth import PublicError


class TemporalAuthority(S1Contract):
    owner: Ref
    semantic_version: Ref
    semantic_hash: Digest
    source_ref: Ref
    source_version: Annotated[int, Field(ge=1)]
    schema_hash: Digest
    version: Ref
    evidence_ref: Ref
    reference_now: datetime
    calendar: CalendarPolicy
    time_column: Annotated[str, Field(min_length=1,max_length=200)]
    @model_validator(mode='after')
    def aware(self):
        if self.reference_now.utcoffset() is None:raise ValueError('aware reference required')
        return self


class ResolutionProposal(S1Contract):
    request_id: Ref
    context_hash: Digest
    metric: SlotProposal
    dimensions: Annotated[tuple[SlotProposal,...],Field(max_length=3)] = ()
    # Only structural intent: authority supplies reference/timezone/calendar/cutoff.
    temporal: TemporalIntent | None = None


class ResolutionReceipt(S1Contract):
    status: Literal['resolved','needs_clarification']
    code: Ref
    context_hash: Digest
    authority_hash: Digest
    catalog_version: Ref
    metric: SlotResolution
    dimensions: tuple[SlotResolution,...]
    temporal: TemporalResolution | None = None
    receipt_hash: Digest


class S2Coordinator:
    def __init__(self, sdk):
        self.sdk=sdk
        # Internal session-only store, no HTTP mutation or production persistence.
        self.authorities: dict[str,TemporalAuthority]={}
        self.receipts: dict[str,ResolutionReceipt]={}
        self.pending: set[str]=set()
        self.proposal_hashes: dict[str,str]={}

    def _current(self, auth, task_id):
        self.sdk.auth(auth)
        record=self.sdk._record(auth,task_id)
        self.sdk._validate_s1(record)
        grant=current_grant(self.sdk,record)
        return record,grant

    def catalog(self, auth, task_id):
        record,grant=self._current(auth,task_id)
        semantic=self.sdk.app.state.semantics.version(auth,record.task.semantic_version_id)
        evidence=opaque('semantic',semantic.id)
        entries=tuple(CatalogEntry(ref=opaque('metric',m.id),kind='metric',evidence_ref=evidence) for m in semantic.contract.metrics)
        # Only existing approved grain fields, not arbitrary metadata columns/enums.
        entries+=tuple(CatalogEntry(ref=opaque('dimension',f),kind='dimension',evidence_ref=evidence) for f in semantic.contract.grain)
        return ApprovedCatalog(version=grant.binding.semantic_hash,approved=True,entries=entries)

    def set_temporal_authority(self, auth, task_id, authority):
        """Trusted-server integration only; not a user-supplied approval endpoint."""
        record,grant=self._current(auth,task_id)
        authority=TemporalAuthority.model_validate_json(authority.model_dump_json())
        self._check_authority(record,grant,authority)
        if record.submitted or record.task.phase in ('VALIDATING','EXECUTING','CHECKING'):
            raise PublicError(409,'SDK_S2_ALREADY_SUBMITTED','执行中不能替换时间合同；不会重提。')
        # Registry replacement makes every old receipt invalid; no silent rebinding.
        self.authorities[task_id]=authority
        self.receipts.pop(task_id,None)
        if task_id in self.pending:self._clear_plan(record)

    def _check_authority(self, record, grant, authority):
        binding=grant.binding
        source=binding.sources[0]
        actual=(binding.owner,binding.semantic_version,binding.semantic_hash,source.source_ref,source.source_version,source.schema_hash)
        declared=(authority.owner,authority.semantic_version,authority.semantic_hash,authority.source_ref,authority.source_version,authority.schema_hash)
        meaning=record.semantic.contract.time
        if actual!=declared or not meaning or meaning.column!=authority.time_column or meaning.timezone!=authority.calendar.timezone or not authority.calendar.approved:
            raise PublicError(403,'SDK_S2_AUTHORITY_DENIED','时间证据与已批准口径/当前来源不一致，未执行。')

    @staticmethod
    def _clear_plan(record):
        if record.task.plan_hash:record.s1_stale_plan_hashes.add(record.task.plan_hash)
        record.task.plan_hash=None;record.task.plan=None;record.task.sql=None;record.confirmation_id=None

    def resolve(self, auth, task_id, proposal):
        record,grant=self._current(auth,task_id)
        proposal=ResolutionProposal.model_validate_json(proposal.model_dump_json())
        if record.submitted or record.task.phase in ('VALIDATING','EXECUTING','CHECKING'):
            raise PublicError(409,'SDK_S2_ALREADY_SUBMITTED','任务已进入执行，不能重新落地或重提。')
        if proposal.request_id!=grant.request_id or proposal.context_hash!=grant.request_hash:
            raise PublicError(409,'SDK_S2_CONTEXT_EXPIRED','上下文已变化，请重新确认本次范围。')
        existing=self.receipts.get(task_id)
        incoming_hash=digest(proposal.model_dump(mode='json'))
        authority=self.authorities.get(task_id)
        expected_authority_hash=digest(authority.model_dump(mode='json')) if proposal.temporal and authority else digest(None)
        if (existing is not None and self.proposal_hashes.get(task_id)==incoming_hash
                and existing.context_hash==grant.request_hash and existing.catalog_version==grant.binding.semantic_hash
                and existing.authority_hash==expected_authority_hash):
            if proposal.temporal and authority:self._check_authority(record,grant,authority)
            return existing
        self.pending.add(task_id);self.receipts.pop(task_id,None);self._clear_plan(record)
        catalog=self.catalog(auth,task_id)
        metric=resolve_slot(proposal.metric,catalog)
        dimensions=tuple(resolve_slot(s,catalog) for s in proposal.dimensions)
        selected_dims=[s.selected.ref for s in dimensions if s.selected]
        if len(set(selected_dims))!=len(selected_dims):
            raise PublicError(403,'SDK_S2_SLOT_DENIED','分组字段重复，不能合并为新的口径。')
        if proposal.metric.kind!='metric' or any(s.kind!='dimension' for s in proposal.dimensions):
            raise PublicError(403,'SDK_S2_SLOT_DENIED','候选类型不在本任务批准范围。')
        for slot in (metric,*dimensions):
            if slot.status in ('denied','expired'):
                # Failed proposals poison old context/plan, never route around denial.
                self.pending.add(task_id);self.receipts.pop(task_id,None);self._clear_plan(record)
                raise PublicError(403,'SDK_S2_SLOT_DENIED','目录候选无权限或版本失效，不尝试其他路径。')
        temporal=None;authority_hash=digest(None)
        if proposal.temporal is not None:
            authority=self.authorities.get(task_id)
            if authority is None:
                temporal=TemporalResolution(status='needs_clarification',code='CALENDAR_REQUIRED')
            else:
                self._check_authority(record,grant,authority)
                authority_hash=digest(authority.model_dump(mode='json'))
                incoming=proposal.temporal
                # Untrusted proposal cannot replace reference, timezone or cutoff.
                expected=dict(reference_now=authority.reference_now,timezone=authority.calendar.timezone,
                              calendar_version=authority.calendar.version,data_cutoff_exclusive=authority.calendar.data_cutoff_exclusive)
                for key,value in expected.items():
                    if getattr(incoming,key) is not None and getattr(incoming,key)!=value:
                        self.pending.add(task_id);self.receipts.pop(task_id,None);self._clear_plan(record)
                        raise PublicError(403,'SDK_S2_AUTHORITY_DENIED','提案不能覆盖受信时间基准/截止或日历。')
                resolved=TemporalIntent.model_validate_json(json.dumps({**incoming.model_dump(mode='json'),**{k:v.isoformat() if hasattr(v,'isoformat') else v for k,v in expected.items()}}))
                temporal=resolve_time(resolved,authority.calendar)
                if temporal.status=='denied':
                    raise PublicError(403,'SDK_S2_AUTHORITY_DENIED','时间合同不在批准范围，未执行。')
        missing=next((s.code for s in (metric,*dimensions) if s.status!='resolved'),None)
        if temporal and temporal.status!='resolved':missing=temporal.code
        payload=dict(status='needs_clarification' if missing else 'resolved',code=missing or 'OK',
                     context_hash=grant.request_hash,authority_hash=authority_hash,catalog_version=catalog.version,
                     metric=metric,dimensions=dimensions,temporal=temporal)
        signature=digest({k:v.model_dump(mode='json') if hasattr(v,'model_dump') else [x.model_dump(mode='json') for x in v] if isinstance(v,tuple) else v for k,v in payload.items()})
        receipt=ResolutionReceipt(**payload,receipt_hash=signature)
        self.pending.add(task_id);self.receipts[task_id]=receipt
        self.proposal_hashes[task_id]=incoming_hash
        self._clear_plan(record)
        if missing:
            record.task.events=(record.task.events+['缺少唯一目录候选或可信时间条件；本次未执行，请补充后再确认。'])[-12:]
        return receipt

    def check_plan(self, record):
        """Called immediately before Web confirmation/publication. No egress."""
        if record.task.id not in self.pending:return
        _,grant=self._current(record.auth,record.task.id)
        receipt=self.receipts.get(record.task.id)
        if receipt is None or receipt.context_hash!=grant.request_hash or receipt.status!='resolved':
            raise PublicError(409,'SDK_S2_RESOLUTION_REQUIRED','时间/目录尚未明确或已变化，请补充后再确认。')
        if receipt.catalog_version!=grant.binding.semantic_hash:
            raise PublicError(409,'SDK_S2_CONTEXT_EXPIRED','口径版本已变化，请重新规划。')
        authority=self.authorities.get(record.task.id)
        if receipt.temporal:
            if authority is None or digest(authority.model_dump(mode='json'))!=receipt.authority_hash:
                raise PublicError(409,'SDK_S2_CONTEXT_EXPIRED','日历/截止证据已变化，旧确认失效。')
            self._check_authority(record,grant,authority)
        plan=record.task.plan
        if plan is None or receipt.metric.selected is None or opaque('metric',plan.metric.id)!=receipt.metric.selected.ref:
            raise PublicError(409,'SDK_S2_PLAN_MISMATCH','执行计划与批准指标不一致，未确认。')
        metric=next((m for m in record.semantic.contract.metrics if m.id==plan.metric.id),None)
        if metric is None or metric.model_dump()!=plan.metric.model_dump() or plan.table!=record.semantic.contract.table_id or plan.schema_hash!=record.warehouse_schema_hash or plan.grain!=record.semantic.contract.grain:
            raise PublicError(409,'SDK_S2_PLAN_MISMATCH','执行合同与批准目录不一致。')
        if [opaque('dimension',d) for d in plan.dimensions]!=[s.selected.ref for s in receipt.dimensions]:
            raise PublicError(409,'SDK_S2_PLAN_MISMATCH','分组字段与已落地范围不一致。')
        if plan.filters:
            raise PublicError(409,'SDK_S2_ENUM_EVIDENCE_REQUIRED','本切片尚无批准枚举值证据，不能用新筛选绕过目录。')
        if receipt.temporal:
            time=receipt.temporal
            # Existing execution compiler only supports approved UTC date bounds.
            if time.timezone!='UTC':
                raise PublicError(409,'SDK_S2_TIME_EXECUTION_UNSUPPORTED','时间可解析但执行适配尚不支持此时区，不转换为成功。')
            if not plan.time_filter or (plan.time_filter.column,plan.time_filter.start,plan.time_filter.end_exclusive)!=(authority.time_column,time.start,time.end_exclusive):
                raise PublicError(409,'SDK_S2_PLAN_MISMATCH','时间范围与受信解析不一致。')
        elif plan.time_filter:
            raise PublicError(409,'SDK_S2_PLAN_MISMATCH','计划添加了未确认时间范围。')

    def clear_for_clarification(self, record):
        self.receipts.pop(record.task.id,None)
        # Keep pending gate active: answering is not permission to skip resolution.
