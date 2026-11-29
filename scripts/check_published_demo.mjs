import {chromium} from '../apps/web/node_modules/@playwright/test/index.mjs';import fs from 'node:fs/promises';import path from 'node:path';
const url=process.argv[2],out=path.resolve(process.argv[3]),root=process.cwd();if(!out.startsWith(root+path.sep))throw Error('Evidence path');const origin=new URL(url).origin;await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chrome',headless:true});const page=await browser.newPage({viewport:{width:1440,height:1050}});const requests=[],bad=[],errors=[],checks=[];
page.on('pageerror',e=>errors.push(e.message));page.on('response',r=>{if(r.status()>=400)bad.push({url:r.url(),status:r.status()});});await page.route(/^https?:/,r=>{requests.push(r.request().url());if(new URL(r.request().url()).origin!==origin)return r.abort();return r.continue();});
async function check(id,fn){await fn();checks.push({id,status:'passed'});}
try{
const r=await page.goto(url,{waitUntil:'networkidle',timeout:60000});if(!r?.ok())throw Error('Demo response '+r?.status());await page.locator('.scenario').first().waitFor();
await check('public-no-login-entry',async()=>{if(!(await page.locator('.demo-banner').innerText()).includes('合成引导'))throw Error('Missing public demo');if(await page.locator('input[type=password]').count())throw Error('Login required');});
await page.screenshot({path:path.join(out,'public-home.png'),fullPage:true});
await page.locator('[data-scenario=query]').click();await page.getByRole('button',{name:'订单量 · 按有效订单计数',exact:true}).click();await page.getByRole('button',{name:'确认本地合成计算',exact:true}).click();
await check('public-confirmed-local-result',async()=>{if(!(await page.locator('.result-number').innerText()).includes('1,911'))throw Error('Wrong result');});
await page.locator('#new-chat').click();await page.locator('[data-scenario=attachment]').click();await page.getByRole('button',{name:'确认使用全部 6000 个 ID',exact:true}).click();await check('public-full-attachment-demo',async()=>{if(!(await page.locator('.result-number').innerText()).includes('53,970'))throw Error('Wrong total');});
await page.locator('#theme').click();await check('public-theme',async()=>{if(await page.locator('html').getAttribute('data-theme')!=='dark')throw Error('Theme fail');});
await page.setViewportSize({width:390,height:844});await check('public-mobile',async()=>{if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Overflow');});
await page.locator('.progress-link').click();await check('public-progress',async()=>{if(!(await page.locator('#sync').innerText()).includes('发布快照'))throw Error('False live status');await page.getByRole('tab',{name:'项目进度图'}).click();if(!(await page.locator('#progress').isVisible()))throw Error('Missing progress');});
await check('public-resources-only-no-api',async()=>{if(errors.length||bad.length)throw Error(JSON.stringify({errors,bad}));if(requests.some(u=>new URL(u).origin!==origin||u.includes('/api/')))throw Error('External/API request');});
await fs.writeFile(path.join(out,'results.json'),JSON.stringify({status:'passed',url,checks,requests,bad,errors,authentication:'none; fresh browser context',scope:'public static synthetic demo and progress only, not real product deployment'},null,2));console.log(JSON.stringify({status:'passed',checks:checks.length,url}));
}catch(e){await fs.writeFile(path.join(out,'failure.json'),JSON.stringify({status:'failed',url,error:String(e),checks,requests,bad,errors},null,2));throw e;}finally{await browser.close();}
