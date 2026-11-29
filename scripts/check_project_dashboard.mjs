/** Isolated diagram UI QA: file snapshot, responsive themes, and no product API. */
import { chromium } from '../apps/web/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const root=path.resolve(process.argv[2]);const target=path.resolve(process.argv[3]);
if(!target.startsWith(root+path.sep))throw Error('Evidence must stay in project');
await fs.mkdir(target,{recursive:true});
const snapshot=JSON.parse(await fs.readFile(path.join(root,'project-control/dashboard/status.json'),'utf-8'));
const nodeIds=new Set(snapshot.architecture.map(n=>n.id));
const expectedAccepted=snapshot.modules.filter(m=>nodeIds.has(m.id)&&m.status==='accepted').length;
const expectedActive=snapshot.modules.filter(m=>nodeIds.has(m.id)&&m.status==='active').length;
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_EXECUTABLE_PATH?undefined:'chrome',executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH||undefined,headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1420}});const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const checks=[];
async function check(id,fn){await fn();checks.push({id,status:'passed'})}
try{
await page.goto(pathToFileURL(path.join(root,'project-control/dashboard/index.html')).href);
await check('architecture-render',async()=>{if(await page.locator('.node').count()!==snapshot.architecture.length)throw Error('Missing architecture nodes');if(await page.locator('.node.accepted').count()!==expectedAccepted)throw Error('Acceptance incorrect');if(await page.locator('.node.active').count()!==expectedActive)throw Error('M04 should not glow')});
await check('file-mode-truthful',async()=>{if(!(await page.locator('#sync').innerText()).includes('快照'))throw Error('File mode not labelled')});
await page.screenshot({path:path.join(target,'architecture-dark.png'),fullPage:true});
await check('progress-tab',async()=>{await page.getByRole('tab',{name:'项目进度图'}).click();if(!(await page.locator('#progress').isVisible()))throw Error('Tab not working');if(await page.locator('.module-card').count()!==snapshot.modules.length)throw Error('Missing modules');if(await page.locator('.step').count()!==snapshot.steps.length)throw Error('Missing steps')});
await page.screenshot({path:path.join(target,'progress-dark.png'),fullPage:true});
await check('module-select',async()=>{await page.locator('.module-card').filter({hasText:'M02'}).click();if((await page.locator('#detail-id').innerText())!=='M02')throw Error('Module selection failed');if(snapshot.modules.find(m=>m.id==='M02').pending_items && !(await page.locator('#detail-body').innerText()).includes('历史'))throw Error('Pending legacy scope hidden')});
await check('theme-selection',async()=>{await page.locator('#theme').click();if(await page.locator('html').getAttribute('data-theme')!=='light')throw Error('Theme not applied');if(!(await page.locator('#theme').innerText()).includes('黑色'))throw Error('Theme label missing')});
await page.getByRole('tab',{name:'新架构图'}).click();await page.screenshot({path:path.join(target,'architecture-light.png'),fullPage:true});
await check('narrow-screen',async()=>{await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('Mobile overflow');await page.getByRole('tab',{name:'项目进度图'}).click();if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('Progress mobile overflow')});
await page.screenshot({path:path.join(target,'progress-mobile.png'),fullPage:true});
await check('no-script-errors',async()=>{if(errors.length)throw Error('Browser runtime error')});
await fs.writeFile(path.join(target,'results.json'),JSON.stringify({status:'passed',checks,scope:'isolated local diagram only; no business UI, model, warehouse or default service',errors},null,2));
console.log(JSON.stringify({status:'passed',checks:checks.length}));
}finally{await browser.close()}
