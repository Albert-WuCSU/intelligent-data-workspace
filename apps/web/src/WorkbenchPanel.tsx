import type {AgentTask} from './api';
import type {ConversationAttachment} from './ChatFiles';
import type {Message} from './conversations';
import {workbenchEvidence} from './workbench';

type Props={agentTask?:AgentTask;messages:Message[];busy:boolean;attachments:ConversationAttachment[];onClose:()=>void;onConnect:()=>void};
type ConsultationView={semantic_versions?:{semantic_version_id:string}[]};
export default function WorkbenchPanel({agentTask,messages,busy,attachments,onClose,onConnect}:Props){
 const evidence=workbenchEvidence(messages,busy);
 const consult=agentTask?.consultation as ConsultationView|undefined|null;
 const steps=agentTask?[{label:'口径确认',state:consult?'咨询完成：基于授权口径定义，未取数':agentTask.plan_hash?'计划已检查，用户执行需确认':agentTask.semantic_version_id?'Agent已选定口径，规划中':'模型规划/必要口径澄清中'},{label:'数据检索',state:agentTask.events?.some(event=>event.startsWith('已读取授权元数据')||event==='已读取并校验授权语义和真实元数据')?'已读取授权字段元数据':'未读取或校验未完成'},{label:'SQL执行',state:agentTask.sql_executed?'已收到实际执行成功回执':agentTask.phase==='EXECUTING'?'执行中，结果未确认':consult?'咨询任务不执行SQL':'尚未执行'},{label:'结果校验',state:agentTask.result?`质量 ${agentTask.result.quality}`:consult?'以发现回执结束，无查询结果':'尚无完整结果'}]:evidence.steps;
 return <aside className="workbench-panel" aria-label="会话摘要"><header><div><span>CONVERSATION CONTEXT</span><h2>会话摘要</h2></div><button type="button" aria-label="收起会话摘要" onClick={onClose}>×</button></header>
  <section><h3>当前目标</h3><p className="summary-goal">{evidence.user?.text??'直接描述业务问题；Agent 在授权范围内探索并自主选源。'}</p><small>来源由 Agent 在授权集合内选定；右侧只显示实际使用结果，不是候选目录。</small></section>
  <section><div className="summary-heading"><h3>任务进度</h3><span>{agentTask?agentTask.phase:evidence.state}</span></div>{agentTask&&<p>{agentTask.events?.at(-1)??'等待实际节点'} · {agentTask.sql_executed?'SQL已执行':consult?'咨询答复 · 未执行SQL':'SQL未执行'}</p>}{agentTask&&agentTask.events?.length?<ol className="summary-events" aria-label="Agent 实际步骤">{(agentTask.events??[]).slice(-8).map((event,index)=><li key={index}>{event}</li>)}</ol>:null}<ol className="summary-steps">{steps.map((step,i)=><li key={step.label}><span className="summary-step-number">{i+1}</span><div><strong>{step.label}</strong><small>{step.state}</small></div></li>)}</ol></section>
  <section aria-label="实际来源与附件"><h3>来源与附件</h3><p>Agent 只能使用授权范围内已发布口径绑定的来源；此处投影本会话实际使用的来源、输入附件与产物，可选多个来源不代表JOIN已执行，跨源JOIN尚待受控实现。</p>{attachments.length>0&&<ul className="context-attachment-list">{attachments.map(file=><li key={file.receipt.test_id}>{file.filename}<small>{file.receipt.tables.length}张表 · 本会话临时附件</small></li>)}</ul>}{agentTask?.plan&&<p>本次任务实际使用：授权表 {agentTask.plan.table} · 口径 {agentTask.plan.metric.name}{agentTask.semantic_version_id?` · 版本 ${agentTask.semantic_version_id.slice(0,8)}`:''}</p>}{consult&&<p>咨询引用口径：{consult.semantic_versions?.length?consult.semantic_versions.map(v=>v.semantic_version_id.slice(0,8)).join('、'):'无（授权目录为空）'} · 未执行SQL</p>}{!agentTask?.plan&&!consult&&<p>尚无实际使用来源；提出问题后 Agent 将在授权范围内选定。</p>}</section><section><h3>来源与证据</h3>{agentTask?.plan&&<p>授权表：{agentTask.plan.table} · 指标：{agentTask.plan.metric.name} · 分组：{(agentTask.plan.dimensions??[]).length?(agentTask.plan.dimensions??[]).join('、'):'无'} · 筛选：{(agentTask.plan.filters??[]).length?(agentTask.plan.filters??[]).map(f=>`${f.column} ${f.operator}`).join('、'):'无'}</p>}{agentTask?.result?<><p>收到真实完整输入聚合回执。</p><p>来源：{agentTask.result.source} · 匹配 {agentTask.result.matched_rows} 行 · 质量 {agentTask.result.quality}</p><small>结果基于该任务，不代表新问题已执行；版本与SQL可在结果卡查看。</small></>:consult?<p>本次为口径/知识咨询：以发现回执结束，无查询结果或SQL；结论依据已发布口径定义与授权元数据。</p>:evidence.preview?<><p>本会话已收到真实只读预览回执。</p><dl><dt>数据来源</dt><dd>{evidence.preview.result.source==='independently_generated_synthetic'?'独立合成测试仓 · TEST':'实际来源'}</dd><dt>返回记录</dt><dd>{evidence.preview.result.returned_row_count} 行，最多100行预览</dd></dl><p>这是已有回执，不表示新问题已执行；预览不是完整数据资产。</p></>:<p>暂无查询来源回执；提问不等于已经取数。</p>}
   {evidence.validation&&<details><summary>结构校验记录</summary><p>请求结构通过；业务语义和SQL执行未验证。</p></details>}
   {evidence.task&&<details><summary>测试任务记录</summary><p>{evidence.task.task.status} · {evidence.task.task.error?.code??'暂无执行器回执'}</p></details>}
  </section>
  <section><h3>结果与文件</h3><p>未生成可下载文件。会话文字只保存在此浏览器，API回执不跨刷新保留。</p></section>
  <footer><button type="button" className="secondary" onClick={onConnect} disabled={busy}>管理数据源</button><small>只读摘要 · 不执行查询</small></footer>
 </aside>;
}
