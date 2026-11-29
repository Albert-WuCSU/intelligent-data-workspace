"""Fixed Web-only SDK batch proposal transport and trusted runner budget snapshot.
Snapshot is generated inside tool handler from SdkBudget, never tool input.
"""
import asyncio,json,time
from uuid import uuid4
from typing import Annotated,Literal
from pydantic import Field,model_validator
from .agent_v2_contracts import S1Contract,Ref,Digest
from .query_batch import QueryChild
from .sdk_slot_bridge import read_packet,write_packet
from .auth import PublicError


class ModelBatchSlots(S1Contract):
    queries: Annotated[tuple[QueryChild,...],Field(min_length=2,max_length=3)]
    merge_inputs: Annotated[tuple[Ref,...],Field(min_length=2,max_length=3)]
    operation: Literal['sum_disjoint','difference','ratio','relative_change']


class RunnerBudgetSnapshot(S1Contract):
    tool_calls: Annotated[int,Field(ge=0,le=20)]
    metadata_calls: Annotated[int,Field(ge=0,le=6)]
    model_steps: Annotated[int,Field(ge=0,le=16)]
    deadline_monotonic: float
    skill_hash: Digest
    scope_hash: Digest
    pause: Literal[True]
    @model_validator(mode='after')
    def finite(self):
        import math
        if not math.isfinite(self.deadline_monotonic) or self.deadline_monotonic<=0:raise ValueError('finite deadline required')
        return self


class BatchBridgePacket(S1Contract):
    protocol: Literal['workspace_batch_v1'] = 'workspace_batch_v1'
    id: Annotated[str,Field(pattern=r'^[a-f0-9-]{36}$')]
    binding_hash: Digest
    slots: ModelBatchSlots
    budget: RunnerBudgetSnapshot


class BatchBridgeReply(S1Contract):
    protocol: Literal['workspace_batch_v1']
    id: Ref
    binding_hash: Digest
    status: Literal['AWAITING_CONFIRMATION','denied']
    batch_id: Ref | None = None
    plan_hash: Digest | None = None
    @model_validator(mode='after')
    def complete(self):
        if self.status=='AWAITING_CONFIRMATION' and (not self.batch_id or not self.plan_hash):raise ValueError('missing batch receipt')
        return self


class BatchBridgeStatus(S1Contract):
    batch_id: Ref
    binding_hash: Digest
    phase: Literal['AWAITING_CONFIRMATION','EXECUTING','CHECKING','SUCCEEDED','FAILED','UNKNOWN','EXPIRED','CANCELLED']
    quality: Literal['PASS','WARN'] | None = None
    receipt_id: Ref | None = None
    tool_calls: Annotated[int,Field(ge=0,le=20)]
    metadata_calls: Annotated[int,Field(ge=0,le=6)]
    @model_validator(mode='after')
    def complete(self):
        if self.phase=='SUCCEEDED' and (not self.quality or not self.receipt_id):raise ValueError('missing publication QA')
        return self


async def exchange_batch(root,binding,slots,snapshot):
    packet=BatchBridgePacket(id=str(uuid4()),binding_hash=binding,slots=slots,budget=snapshot)
    write_packet(root/'batch-request.json',packet.model_dump(mode='json'))
    while time.monotonic()<snapshot.deadline_monotonic:
        raw=read_packet(root/'batch-response.json')
        if raw and raw.get('id')==packet.id:
            response=BatchBridgeReply.model_validate_json(json.dumps(raw))
            if response.binding_hash!=binding:raise PublicError(403,'SDK_BATCH_BINDING_DENIED','多查询回执绑定不匹配。')
            if response.status=='denied':raise PublicError(403,'SDK_BATCH_SCOPE_DENIED','多查询范围、日历或预算未获批准。')
            return response
        await asyncio.sleep(.1)
    raise PublicError(409,'SDK_BATCH_TIMEOUT','多查询计划等待超时，未自动提交。')


async def wait_batch(root,binding,id,deadline):
    while time.monotonic()<deadline:
        raw=read_packet(root/'batch-status.json')
        if raw and raw.get('batch_id')==id:
            status=BatchBridgeStatus.model_validate_json(json.dumps(raw))
            if status.binding_hash!=binding:raise PublicError(403,'SDK_BATCH_BINDING_DENIED','多查询回执绑定已失效。')
            if status.phase=='SUCCEEDED':return status
            if status.phase in ('UNKNOWN','FAILED','EXPIRED','CANCELLED'):
                raise PublicError(409,'SDK_BATCH_STOPPED','多查询未完成或已取消，不重提。')
        await asyncio.sleep(.1)
    raise PublicError(409,'SDK_BATCH_TIMEOUT','多查询确认或执行超时，不重提。')
