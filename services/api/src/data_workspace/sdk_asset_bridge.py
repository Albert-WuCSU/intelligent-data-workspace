"""Web-only SDK existing-artifact planning IPC. No rows or grants in tool replies."""
import asyncio
import json
import time
from uuid import uuid4
from typing import Annotated,Literal
from datetime import date
from pydantic import Field,model_validator
from .agent_v2_contracts import S1Contract,Ref,Digest
from .sdk_slot_bridge import read_packet,write_packet
from .auth import PublicError


class AssetBridgeRequest(S1Contract):
    protocol: Literal['workspace_assets_v1'] = 'workspace_assets_v1'
    id: Annotated[str,Field(pattern=r'^[a-f0-9-]{36}$')]
    binding_hash: Digest
    action: Literal['list','propose']
    task_ids: Annotated[tuple[Ref,...],Field(max_length=3)] = ()
    operation: Literal['sum_disjoint','difference','ratio','relative_change'] | None = None

    @model_validator(mode='after')
    def actions(self):
        if self.action=='list' and (self.task_ids or self.operation is not None):raise ValueError('list cannot propose')
        if self.action=='propose' and (len(self.task_ids)<2 or len(set(self.task_ids))!=len(self.task_ids) or self.operation is None):raise ValueError('bounded distinct inputs required')
        return self


class ArtifactContract(S1Contract):
    task_id: Ref
    start: date
    end_exclusive: date
    dimensions: Annotated[tuple[Ref,...],Field(max_length=3)]
    quality: Literal['PASS','WARN']


class AssetBridgeResponse(S1Contract):
    protocol: Literal['workspace_assets_v1']
    id: Ref
    binding_hash: Digest
    status: Literal['available','AWAITING_CONFIRMATION','denied']
    artifacts: Annotated[tuple[ArtifactContract,...],Field(max_length=3)] = ()
    operations: Annotated[tuple[Literal['sum_disjoint','difference','ratio','relative_change'],...],Field(max_length=4)] = ()
    merge_id: Ref | None = None
    plan_hash: Digest | None = None
    @model_validator(mode='after')
    def complete(self):
        if self.status=='AWAITING_CONFIRMATION' and (not self.merge_id or not self.plan_hash):raise ValueError('merge receipt missing')
        if self.status=='available' and (self.merge_id or self.plan_hash):raise ValueError('list cannot approve')
        return self


class MergeBridgeStatus(S1Contract):
    merge_id: Ref
    binding_hash: Digest
    phase: Literal['AWAITING_CONFIRMATION','CHECKING','SUCCEEDED','CANCELLED','EXPIRED','DENIED']
    quality: Literal['PASS','WARN'] | None = None
    receipt_id: Ref | None = None
    @model_validator(mode='after')
    def complete(self):
        if self.phase=='SUCCEEDED' and (not self.quality or not self.receipt_id):raise ValueError('published merge requires QA receipt')
        return self


async def request_assets(root,binding_hash,action,task_ids=(),operation=None,timeout=600):
    packet=AssetBridgeRequest(id=str(uuid4()),binding_hash=binding_hash,action=action,task_ids=tuple(task_ids),operation=operation)
    write_packet(root/'assets-request.json',packet.model_dump(mode='json'))
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        response=read_packet(root/'assets-response.json')
        if response and response.get('id')==packet.id:
            response=AssetBridgeResponse.model_validate_json(json.dumps(response)).model_dump(mode='json')
            if response.get('protocol')!='workspace_assets_v1' or response.get('binding_hash')!=binding_hash:
                raise PublicError(403,'SDK_ASSET_RECEIPT_DENIED','工件回执不属于当前任务。')
            if response.get('status')=='denied':raise PublicError(403,'SDK_ASSET_SCOPE_DENIED','工件或操作未获当前授权，未执行。')
            if action=='list' and response.get('status')=='available':return response
            if action=='propose' and response.get('status')=='AWAITING_CONFIRMATION':return response
            raise PublicError(422,'SDK_ASSET_RECEIPT_INVALID','工件协议回执无效。')
        await asyncio.sleep(.1)
    raise PublicError(409,'SDK_ASSET_TIMEOUT','工件规划超时，未执行，不自动重提。')


async def wait_merge(root,binding_hash,merge_id,timeout):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        response=read_packet(root/'assets-status.json')
        if response and response.get('merge_id')==merge_id:
            response=MergeBridgeStatus.model_validate_json(json.dumps(response)).model_dump(mode='json')
            if response.get('binding_hash')!=binding_hash:raise PublicError(403,'SDK_ASSET_RECEIPT_DENIED','合并回执绑定失效。')
            if response.get('phase')=='SUCCEEDED':
                # Only receipts/status return to model, never data values/rows.
                return {'merge_id':merge_id,'publication_status':'PUBLISHED','quality_status':response['quality'],
                        'receipt_id':response['receipt_id']}
            if response.get('phase') in ('CANCELLED','EXPIRED','DENIED'):
                raise PublicError(409,'SDK_ASSET_MERGE_EXPIRED','合并已取消或工件过期，不重新提交。')
        await asyncio.sleep(.1)
    raise PublicError(409,'SDK_ASSET_CONFIRM_TIMEOUT','合并确认等待超时，不自动计算。')
