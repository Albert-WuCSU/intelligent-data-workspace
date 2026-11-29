"""Server-bound SDK capability gate + reviewed description-first Skill loader.

No arbitrary paths, generated Skills, external storage, or new auth grants.
The runner is bound to the parent S1 scope; parent confirm/publication still
revalidate actual model/semantic/source authorization before execution results.
"""
from pathlib import Path
import hashlib
from .capability_routing import (CapabilityDirectory,RouteContext,RouteDenied,query_manifests,fingerprint)
from .auth import PublicError


class SdkCapabilityGate:
    def __init__(self,backend,scope_hash,skill_path,skill_version):
        self.backend=backend;self.scope_hash=scope_hash;self.skill_path=Path(skill_path)
        self.skill_version=skill_version
        self.directory=CapabilityDirectory(query_manifests(backend.skill_sha256,skill_version))
        self.active=False;self.selected=None;self.selection_context=None
        self.skill_candidates=False;self.body_loaded=False

    def context(self):
        b=self.backend
        tools=['propose_metric_query','load_topic_sql_template','propose_topic_query','request_confirmation','execute_approved_query']
        if b.allow_sql_path:tools.append('propose_sql_query')
        return RouteContext(owner=fingerprint([b.auth.tenant_id,b.auth.principal_id]),task_id=self.scope_hash,
            binding_hash=self.scope_hash,authorization_version=fingerprint([b.binding_hash,b.warehouse_schema_hash]),
            request_hash=fingerprint([b.route,b.clarification_turns]),source_kind='local_snapshot',dialect='duckdb',
            task_type='query',permission_active=b.skill_loaded and not b.clarification_error,
            metric_available=bool(b.metrics),l1_match=bool(b.route and b.route['published_metric_match']),
            canonical_contract=bool(b.metrics),l2_applicable=bool(b.metrics),available_tools=tuple(tools),
            loaded_skill_id='governed:data-query' if b.skill_loaded else None,
            loaded_skill_version=self.skill_version if b.skill_loaded else None,
            loaded_skill_hash=b.skill_sha256 if b.skill_loaded else None,
            remaining_tool_calls=max(0,b.budget.max_tool_calls-b.budget.tool_calls),submitted=b.submitted,
            execution_unknown=bool(b.query_receipt and b.query_receipt.get('status')=='UNKNOWN'),
            qa_failed=bool(b.quality_receipt and b.quality_receipt.get('status')=='FAIL'))

    def invalidate(self):
        self.selected=None;self.selection_context=None;self.body_loaded=False;self.skill_candidates=False

    def _clear_plan(self):
        b=self.backend
        b.plan=None;b.plan_hash=None;b.plan_sql=None;b.confirmed=False;b.confirmation_id=None

    def descriptions(self,route):
        self.backend._require_route(route);self.backend._clarification_ready()
        if self.backend.submitted:raise PublicError(409,'SDK_ALREADY_SUBMITTED','已提交任务只能查回执，不重新路由。')
        self.active=True
        self.backend._event('CAPABILITY_DIRECTORY_READ')
        return {'capabilities':self.directory.descriptions(self.context()),'scope':'current_bound_single_table',
                'selection_required':True,'implemented_l4':False}

    def select(self,route,id):
        self.backend._require_route(route);self.backend._clarification_ready()
        if self.backend.submitted:raise PublicError(409,'SDK_ALREADY_SUBMITTED','已提交任务不能重选能力。')
        self.active=True
        self.invalidate();self._clear_plan()
        try:
            c=self.context()
            manifest=self.directory.manifests.get(id)
            if manifest and c.remaining_tool_calls<manifest.max_tool_calls+2:
                raise RouteDenied('BUDGET_INSUFFICIENT')
            self.selected=self.directory.select(id,c);self.selection_context=c
        except (RouteDenied,ValueError):
            raise PublicError(403,'SDK_CAPABILITY_DENIED','能力不适用、未批准或资源不足；不得换旧工具绕过。') from None
        self.backend._event('CAPABILITY_SELECTED',capability_id=id,version=self.selected.capability_version,reason=self.selected.reason)
        return {'route_token':self.selected.token,'capability_id':id,'capability_version':self.selected.capability_version,
                'layer':self.selected.layer,'reason':self.selected.reason,'skill_version':self.skill_version,
                'skill_loading_required':True}

    def _validate(self,token,after_execution=False):
        if not self.selected or token!=self.selected.token or self.selection_context is None:
            raise PublicError(403,'SDK_CAPABILITY_ROUTE_REQUIRED','缺少当前能力选择回执。')
        c=self.context()
        if c.execution_unknown or c.qa_failed:raise PublicError(403,'SDK_CAPABILITY_DENIED','结果不明或QA失败，只能保留回执整改。')
        # Spending never changes identity/authorization/semantic scope. Issuance
        # checks full pipeline budget; handlers debit the current tool before use.
        if self.backend.budget.tool_calls>self.backend.budget.max_tool_calls:
            raise PublicError(429,'SDK_TOOL_BUDGET_EXCEEDED','本任务工具预算不足。')
        c=c.model_copy(update={'remaining_tool_calls':self.selection_context.remaining_tool_calls,
                              'submitted':False if after_execution else c.submitted})
        try:self.directory.validate(token,c)
        except (RouteDenied,ValueError):raise PublicError(403,'SDK_CAPABILITY_EXPIRED','能力或上下文已变化，旧回执不可复用。') from None
        return self.selected

    def skill_descriptions(self,token):
        self._validate(token)
        self.skill_candidates=True
        return {'skills':[{'id':'governed:data-query','version':self.skill_version,
            'description':'批准单表数据查询、必要澄清与治理结果回执报告','approval':'reviewed'}]}

    def load_skill(self,token,id,version):
        self._validate(token)
        if not self.skill_candidates or id!='governed:data-query' or version!=self.skill_version:
            raise PublicError(403,'SDK_SKILL_CATALOG_DENIED','必须先查当前批准Skill描述，不加载实验或未知版本。')
        data=self._body_bytes()
        body=data.decode('utf-8-sig')
        if 'Skill version: '+version not in body:
            raise PublicError(403,'SDK_SKILL_CATALOG_DENIED','正文声明与版本不一致。')
        self.body_loaded=True
        self.backend._event('APPROVED_SKILL_BODY_LOADED',version=version)
        return {'id':id,'version':version,'sha256':self.backend.skill_sha256,'approval':'reviewed','body':body}

    def _body_bytes(self):
        p=self.skill_path
        current=p
        while current!=current.parent:
            if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):
                raise PublicError(403,'SDK_SKILL_CATALOG_DENIED','批准Skill目录存在不安全引用。')
            current=current.parent
        if not p.is_file() or p.stat().st_size>32000:
            raise PublicError(403,'SDK_SKILL_CATALOG_DENIED','批准Skill正文缺失或超限。')
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=self.backend.skill_sha256:
            raise PublicError(403,'SDK_SKILL_CATALOG_DENIED','正文版本指纹不匹配，不执行。')
        return data

    def check(self,layer=None,after_execution=False):
        if not self.active:return # Existing explicitly governed legacy paths retained.
        d=self._validate(self.selected.token if self.selected else '',after_execution)
        if not self.body_loaded:
            raise PublicError(403,'SDK_SKILL_CATALOG_REQUIRED','批准Skill正文尚未按当前路由核验加载。')
        # Rehash on dangerous tool entry; no mutation after load can escape gate.
        self._body_bytes()
        if layer and d.layer!=layer:
            raise PublicError(403,'SDK_CAPABILITY_TOOL_DENIED','此工具不属于选中能力范围。')


    def publication_receipt(self):
        if not self.active:return None
        self.check(self.backend.query_path,after_execution=True)
        return {'scope_hash':self.scope_hash,'route_token':self.selected.token,
                'capability_id':self.selected.capability_id,'capability_version':self.selected.capability_version,
                'layer':self.selected.layer,'manifest_hash':self.selected.manifest_hash,
                'skill_version':self.skill_version,'skill_hash':self.backend.skill_sha256,
                'skill_body_verified':self.body_loaded}
