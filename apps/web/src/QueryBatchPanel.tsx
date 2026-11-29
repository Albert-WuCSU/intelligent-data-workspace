import {useEffect,useState} from 'react';
import {request,ApiError} from './api';
import type {AgentTask,BatchTask} from './api';
const phases:Record<string,string>={AWAITING_CONFIRMATION:'等待确认',EXECUTING:'查询执行中',CHECKING:'结果质检中',SUCCEEDED:'已完成并核验',FAILED:'质量或计划失败',UNKNOWN:'执行结果不明，不重提',EXPIRED:'授权或计划失效',CANCELLED:'已取消'};
const names={sum_disjoint:'相邻期间相加',difference:'左项减右项',ratio:'左项除以右项',relative_change:'相对右项变化比例'};
export default function QueryBatchPanel({task}:{task:AgentTask}){
 const [batch,setBatch]=useState<BatchTask|null>(null),[approved,setApproved]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 function failure(e:unknown){setError(e instanceof ApiError?`${e.code} · ${e.message}`:'状态未确认，请读取同一多查询任务，不重复提交。');}
 async function read(){if(!task.batch_task_id)return;try{setBatch(await request<BatchTask>(`/api/v1/agent/batches/${task.batch_task_id}`));}catch(e){failure(e);}}
 useEffect(()=>{setApproved(false);void read();},[task.batch_task_id]);
 useEffect(()=>setApproved(false),[batch?.plan_hash]);
 useEffect(()=>{if(!task.batch_task_id)return;const timer=setInterval(()=>void read(),1500);return()=>clearInterval(timer);},[task.batch_task_id]);
 if(!task.batch_task_id)return null;
 async function act(kind:'confirm'|'cancel'){if(!batch)return;setBusy(true);setError('');try{setBatch(await request<BatchTask>(`/api/v1/agent/batches/${batch.id}/${kind}`,kind==='confirm'?{plan_hash:batch.plan_hash,generation:batch.generation,confirm_queries:true}:{},60000));}catch(e){failure(e);}finally{setBusy(false);}}
 return <section className="merge-task-panel" aria-label="多查询计划与确认"><h3>多查询与结果合并</h3><p>模型提出计划，服务端逐项核验授权、期间、口径和共享预算。确认仅执行下列查询，不新增模型调用；结果不明不会重提。</p>{error&&<p role="alert">{error}</p>}
 {batch?<><p>状态：{phases[batch.phase]??batch.phase} · 计算方式：{names[batch.operation]} · 合并顺序：{batch.merge_order.join(' → ')}</p><ol>{batch.query_scopes.map((scope,i)=><li key={String(scope.id)}><strong>查询 {i+1}：{String(scope.metric)}</strong><p>{String(scope.start)} 至 {String(scope.end_exclusive)}（不含） · 单位：{String(scope.unit)} · 分组：{Array.isArray(scope.dimensions)&&scope.dimensions.length?scope.dimensions.join('、'):'无分组'}</p></li>)}</ol>
 {batch.phase==='AWAITING_CONFIRMATION'&&<><label><input aria-label="确认整个多查询计划与合并顺序" type="checkbox" checked={approved} onChange={e=>setApproved(e.target.checked)}/>我已核对每项指标、期间、单位及合并顺序，确认执行整个计划</label><button className="primary" disabled={!approved||busy} onClick={()=>void act('confirm')}>确认执行多查询计划</button><button className="secondary" disabled={busy} onClick={()=>void act('cancel')}>取消多查询计划</button></>}
 <button className="secondary" onClick={()=>void read()}>复核多查询状态</button>
 {batch.phase==='SUCCEEDED'&&<><p>质量：{batch.quality} · 单位：{batch.unit} · 仅描述性计算，不支持因果结论</p><div className="preview-table-wrapper"><table aria-label="多查询合并结果"><thead><tr><th>分组</th><th>合并值</th></tr></thead><tbody>{batch.rows.map(([key,value],i)=><tr key={i}><td>{key.join('、')||'总体'}</td><td>{value===null?'空值':value}</td></tr>)}</tbody></table></div><small>查询与合并由后台回执核验，结果行不发送给模型。{batch.limitations.join('；')}</small></>}
 {['UNKNOWN','FAILED','EXPIRED','CANCELLED'].includes(batch.phase)&&<p>本次未发布成功结果。{batch.error_code} · 请保留当前任务及回执，勿重复执行或换模型重提。</p>}
 <details><summary>子任务与质量回执</summary><p>任务：{batch.id} · 后端会话内存，重启失效</p><p>计划：{batch.plan_hash} · 已提交：{batch.submitted_children.join('、')||'无'}</p><p>回执：{String(batch.receipt?.id??'未发布')}</p></details></>:<p>读取服务端计划中，尚不表示查询已执行。</p>}</section>;
}
