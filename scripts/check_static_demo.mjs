import { chromium } from '../apps/web/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const root=path.resolve(process.argv[2]||'.'),out=path.resolve(process.argv[3]);if(!out.startsWith(root+path.sep))throw Error('Evidence must stay inside project');await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chrome',headless:true});const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[],network=[],checks=[];
page.on('pageerror',e=>errors.push(e.message));await page.route(/^https?:/,r=>{network.push(r.request().url());return r.abort();});
async function check(id,fn){await fn();checks.push({id,status:'passed'});}async function reset(){await page.locator('#new-chat').click();}
try{
await page.goto(pathToFileURL(path.join(root,'docs/demo/index.html')).href);
await check('safe-explicit-demo-entry',async()=>{if(!(await page.locator('.demo-banner').innerText()).includes('不是实时 AI'))throw Error('Missing demo boundary');if(await page.locator('input[type=file],select').count())throw Error('Real upload/mandatory selections');if(await page.locator('.scenario').count()!==4)throw Error('Missing scenarios');});
await page.screenshot({path:path.join(root,'docs/portfolio/assets/demo-home.png'),fullPage:true});
await page.locator('[data-scenario=query]').click();
await check('question-first-clarification',async()=>{if(!(await page.locator('.clarification').innerText()).includes('酒店产量'))throw Error('No clarification');if(await page.locator('.result-number').count())throw Error('Premature numbers');});
await page.getByRole('button',{name:'订单量 · 按有效订单计数',exact:true}).click();
await check('agent-source-and-user-plan-confirmation',async()=>{if(!(await page.locator('#sources').innerText()).includes('synthetic_hotel_monthly'))throw Error('No actual scenario source');if(await page.locator('.result-number').count())throw Error('Execution without confirm');});
await page.getByRole('button',{name:'确认本地合成计算',exact:true}).click();
const expected=Array.from({length:120},(_,i)=>12+i%9).reduce((a,b)=>a+b,0);
await check('computed-synthetic-total',async()=>{if(!(await page.locator('.result-number').innerText()).includes(expected.toLocaleString('en-US')))throw Error('Wrong total');if(!(await page.locator('#evidence').innerText()).includes('无真实执行回执'))throw Error('False receipt');});
await page.screenshot({path:path.join(root,'docs/portfolio/assets/demo-result.png'),fullPage:true});
await reset();await page.locator('[data-scenario=attachment]').click();await page.getByRole('button',{name:'确认使用全部 6000 个 ID',exact:true}).click();
const full=Array.from({length:6000},(_,i)=>i%19).reduce((a,b)=>a+b,0);
await check('full-6000-id-attachment',async()=>{if(!(await page.locator('.result-number').innerText()).includes(full.toLocaleString('en-US')))throw Error('Wrong full total');if(!(await page.locator('#attachments').innerText()).includes('未读取本机文件'))throw Error('Upload confusion');await page.locator('summary').click();if(!(await page.locator('details').innerText()).includes('S006000'))throw Error('Truncated ID list');});
await reset();await page.locator('[data-scenario=consult]').click();await check('consultation-no-query-result',async()=>{if(await page.locator('.result-number').count())throw Error('Consult ran query');if(!(await page.locator('#task-summary').innerText()).includes('不取数'))throw Error('Wrong terminal');});
await reset();await page.locator('[data-scenario=analysis]').click();await check('analysis-not-fabricated',async()=>{if(!(await page.locator('.notice-card').innerText()).includes('需要先检查分析条件'))throw Error('Analysis falsely available');if(await page.locator('.result-number').count())throw Error('Invented result');});
for(const kind of ['denied','budget']){await reset();await page.locator(`[data-scenario=${kind}]`).click();await check(kind+'-stop-without-output',async()=>{if(await page.locator('.result-number').count())throw Error('Failed gate output');if(!(await page.locator('.notice-card').innerText()).includes('没有成功回执'))throw Error('Missing fail boundary');});}
await reset();await page.locator('[data-scenario=query]').click();await page.getByRole('button',{name:'间夜量 · 入住晚数合计',exact:true}).click();await page.getByRole('button',{name:'取消本次任务',exact:true}).click();await check('cancel-does-not-execute',async()=>{if(await page.locator('.result-number').count())throw Error('Cancel executed');});
await reset();await page.locator('#question').fill('<img src=x onerror=alert(1)>');await page.locator('#send').click();await check('unrecognised-text-is-inert',async()=>{if(await page.locator('.message.user img').count())throw Error('HTML injection');if(!(await page.locator('.message.user').innerText()).includes('<img'))throw Error('Lost text');});
await reset();await page.locator('#add-attachment').click();await page.locator('#remove-attachment').click();await check('attachment-remove',async()=>{if(await page.locator('#attachment-chip').isVisible())throw Error('Attachment not removed');});
await page.locator('#theme').click();await check('dark-theme',async()=>{if(await page.locator('html').getAttribute('data-theme')!=='dark')throw Error('Theme fail');});
await page.screenshot({path:path.join(out,'demo-dark.png'),fullPage:true});
await page.setViewportSize({width:390,height:844});await check('mobile-home-overflow',async()=>{if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Mobile overflow');});
await page.locator('[data-scenario=attachment]').click();await page.getByRole('button',{name:'确认使用全部 6000 个 ID',exact:true}).click();await check('mobile-result-overflow',async()=>{if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Mobile result overflow');});await page.screenshot({path:path.join(out,'demo-mobile.png'),fullPage:true});
await page.setViewportSize({width:1440,height:1050});await page.locator('#about').click();await check('accessible-boundary-dialog',async()=>{if(!(await page.locator('dialog').innerText()).includes('不连接真实模型'))throw Error('No boundary');});await page.locator('#close-about').click();
await page.locator('.progress-link').click();await check('progress-link-and-theme',async()=>{if(!(await page.locator('#sync').innerText()).includes('发布快照'))throw Error('Not offline snapshot');await page.getByRole('tab',{name:'项目进度图'}).click();if(!(await page.locator('#progress').isVisible()))throw Error('No progress');});
await check('no-network-no-script-errors',async()=>{if(network.length||errors.length)throw Error(JSON.stringify({network,errors}));});
await fs.writeFile(path.join(out,'results.json'),JSON.stringify({status:'passed',checks,network,errors,fullSyntheticSales:full,scope:'independent offline guided demo only; real product/model/warehouse not_run'},null,2));console.log(JSON.stringify({status:'passed',checks:checks.length,fullSyntheticSales:full}));
}catch(e){await fs.writeFile(path.join(out,'failure.json'),JSON.stringify({status:'failed',checks,error:String(e),network,errors},null,2));throw e;}finally{await browser.close();}
