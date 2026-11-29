"""Web task service for the governed Claude Agent SDK runner.

The browser only ever supplies a server-catalog model reference. This service
resolves that reference, freezes the semantic/source/schema binding, reserves
the approved task budget, launches the isolated runner and keeps the existing
confirmation, idempotency, QA and receipt gates at the API boundary.
"""
import asyncio
import hashlib
import json
import os
import shutil
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from .agent_contracts import AgentConfirm, AgentRequest, AgentTask, AgentClarify, AgentClarificationTurn
from .auth import PublicError
from .sdk_dialogue import public_dialogue
from .sdk_s1_context import assemble as assemble_s1, validate_current as validate_s1
from .sdk_s2_coordinator import S2Coordinator, ResolutionProposal
from .sdk_slot_bridge import SlotBridgeRequest, read_packet, write_packet
from .sdk_asset_bridge import AssetBridgeRequest
from .sdk_batch_bridge import BatchBridgePacket
from .semantic_resolution import SlotProposal
from .sdk_s1_context import current_grant, opaque
from .agent_v2_contracts import S1Denied
from .contracts import AuthContext
from .model_routes import resolve_bound_model, resolve_catalog_model
from .semantic_metadata import read_schema
from .warehouse.aggregate_contract import AggregateRequest, AggregateResult, schema_hash

try:  # The SDK package may be absent in a non-SDK deployment; do not fake success.
    from .sdk_agent_runner import (
        APPROVED_SDK_BASE_URL,
        APPROVED_SDK_BASE_URLS,
        REJECTED_MODEL_ALIAS,
        minimal_runner_environment,
    )
    from .sdk_process import SdkProcessLimits, run_sdk_process

    SDK_IMPORT_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only on an unsupported install
    APPROVED_SDK_BASE_URL = ""
    APPROVED_SDK_BASE_URLS = ()
    REJECTED_MODEL_ALIAS = "deepseek-v4-1-flash-261017"
    minimal_runner_environment = None
    SdkProcessLimits = None
    run_sdk_process = None
    SDK_IMPORT_AVAILABLE = False

ENGINE = "claude_agent_sdk_skills_v1"
CONFIRMATION_TIMEOUT_SECONDS = 600
MODEL_WALL_CLOCK_SECONDS = 600
PROCESS_WALL_SECONDS = MODEL_WALL_CLOCK_SECONDS + CONFIRMATION_TIMEOUT_SECONDS + 60

EVENT_LABELS = {
    "TABLES_DISCOVERED": "已列出当前授权单表",
    "FIELDS_DISCOVERED": "已检索实际授权字段",
    "TOPIC_TEMPLATE_LOADED": "已加载批准口径派生的L2单表模板",
    "ROUTE_READY": "Skill路由完成",
    "METADATA_READ": "已读取授权元数据",
    "PLAN_READY": "模型计划已通过确定性字段与指标校验",
    "CLARIFICATION": "需要补充关键口径",
    "CLARIFICATION_LIMIT": "澄清次数已达上限，未执行；请整理口径后新建问题",
    "CLARIFICATION_TIMED_OUT": "澄清等待已超时，未执行；请整理口径后新建问题",
    "CLARIFICATION_ANSWERED": "已收到补充口径，继续同一任务规划",
    "AWAITING_CONFIRMATION": "计划已生成，等待用户确认口径与执行",
    "CONFIRMED": "已获得当前用户确认",
    "EXECUTING": "受治理MCP正在执行完整输入聚合",
    "CHECKING": "收到执行回执，正在校验结果质量",
    "PUBLISHED": "结果已通过执行与质量回执发布",
    "FAILED": "任务未完成，未发布结果",
}


@dataclass
class _SdkTaskRecord:
    owner: str
    auth: AuthContext
    body: AgentRequest
    fingerprint: str
    task: AgentTask
    provider_key: str = field(repr=False, default="")
    provider_endpoint: str = ""
    budget: object = None
    model_id: str = ""
    config_version: str = ""
    semantic: object = None
    source: dict = field(default_factory=dict)
    database: Path | None = None
    source_id: str = ""
    source_version: int = 0
    semantic_state_revision: int = 0
    semantic_fingerprint: str = ""
    warehouse_schema_hash: str = ""
    binding_hash: str = ""
    runtime_root: Path | None = None
    control: Path | None = None
    config_path: Path | None = None
    output_path: Path | None = None
    stdout_path: Path | None = None
    stderr_path: Path | None = None
    state_path: Path | None = None
    confirmation_path: Path | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    budget_ids: list[str] = field(default_factory=list)
    clarification_answers: dict = field(default_factory=dict)
    confirmation_id: str | None = None
    submitted: bool = False
    terminal: bool = False
    invalidated: bool = False
    invalid_reason: str | None = None
    cancelled: bool = False
    worker: asyncio.Task | None = None
    s1_bundle: object = field(default=None, repr=False)
    s1_consent_active: bool = True
    capability_scope_hash: str = ""
    capability_gate_active: bool = False
    query_batch_id: str | None = None
    batch_tool_paused: bool = False
    batch_bridge_ids: set[str] = field(default_factory=set,repr=False)
    model_deadline: float = 0.0
    asset_merge_denied: bool = False
    asset_bridge_ids: set[str] = field(default_factory=set, repr=False)
    slot_bridge_ids: set[str] = field(default_factory=set, repr=False)
    s1_stale_plan_hashes: set[str] = field(default_factory=set, repr=False)
    # D086 question-first: frozen authorized published-semantic scope entries
    # (metadata only) plus the live binding flag once the model binds one.
    scope: list = field(default_factory=list, repr=False)
    bound: bool = False


class SdkWebAgentService:
    def __init__(self, app):
        self.app = app
        self.generation = str(uuid4())
        self.tasks: dict[str, AgentTask] = {}
        self.records: dict[str, _SdkTaskRecord] = {}
        self.keys: dict[tuple[str, str], str] = {}
        self._start_lock = asyncio.Lock()
        self._confirm_lock = asyncio.Lock()
        self._available = SDK_IMPORT_AVAILABLE
        self.s2 = S2Coordinator(self)
        from .merge_tasks import MergeTaskService
        self.merges = MergeTaskService(self)
        from .query_batch import QueryBatchCoordinator
        self.query_batches = QueryBatchCoordinator(self)

    # -- common service surface ------------------------------------------------
    def auth(self, auth):
        self.app.state.semantics.authorize(auth)

    def capabilities(self):
        return {
            "available": self._available,
            "sdk_web_binding": self._available,
            "engines": [ENGINE] if self._available else [],
        }

    def _owner(self, auth):
        return self.app.state.sources.owner(auth)

    def _record(self, auth, task_id):
        record = self.records.get(task_id)
        if record is None or record.owner != self._owner(auth):
            raise PublicError(404, "AGENT_TASK_NOT_FOUND", "任务不在当前本机会话，请不要重提未知执行。")
        return record

    def get(self, auth, task_id):
        self.auth(auth)
        record = self._record(auth, task_id)
        if not record.terminal and not record.invalidated:
            self._invalidate_if_needed(record)
        if record.task.batch_result is not None:
            batch=self.query_batches.read(auth,record.query_batch_id)
            if batch.phase!='SUCCEEDED':record.task.batch_result=None;record.task.phase='EXPIRED'
        if record.task.merged_result is not None:
            merged=self.merges.read(auth,record.task.merge_task_id)
            if merged.phase!='SUCCEEDED':
                record.task.merged_result=None;record.task.phase='EXPIRED'
        return record.task

    def list(self, auth):
        self.auth(auth)
        owner = self._owner(auth)
        result = []
        for record in self.records.values():
            if record.owner != owner:
                continue
            if not record.terminal and not record.invalidated:
                self._invalidate_if_needed(record)
            result.append(self.get(auth,record.task.id))
        return result

    # -- start -----------------------------------------------------------------
    async def start(self, auth, body: AgentRequest):
        self.auth(auth)
        if not self._available:
            raise PublicError(503, "SDK_UNAVAILABLE", "当前部署未安装受控Claude Agent SDK，未启动问数。")
        try:
            if body.conversation_id and str(UUID(body.conversation_id)) != body.conversation_id:
                raise ValueError()
            if str(UUID(body.request_id)) != body.request_id:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise PublicError(422, "AGENT_REQUEST_INVALID", "请求或会话编号无效。") from None
        digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        async with self._start_lock:
            return await self._start_locked(auth, body, digest)

    async def _start_locked(self, auth, body, digest):
        owner = self._owner(auth)
        key = (owner, body.request_id)
        if key in self.keys:
            task_id = self.keys[key]
            record = self.records[task_id]
            if record.fingerprint != digest:
                raise PublicError(409, "AGENT_REQUEST_CONFLICT", "同一编号不能用于不同问题。")
            return record.task
        if len(self.tasks) >= 60:
            raise PublicError(409, "AGENT_CAPACITY", "当前会话任务到达上限，请保存证据后新建后端会话。")
        if any(not record.terminal and record.task.phase in ("PLANNING", "VALIDATING", "EXECUTING", "CHECKING") for record in self.records.values()):
            raise PublicError(409, "AGENT_BUSY", "已有任务处理，请等待。")

        provider = resolve_catalog_model(self.app, body.model_ref)
        if not self._eligible(provider):
            raise PublicError(409, "SDK_MODEL_NOT_ELIGIBLE", "当前模型不在受控SDK问数范围；未调用模型。")
        if body.semantic_version_id is None:
            # D086 question-first: no preselected metric/source; discovery runs
            # inside the owner's frozen authorized published-semantic scope.
            scope = self._discovery_scope(auth)
            value = None
            source = {}
            semantic_fingerprint = ""
            warehouse_hash = ""
            if not body.question.strip() or provider.key in body.question:
                raise PublicError(422, "AGENT_INPUT_INVALID", "请勿在问题中填写密钥或空白。")
        else:
            value = self.app.state.semantics.version(auth, body.semantic_version_id)
            if value.state != "published_recheck_required":
                raise PublicError(409, "SEMANTIC_DISABLED", "请选择启用的最新语义版本。")
            if value.contract.source_id not in body.selected_source_refs:
                raise PublicError(403, "AGENT_SOURCE_DENIED", "语义定义的数据源不在本次选择范围。")
            source = self.app.state.sources.get(auth, value.contract.source_id)
            if not source["enabled"]:
                raise PublicError(409, "SOURCE_DISABLED", "数据源已停用。")
            if source["kind"] != "local_file":
                raise PublicError(409, "AGENT_SOURCE_UNSUPPORTED", "当前受限聚合只支持本机快照MCP；旧HTTP/PG仅导航，不自动扩权。")
            scope = []
            semantic_fingerprint = value.schema_snapshot.fingerprint
            warehouse_hash = schema_hash({
                "table": value.schema_snapshot.table_name,
                "fields": [{"name": column.name, "type": column.data_type} for column in value.schema_snapshot.columns],
            })
            if not body.question.strip() or provider.key in body.question or provider.key in value.contract.model_dump_json():
                raise PublicError(422, "AGENT_INPUT_INVALID", "请勿在问题中填写密钥或空白。")
        budget = provider.budget
        if budget is None or not hasattr(budget, "reserve_sdk_task"):
            raise PublicError(409, "MODEL_BUDGET_UNVERIFIED", "尚无可靠费用控制，未调用模型。")

        task_id = str(uuid4())
        if value is not None:
            binding_hash = self._binding_hash(
                task_id=task_id,
                body=body,
                provider=provider,
                value=value,
                semantic_fingerprint=semantic_fingerprint,
                warehouse_schema_hash=warehouse_hash,
            )
        else:
            binding_hash = self._scope_binding_hash(task_id=task_id, body=body, provider=provider, scope=scope)
        runtime_root = Path(tempfile.mkdtemp(prefix="workspace-sdk-web-")).resolve()
        project_root = Path(__file__).resolve().parents[4]
        if runtime_root == project_root or project_root in runtime_root.parents:
            shutil.rmtree(runtime_root, ignore_errors=True)
            raise PublicError(503, "SDK_RUNTIME_UNSAFE", "SDK运行目录不在项目外，未启动。")
        control = runtime_root / "control"
        control.mkdir(parents=True, exist_ok=False)
        task = AgentTask(
            conversation_id=body.conversation_id,
            id=task_id,
            request_id=body.request_id,
            execution_generation=self.generation,
            phase="PLANNING",
            model_ref=body.model_ref,
            semantic_version_id=body.semantic_version_id,
            engine=ENGINE,
        )
        record = _SdkTaskRecord(
            owner=owner,
            auth=auth,
            body=body,
            fingerprint=digest,
            task=task,
            provider_key=provider.key,
            provider_endpoint=provider.configuration.endpoint,
            budget=budget,
            model_id=provider.configuration.model_id,
            config_version=provider.configuration.version,
            semantic=value,
            source=source,
            database=Path(source["database_path"]) if value is not None else None,
            source_id=value.contract.source_id if value is not None else "",
            source_version=value.schema_snapshot.source_version if value is not None else 0,
            semantic_state_revision=value.state_revision if value is not None else 0,
            semantic_fingerprint=semantic_fingerprint,
            warehouse_schema_hash=warehouse_hash,
            binding_hash=binding_hash,
            scope=scope,
            bound=value is not None,
            runtime_root=runtime_root,
            control=control,
            config_path=control / "config.json",
            output_path=control / "output.json",
            stdout_path=control / "runner-stdout.txt",
            stderr_path=control / "runner-stderr.txt",
            state_path=runtime_root / task_id / "state.json",
            confirmation_path=runtime_root / task_id / "confirmation.json",
            budget_ids=[],
        )
        try:
            self._prepare_s1(record)
            record.budget_ids = await budget.reserve_sdk_task()
        except Exception:
            shutil.rmtree(runtime_root, ignore_errors=True)
            raise
        self.tasks[task_id] = task
        self.records[task_id] = record
        self.keys[key] = task_id
        record.worker = asyncio.create_task(self._run(task_id))
        return task

    @staticmethod
    def _eligible(provider):
        configuration = provider.configuration
        return bool(
            configuration.protocol == "anthropic_messages"
            and configuration.endpoint in {base + "/v1/messages" for base in APPROVED_SDK_BASE_URLS}
            and configuration.model_id != REJECTED_MODEL_ALIAS
            and provider.key
        )

    def _binding_hash(self, *, task_id, body, provider, value, semantic_fingerprint, warehouse_schema_hash):
        payload = {
            "task_id": task_id,
            "model_ref": body.model_ref,
            "model_config_version": provider.configuration.version,
            "model_id": provider.configuration.model_id,
            "semantic_version_id": body.semantic_version_id,
            "semantic_state_revision": value.state_revision,
            "source_id": value.contract.source_id,
            "source_version": value.schema_snapshot.source_version,
            "semantic_fingerprint": semantic_fingerprint,
            "warehouse_schema_hash": warehouse_schema_hash,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def _discovery_scope(self, auth):
        """Frozen authorized scope for question-first tasks (D086).

        Only latest published, enabled semantics on enabled local-file sources
        enter the scope; metadata-only, never rows. Bounded to 8 entries.
        """
        scope = []
        for value in self.app.state.semantics.versions(auth):
            if value.state != "published_recheck_required":
                continue
            try:
                source = self.app.state.sources.get(auth, value.contract.source_id)
            except PublicError:
                continue
            if not source["enabled"] or source["kind"] != "local_file":
                continue
            snapshot = value.schema_snapshot
            scope.append({
                "semantic_version_id": value.id,
                "semantic_state_revision": value.state_revision,
                "semantic_fingerprint": snapshot.fingerprint,
                "semantic_name": value.contract.name,
                "semantic_version": value.version,
                "source_id": source["id"],
                "source_version": source["version"],
                "database": source["database_path"],
                "table": value.contract.table_id,
                "warehouse_schema_hash": schema_hash({
                    "table": snapshot.table_name,
                    "fields": [{"name": column.name, "type": column.data_type} for column in snapshot.columns],
                }),
                "metrics": [metric.model_dump(mode="json") for metric in value.contract.metrics],
                "grain": list(value.contract.grain),
                "time_meaning": value.contract.time.model_dump(mode="json") if value.contract.time else None,
            })
            if len(scope) >= 8:
                break
        return scope

    def _scope_binding_hash(self, *, task_id, body, provider, scope):
        payload = {
            "task_id": task_id,
            "model_ref": body.model_ref,
            "model_config_version": provider.configuration.version,
            "model_id": provider.configuration.model_id,
            "scope": [
                {
                    "semantic_version_id": entry["semantic_version_id"],
                    "semantic_state_revision": entry["semantic_state_revision"],
                    "semantic_fingerprint": entry["semantic_fingerprint"],
                    "source_id": entry["source_id"],
                    "source_version": entry["source_version"],
                    "warehouse_schema_hash": entry["warehouse_schema_hash"],
                }
                for entry in scope
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    # -- runner lifecycle ------------------------------------------------------
    async def _run(self, task_id):
        record = self.records[task_id]
        try:
            self._write_config(record)
            runner_task = asyncio.create_task(asyncio.to_thread(self._run_process, record))
            try:
                while not runner_task.done():
                    await asyncio.sleep(0.1)
                    self._sync_state(record)
                    self._service_slots(record)
                    self._service_assets(record)
                    self._service_batches(record)
                    if not record.terminal and not record.invalidated:
                        self._invalidate_if_needed(record)
                completed = await runner_task
            except asyncio.CancelledError:
                record.cancel_event.set()
                await asyncio.gather(runner_task, return_exceptions=True)
                raise
            self._finish(record, completed)
        except PublicError as exc:
            self._fail(record, exc.code, exc.message)
        except Exception:
            self._fail(record, "SDK_WEB_TASK_FAILED", "SDK问数任务未完成，未发布结果；不自动重试。")
        finally:
            if record.query_batch_id:
                batch=self.query_batches.read(record.auth,record.query_batch_id)
                if batch.phase in ('AWAITING_CONFIRMATION','EXECUTING','CHECKING'):self.query_batches.cancel(record.auth,batch.id)
            record.batch_tool_paused=False
            if record.task.merge_task_id:
                merge=self.merges.read(record.auth,record.task.merge_task_id)
                if merge.phase=='AWAITING_CONFIRMATION':self.merges.cancel(record.auth,merge.id)
            record.terminal = True
            record.provider_key = ""
            if record.runtime_root is not None:
                shutil.rmtree(record.runtime_root, ignore_errors=True)

    def _service_batches(self,record):
        import time
        if record.query_batch_id:
            batch=self.query_batches.read(record.auth,record.query_batch_id)
            core=self.query_batches.records[batch.id]
            write_packet(record.runtime_root/record.task.id/'batch-status.json',{
                'batch_id':batch.id,'binding_hash':record.binding_hash,'phase':batch.phase,
                'quality':batch.quality,'receipt_id':(batch.receipt or {}).get('id'),
                'tool_calls':core.tools_used,'metadata_calls':core.metadata_used})
            if not record.cancelled and not record.terminal:
                record.task.phase='CHECKING' if batch.phase=='SUCCEEDED' else batch.phase
                record.task.plan_hash=batch.plan_hash
                record.task.batch_task_id=batch.id
        raw=read_packet(record.runtime_root/record.task.id/'batch-request.json')
        if raw is None:return
        packet=BatchBridgePacket.model_validate_json(json.dumps(raw))
        if packet.id in record.batch_bridge_ids:return
        if len(record.batch_bridge_ids)>=1:raise PublicError(403,'SDK_BATCH_DUPLICATE','每次模型任务仅允许一个新查询批次。')
        record.batch_bridge_ids.add(packet.id)
        response={'protocol':'workspace_batch_v1','id':packet.id,'binding_hash':record.binding_hash}
        try:
            if record.body.semantic_version_id is None and not record.bound:
                raise PublicError(403,'SDK_SCOPE_UNBOUND','请先通过propose_metric_query绑定唯一已发布口径，再使用该工具。')
            self._validate_s1(record)
            from .sdk_agent_runner import SKILL_VERSION
            import math
            skill=Path(__file__).with_name('sdk_skills')/'data-query'/'SKILL.md'
            budget=packet.budget
            if (packet.binding_hash!=record.binding_hash or record.query_batch_id or record.task.plan is not None or record.submitted
                or budget.scope_hash!=record.capability_scope_hash or budget.skill_hash!=hashlib.sha256(skill.read_bytes()).hexdigest()
                or budget.pause is not True or not math.isfinite(budget.deadline_monotonic)
                or budget.deadline_monotonic>record.model_deadline or budget.deadline_monotonic<=time.monotonic()):
                raise PublicError(403,'SDK_BATCH_SCOPE_DENIED','预算暂停或授权范围不一致。')
            # The fixed tool handler produces the snapshot, not the model schema.
            # Runner waits inside this tool until parent finishes; no model steps
            # or other tools can spend its shared allowance in parallel.
            record.batch_tool_paused=True
            from .query_batch import BatchProposal
            grant=current_grant(self,record)
            slots=packet.slots
            proposal=BatchProposal(request_id=packet.id,context_hash=grant.request_hash,
                queries=slots.queries,merge_inputs=slots.merge_inputs,operation=slots.operation)
            task=self.query_batches.propose(record.auth,record.task.id,proposal,
                remaining_tool_calls=20-budget.tool_calls,remaining_metadata_calls=6-budget.metadata_calls,
                remaining_wall_seconds=int(budget.deadline_monotonic-time.monotonic()))
            record.task.batch_task_id=task.id;record.task.plan_hash=task.plan_hash;record.task.phase='AWAITING_CONFIRMATION'
            response.update(status='AWAITING_CONFIRMATION',batch_id=task.id,plan_hash=task.plan_hash)
            record.task.events=(record.task.events+['模型已提交有界多查询方案，等待逐项口径和整个计划的明确确认。'])[-12:]
        except (PublicError,ValueError,TypeError):
            record.batch_tool_paused=False
            response.update(status='denied')
        write_packet(record.runtime_root/record.task.id/'batch-response.json',response)

    def _service_assets(self,record):
        if record.task.merge_task_id:
            if record.cancelled:return
            task=self.merges.read(record.auth,record.task.merge_task_id)
            write_packet(record.runtime_root/record.task.id/'assets-status.json',{
                'merge_id':task.id,'binding_hash':record.binding_hash,'phase':task.phase,
                'quality':task.quality,'receipt_id':(task.receipt or {}).get('id')})
            if task.phase=='AWAITING_CONFIRMATION':
                record.task.phase='AWAITING_CONFIRMATION'
                record.task.plan_hash=task.plan_hash
        value=read_packet(record.runtime_root/record.task.id/'assets-request.json')
        if value is None:return
        packet=AssetBridgeRequest.model_validate_json(json.dumps(value))
        if packet.id in record.asset_bridge_ids:return
        if len(record.asset_bridge_ids)>=20:raise PublicError(429,'SDK_ASSET_BUDGET','工件工具请求超限。')
        record.asset_bridge_ids.add(packet.id)
        reply={'protocol':'workspace_assets_v1','id':packet.id,'binding_hash':record.binding_hash}
        try:
            if record.body.semantic_version_id is None and not record.bound:
                raise PublicError(403,'SDK_SCOPE_UNBOUND','请先通过propose_metric_query绑定唯一已发布口径，再使用该工具。')
            self._validate_s1(record)
            if (packet.binding_hash!=record.binding_hash or record.submitted or record.query_batch_id or record.task.merge_task_id
                or (packet.action=='propose' and record.task.plan is not None)):
                raise PublicError(403,'SDK_ASSET_SCOPE_DENIED','任务不能新增工件规划。')
            if packet.action=='list':
                candidates=[]
                for previous in self.records.values():
                    if (previous.owner!=record.owner or previous.task.id==record.task.id
                        or previous.body.conversation_id!=record.body.conversation_id
                        or previous.task.semantic_version_id!=record.task.semantic_version_id
                        or previous.source_id!=record.source_id or previous.task.phase!='SUCCEEDED'):continue
                    try:
                        asset=self.merges._register(record.auth,previous.task.id,record.body.conversation_id)
                        candidates.append({'task_id':asset.task_id,'start':asset.asset.start.isoformat(),
                            'end_exclusive':asset.asset.end_exclusive.isoformat(),'dimensions':list(asset.asset.dimensions),
                            'quality':asset.asset.quality_status})
                    except PublicError:continue
                reply.update(status='available',artifacts=candidates[:3],operations=['sum_disjoint','difference','ratio','relative_change'])
            else:
                from .merge_tasks import MergeRequest
                for id in packet.task_ids:
                    source=self._record(record.auth,id)
                    if source.source_id!=record.source_id or source.task.semantic_version_id!=record.task.semantic_version_id:
                        raise PublicError(403,'SDK_ASSET_SCOPE_DENIED','输入工件超出任务语义范围。')
                task=self.merges.propose(record.auth,MergeRequest(request_id=packet.id,
                    conversation_id=record.body.conversation_id,task_ids=packet.task_ids,operation=packet.operation))
                record.task.merge_task_id=task.id;record.task.phase='AWAITING_CONFIRMATION';record.task.plan_hash=task.plan_hash
                record.task.events=(record.task.events+['模型已选择已有工件与合并方式；等待用户确认，不执行新SQL。'])[-12:]
                reply.update(status='AWAITING_CONFIRMATION',merge_id=task.id,plan_hash=task.plan_hash)
        except (PublicError,ValueError,TypeError):
            if packet.action=='propose':
                record.asset_merge_denied=True
            reply.update(status='denied')
        write_packet(record.runtime_root/record.task.id/'assets-response.json',reply)

    def _service_slots(self, record):
        path=record.runtime_root / record.task.id / 'slots-request.json'
        value=read_packet(path)
        if value is None:return
        packet=SlotBridgeRequest.model_validate_json(json.dumps(value))
        if packet.id in record.slot_bridge_ids:return
        if len(record.slot_bridge_ids)>=20:
            raise PublicError(429,'SDK_SLOT_BUDGET','槽位请求已达到任务上限。')
        record.slot_bridge_ids.add(packet.id)
        response={'protocol':'workspace_slots_v1','id':packet.id,'binding_hash':record.binding_hash}
        try:
            if record.body.semantic_version_id is None and not record.bound:
                raise PublicError(403,'SDK_SCOPE_UNBOUND','请先通过propose_metric_query绑定唯一已发布口径，再使用该工具。')
            if packet.binding_hash!=record.binding_hash or record.query_batch_id:
                raise PublicError(403,'SDK_SLOT_DENIED','任务绑定不一致。')
            grant=current_grant(self,record)
            catalog=self.s2.catalog(record.auth,record.task.id)
            slots=packet.slots
            proposal=ResolutionProposal(request_id=grant.request_id,context_hash=grant.request_hash,
                metric=SlotProposal(kind='metric',catalog_version=catalog.version,
                    candidates=tuple(opaque('metric',m) for m in slots.metric_candidates)),
                dimensions=tuple(SlotProposal(kind='dimension',catalog_version=catalog.version,
                    candidates=(opaque('dimension',d),)) for d in slots.dimensions),temporal=slots.temporal)
            receipt=self.s2.resolve(record.auth,record.task.id,proposal)
            response.update(status=receipt.status,receipt_hash=receipt.receipt_hash)
            if receipt.status=='resolved':
                # Echo only explicitly requested, validated IDs and civil-date bounds.
                response.update(metric_id=slots.metric_candidates[0],dimensions=list(slots.dimensions),
                    time_range={'start':receipt.temporal.start.isoformat(),'end_exclusive':receipt.temporal.end_exclusive.isoformat()} if receipt.temporal else None)
                if receipt.temporal and receipt.temporal.timezone!='UTC':
                    raise PublicError(409,'SDK_SLOT_DENIED','执行适配不支持此时区。')
            else:
                response['question']=('指标已明确；日期筛选还缺少该来源的批准日历或数据截止证据，请接入人员确认，或明确改为不筛选日期。'
                    if receipt.metric.status=='resolved' else '请明确要使用的唯一已批准指标；本次尚未执行。')
        except (PublicError,ValueError,TypeError):
            response.update(status='denied')
        write_packet(record.runtime_root/record.task.id/'slots-response.json',response)

    def _prepare_s1(self, record):
        if record.body.semantic_version_id is None and not record.bound:
            # D086 question-first: the S1 bundle is assembled when the model
            # binds one published semantic; until then only scope/owner/consent
            # checks apply and no execution-oriented gate can pass.
            record.s1_bundle = None
            return
        try:
            record.s1_bundle = assemble_s1(self, record)
        except (S1Denied, ValueError, TypeError):
            raise PublicError(409, "SDK_CONTEXT_INVALID", "当前上下文合同不可用，未新增调用；请重新核对授权口径。") from None

    def _validate_s1(self, record, schema=None, bundle=None):
        if record.body.semantic_version_id is None and not record.bound:
            # Unbound discovery: nothing is executable yet, so there is no bound
            # context to validate; binding itself re-resolves from live stores.
            return
        try:
            if record.s1_bundle is None:
                raise S1Denied("S1_CONTEXT_MISSING")
            return validate_s1(self, record, bundle or record.s1_bundle, schema)
        except (S1Denied, ValueError, TypeError):
            raise PublicError(409, "SDK_CONTEXT_EXPIRED", "上下文、同意或版本已变化；旧计划不可复用。") from None

    def _write_config(self, record):
        self._validate_s1(record)
        if minimal_runner_environment is None:
            raise PublicError(503, "SDK_UNAVAILABLE", "受控SDK不可用，未启动。")
        semantic = record.semantic
        time_meaning = semantic.contract.time.model_dump(mode="json") if semantic is not None and semantic.contract.time else None
        test_base = getattr(self.app.state, "sdk_web_test_base_url", None)
        base_url = test_base or self._base_url(record)
        import time
        record.model_deadline=time.monotonic()+MODEL_WALL_CLOCK_SECONDS
        if record.s1_bundle is not None:
            record.capability_scope_hash=hashlib.sha256(record.s1_bundle.context.model_dump_json().encode()).hexdigest()
        else:
            # D086 question-first: the capability scope covers the whole frozen
            # authorized discovery scope until one semantic is bound.
            record.capability_scope_hash=hashlib.sha256(json.dumps(record.scope, sort_keys=True, default=str).encode()).hexdigest()
        first = record.scope[0] if record.scope else None
        config = {
            "database": str(record.database) if record.database is not None else (first["database"] if first else ""),
            "question": record.body.question,
            "base_url": base_url,
            "runtime_root": str(record.runtime_root),
            "task_id": record.task.id,
            "model": record.model_id,
            "mode": "web_catalog",
            "auto_confirm_fixture": False,
            "wall_clock_seconds": MODEL_WALL_CLOCK_SECONDS,
            "model_ref": record.body.model_ref,
            "model_config_version": record.config_version,
            "semantic_version_id": record.body.semantic_version_id or "",
            "semantic_state_revision": record.semantic_state_revision,
            "source_id": record.source_id,
            "source_version": record.source_version,
            "semantic_fingerprint": record.semantic_fingerprint,
            "warehouse_schema_hash": record.warehouse_schema_hash,
            "table": semantic.contract.table_id if semantic is not None else (first["table"] if first else ""),
            "metrics": [metric.model_dump(mode="json") for metric in semantic.contract.metrics] if semantic is not None else ([m for m in (first["metrics"] if first else [])]),
            "grain": semantic.contract.grain if semantic is not None else list(first["grain"] if first else ["id"]),
            "time_meaning": time_meaning,
            "binding_hash": record.binding_hash,
            "idempotency_key": record.body.request_id,
            "confirmation_timeout_seconds": CONFIRMATION_TIMEOUT_SECONDS,
            "test_gateway": bool(test_base),
            "structured_slot_bridge": True,
            "capability_scope_hash": record.capability_scope_hash,
            "asset_bridge": True,
            "batch_bridge": True,
            "model_deadline": record.model_deadline,
        }
        if record.body.semantic_version_id is None and not record.bound:
            config["scope"] = record.scope
            config["question_first"] = True
        record.config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    def _base_url(self, record):
        endpoint = record.provider_endpoint
        if endpoint.endswith("/v1/messages"):
            return endpoint[: -len("/v1/messages")]
        return endpoint

    def _run_process(self, record):
        env = minimal_runner_environment(
            record.control / "outer-home",
            record.control / "outer-config",
            record.control / "outer-temp",
        )
        env["SDK_WEB_AUTH_TOKEN"] = record.provider_key
        if getattr(self.app.state, "sdk_web_test_base_url", None):
            env["SDK_WEB_TEST"] = "1"
        limits = SdkProcessLimits(wall_seconds=PROCESS_WALL_SECONDS, cpu_seconds=600)
        return run_sdk_process(
            record.config_path,
            record.output_path,
            record.stdout_path,
            record.stderr_path,
            env,
            limits,
            record.cancel_event,
        )

    def _sync_state(self, record):
        value = self._read_state(record)
        if value is None:
            return
        if value.get("binding_hash") != record.binding_hash:
            return
        # D086: a question-first task reports its bound semantic/source from the
        # subprocess; the service re-resolves and re-validates from its own
        # stores before adopting the binding. The subprocess only sends IDs.
        bound_id = value.get("bound_semantic_version_id")
        if (record.body.semantic_version_id is None and isinstance(bound_id, str) and bound_id
                and record.task.semantic_version_id != bound_id):
            self._bind_record_semantic(record, bound_id, value.get("bound_source_id"))
            if record.invalidated:
                return
        record.submitted = bool(value.get("submitted"))
        record.capability_gate_active = record.capability_gate_active or value.get("capability_gate_active") is True
        record.confirmation_id = value.get("confirmation_id") or record.confirmation_id
        if value.get("query_path") in ("L1", "L2", "L3", None):
            record.task.query_path = value.get("query_path")
        if "plan_hash" in value:
            record.task.plan_hash = value["plan_hash"]
        if "plan" in value:
            try:
                record.task.plan = AggregateRequest.model_validate(value["plan"]) if value["plan"] else None
            except (ValueError, TypeError):
                record.task.plan = None
        if "sql" in value:
            record.task.sql = value["sql"]
        phase = value.get("phase")
        mappings = {
            "PLANNING": "PLANNING",
            "NEEDS_CLARIFICATION": "NEEDS_CLARIFICATION",
            "AWAITING_CONFIRMATION": "AWAITING_CONFIRMATION",
            "VALIDATING": "VALIDATING",
            "EXECUTING": "EXECUTING",
            "CHECKING": "CHECKING",
        }
        if phase in mappings and not record.terminal and record.task.phase not in ("SUCCEEDED", "FAILED", "UNKNOWN", "EXPIRED", "CANCELLED"):
            record.task.phase = mappings[phase]
        record.task.clarification = value.get("clarification")
        record.task.clarification_id = value.get("clarification_id")
        try:
            turns = [AgentClarificationTurn.model_validate(turn) for turn in value.get("clarification_turns", [])[:2]]
            # A just-written answer must not disappear under an older state snapshot.
            for turn in turns:
                if turn.clarification_id in record.clarification_answers:
                    turn.answer = record.clarification_answers[turn.clarification_id][1]
            record.task.clarification_turns = turns
            if record.task.clarification_id in record.clarification_answers:
                record.task.clarification = None
                record.task.clarification_id = None
                if record.task.phase == "NEEDS_CLARIFICATION": record.task.phase = "PLANNING"
        except (ValueError, TypeError):
            pass
        if record.task.plan_hash in record.s1_stale_plan_hashes:
            record.task.plan_hash = None
            record.task.plan = None
            record.task.sql = None
            record.confirmation_id = None
            if record.task.phase == "AWAITING_CONFIRMATION":
                record.task.phase = "PLANNING"
        record.task.dialogue = public_dialogue(value.get("events", []), record.task.clarification_turns, record.provider_key)
        events = self._human_events(value.get("events", []))
        if events:
            record.task.events = events

    def _bind_record_semantic(self, record, semantic_version_id, source_id):
        """Adopt a discovery binding reported by the subprocess (D086).

        The IDs must match a frozen scope entry AND the current live stores
        (published state, revision, fingerprint, enabled source version); any
        mismatch expires the task instead of executing on stale scope.
        """
        def _expire(reason):
            record.invalidated = True
            record.invalid_reason = reason
            record.task.phase = "EXPIRED"
            record.task.error_code = reason
            record.cancel_event.set()
        entry = next((item for item in record.scope
                      if item["semantic_version_id"] == semantic_version_id
                      and item["source_id"] == source_id), None)
        if entry is None:
            _expire("SDK_SCOPE_BINDING_INVALID")
            return
        try:
            value = self.app.state.semantics.version(record.auth, semantic_version_id)
            source = self.app.state.sources.get(record.auth, source_id)
        except PublicError:
            _expire("AGENT_PLAN_EXPIRED")
            return
        if (value.state != "published_recheck_required"
                or value.state_revision != entry["semantic_state_revision"]
                or value.schema_snapshot.fingerprint != entry["semantic_fingerprint"]
                or not source["enabled"] or source["version"] != entry["source_version"]):
            _expire("AGENT_PLAN_EXPIRED")
            return
        if record.task.plan_hash:
            record.s1_stale_plan_hashes.add(record.task.plan_hash)
        record.semantic = value
        record.source = source
        record.database = Path(source["database_path"])
        record.source_id = source_id
        record.source_version = entry["source_version"]
        record.semantic_state_revision = value.state_revision
        record.semantic_fingerprint = entry["semantic_fingerprint"]
        record.warehouse_schema_hash = entry["warehouse_schema_hash"]
        record.task.semantic_version_id = semantic_version_id
        record.bound = True
        try:
            record.s1_bundle = assemble_s1(self, record)
        except (S1Denied, ValueError, TypeError):
            _expire("SDK_CONTEXT_INVALID")
            return
        record.task.events = (record.task.events + ["Agent已在授权范围内选定口径，后续计划与执行按该口径核验。"])[-12:]

    @staticmethod
    def _read_state(record):
        if record.state_path is None or not record.state_path.is_file():
            return None
        try:
            return json.loads(record.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @staticmethod
    def _human_events(events):
        labels = []
        for event in events:
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            if kind == "METADATA_READ":
                table = event.get("table")
                label = f"已读取授权元数据：{table}" if table else EVENT_LABELS["METADATA_READ"]
            elif kind == "ROUTE_READY" and event.get("metrics"):
                label = "已匹配已发布指标：" + ", ".join(str(item) for item in event["metrics"])
            elif kind == "CLARIFICATION":
                label = EVENT_LABELS["CLARIFICATION"]
            else:
                label = EVENT_LABELS.get(kind)
            if label and label not in labels:
                labels.append(label)
        return labels[-12:]

    def _invalidate_if_needed(self, record):
        if record.terminal or record.invalidated:
            return
        valid, code = self._binding_valid(record)
        if valid:
            return
        record.invalidated = True
        record.invalid_reason = code
        record.task.phase = "EXPIRED"
        record.task.error_code = code
        record.task.events = (record.task.events + ["模型、语义或来源绑定已变化，旧计划/确认失效。"])[-12:]
        record.cancel_event.set()

    def _binding_valid(self, record):
        if (record.owner != self._owner(record.auth)
                or record.task.execution_generation != self.generation
                or record.task.conversation_id != record.body.conversation_id):
            return False, "SDK_CONTEXT_EXPIRED"
        if not record.s1_consent_active or record.body.accept_model_egress is not True:
            return False, "SDK_CONTEXT_EXPIRED"
        try:
            provider = resolve_bound_model(self.app, record.task.model_ref)
        except PublicError as exc:
            return False, exc.code if exc.code == "MODEL_SELECTION_EXPIRED" else "MODEL_SELECTION_EXPIRED"
        if provider.configuration.version != record.config_version or provider.configuration.model_id != record.model_id:
            return False, "MODEL_SELECTION_EXPIRED"
        if record.task.semantic_version_id is None:
            # D086 unbound question-first discovery: no semantic is bound yet;
            # semantic/source checks apply at binding and confirmation time.
            return True, None
        try:
            value = self.app.state.semantics.version(record.auth, record.task.semantic_version_id)
        except PublicError:
            return False, "AGENT_PLAN_EXPIRED"
        if value.state != "published_recheck_required" or value.state_revision != record.semantic_state_revision:
            return False, "AGENT_PLAN_EXPIRED"
        if value.schema_snapshot.fingerprint != record.semantic_fingerprint:
            return False, "SEMANTIC_MAPPING_STALE"
        try:
            source = self.app.state.sources.get(record.auth, value.contract.source_id)
        except PublicError:
            return False, "AGENT_PLAN_EXPIRED"
        if not source["enabled"] or source["version"] != record.source_version:
            return False, "AGENT_PLAN_EXPIRED"
        return True, None

    async def _live_binding_valid(self, record):
        valid, code = self._binding_valid(record)
        if not valid:
            return False, code
        if record.task.semantic_version_id is None:
            return True, None
        value = self.app.state.semantics.version(record.auth, record.task.semantic_version_id)
        try:
            schema = await read_schema(
                self.app.state.sources,
                record.auth,
                value.contract.source_id,
                value.contract.table_id,
            )
        except PublicError as exc:
            return False, exc.code
        if schema.fingerprint != record.semantic_fingerprint or schema.source_version != record.source_version:
            return False, "SEMANTIC_MAPPING_STALE"
        actual = schema_hash({
            "table": schema.table_name,
            "fields": [{"name": column.name, "type": column.data_type} for column in schema.columns],
        })
        if actual != record.warehouse_schema_hash:
            return False, "SEMANTIC_MAPPING_STALE"
        try:
            self._validate_s1(record, schema)
        except PublicError as exc:
            return False, exc.code
        return True, None

    # -- confirm / cancel ------------------------------------------------------
    async def confirm(self, auth, task_id, body: AgentConfirm):
        self.auth(auth)
        record = self._record(auth, task_id)
        task = record.task
        if record.query_batch_id:
            raise PublicError(409,'SDK_BATCH_CONFIRM_REQUIRED','多查询计划需独立确认，不能用旧单查询确认。')
        if record.asset_merge_denied:
            raise PublicError(403,'SDK_ASSET_SCOPE_DENIED','工件方案拒绝后不能改旧SQL确认绕过。')
        if task.merge_task_id:
            raise PublicError(409,'SDK_MERGE_CONFIRM_REQUIRED','请在合并口径入口另行确认，不使用SQL确认。')
        if body.execution_generation != self.generation or body.plan_hash != task.plan_hash:
            raise PublicError(409, "AGENT_PLAN_EXPIRED", "确认与当前计划不一致。")
        async with self._confirm_lock:
            if task.phase != "AWAITING_CONFIRMATION":
                return task
            self._sync_state(record)
            if task.phase != "AWAITING_CONFIRMATION" or not record.confirmation_id:
                return task
            if body.plan_hash != task.plan_hash:
                raise PublicError(409, "AGENT_PLAN_EXPIRED", "计划已变化，请重新核对口径后确认。")
            valid, code = await self._live_binding_valid(record)
            if not valid:
                if code == "SOURCE_BUSY":
                    raise PublicError(409, "SOURCE_BUSY", "数据源正在读取，请稍后再次确认；本次未执行。")
                record.invalidated = True
                record.invalid_reason = code
                task.phase = "EXPIRED"
                task.error_code = code
                record.cancel_event.set()
                return task
            self._sync_state(record)
            if record.cancelled or record.invalidated or record.terminal or task.phase != "AWAITING_CONFIRMATION":
                return task
            if body.plan_hash != task.plan_hash or not record.confirmation_id:
                raise PublicError(409, "AGENT_PLAN_EXPIRED", "元数据复核期间计划已变化，请重新确认。")
            self._validate_s1(record)
            self.s2.check_plan(record)
            confirmation = {
                "confirmation_id": record.confirmation_id,
                "plan_hash": task.plan_hash,
                "approved": True,
                "confirmation_source": "web_user",
                "binding": record.binding_hash,
            }
            temporary = record.confirmation_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(confirmation, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, record.confirmation_path)
            task.phase = "VALIDATING"
            task.events = (task.events + ["已获得当前用户确认，正在重新核验版本与权限。"])[-12:]
        return task

    async def clarify(self, auth, task_id, body: AgentClarify):
        self.auth(auth)
        record = self._record(auth, task_id)
        async with self._confirm_lock:
            if body.execution_generation != self.generation:
                raise PublicError(409, "AGENT_PLAN_EXPIRED", "任务运行代际已变化，不能继续旧澄清。")
            for value in (body.clarification_id, body.request_id):
                try:
                    if str(UUID(value)) != value: raise ValueError()
                except ValueError:
                    raise PublicError(422, "AGENT_REQUEST_INVALID", "澄清编号无效。") from None
            answer = body.answer.strip()
            if not answer or (record.provider_key and record.provider_key in answer):
                raise PublicError(422, "AGENT_INPUT_INVALID", "请勿填写密钥或空白回答。")
            self._sync_state(record)
            if record.terminal or record.cancelled or record.invalidated:
                raise PublicError(409, "AGENT_CLARIFICATION_EXPIRED", "任务已结束或失效，不能恢复；不会自动重试。")
            valid, code = await self._live_binding_valid(record)
            if not valid:
                if code == "SOURCE_BUSY":
                    raise PublicError(409, code, "来源正在读取，请稍后回答同一澄清。")
                record.invalidated = True
                record.invalid_reason = code
                record.task.phase = "EXPIRED"
                record.task.error_code = code
                record.cancel_event.set()
                return record.task
            self._sync_state(record)
            if record.terminal or record.cancelled or record.invalidated:
                raise PublicError(409, "AGENT_CLARIFICATION_EXPIRED", "复核期间任务已结束或失效，未发送回答。")
            self._validate_s1(record)
            previous = record.clarification_answers.get(body.clarification_id)
            if previous:
                if previous != (body.request_id, answer):
                    raise PublicError(409, "AGENT_CLARIFICATION_CONFLICT", "此澄清已回答，不能用旧编号改变口径。")
                return record.task
            if (record.task.phase != "NEEDS_CLARIFICATION"
                or record.task.clarification_id != body.clarification_id):
                raise PublicError(409, "AGENT_CLARIFICATION_EXPIRED", "此问题不是当前等待的澄清。")
            if any(request_id == body.request_id for request_id, _ in record.clarification_answers.values()):
                raise PublicError(409, "AGENT_CLARIFICATION_CONFLICT", "回答编号已用于另一澄清。")
            value = {"clarification_id": body.clarification_id, "request_id": body.request_id,
                     "answer": answer, "answer_source": "web_user", "binding": record.binding_hash,
                     "accept_model_egress": True}
            path = record.control.parent / record.task.id / "clarification.json"
            temporary = path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, path)
            record.clarification_answers[body.clarification_id] = (body.request_id, answer)
            for turn in record.task.clarification_turns:
                if turn.clarification_id == body.clarification_id: turn.answer = answer
            self._prepare_s1(record)
            self.s2.clear_for_clarification(record)
            if record.task.plan_hash:
                record.s1_stale_plan_hashes.add(record.task.plan_hash)
            record.task.plan_hash = None
            record.task.plan = None
            record.task.sql = None
            record.confirmation_id = None
            record.task.clarification = None
            record.task.clarification_id = None
            record.task.phase = "PLANNING"
            record.task.events = (record.task.events + [EVENT_LABELS["CLARIFICATION_ANSWERED"]])[-12:]
            return record.task

    async def cancel(self, auth, task_id):
        self.auth(auth)
        record = self._record(auth, task_id)
        task = record.task
        if record.terminal or task.phase in ("SUCCEEDED", "FAILED", "UNKNOWN", "EXPIRED", "CANCELLED"):
            return task
        batch_submitted=bool(record.query_batch_id and self.query_batches.records.get(record.query_batch_id) and self.query_batches.records[record.query_batch_id].submitted)
        submitted = record.submitted or batch_submitted or task.phase in ("EXECUTING", "CHECKING")
        if record.task.merge_task_id:self.merges.cancel(auth,record.task.merge_task_id)
        if record.query_batch_id:self.query_batches.cancel(auth,record.query_batch_id)
        record.cancelled = True
        record.cancel_event.set()
        task.phase = "UNKNOWN" if submitted else "CANCELLED"
        task.error_code = "AGENT_CANCELLED_UNKNOWN" if submitted else "AGENT_CANCELLED"
        task.events = (task.events + ["任务已取消；执行结果不明时不会自动重提。"])[-12:]
        return task

    # -- finalization ----------------------------------------------------------
    def _finish(self, record, completed):
        if record.invalidated:
            record.task.phase = "EXPIRED"
            record.task.error_code = record.invalid_reason
            self._finish_budget(record, None)
            return
        if record.cancelled:
            self._finish_budget(record, None)
            return
        self._sync_state(record)
        if completed.get("cancelled"):
            record.task.phase = "UNKNOWN" if record.submitted else "CANCELLED"
            record.task.error_code = "AGENT_CANCELLED_UNKNOWN" if record.submitted else "AGENT_CANCELLED"
            self._finish_budget(record, None)
            return
        if completed.get("timed_out"):
            record.task.phase = "UNKNOWN" if record.submitted else "FAILED"
            record.task.error_code = "AGENT_RESULT_UNKNOWN" if record.submitted else "SDK_TIMEOUT"
            self._finish_budget(record, None)
            return
        result = completed.get("result")
        if isinstance(result,dict) and result.get('status')=='BATCHED':
            from .sdk_agent_runner import valid_result_usage
            valid,_=self._binding_valid(record)
            if (not valid or not valid_result_usage(result.get('usage')) or not record.query_batch_id
                or result.get('batch_id')!=record.query_batch_id or result.get('binding_hash')!=record.binding_hash
                or result.get('model_ref')!=record.task.model_ref or result.get('model_config_version')!=record.config_version):
                self._fail(record,'SDK_BATCH_RECEIPT_INVALID','多查询/用量回执不一致。');return
            batch=self.query_batches.read(record.auth,record.query_batch_id)
            if batch.phase!='SUCCEEDED' or not batch.receipt or result.get('receipt_id')!=batch.receipt.get('id'):
                self._fail(record,'SDK_BATCH_RECEIPT_INVALID','多查询尚未取得有效发布回执。');return
            record.task.phase='SUCCEEDED';record.task.batch_result=batch.model_dump(mode='json')
            record.task.sql_executed=True;record.task.answer=self._answer_text(record,result)
            record.task.intent='data_query'
            record.task.events=(record.task.events+['多查询子任务与合并已通过当前授权、各项QA和发布回执。'])[-12:]
            self._finish_budget(record,self._usage_counts(result));return
        if isinstance(result,dict) and result.get('status')=='MERGED':
            from .sdk_agent_runner import valid_result_usage
            valid,code=self._binding_valid(record)
            if (not valid or not valid_result_usage(result.get('usage')) or not record.task.merge_task_id
                or result.get('merge_id')!=record.task.merge_task_id or result.get('binding_hash')!=record.binding_hash
                or result.get('model_ref')!=record.task.model_ref or result.get('model_config_version')!=record.config_version):
                self._fail(record,'SDK_MERGE_RECEIPT_INVALID','合并任务或模型用量回执无效。');return
            merged=self.merges.read(record.auth,record.task.merge_task_id)
            if merged.phase!='SUCCEEDED' or not merged.receipt or result.get('receipt_id')!=merged.receipt.get('id'):
                self._fail(record,'SDK_MERGE_RECEIPT_INVALID','合并尚无有效后台发布回执。');return
            record.task.phase='SUCCEEDED';record.task.merged_result=merged.model_dump(mode='json')
            record.task.sql_executed=False;record.task.answer=self._answer_text(record,result)
            record.task.intent='data_query'
            record.task.events=(record.task.events+['已有工件合并通过后端授权、算术QA与发布回执；本次未执行新SQL。'])[-12:]
            self._finish_budget(record,self._usage_counts(result));return
        if isinstance(result, dict) and result.get("status") == "CONSULTED":
            from .sdk_agent_runner import valid_result_usage
            consultation = result.get("consultation")
            if not isinstance(consultation, dict) or consultation.get("binding_hash") != record.binding_hash \
                    or result.get("model_ref") != record.task.model_ref or result.get("model_config_version") != record.config_version:
                self._fail(record,'SDK_CONSULT_RECEIPT_INVALID','咨询回执与当前任务绑定不一致。');return
            if not valid_result_usage(result.get('usage')):
                self._fail(record,'SDK_USAGE_INVALID','缺少有效模型用量回执。');return
            # Scope-version recheck: every consulted semantic must still be the
            # same published revision; no execution, rows or SQL by design.
            scope_ids = {entry["semantic_version_id"]: entry for entry in record.scope} if record.scope else {}
            for item in consultation.get("semantic_versions") or []:
                sid = item.get("semantic_version_id")
                if not isinstance(sid, str) or sid not in scope_ids:
                    self._fail(record,'SDK_CONSULT_RECEIPT_INVALID','咨询引用超出授权范围。');return
                if item.get("semantic_state_revision") != scope_ids[sid]["semantic_state_revision"]:
                    self._fail(record,'AGENT_PLAN_EXPIRED','咨询期间口径版本已变化。');return
            record.task.phase='CONSULTED'
            record.task.intent=consultation.get('intent') if consultation.get('intent') in ('consulting','analysis','attribution') else 'consulting'
            record.task.consultation=consultation
            record.task.sql_executed=False
            record.task.returned_model_id=result.get("returned_model_id") or record.model_id
            record.task.answer=self._answer_text(record,result)
            record.task.events=(record.task.events+['咨询任务以发现回执结束；未执行SQL或查询。'])[-12:]
            if result.get("backend_events"):
                record.task.dialogue=public_dialogue(result["backend_events"],record.task.clarification_turns,record.provider_key)
            self._finish_budget(record,self._usage_counts(result));return
        if isinstance(result, dict) and result.get("status") == "NEEDS_CLARIFICATION":
            self._finish_clarification(record, result)
            return
        if not isinstance(result, dict) or result.get("status") != "SUCCEEDED":
            self._fail_from_output(record, result)
            return
        if not record.task.plan_hash and result.get("plan_hash"):
            record.task.plan_hash = result["plan_hash"]
        valid, code = self._binding_valid(record)
        if not valid:
            record.invalidated = True
            record.invalid_reason = code
            record.task.phase = "EXPIRED"
            record.task.error_code = code
            self._finish_budget(record, None)
            return
        try:
            data, receipts = self._validated_publication(record, result)
        except PublicError as exc:
            record.task.phase = "FAILED"
            record.task.error_code = exc.code
            record.task.events = (record.task.events + [exc.message])[-12:]
            self._finish_budget(record, None)
            return
        record.task.phase = "SUCCEEDED"
        record.task.intent = "data_query"
        record.task.result = data
        record.task.execution_receipt = receipts
        record.task.sql_executed = True
        record.task.returned_model_id = result.get("returned_model_id") or record.model_id
        record.task.answer = self._answer_text(record, result)
        if result.get("backend_events"):
            record.task.dialogue = public_dialogue(result["backend_events"], record.task.clarification_turns, record.provider_key)
        record.task.events = (record.task.events + ["结果已通过执行与质量回执发布。"])[-12:]
        self._finish_budget(record, self._usage_counts(result))

    def _finish_clarification(self, record, result):
        question = (result.get("clarification") or {}).get("question")
        if not isinstance(question, str) or not question.strip():
            self._fail_from_output(record, result)
            return
        record.task.phase = "NEEDS_CLARIFICATION"
        record.task.clarification = question.strip()[:500]
        record.task.returned_model_id = result.get("returned_model_id") or record.model_id
        record.task.answer = self._answer_text(record, result)
        record.task.events = (record.task.events + ["需要补充关键口径；本次未执行SQL。"])[-12:]
        self._finish_budget(record, self._usage_counts(result))

    @staticmethod
    def _answer_text(record, result):
        text = result.get("model_text")
        if not isinstance(text, str) or not text.strip():
            return None
        text = text.strip()
        if record.provider_key and record.provider_key in text:
            return None
        return text[:4000]

    @staticmethod
    def _usage_counts(result):
        usage = result.get("usage") if isinstance(result, dict) else None
        if not isinstance(usage, dict):
            return None
        try:
            return (
                sum(int(item.get("inputTokens", 0)) for item in usage.values()),
                sum(int(item.get("outputTokens", 0)) for item in usage.values()),
            )
        except (TypeError, ValueError, AttributeError):
            return None

    def _validated_publication(self, record, result):
        self.s2.check_plan(record)
        if result.get("plan_hash") in record.s1_stale_plan_hashes:
            raise PublicError(502, "AGENT_PLAN_EXPIRED", "澄清前的旧计划已失效，不能复用旧回执发布。")
        if result.get("model_ref") != record.task.model_ref:
            raise PublicError(502, "AGENT_RESULT_UNKNOWN", "结果模型引用与任务不一致，不能发布。")
        if result.get("model_config_version") != record.config_version:
            raise PublicError(502, "AGENT_RESULT_UNKNOWN", "结果模型版本与任务不一致，不能发布。")
        if not record.task.plan_hash or result.get("plan_hash") != record.task.plan_hash:
            raise PublicError(502, "AGENT_RESULT_UNKNOWN", "结果计划与当前任务不一致，不能发布。")
        publication = result.get("publication")
        if not isinstance(publication, dict) or publication.get("plan_hash") != record.task.plan_hash:
            raise PublicError(502, "AGENT_QUALITY_FAILED", "缺少有效发布回执，不能发布。")
        if publication.get("query_path") not in (None, "L1", "L2"):
            raise PublicError(502, "AGENT_QUALITY_FAILED", "当前Web发布路径不在批准范围。")
        if publication.get("query_path") != record.task.query_path:
            raise PublicError(502, "AGENT_QUALITY_FAILED", "发布路径与当前计划不一致。")
        capability=publication.get('capability_receipt')
        if record.capability_gate_active or capability is not None:
            from .sdk_agent_runner import SKILL_VERSION
            from .capability_routing import query_manifests,fingerprint
            source=Path(__file__).with_name('sdk_skills')/'data-query'/'SKILL.md'
            expected_hash=hashlib.sha256(source.read_bytes()).hexdigest()
            if not isinstance(capability,dict):
                raise PublicError(502,'SDK_CAPABILITY_RECEIPT_REQUIRED','缺少已加载Skill/能力回执。')
            manifest=next((m for m in query_manifests(expected_hash,SKILL_VERSION) if m.id==capability.get('capability_id')),None)
            if (manifest is None or capability.get('scope_hash')!=record.capability_scope_hash
                or capability.get('capability_version')!=manifest.version or capability.get('manifest_hash')!=fingerprint(manifest)
                or capability.get('layer')!=record.task.query_path or capability.get('skill_version')!=SKILL_VERSION
                or capability.get('skill_hash')!=expected_hash or capability.get('skill_body_verified') is not True
                or not isinstance(capability.get('route_token'),str) or not capability['route_token'].startswith('route:')):
                raise PublicError(502,'SDK_CAPABILITY_RECEIPT_INVALID','能力/Skill/任务范围回执不一致，不能发布。')
        if publication.get("model_generated_numbers") is not False:
            raise PublicError(502, "AGENT_QUALITY_FAILED", "结果不是由后端回执发布。")
        query = publication.get("query_receipt") or {}
        quality = publication.get("quality_receipt") or {}
        if query.get("status") != "SUCCEEDED" or quality.get("status") not in ("PASS", "WARN"):
            raise PublicError(502, "AGENT_QUALITY_FAILED", "执行或质量回执无效，不能发布。")
        plan = record.task.plan
        if plan is None:
            try:
                plan = AggregateRequest.model_validate(result.get("plan"))
            except (ValueError, TypeError):
                raise PublicError(502, "AGENT_RESULT_UNKNOWN", "结果缺少有效计划，不能发布。") from None
            record.task.plan = plan
        try:
            data = AggregateResult.model_validate(publication.get("result"))
        except (ValueError, TypeError):
            raise PublicError(502, "AGENT_RESULT_UNKNOWN", "结果合同无法解析，不能发布。") from None
        if (
            data.returned_row_count != len(data.rows)            or not data.full_input_aggregate
            or data.truncated
            or data.unit != plan.metric.unit
            or len(data.columns) != len(plan.dimensions) + 1
            or data.columns[-1].get("name") != "metric_value"
            or [column.get("name") for column in data.columns[:-1]] != plan.dimensions
            or any(len(row) != len(data.columns) for row in data.rows)
        ):
            raise PublicError(502, "AGENT_QUALITY_FAILED", "结果合同不一致，不能发布。")
        return data, {
            "publication_id": publication.get("publication_id"),
            "query_receipt": query,
            "quality_receipt": quality,
        }

    def _fail_from_output(self, record, result):
        code = result.get("error") if isinstance(result, dict) else None
        if record.submitted:
            record.task.phase = "UNKNOWN"
            record.task.error_code = "AGENT_RESULT_UNKNOWN"
        else:
            record.task.phase = "FAILED"
            record.task.error_code = code if isinstance(code, str) and code.startswith("SDK_") else "SDK_RUN_FAILED"
        message = result.get("message") if isinstance(result, dict) else None
        if isinstance(message, str) and message:
            record.task.events = (record.task.events + [message])[-12:]
        self._finish_budget(record, None)

    def _fail(self, record, code, message):
        if record.terminal or record.task.phase in ("SUCCEEDED", "UNKNOWN", "EXPIRED", "CANCELLED"):
            return
        record.task.phase = "UNKNOWN" if record.submitted else "FAILED"
        record.task.error_code = code if isinstance(code, str) and code.startswith("SDK_") else "SDK_WEB_TASK_FAILED"
        record.task.events = (record.task.events + [message])[-12:]
        self._finish_budget(record, None)

    def _finish_budget(self, record, usage):
        budget = record.budget
        if budget is None or not hasattr(budget, "finish_sdk_task") or not record.budget_ids:
            return
        try:
            if usage is None:
                budget.finish_sdk_task(record.budget_ids)
            else:
                budget.finish_sdk_task(record.budget_ids, usage[0], usage[1])
        except (ValueError, OSError):
            # The ledger is append-only; an unavailable ledger must not make a
            # completed query look successful or trigger a retry.
            pass

    async def close(self):
        await self.query_batches.close()
        workers = [record.worker for record in self.records.values() if record.worker is not None and not record.worker.done()]
        for record in self.records.values():
            record.cancel_event.set()
        if workers:
            await asyncio.gather(*workers, return_exceptions=True)
