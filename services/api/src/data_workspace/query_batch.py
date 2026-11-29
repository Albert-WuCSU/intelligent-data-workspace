"""S4 bounded NEW-query coordinator, using original authorized MCP and no model calls.

Server-owned contexts/policies only. An existing SDK task supplies the already
reserved campaign budget; child nodes do not create model requests/reservations.
Explicit batch confirmation authorizes exactly the hash-frozen read-only plans.
Not durable execution, arbitrary SQL, parallel agents or production authentication.
"""
import asyncio
import time
import json
from dataclasses import dataclass,field,replace
from typing import Annotated,Literal
from uuid import uuid4
from pydantic import Field,field_validator,model_validator
from .agent_v2_contracts import S1Contract,Ref,Digest,TaskPlan,TaskNode,OutputContract,PlanBudget
from .sdk_slot_bridge import StructuredSlots
from .sdk_s1_context import current_grant
from .semantic_resolution import TemporalIntent,resolve_time
from .merge_tasks import digest
from .asset_merge import VerifiedAggregateAsset,asset_fingerprint,merge_verified_assets
from .warehouse.aggregate_contract import AggregateRequest,AggregateTime,AggregateResult,schema_hash,compile_aggregate
from .auth import PublicError


def deny(code):raise PublicError(409,code,'多查询计划、授权或执行回执不满足条件；未发布结果，不自动重提。')


def failure_code(error,submitted):
    # AnyIO task groups wrap errors raised inside MCP scopes. Only an entirely
    # homogeneous, bounded group of fixed PublicError codes remains classified;
    # mixed/transport failures stay UNKNOWN and never become safe-to-retry.
    pending=[(error,0)];leaves=[]
    while pending:
        exc,depth=pending.pop()
        if depth>8 or len(pending)+len(leaves)>16:return 'BATCH_QUERY_UNKNOWN' if submitted else 'BATCH_VALIDATION_FAILED'
        if isinstance(exc,BaseExceptionGroup):pending.extend((child,depth+1) for child in exc.exceptions)
        else:leaves.append(exc)
    if leaves and all(isinstance(exc,PublicError) for exc in leaves) and len({exc.code for exc in leaves})==1:
        return leaves[0].code
    return 'BATCH_QUERY_UNKNOWN' if submitted else 'BATCH_VALIDATION_FAILED'


class QueryChild(S1Contract):
    id: Ref
    slots: StructuredSlots


class BatchProposal(S1Contract):
    request_id: Ref
    context_hash: Digest
    queries: Annotated[tuple[QueryChild,...],Field(min_length=2,max_length=3)]
    merge_inputs: Annotated[tuple[Ref,...],Field(min_length=2,max_length=3)]
    operation: Literal['sum_disjoint','difference','ratio','relative_change']
    @model_validator(mode='after')
    def distinct(self):
        ids=[q.id for q in self.queries]
        if len(ids)!=len(set(ids)) or len(set(self.merge_inputs))!=len(self.merge_inputs):raise ValueError('duplicate node/input')
        if set(self.merge_inputs)!=set(ids):raise ValueError('merge inputs must be exact query outputs')
        if 'merge' in ids:raise ValueError('reserved node id')
        if self.operation!='sum_disjoint' and len(ids)!=2:raise ValueError('binary operation arity')
        return self


class BatchConfirm(S1Contract):
    plan_hash: Digest
    generation: Ref
    confirm_queries: Literal[True]
    @field_validator('confirm_queries',mode='before')
    @classmethod
    def explicit(cls,v):
        if v is not True:raise ValueError('explicit confirmation required')
        return v


class BatchTask(S1Contract):
    id: Ref
    parent_task_id: Ref
    generation: Ref
    phase: Literal['AWAITING_CONFIRMATION','EXECUTING','CHECKING','SUCCEEDED','FAILED','UNKNOWN','EXPIRED','CANCELLED']
    plan_hash: Digest
    child_ids: tuple[Ref,...]
    operation: Literal['sum_disjoint','difference','ratio','relative_change']
    merge_order: tuple[Ref,...] = ()
    submitted_children: tuple[Ref,...] = ()
    quality: Literal['PASS','WARN'] | None = None
    rows: tuple[tuple[tuple[str,...],str | None],...] = ()
    unit: str | None = None
    limitations: tuple[str,...] = ()
    receipt: dict | None = None
    error_code: Ref | None = None
    storage: Literal['backend_session_memory'] = 'backend_session_memory'
    model_calls_added: Literal[0] = 0
    query_scopes: tuple[dict,...] = ()


@dataclass
class BatchRecord:
    task: BatchTask
    owner: str
    proposal: BatchProposal
    context_hash: str
    authority_hash: str
    plan: TaskPlan
    requests: dict[str,AggregateRequest]
    initial_tools: int
    initial_metadata: int
    started: float
    deadline: float
    tools_used: int = 0
    metadata_used: int = 0
    cancelled: bool = False
    submitted: set[str] = field(default_factory=set)
    receipts: dict = field(default_factory=dict)
    execution_task: asyncio.Task | None = field(default=None,repr=False)


class QueryBatchCoordinator:
    def __init__(self,sdk):
        self.sdk=sdk;self.generation=str(uuid4());self.records={};self.keys={};self.lock=asyncio.Lock()

    def _parent(self,auth,id):
        self.sdk.auth(auth);parent=self.sdk._record(auth,id)
        if parent.terminal and parent.task.batch_result is None:deny('BATCH_PARENT_FINISHED')
        finalized=parent.terminal or parent.task.batch_result is not None
        if not finalized:
            self.sdk._validate_s1(parent)
        else:
            valid,_=self.sdk._binding_valid(parent)
            if not valid or parent.cancelled or parent.invalidated:deny('BATCH_CONTEXT_EXPIRED')
        if parent.submitted or parent.task.merge_task_id or parent.task.plan is not None:deny('BATCH_PARENT_ALREADY_PLANNED')
        if finalized:
            # Final parent status changes cannot recreate credentials/context;
            # use frozen original grant only after live original binding checks.
            grant=parent.s1_bundle.context
            from .agent_v2_contracts import ContextGrant
            grant=ContextGrant(binding=grant.binding,request_id=parent.body.request_id,
                request_hash=parent.s1_bundle.intent.request_hash,purpose=grant.purpose,consent_ref=grant.consent_ref,
                consent_active=parent.s1_consent_active,allowed_fields=grant.allowed_fields,references=grant.references,
                candidate_refs=(),evidence_refs=(),budget=parent.s1_bundle.plan.budget)
            return parent,grant
        return parent,current_grant(self.sdk,parent)

    def _current(self,auth,record):
        parent,grant=self._parent(auth,record.task.parent_task_id)
        if record.owner!=grant.binding.owner or grant.request_hash!=record.context_hash:deny('BATCH_CONTEXT_EXPIRED')
        authority=self.sdk.s2.authorities.get(parent.task.id)
        if authority is None or digest(authority.model_dump(mode='json'))!=record.authority_hash:deny('BATCH_AUTHORITY_EXPIRED')
        self.sdk.s2._check_authority(parent,grant,authority)
        try:plan=TaskPlan.model_validate_json(record.plan.model_dump_json())
        except (ValueError,TypeError):deny('BATCH_PLAN_CHANGED')
        payload=[plan.model_dump(mode='json'),record.proposal.model_dump(mode='json'),
                 {key:req.model_dump(mode='json') for key,req in record.requests.items()}]
        if digest(payload)!=record.task.plan_hash:deny('BATCH_PLAN_CHANGED')
        if record.task.phase!='SUCCEEDED' and time.monotonic()>record.deadline:deny('BATCH_WALL_BUDGET_EXCEEDED')
        return parent,grant,authority

    def propose(self,auth,parent_id,proposal,*,remaining_tool_calls,remaining_metadata_calls,remaining_wall_seconds):
        from .warehouse.local_file import LocalFileWarehouse
        proposal=BatchProposal.model_validate_json(proposal.model_dump_json())
        parent,grant=self._parent(auth,parent_id)
        if parent.terminal:deny('BATCH_PARENT_FINISHED')
        if proposal.context_hash!=grant.request_hash:deny('BATCH_CONTEXT_EXPIRED')
        if parent.worker is not None and not parent.worker.done() and not parent.batch_tool_paused:deny('BATCH_ACTIVE_MODEL_ADAPTER_REQUIRED')
        key=(grant.binding.owner,parent_id,proposal.request_id)
        if key in self.keys:
            id,hash=self.keys[key]
            if hash!=digest(proposal.model_dump(mode='json')):deny('BATCH_REQUEST_CONFLICT')
            return self.read(auth,id)
        if len(self.records)>=20:deny('BATCH_TASK_CAPACITY')
        if any(r.task.parent_task_id==parent_id and (r.submitted or r.task.phase not in ('CANCELLED','EXPIRED','FAILED')) for r in self.records.values()):deny('BATCH_PARENT_BUSY')
        authority=self.sdk.s2.authorities.get(parent_id)
        if authority is None:deny('BATCH_APPROVED_CALENDAR_REQUIRED')
        self.sdk.s2._check_authority(parent,grant,authority)
        if authority.calendar.timezone!='UTC':deny('BATCH_TIME_ADAPTER_UNSUPPORTED')
        # Shared fixed upper bounds from the original Web SDK regime, no new model turns.
        # Trusted caller must pass an actual remaining-budget snapshot; no
        # guessing SDK use from metadata/IPC packet counts.
        if type(remaining_tool_calls) is not int or not 0<=remaining_tool_calls<=20:
            deny('BATCH_TOOL_BUDGET_UNVERIFIED')
        if type(remaining_metadata_calls) is not int or not len(proposal.queries)<=remaining_metadata_calls<=6:
            deny('BATCH_METADATA_BUDGET_UNVERIFIED')
        if type(remaining_wall_seconds) is not int or not 1<=remaining_wall_seconds<=600:
            deny('BATCH_WALL_BUDGET_UNVERIFIED')
        initial_tools=20-remaining_tool_calls
        if initial_tools+len(proposal.queries)*3+1>20:deny('BATCH_TOOL_BUDGET_EXCEEDED')
        description=LocalFileWarehouse(parent.database).describe(parent.semantic.contract.table_id)
        if schema_hash(description)!=parent.warehouse_schema_hash:deny('BATCH_SCHEMA_EXPIRED')
        requests={};nodes=[];signatures=set()
        for q in proposal.queries:
            slots=q.slots
            if len(slots.metric_candidates)!=1 or slots.temporal is None:deny('BATCH_UNRESOLVED_SLOT')
            metric=next((m for m in parent.semantic.contract.metrics if m.id==slots.metric_candidates[0]),None)
            if metric is None or not set(slots.dimensions)<=set(parent.semantic.contract.grain):deny('BATCH_SCOPE_DENIED')
            if len(set(slots.dimensions))!=len(slots.dimensions):deny('BATCH_DIMENSION_DUPLICATE')
            temporal=slots.temporal
            expected=dict(reference_now=authority.reference_now,timezone=authority.calendar.timezone,
                          calendar_version=authority.calendar.version,data_cutoff_exclusive=authority.calendar.data_cutoff_exclusive)
            for name,value in expected.items():
                if getattr(temporal,name) is not None and getattr(temporal,name)!=value:deny('BATCH_AUTHORITY_OVERRIDE')
            time_intent=TemporalIntent.model_validate_json(json.dumps({**temporal.model_dump(mode='json'),
                **{k:v.isoformat() if hasattr(v,'isoformat') else v for k,v in expected.items()}}))
            resolved=resolve_time(time_intent,authority.calendar)
            if resolved.status!='resolved':deny('BATCH_TIME_UNRESOLVED')
            req=AggregateRequest(table=parent.semantic.contract.table_id,schema_hash=parent.warehouse_schema_hash,
                metric=metric,grain=parent.semantic.contract.grain,dimensions=list(slots.dimensions),
                time_filter=AggregateTime(column=authority.time_column,start=resolved.start,end_exclusive=resolved.end_exclusive))
            signature=digest(req.model_dump(mode='json'))
            if signature in signatures:deny('BATCH_REDUNDANT_QUERY')
            signatures.add(signature);compile_aggregate(req,description);requests[q.id]=req
            nodes.append(TaskNode(id=q.id,operation='query',source_refs=(parent.source_id,),
                output=OutputContract(artifact_ref='result:'+q.id,grain=tuple(req.grain),dimensions=tuple(req.dimensions),
                    unit_ref='unit:'+digest(req.metric.unit),coverage_ref='period:'+digest([resolved.start,resolved.end_exclusive]),schema_ref=req.schema_hash),
                model_tokens=0,tool_calls=3,model_turns=0))
        # Precheck merge scope/period compatibility using empty placeholder values, never manufactured business data.
        dry=[]
        for id in proposal.merge_inputs:
            req=requests[id]
            a=self._asset(parent,grant,req,id,(), 'PASS','pending-confirmation','pending-qa')
            dry.append(a)
        merge_verified_assets(proposal.operation,tuple(dry),owner=grant.binding.owner,authorization_version=self.generation)
        nodes.append(TaskNode(id='merge',operation='ratio' if proposal.operation=='ratio' else 'compare' if len(dry)==2 else 'explain',
            depends_on=proposal.merge_inputs,input_refs=tuple('result:'+id for id in proposal.merge_inputs),
            output=OutputContract(artifact_ref='merged-result',grain=tuple(parent.semantic.contract.grain),unit_ref='merge-unit',coverage_ref='merge-coverage',schema_ref=parent.warehouse_schema_hash),
            model_tokens=0,tool_calls=1,model_turns=0))
        id=str(uuid4());binding=grant.binding.model_copy(update={'task_id':id})
        plan=TaskPlan(binding=binding,intent_hash=digest(proposal.model_dump(mode='json')),context_hash=grant.request_hash,
            budget=PlanBudget(max_nodes=4,model_tokens=1,model_turns=0,tool_calls=20-initial_tools),nodes=tuple(nodes))
        hash=digest([plan.model_dump(mode='json'),proposal.model_dump(mode='json'),{key:req.model_dump(mode='json') for key,req in requests.items()}])
        task=BatchTask(id=id,parent_task_id=parent_id,generation=self.generation,phase='AWAITING_CONFIRMATION',
                       plan_hash=hash,child_ids=tuple(q.id for q in proposal.queries),operation=proposal.operation,merge_order=proposal.merge_inputs,
                       query_scopes=tuple({'id':key,'metric':req.metric.name,'unit':req.metric.unit,'grain':req.grain,'dimensions':req.dimensions,
                           'start':req.time_filter.start.isoformat(),'end_exclusive':req.time_filter.end_exclusive.isoformat()} for key,req in requests.items()))
        parent.query_batch_id=id
        self.records[id]=BatchRecord(task,grant.binding.owner,proposal,grant.request_hash,digest(authority.model_dump(mode='json')),
            plan,requests,initial_tools,6-remaining_metadata_calls,time.monotonic(),time.monotonic()+remaining_wall_seconds,tools_used=initial_tools,metadata_used=6-remaining_metadata_calls)
        self.keys[key]=(id,digest(proposal.model_dump(mode='json')))
        return task

    def _asset(self,parent,grant,req,id,rows,quality,execution_receipt,quality_receipt):
        semantic=digest([parent.task.semantic_version_id,req.metric.model_dump(mode='json'),[f.model_dump(mode='json') for f in req.filters]])
        a=VerifiedAggregateAsset(id=id,owner=grant.binding.owner,authorization_version=self.generation,
            source_version=digest([parent.source_id,parent.source_version,req.schema_hash]),semantic_version=semantic,
            dimensions=tuple(req.dimensions),grain=tuple(req.grain),unit=req.metric.unit,additive=req.metric.additive,
            start=req.time_filter.start,end_exclusive=req.time_filter.end_exclusive,rows=rows,execution_status='SUCCEEDED',
            quality_status=quality,truncated=False,execution_receipt=execution_receipt,quality_receipt=quality_receipt,fingerprint='')
        return replace(a,fingerprint=asset_fingerprint(a))

    def read(self,auth,id):
        self.sdk.auth(auth);r=self.records.get(id)
        if r is None or r.owner!=self.sdk._owner(auth):raise PublicError(404,'BATCH_NOT_FOUND','当前身份不可读取该任务。')
        if r.task.phase in ('AWAITING_CONFIRMATION','SUCCEEDED'):
            try:self._current(auth,r)
            except PublicError:r.task=r.task.model_copy(update={'phase':'EXPIRED','rows':(),'receipt':None})
        return r.task

    def cancel(self,auth,id):
        task=self.read(auth,id);r=self.records[id]
        if task.phase in ('AWAITING_CONFIRMATION','EXECUTING','CHECKING'):
            r.cancelled=True
            r.task=task.model_copy(update={'phase':'UNKNOWN' if r.submitted else 'CANCELLED','rows':(),'receipt':None})
        return r.task

    async def confirm(self,auth,id,body):
        from .warehouse.aggregate_client import AggregateMCPClient
        body=BatchConfirm.model_validate_json(body.model_dump_json())
        async with self.lock:
            task=self.read(auth,id);r=self.records[id]
            if body.plan_hash!=task.plan_hash or body.generation!=self.generation:deny('BATCH_CONFIRM_EXPIRED')
            if task.phase=='SUCCEEDED':return task
            if task.phase!='AWAITING_CONFIRMATION':deny('BATCH_NOT_CONFIRMABLE')
            assets={}
            r.execution_task=asyncio.current_task()
            tools=r.initial_tools
            metadata_calls=r.initial_metadata
            try:
                async with asyncio.timeout(max(.1,r.deadline-time.monotonic())):
                    parent,grant,authority=self._current(auth,r)
                    async with AggregateMCPClient(auth,database=parent.database).connected() as client:
                        for idchild in task.child_ids:
                            if r.cancelled:deny('BATCH_CANCELLED')
                            parent,grant,_=self._current(auth,r)
                            req=r.requests[idchild]
                            tools+=1
                            r.tools_used=tools
                            metadata_calls+=1
                            r.metadata_used=metadata_calls
                            if metadata_calls>6:deny('BATCH_METADATA_BUDGET_EXCEEDED')
                            metadata=await client.call('aggregate_metadata',{'table':req.table})
                            if metadata.get('capability')!='workspace_aggregate_v1' or metadata['metadata']['schema_hash']!=req.schema_hash:deny('BATCH_SCHEMA_EXPIRED')
                            if r.cancelled:deny('BATCH_CANCELLED')
                            self._current(auth,r)
                            if tools+2>20:deny('BATCH_TOOL_BUDGET_EXCEEDED')
                            # Mark before submit so lost response never causes a retry.
                            r.submitted.add(idchild);r.task=r.task.model_copy(update={'phase':'EXECUTING','submitted_children':tuple(sorted(r.submitted))})
                            key=str(uuid4());tools+=1
                            r.tools_used=tools
                            r.receipts[idchild]={'idempotency_key':key,'execution_status':'UNKNOWN'}
                            execution=await client.call('submit_aggregate',{'request':req.model_dump(mode='json'),'idempotency_key':key})
                            r.receipts[idchild].update(execution=execution,execution_status=execution.get('task',{}).get('status','UNKNOWN'))
                            if execution.get('task',{}).get('status')!='SUCCEEDED':deny('BATCH_QUERY_UNKNOWN')
                            tools+=1
                            r.tools_used=tools
                            value=await client.call('aggregate_result',{'task_id':execution['task']['id']})
                            result=AggregateResult.model_validate(value['result'])
                            r.receipts[idchild]['result_hash']=digest(result.model_dump(mode='json'))
                            if (result.unit!=req.metric.unit or result.returned_row_count!=len(result.rows)
                                or len(result.columns)!=len(req.dimensions)+1 or result.columns[-1].get('name')!='metric_value'
                                or [c.get('name') for c in result.columns[:-1]]!=req.dimensions):deny('BATCH_QA_FAILED')
                            rows=[]
                            for row in result.rows:
                                if len(row)!=len(result.columns) or row[-1] is None:deny('BATCH_QA_FAILED')
                                if any(not isinstance(k,(str,int,bool)) for k in row[:-1]):deny('BATCH_QA_FAILED')
                                rows.append((tuple(str(k) for k in row[:-1]),str(row[-1])))
                            assets[idchild]=self._asset(parent,grant,req,idchild,tuple(rows),result.quality,execution['task']['id'],r.receipts[idchild]['result_hash'])
                            if r.cancelled:deny('BATCH_CANCELLED')
                            self._current(auth,r)
                        r.task=r.task.model_copy(update={'phase':'CHECKING'})
                        self._current(auth,r)
                        merged=merge_verified_assets(task.operation,tuple(assets[k] for k in r.proposal.merge_inputs),owner=r.owner,authorization_version=self.generation)
                        if r.cancelled:deny('BATCH_CANCELLED')
                        self._current(auth,r)
                        receipt={'id':str(uuid4()),'status':'PUBLISHED','plan_hash':task.plan_hash,
                            'quality':merged.quality,'input_receipts':{k:v['execution']['task']['id'] for k,v in r.receipts.items()},
                            'result_hash':digest([merged.rows,merged.unit,merged.limitations]),'model_generated_numbers':False,
                            'checks':['current_authorization','schema','full_metric','grain_unit','period','child_QA','merge_QA'],
                            'tool_calls':tools+1,'new_model_calls':0,'extra_budget_reservations':0}
                        r.tools_used=tools+1
                        r.task=r.task.model_copy(update={'phase':'SUCCEEDED','rows':merged.rows,'quality':merged.quality,'unit':merged.unit,
                            'limitations':merged.limitations,'receipt':receipt})
            except asyncio.CancelledError:
                r.cancelled=True;r.task=r.task.model_copy(update={'phase':'UNKNOWN' if r.submitted else 'CANCELLED','rows':(),'receipt':None})
                raise
            except Exception as error:
                code=failure_code(error,bool(r.submitted))
                r.task=r.task.model_copy(update={'phase':'FAILED' if code=='BATCH_QA_FAILED' else 'UNKNOWN' if r.submitted else 'CANCELLED' if r.cancelled else 'EXPIRED',
                    'rows':(),'receipt':None,'error_code':code})
            finally:
                r.execution_task=None
            return r.task


    async def close(self):
        own=[]
        for r in self.records.values():
            if r.execution_task is not None and r.execution_task is not asyncio.current_task() and not r.execution_task.done():
                r.cancelled=True;r.execution_task.cancel();own.append(r.execution_task)
            elif r.task.phase=='AWAITING_CONFIRMATION':
                r.cancelled=True;r.task=r.task.model_copy(update={'phase':'CANCELLED'})
        if own:await asyncio.gather(*own,return_exceptions=True)
