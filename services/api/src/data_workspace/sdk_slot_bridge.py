"""Versioned, bounded single-flight IPC for governed S2 slots. No tool paths in payloads."""
import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from typing import Annotated, Literal
from datetime import date
from pydantic import Field,model_validator
from .agent_v2_contracts import S1Contract, Digest, Ref
from .semantic_resolution import TemporalIntent
from .auth import PublicError


class StructuredSlots(S1Contract):
    metric_candidates: Annotated[tuple[Ref,...],Field(max_length=8)] = ()
    dimensions: Annotated[tuple[Ref,...],Field(max_length=3)] = ()
    temporal: TemporalIntent | None = None


class SlotBridgeRequest(S1Contract):
    protocol: Literal['workspace_slots_v1'] = 'workspace_slots_v1'
    id: Annotated[str,Field(pattern=r"^[a-f0-9-]{36}$")]
    binding_hash: Digest
    slots: StructuredSlots


class BridgeDateRange(S1Contract):
    start: date
    end_exclusive: date
    @model_validator(mode='after')
    def order(self):
        if self.start>=self.end_exclusive:raise ValueError('invalid date range')
        return self


class SlotBridgeResponse(S1Contract):
    protocol: Literal['workspace_slots_v1']
    id: Annotated[str,Field(pattern=r"^[a-f0-9-]{36}$")]
    binding_hash: Digest
    status: Literal['resolved','needs_clarification','denied']
    receipt_hash: Digest | None = None
    metric_id: Ref | None = None
    dimensions: Annotated[tuple[Ref,...],Field(max_length=3)] = ()
    time_range: BridgeDateRange | None = None
    question: Annotated[str,Field(min_length=1,max_length=500)] | None = None

    @model_validator(mode='after')
    def complete(self):
        if self.status=='resolved' and (not self.receipt_hash or not self.metric_id or self.question is not None):
            raise ValueError('resolved slots need complete evidence')
        if self.status=='needs_clarification' and (not self.question or self.metric_id or self.time_range is not None):
            raise ValueError('clarification cannot publish a plan')
        return self


def safe_file(path):
    path=Path(path)
    current=path
    while current!=current.parent:
        if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):
            raise PublicError(409,'SDK_SLOT_CHANNEL_UNSAFE','槽位通道不可用，未执行。')
        current=current.parent
    return path


def read_packet(path):
    path=safe_file(path)
    if not path.is_file():return None
    if path.stat().st_size>16384:
        raise PublicError(422,'SDK_SLOT_PACKET_LIMIT','槽位合同超限，未执行。')
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):raise PublicError(422,'SDK_SLOT_PACKET_INVALID','槽位合同无效，未执行。') from None


def write_packet(path,value):
    path=safe_file(path);temporary=safe_file(path.with_suffix('.tmp'))
    encoded=json.dumps(value,ensure_ascii=False)
    if len(encoded.encode())>16384:raise PublicError(422,'SDK_SLOT_PACKET_LIMIT','槽位合同超限。')
    temporary.write_text(encoded,encoding='utf-8');os.replace(temporary,path)


async def exchange(root,binding_hash,slots,timeout):
    packet=SlotBridgeRequest(id=str(uuid.uuid4()),binding_hash=binding_hash,slots=slots)
    write_packet(root/'slots-request.json',packet.model_dump(mode='json'))
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        response=read_packet(root/'slots-response.json')
        if response and response.get('id')==packet.id:
            response=SlotBridgeResponse.model_validate_json(json.dumps(response)).model_dump(mode='json')
            if response.get('protocol')!='workspace_slots_v1' or response.get('binding_hash')!=binding_hash:
                raise PublicError(403,'SDK_SLOT_RESPONSE_INVALID','槽位回执与当前任务不一致。')
            if response.get('status')=='denied':
                raise PublicError(403,'SDK_SLOT_DENIED','槽位权限或版本失效，停止该路径。')
            if response.get('status') not in ('resolved','needs_clarification'):
                raise PublicError(422,'SDK_SLOT_RESPONSE_INVALID','槽位回执状态无效。')
            return response
        await asyncio.sleep(.1)
    raise PublicError(409,'SDK_SLOT_TIMEOUT','槽位落地等待超时，未执行，不自动重试。')
