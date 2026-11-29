"""M04-S2 offline deterministic civil-time and approved-catalog resolution.

Trusted policy/catalog come from the server, never model proposals. No natural
language parsing, queries, model calls, calendar defaults or permission grants.
"""
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import Field, model_validator
from .agent_v2_contracts import S1Contract, Ref


ZoneName = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*$")]


class CalendarPolicy(S1Contract):
    version: Ref
    timezone: ZoneName
    approved: bool
    data_cutoff_exclusive: date
    rule: Literal['gregorian_civil_days'] = 'gregorian_civil_days'


class TemporalIntent(S1Contract):
    kind: Literal['explicit_range', 'today', 'yesterday', 'last_complete_days']
    reference_now: datetime | None = None
    timezone: ZoneName | None = None
    calendar_version: Ref | None = None
    data_cutoff_exclusive: date | None = None
    start: date | None = None
    end_exclusive: date | None = None
    days: Annotated[int, Field(ge=1, le=366)] | None = None

    @model_validator(mode='after')
    def valid(self):
        if self.reference_now is not None and self.reference_now.utcoffset() is None:
            raise ValueError('reference_now must be timezone-aware')
        if self.kind == 'explicit_range':
            if self.days is not None:
                raise ValueError('explicit range cannot include relative days')
            if self.start and self.end_exclusive and self.start >= self.end_exclusive:
                raise ValueError('invalid half-open range')
        elif self.start is not None or self.end_exclusive is not None:
            raise ValueError('relative intent cannot include explicit bounds')
        if self.kind != 'last_complete_days' and self.days is not None:
            raise ValueError('days apply only to last_complete_days')
        return self


class TemporalResolution(S1Contract):
    status: Literal['resolved', 'needs_clarification', 'denied']
    code: Literal['OK','REFERENCE_REQUIRED','TIMEZONE_REQUIRED','CALENDAR_REQUIRED','CALENDAR_NOT_APPROVED',
                  'TIMEZONE_NOT_APPROVED','TIMEZONE_UNAVAILABLE','CUTOFF_REQUIRED','DATA_CUTOFF_NOT_APPROVED','RANGE_REQUIRED',
                  'DAYS_REQUIRED','DATA_CUTOFF_EXCEEDED','TIME_BOUNDARY_AMBIGUOUS','RANGE_OUT_OF_BOUNDS']
    start: date | None = None
    end_exclusive: date | None = None
    start_utc: datetime | None = None
    end_utc_exclusive: datetime | None = None
    calendar_version: Ref | None = None
    timezone: ZoneName | None = None
    reference_now: datetime | None = None
    data_cutoff_exclusive: date | None = None

    @model_validator(mode='after')
    def complete(self):
        fields=(self.start,self.end_exclusive,self.start_utc,self.end_utc_exclusive,
                self.calendar_version,self.timezone,self.reference_now,self.data_cutoff_exclusive)
        if self.status=='resolved':
            if self.code!='OK' or any(value is None for value in fields):
                raise ValueError('resolved time requires complete evidence')
            if self.start>=self.end_exclusive or self.start_utc>=self.end_utc_exclusive:
                raise ValueError('resolved time range invalid')
        elif self.code=='OK' or any(value is not None for value in fields):
            raise ValueError('unresolved time cannot publish a resolved range')
        return self


def resolve_time(intent: TemporalIntent, policy: CalendarPolicy) -> TemporalResolution:
    intent = TemporalIntent.model_validate_json(intent.model_dump_json())
    policy = CalendarPolicy.model_validate_json(policy.model_dump_json())
    def stop(code, status='needs_clarification'):
        return TemporalResolution(status=status, code=code)
    if not intent.reference_now: return stop('REFERENCE_REQUIRED')
    if not intent.timezone: return stop('TIMEZONE_REQUIRED')
    if not intent.calendar_version: return stop('CALENDAR_REQUIRED')
    if not policy.approved or policy.version != intent.calendar_version:
        return stop('CALENDAR_NOT_APPROVED','denied')
    if intent.timezone != policy.timezone:
        return stop('TIMEZONE_NOT_APPROVED','denied')
    try: zone = ZoneInfo(policy.timezone)
    except ZoneInfoNotFoundError: return stop('TIMEZONE_UNAVAILABLE')
    if not intent.data_cutoff_exclusive: return stop('CUTOFF_REQUIRED')
    if intent.data_cutoff_exclusive > policy.data_cutoff_exclusive: return stop('DATA_CUTOFF_NOT_APPROVED','denied')
    try: today = intent.reference_now.astimezone(zone).date()
    except (OverflowError, ValueError): return stop('RANGE_OUT_OF_BOUNDS')
    try:
        if intent.kind == 'explicit_range':
            if not intent.start or not intent.end_exclusive: return stop('RANGE_REQUIRED')
            start, end = intent.start, intent.end_exclusive
        elif intent.kind == 'today': start, end = today, today + timedelta(days=1)
        elif intent.kind == 'yesterday': start, end = today - timedelta(days=1), today
        else:
            if intent.days is None: return stop('DAYS_REQUIRED')
            start, end = today - timedelta(days=intent.days), today
    except OverflowError: return stop('RANGE_OUT_OF_BOUNDS')
    if end > intent.data_cutoff_exclusive: return stop('DATA_CUTOFF_EXCEEDED')
    # No silent clipping/UTC-24h assumption. Reject nonexistent/ambiguous local
    # midnight; DST days can legitimately contain 23 or 25 actual hours.
    def boundary(day):
        local = datetime.combine(day,time.min)
        a, b = local.replace(tzinfo=zone,fold=0), local.replace(tzinfo=zone,fold=1)
        if a.utcoffset() != b.utcoffset(): return None
        utc = a.astimezone(timezone.utc)
        if utc.astimezone(zone).replace(tzinfo=None) != local: return None
        return utc
    try: a,b = boundary(start),boundary(end)
    except (OverflowError, ValueError): return stop('RANGE_OUT_OF_BOUNDS')
    if a is None or b is None: return stop('TIME_BOUNDARY_AMBIGUOUS')
    return TemporalResolution(status='resolved',code='OK',start=start,end_exclusive=end,
                              start_utc=a,end_utc_exclusive=b,calendar_version=policy.version,
                              timezone=policy.timezone,reference_now=intent.reference_now,
                              data_cutoff_exclusive=intent.data_cutoff_exclusive)


class CatalogEntry(S1Contract):
    ref: Ref
    kind: Literal['metric','dimension','enum']
    evidence_ref: Ref
    parent_ref: Ref | None = None
    @model_validator(mode='after')
    def parent(self):
        if (self.kind == 'enum') != (self.parent_ref is not None):
            raise ValueError('only enum must declare a parent')
        return self


class ApprovedCatalog(S1Contract):
    version: Ref
    approved: bool
    entries: Annotated[tuple[CatalogEntry,...], Field(max_length=64)]
    @model_validator(mode='after')
    def distinct(self):
        if len({e.ref for e in self.entries}) != len(self.entries):
            raise ValueError('duplicate catalog ref')
        return self


class SlotProposal(S1Contract):
    kind: Literal['metric','dimension','enum']
    catalog_version: Ref
    candidates: Annotated[tuple[Ref,...], Field(max_length=8)] = ()
    parent_ref: Ref | None = None
    @model_validator(mode='after')
    def distinct(self):
        if len(set(self.candidates)) != len(self.candidates):
            raise ValueError('duplicate candidate')
        return self


class SlotResolution(S1Contract):
    status: Literal['resolved','needs_clarification','denied','expired']
    code: Literal['OK','CATALOG_NOT_APPROVED','CATALOG_VERSION_EXPIRED','SLOT_REQUIRED',
                  'CANDIDATE_SCOPE_DENIED','MULTIPLE_CANDIDATES','PARENT_REQUIRED']
    selected: CatalogEntry | None = None
    catalog_version: Ref | None = None

    @model_validator(mode='after')
    def complete(self):
        if self.status=='resolved':
            if self.code!='OK' or self.selected is None or self.catalog_version is None:
                raise ValueError('resolved slot requires approved evidence')
        elif self.code=='OK' or self.selected is not None or self.catalog_version is not None:
            raise ValueError('unresolved slot cannot claim a selection')
        return self


def resolve_slot(proposal: SlotProposal, catalog: ApprovedCatalog) -> SlotResolution:
    proposal = SlotProposal.model_validate_json(proposal.model_dump_json())
    catalog = ApprovedCatalog.model_validate_json(catalog.model_dump_json())
    def stop(status, code): return SlotResolution(status=status,code=code)
    if not catalog.approved: return stop('denied','CATALOG_NOT_APPROVED')
    if catalog.version != proposal.catalog_version: return stop('expired','CATALOG_VERSION_EXPIRED')
    if proposal.kind == 'enum' and proposal.parent_ref is None: return stop('needs_clarification','PARENT_REQUIRED')
    if not proposal.candidates: return stop('needs_clarification','SLOT_REQUIRED')
    entries={e.ref:e for e in catalog.entries}
    for candidate in proposal.candidates:
        entry=entries.get(candidate)
        if not entry or entry.kind!=proposal.kind or entry.parent_ref!=proposal.parent_ref:
            return stop('denied','CANDIDATE_SCOPE_DENIED')
    if len(proposal.candidates)>1: return stop('needs_clarification','MULTIPLE_CANDIDATES')
    return SlotResolution(status='resolved',code='OK',selected=entries[proposal.candidates[0]],catalog_version=catalog.version)
