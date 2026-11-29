/** Offline portfolio QA; no product service, model, or remote requests. */
import { chromium } from '../apps/web/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const root=path.resolve(process.argv[2]||'.');
const evidence=path.resolve(process.argv[3]);
if(!evidence.startsWith(root+path.sep))throw Error('Evidence must stay in workspace');
await fs.mkdir(evidence,{recursive:true});
const assets=path.join(root,'docs/portfolio/assets');
const snapshot=JSON.parse(await fs.readFile(path.join(root,'docs/portfolio/progress-snapshot.json'),'utf-8'));
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_EXECUTABLE_PATH?undefined:'chrome',executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH||undefined,headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1050}});
const errors=[],requests=[],checks=[];
page.on('pageerror',e=>errors.push(e.message));
await page.route(/^https?:/,route=>{requests.push(route.request().url());return route.abort();});
async function check(id,fn){await fn();checks.push({id,status:'passed'});}
try{
 for(const [name,width,height] of [['hero',1160,360],['architecture',1160,780]]){
  await page.setViewportSize({width,height});
  await page.goto(pathToFileURL(path.join(assets,name+'.svg')).href);
  await check(name+'-svg',async()=>{if(await page.locator('parsererror').count())throw Error('Malformed SVG');});
  await page.screenshot({path:path.join(assets,name+'.png')});
 }
 await page.setViewportSize({width:1440,height:1050});
 await page.goto(pathToFileURL(path.join(root,'docs/portfolio/progress.html')).href);
 await check('published-snapshot-label',async()=>{if(!(await page.locator('#sync').innerText()).includes('发布快照'))throw Error('False live claim');});
 const archIds=new Set(snapshot.architecture.map(n=>n.id));
 await check('fluorescence-from-acceptance',async()=>{if(await page.locator('.node.accepted').count()!==snapshot.modules.filter(m=>archIds.has(m.id)&&m.status==='accepted').length)throw Error('Incorrect fluorescence');if(await page.locator('.node.accepted[aria-label^="M04 "]').count())throw Error('M04 cannot glow');});
 await page.screenshot({path:path.join(assets,'progress-dark.png'),fullPage:true});
 await page.getByRole('tab',{name:'项目进度图'}).click();
 await check('step-states',async()=>{if(await page.locator('.step').count()!==snapshot.steps.length)throw Error('Missing steps');for(const id of ['QF-UI','QF-ROUTE','QF-KNOWLEDGE','QF-ATTACH']){if(snapshot.steps.find(s=>s.id===id)?.status!=='pending')throw Error('New requirement green');}});
 await page.screenshot({path:path.join(assets,'steps-dark.png'),fullPage:true});
 await page.locator('.module-card').filter({hasText:'M02'}).click();
 await check('module-detail',async()=>{if((await page.locator('#detail-id').innerText())!=='M02')throw Error('Selection failed');});
 await page.locator('#theme').click();
 await check('theme',async()=>{if(await page.locator('html').getAttribute('data-theme')!=='light')throw Error('Theme failed');});
 await page.setViewportSize({width:390,height:844});
 await check('mobile-no-overflow',async()=>{if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Overflow');});
 await page.screenshot({path:path.join(evidence,'mobile.png'),fullPage:true});
 await check('offline-no-network-or-errors',async()=>{if(requests.length||errors.length)throw Error('Unexpected network or error');});
 const readme=await fs.readFile(path.join(root,'README.md'),'utf-8');
 await check('relative-readme-links',async()=>{for(const m of readme.matchAll(/\]\(([^)]+)\)|href="([^"]+)"/g)){const url=m[1]||m[2];if(url.startsWith('#')||/^https?:/.test(url))continue;await fs.access(path.resolve(root,url.split('#')[0]));}});
 await check('no-fake-live-demo',async()=>{if(!readme.includes('合成引导'))throw Error('Missing demo boundary');if(readme.includes('<iframe')||readme.includes('<script'))throw Error('Unsupported README embed');});
 const sources={};for(const f of ['README.md','docs/DEMO_OPTIONS.md','scripts/export_portfolio.py','scripts/check_portfolio.mjs','docs/portfolio/progress.html','docs/portfolio/progress-snapshot.json']){const crypto=await import('node:crypto');sources[f]=crypto.createHash('sha256').update(await fs.readFile(path.join(root,f))).digest('hex');}
 await fs.writeFile(path.join(evidence,'sources.json'),JSON.stringify(sources,null,2));
 await fs.writeFile(path.join(evidence,'results.json'),JSON.stringify({status:'passed',checks,revision:snapshot.revision,errors,networkRequests:requests,scope:'offline authored portfolio visuals and sanitized dashboard only; product/model/deployment not_run'},null,2));
 console.log(JSON.stringify({status:'passed',checks:checks.length,revision:snapshot.revision}));
}finally{await browser.close();}
