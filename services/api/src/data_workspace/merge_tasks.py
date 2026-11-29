"""S4 backend-session artifact registry and bounded merge task coordinator.

Only real published SDK task records can register data, never caller rows/ACL.
No query/model runs, durable state, cross-source join, arbitrary code or download.
"""
import asyncio
from dataclasses import dataclass,replace
from datetime import date
import hashlib
import json
from typing import Annotated,Literal
from uuid import uuid4
from pydantic import Field,field_validator
from .agent_v2_contracts import S1Contract,Ref,Digest,TaskPlan,TaskNode,OutputContract,PlanBudget,Binding,SourceBinding
from .asset_merge import VerifiedAggregateAsset,asset_fingerprint,merge_verified_assets
from .auth import PublicError


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()
def deny(code):raise PublicError(409,code,'已有查询工件、授权或合并口径已变化；未执行新查询、未发布合并结果。')


class MergeRequest(S1Contract):
    request_id: Ref
    conversation_id: Ref
    task_ids: Annotated[tuple[Ref,...],Field(min_length=2,max_length=3)]
    operation: Literal['sum_disjoint','difference','ratio','relative_change']

    @field_validator('task_ids',mode='before')
    @classmethod
    def json_array(cls,v):
        # FastAPI parses JSON into Python lists before strict Pydantic validation.
        return tuple(v) if isinstance(v,list) else v


class MergeConfirm(S1Contract):
    plan_hash: Digest
    generation: Ref
    confirm_merge: Literal[True]
    @field_validator('confirm_merge',mode='before')
    @classmethod
    def explicit(cls,v):
        if v is not True:raise ValueError('explicit merge confirmation required')
        return v


class MergeTask(S1Contract):
    id: Ref
    request_id: Ref
    conversation_id: Ref
    generation: Ref
    phase: Literal['AWAITING_CONFIRMATION','CHECKING','SUCCEEDED','EXPIRED','CANCELLED']
    operation: Literal['sum_disjoint','difference','ratio','relative_change']
    task_ids: tuple[Ref,...]
    plan_hash: Digest
    quality: Literal['PASS','WARN'] | None = None
    rows: tuple[tuple[tuple[str,...],str | None],...] = ()
    dimensions: tuple[str,...] = ()
    unit: str | None = None
    limitations: tuple[str,...] = ()
    receipt: dict | None = None
    storage: Literal['backend_session_memory'] = 'backend_session_memory'
    sql_executed: Literal[False] = False
    model_called: Literal[False] = False


@dataclass(frozen=True)
class RegisteredArtifact:
    handle: str
    task_id: str
    conversation: str
    owner: str
    asset: VerifiedAggregateAsset
    provenance_hash: str


class MergeTaskService:
    def __init__(self,sdk):
        self.sdk=sdk;self.generation=str(uuid4());self.artifacts={};self.tasks={};self.owners={}
        self.plans={};self.inputs={};self.keys={};self.lock=asyncio.Lock()

    def _record(self,auth,id,conversation):
        self.sdk.auth(auth);r=self.sdk._record(auth,id)
        if (r.task.phase!='SUCCEEDED' or not r.task.sql_executed or r.task.result is None
                or not r.task.execution_receipt or not r.s1_consent_active or r.cancelled or r.invalidated
                or r.task.execution_generation!=self.sdk.generation or r.body.conversation_id!=conversation or not conversation):deny('MERGE_TASK_NOT_USABLE')
        ok,_=self.sdk._binding_valid(r)
        if not ok:deny('MERGE_BINDING_EXPIRED')
        return r

    @staticmethod
    def _provenance(r):
        return digest([r.task.plan.model_dump(mode='json') if r.task.plan else None,
                       r.task.result.model_dump(mode='json') if r.task.result else None,r.task.execution_receipt,
                       r.owner,r.source_id,r.source_version,r.semantic_state_revision,r.warehouse_schema_hash,r.config_version])

    def _register(self,auth,id,conversation):
        r=self._record(auth,id,conversation);plan=r.task.plan;result=r.task.result;receipts=r.task.execution_receipt
        if plan is None or plan.time_filter is None:deny('MERGE_EXPLICIT_PERIOD_REQUIRED')
        meaning=r.semantic.contract.time
        if not meaning or meaning.timezone!='UTC' or plan.time_filter.column!=meaning.column:deny('MERGE_TIME_MEANING_DENIED')
        query=receipts.get('query_receipt',{});qa=receipts.get('quality_receipt',{})
        if (query.get('status')!='SUCCEEDED' or query.get('plan_hash')!=r.task.plan_hash or not query.get('query_receipt_id')
                or qa.get('status') not in ('PASS','WARN') or qa.get('status')!=result.quality or not qa.get('quality_receipt_id')
                or not receipts.get('publication_id') or not result.full_input_aggregate or result.truncated
                or result.returned_row_count!=len(result.rows) or result.unit!=plan.metric.unit):deny('MERGE_VALID_RECEIPTS_REQUIRED')
        canonical=next((m for m in r.semantic.contract.metrics if m.id==plan.metric.id),None)
        if canonical is None or canonical.model_dump()!=plan.metric.model_dump():deny('MERGE_METRIC_NOT_CANONICAL')
        if (plan.table!=r.semantic.contract.table_id or plan.schema_hash!=r.warehouse_schema_hash or plan.grain!=r.semantic.contract.grain
                or len(result.columns)!=len(plan.dimensions)+1
                or [c.get('name') for c in result.columns[:-1]]!=plan.dimensions):deny('MERGE_INPUT_CONTRACT_INVALID')
        rows=[]
        for row in result.rows:
            if len(row)!=len(result.columns) or row[-1] is None:deny('MERGE_NULL_OR_INVALID_VALUE')
            if any(not isinstance(k,(str,int,bool)) for k in row[:-1]):deny('MERGE_DIMENSION_INVALID')
            rows.append((tuple(str(k) for k in row[:-1]),str(row[-1])))
        # Complete metric/filter definition and semantic version; not name/unit alone.
        semantic=digest([r.task.semantic_version_id,plan.metric.model_dump(mode='json'),[f.model_dump(mode='json') for f in plan.filters]])
        asset=VerifiedAggregateAsset(id=id,owner=r.owner,authorization_version=self.generation,
            source_version=digest([r.source_id,r.source_version,r.warehouse_schema_hash]),semantic_version=semantic,
            dimensions=tuple(plan.dimensions),grain=tuple(plan.grain),unit=plan.metric.unit,additive=plan.metric.additive,
            start=plan.time_filter.start,end_exclusive=plan.time_filter.end_exclusive,rows=tuple(rows),
            execution_status=query['status'],quality_status=qa['status'],truncated=result.truncated,
            execution_receipt=query['query_receipt_id'],quality_receipt=qa['quality_receipt_id'],fingerprint='')
        asset=replace(asset,fingerprint=asset_fingerprint(asset));provenance=self._provenance(r)
        existing=self.artifacts.get(id)
        if existing:
            if existing.provenance_hash!=provenance or existing.owner!=r.owner:deny('MERGE_INPUT_CHANGED')
            return existing
        if len(self.artifacts)>=60:deny('MERGE_ARTIFACT_CAPACITY')
        registered=RegisteredArtifact('asset:'+str(uuid4()),id,conversation,r.owner,asset,provenance)
        self.artifacts[id]=registered
        return registered

    def _plan(self,auth,body,registered,id):
        r=self._record(auth,body.task_ids[0],body.conversation_id)
        binding=Binding(owner=r.owner,conversation_id=body.conversation_id,task_id=id,execution_generation=self.generation,
            model_ref=r.task.model_ref,model_version=r.config_version,semantic_version=r.task.semantic_version_id,
            semantic_revision=r.semantic_state_revision,semantic_hash=registered[0].asset.semantic_version,
            authorization_version=self.generation,sources=(SourceBinding(source_ref=r.source_id,source_version=r.source_version,schema_hash=r.warehouse_schema_hash),))
        nodes=[]
        for i,a in enumerate(registered):
            nodes.append(TaskNode(id='input:'+str(i),operation='explain',output=OutputContract(artifact_ref=a.handle,
                dimensions=a.asset.dimensions,grain=a.asset.grain,unit_ref='unit:'+digest(a.asset.unit),
                coverage_ref='period:'+digest([a.asset.start,a.asset.end_exclusive]),schema_ref=r.warehouse_schema_hash),
                source_refs=(r.source_id,),model_tokens=0,tool_calls=0,model_turns=0))
        nodes.append(TaskNode(id='merge',operation='ratio' if body.operation=='ratio' else 'compare' if len(registered)==2 else 'explain',
            depends_on=tuple(n.id for n in nodes),input_refs=tuple(a.handle for a in registered),
            output=OutputContract(artifact_ref='merge:'+id,dimensions=registered[0].asset.dimensions,grain=registered[0].asset.grain,
                unit_ref='merge-unit',coverage_ref='merge-coverage',schema_ref=r.warehouse_schema_hash),
            model_tokens=0,tool_calls=0,model_turns=0))
        return TaskPlan(binding=binding,intent_hash=digest(body.model_dump(mode='json')),context_hash=digest([a.provenance_hash for a in registered]),
            budget=PlanBudget(max_nodes=4,model_tokens=1,tool_calls=0,model_turns=0),nodes=tuple(nodes))

    def propose(self,auth,body):
        self.sdk.auth(auth);body=MergeRequest.model_validate_json(body.model_dump_json());owner=self.sdk._owner(auth)
        if len(set(body.task_ids))!=len(body.task_ids):deny('MERGE_DUPLICATE_INPUT')
        key=(owner,body.request_id);hash=digest(body.model_dump(mode='json'))
        if key in self.keys:
            id,old=self.keys[key]
            if hash!=old:deny('MERGE_REQUEST_CONFLICT')
            return self.read(auth,id)
        if len(self.tasks)>=60:deny('MERGE_TASK_CAPACITY')
        if body.operation!='sum_disjoint' and len(body.task_ids)!=2:deny('MERGE_ARITY_INVALID')
        registered=tuple(self._register(auth,id,body.conversation_id) for id in body.task_ids)
        # Deterministic dry check arithmetic and semantic compatibility, no publication.
        merge_verified_assets(body.operation,tuple(a.asset for a in registered),owner=owner,authorization_version=self.generation)
        id=str(uuid4());plan=self._plan(auth,body,registered,id);hashplan=digest([plan.model_dump(mode='json'),body.operation])
        task=MergeTask(id=id,request_id=body.request_id,conversation_id=body.conversation_id,generation=self.generation,
            phase='AWAITING_CONFIRMATION',operation=body.operation,task_ids=body.task_ids,plan_hash=hashplan)
        self.tasks[id]=task;self.owners[id]=owner;self.plans[id]=plan;self.inputs[id]=registered;self.keys[key]=(id,hash)
        return task

    def _validate_plan(self,id):
        try:
            plan=TaskPlan.model_validate_json(self.plans[id].model_dump_json())
            if digest([plan.model_dump(mode='json'),self.tasks[id].operation])!=self.tasks[id].plan_hash:
                deny('MERGE_PLAN_EXPIRED')
            if plan.binding.execution_generation!=self.generation or plan.binding.owner!=self.owners[id]:deny('MERGE_PLAN_EXPIRED')
            if len(plan.nodes)!=len(self.inputs[id])+1 or plan.nodes[-1].input_refs!=tuple(a.handle for a in self.inputs[id]):deny('MERGE_PLAN_EXPIRED')
        except (ValueError,KeyError,TypeError):deny('MERGE_PLAN_EXPIRED')

    def read(self,auth,id):
        self.sdk.auth(auth)
        if id not in self.tasks or self.owners[id]!=self.sdk._owner(auth):raise PublicError(404,'MERGE_TASK_NOT_FOUND','合并任务不在当前会话。')
        task=self.tasks[id]
        if task.phase not in ('EXPIRED','CANCELLED'):
            try:
                self._validate_plan(id)
                for a in self.inputs[id]:
                    r=self._record(auth,a.task_id,task.conversation_id)
                    if self._provenance(r)!=a.provenance_hash:deny('MERGE_INPUT_CHANGED')
            except PublicError:
                task=task.model_copy(update={'phase':'EXPIRED','rows':(),'receipt':None,'quality':None})
                self.tasks[id]=task
        return task

    async def confirm(self,auth,id,body):
        body=MergeConfirm.model_validate_json(body.model_dump_json())
        async with self.lock:
            task=self.read(auth,id)
            if body.generation!=self.generation or body.plan_hash!=task.plan_hash:deny('MERGE_PLAN_EXPIRED')
            if task.phase=='SUCCEEDED':return task
            if task.phase!='AWAITING_CONFIRMATION':deny('MERGE_TASK_EXPIRED')
            for a in self.inputs[id]:
                r=self._record(auth,a.task_id,task.conversation_id)
                from .semantic_metadata import read_schema
                from .warehouse.aggregate_contract import schema_hash
                metadata=await read_schema(self.sdk.app.state.sources,auth,r.source_id,r.semantic.contract.table_id)
                if metadata.fingerprint!=r.semantic_fingerprint or metadata.source_version!=r.source_version:
                    deny('MERGE_SCHEMA_EXPIRED')
                actual=schema_hash({'table':metadata.table_name,'fields':[{'name':c.name,'type':c.data_type} for c in metadata.columns]})
                if actual!=r.warehouse_schema_hash:deny('MERGE_SCHEMA_EXPIRED')
            # Recheck cancellation/revocation/immutable result after awaited metadata.
            task=self.read(auth,id)
            if task.phase!='AWAITING_CONFIRMATION':deny('MERGE_TASK_EXPIRED')
            self._validate_plan(id)
            result=merge_verified_assets(task.operation,tuple(a.asset for a in self.inputs[id]),owner=self.owners[id],authorization_version=self.generation)
            receipt={'id':str(uuid4()),'status':'PUBLISHED','plan_hash':task.plan_hash,'input_fingerprints':[a.asset.fingerprint for a in self.inputs[id]],
                     'quality':result.quality,'checks':['owner','source_schema','metric_filters','grain_unit','coverage','arithmetic','denominator'],
                     'model_generated_numbers':False,'causal_claim':False,'result_hash':digest([result.rows,result.unit,result.limitations])}
            task=task.model_copy(update={'phase':'SUCCEEDED','rows':result.rows,'dimensions':self.inputs[id][0].asset.dimensions,
                'unit':result.unit,'quality':result.quality,'limitations':result.limitations,'receipt':receipt})
            self.tasks[id]=task;return task

    def cancel(self,auth,id):
        task=self.read(auth,id)
        if task.phase=='AWAITING_CONFIRMATION':self.tasks[id]=task.model_copy(update={'phase':'CANCELLED'})
        return self.tasks[id]
