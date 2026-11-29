"""Disposable true React+FastAPI+SDK(fake gateway)+synthetic-MCP asset-merge UI QA."""
from pathlib import Path
import sys,threading,subprocess,time,socket,os,json
import uvicorn
ROOT=Path(__file__).resolve().parents[5]
sys.path[:0]=[str(ROOT/'services/api/src'),str(ROOT/'services/api/tests'),str(ROOT/'scripts')]
from test_sdk_asset_bridge import AssetHandler,prepared
from test_sdk_slot_bridge import SlotsGateway
from dev import node_path,frontend_environment
from uuid import uuid4


def port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]


def run(target):
    gateway=SlotsGateway('assets');gateway.RequestHandlerClass=AssetHandler
    gw=threading.Thread(target=gateway.serve_forever,daemon=True);gw.start()
    source=target/('synthetic-'+str(uuid4()));source.mkdir()
    app,sdk,body,a,b=prepared(source,gateway.server_port)
    ap,vp=port(),port();api=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=ap,log_level='error'))
    thread=threading.Thread(target=api.run,daemon=True);thread.start()
    env=frontend_environment(os.environ);env['PLAYWRIGHT_EXECUTABLE_PATH']='C:/Program Files/Google/Chrome/Application/chrome.exe'
    vite=subprocess.Popen([node_path(),str(ROOT/'apps/web/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port',str(vp),'--strictPort'],cwd=ROOT/'apps/web',env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    code=r'''
import {chromium} from './apps/web/node_modules/@playwright/test/index.mjs';import fs from 'node:fs/promises';
const api=process.argv[1],web=process.argv[2],body=JSON.parse(process.argv[3]),out=process.argv[4];
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH,headless:true});const page=await browser.newPage({viewport:{width:1280,height:1080}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.route('**/api/v1/**',async route=>{const headers={...route.request().headers()};delete headers.origin;const response=await route.fetch({url:api+new URL(route.request().url()).pathname,headers});await route.fulfill({response})});
try{
 await page.goto(web);const id=await page.evaluate(async body=>{const response=await fetch('/api/v1/agent/tasks',{method:'POST',headers:{'Content-Type':'application/json','X-Workspace-Request':'1'},body:JSON.stringify(body)});if(!response.ok)throw Error('start failed');return (await response.json()).id},body);
 await page.waitForFunction(async id=>{const t=await(await fetch('/api/v1/agent/tasks/'+id)).json();return !!t.merge_task_id},id,{timeout:60000});
 await page.evaluate(async id=>{const React=await import('/node_modules/.vite/deps/react.js');const DOM=await import('/node_modules/.vite/deps/react-dom_client.js');const Card=(await import('/src/AgentTaskCard.tsx')).default;document.body.replaceChildren();const node=document.createElement('div');node.style.cssText='margin:20px auto;max-width:1000px;padding:16px';document.body.append(node);const root=(DOM.createRoot??DOM.default.createRoot)(node);const render=async()=>{const task=await(await fetch('/api/v1/agent/tasks/'+id)).json();root.render((React.createElement??React.default.createElement)(Card,{task,onChanged:render}));};await render();window.assetPoll=setInterval(render,1000)},id);
 await page.getByRole('checkbox',{name:'确认已有结果合并口径'}).waitFor();if(!(await page.getByRole('button',{name:'确认计算已有结果'}).isDisabled()))throw Error('implicit confirmation');
 if(await page.getByRole('button',{name:'确认执行查询',exact:true}).count())throw Error('SQL confirmation offered for merge');
 await page.getByRole('checkbox',{name:'确认已有结果合并口径'}).check();await page.getByRole('button',{name:'确认计算已有结果'}).click();
 await page.getByRole('table',{name:'已有结果合并数据'}).waitFor();let complete=false;for(let n=0;n<120;n++){const status=await page.evaluate(async id=>{const response=await fetch('/api/v1/agent/tasks/'+id);return await response.json()},id);if(status.phase==='SUCCEEDED'&&status.merged_result){complete=true;break;}await page.waitForTimeout(500);}if(!complete)throw Error('merged result never completed');
 const result=await page.evaluate(async id=>(await(await fetch('/api/v1/agent/tasks/'+id)).json()),id);if(result.sql_executed||!result.merged_result||result.merged_result.rows[0][1]!=='11325')throw Error('authoritative merge missing '+JSON.stringify({phase:result.phase,sql_executed:result.sql_executed,has_merge:!!result.merged_result,quality:result.merged_result?.quality,synthetic_gold:result.merged_result?.rows}));
 await page.screenshot({path:out+'/sdk-merge-desktop.png',fullPage:true});await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('mobile overflow');await page.screenshot({path:out+'/sdk-merge-mobile.png',fullPage:true});
 if(errors.length)throw Error('script errors');await fs.writeFile(out+'/sdk-ui-results.json',JSON.stringify({status:'passed',checks:['realSDK-model-selected-refs','realReact-and-API','explicitMerge-confirm-only','no-newSQL','authoritativeQA-published-result','no-mobile-overflow','no-js-errors'],scope:'synthetic disposable servers, no real provider or default runtime',errors},null,2));await page.evaluate(()=>clearInterval(window.assetPoll));console.log('SDK existing-artifact UI checks passed');
}finally{await page.unrouteAll({behavior:'ignoreErrors'});await browser.close()}
'''
    try:
        for _ in range(120):
            if api.started:
                try:
                    with socket.create_connection(('127.0.0.1',vp),timeout=.2):break
                except OSError:pass
            time.sleep(.1)
        r=subprocess.run([node_path(),'--input-type=module','-e',code,f'http://127.0.0.1:{ap}',f'http://127.0.0.1:{vp}',body.model_dump_json(),str(target)],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
        (target/'sdk-ui-command.txt').write_text(r.stdout+r.stderr,encoding='utf-8');print(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError('UI probe failed')
    finally:
        vite.terminate();vite.wait(timeout=15);api.should_exit=True;thread.join(20)
        gateway.shutdown();gateway.server_close();gw.join(10)
        if thread.is_alive():raise RuntimeError('disposable server did not exit')

if __name__=='__main__':run(Path(__file__).resolve().parent)
