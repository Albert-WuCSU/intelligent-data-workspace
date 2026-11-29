import {describe,it,expect} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import MergeTaskPanel from './MergeTaskPanel';
import type {AgentTask} from './api';
const task={id:'synthetic',engine:'claude_agent_sdk_skills_v1',conversation_id:'synthetic-conversation',phase:'SUCCEEDED',plan:{time_filter:{start:'2026-10-01',end_exclusive:'2026-10-11'},metric:{name:'synthetic metric'}}} as unknown as AgentTask;
describe('existing-result merge disclosure',()=>{
 it('only existing successful explicit-period tasks offer reuse',()=>{
  expect(renderToStaticMarkup(<MergeTaskPanel task={{...task,phase:'FAILED'}}/>)).toBe('');
  expect(renderToStaticMarkup(<MergeTaskPanel task={{...task,conversation_id:''}}/>)).toBe('');
  expect(renderToStaticMarkup(<MergeTaskPanel task={{...task,plan:null}}/>)).toBe('');
 });
 it('no automatic model/query and missing source disclosure',()=>{
  const html=renderToStaticMarkup(<MergeTaskPanel task={task}/>);
  expect(html).toContain('计算阶段不会调用模型或再次查询');
  expect(html).toContain('当前结果为左项');
  expect(html).toContain('查看本会话可比较结果');
  expect(html).toContain('另行完成明确期间的查询并确认执行');
  expect(html).not.toContain('已核验并发布');
 });
});


it('model-chosen merge discloses separate confirmation without fake SQL',()=>{
 const html=renderToStaticMarkup(<MergeTaskPanel task={{...task,phase:'AWAITING_CONFIRMATION',plan:null,merge_task_id:'synthetic-merge'}}/>);
 expect(html).toContain('模型已选择本会话的已发布工件');
 expect(html).toContain('仍需你核对输入顺序并确认');
 expect(html).not.toContain('已核验并发布');
});
