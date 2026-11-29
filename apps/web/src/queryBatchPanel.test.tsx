import {describe,it,expect} from 'vitest';import {renderToStaticMarkup} from 'react-dom/server';
import QueryBatchPanel from './QueryBatchPanel';import type {AgentTask} from './api';
describe('batch query explicit scope disclosure',()=>{
 it('does not show absent batch and never fabricates completed data',()=>{
  expect(renderToStaticMarkup(<QueryBatchPanel task={{} as AgentTask}/>)).toBe('');
  const html=renderToStaticMarkup(<QueryBatchPanel task={{batch_task_id:'synthetic'} as AgentTask}/>);
  expect(html).toContain('模型提出计划');expect(html).toContain('确认仅执行下列查询，不新增模型调用');
  expect(html).toContain('读取服务端计划中');expect(html).not.toContain('11325');
 });
});
