"""Disposable real React/API/SDK(fake provider)/MCP batch-plan confirmation QA.
No default service, corporate data, actual model charge or deployment.
"""
from pathlib import Path
import sys,threading,time,socket,subprocess,os,json
import uvicorn
ROOT=Path(__file__).resolve().parents[5]
sys.path[:0]=[str(ROOT/'services/api/src'),str(ROOT/'services/api/tests'),str(ROOT/'scripts')]
from test_sdk_batch_bridge import BatchHandler,prepared
from test_sdk_slot_bridge import SlotsGateway
from dev import node_path,frontend_environment
from uuid import uuid4


def port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]


def run(target):
    server=SlotsGateway('batch');server.RequestHandlerClass=BatchHandler
    gw=threading.Thread(target=server.serve_forever,daemon=True);gw.start()
    source=target/('synthetic-'+str(uuid4()));source.mkdir()
    app,sdk,body=prepared(source,server.server_port,True)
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
 await page.goto(web);const id=await page.evaluate(async body=>{const response=await fetch('/api/v1/agent/tasks',{method:'POST',headers:{'Content-Type':'application/json','X-Workspace-Request':'1'},body:JSON.stringify(body)});if(!response.ok)throw Error('startfailed');return (await response.json()).id},body);
 let waiting=null;for(let i=0;i<120;i++){const task=await page.evaluate(async id=>await(await fetch('/api/v1/agent/tasks/'+id)).json(),id);if(task.batch_task_id){waiting=task;break;}await page.waitForTimeout(500);}if(!waiting)throw Error('no batch proposal');
 await page.evaluate(async id=>{const React=await import('/node_modules/.vite/deps/react.js');const DOM=await import('/node_modules/.vite/deps/react-dom_client.js');const Card=(await import('/src/AgentTaskCard.tsx')).default;document.body.replaceChildren();const node=document.createElement('div');node.style.cssText='margin:20px auto;max-width:1000px;padding:16px';document.body.append(node);const root=(DOM.createRoot??DOM.default.createRoot)(node);const render=async()=>{const task=await(await fetch('/api/v1/agent/tasks/'+id)).json();root.render((React.createElement??React.default.createElement)(Card,{task,onChanged:render}));};await render();window.batchPoll=setInterval(render,1000)},id);
 await page.getByRole('checkbox',{name:'确认整个多查询计划与合并顺序'}).waitFor();if(!(await page.getByRole('button',{name:'确认执行多查询计划'}).isDisabled()))throw Error('implicitconfirmation');
 if(await page.getByRole('button',{name:'确认执行查询',exact:true}).count())throw Error('singlequerybypass');
 const panel=page.getByRole('region',{name:'多查询计划与确认'});if(!(await panel.innerText()).includes('2026-10-01')||!(await panel.innerText()).includes('2026-10-21'))throw Error('missing scope dates');
 await page.screenshot({path:out+'/batch-before-confirm.png',fullPage:true});
 await page.getByRole('checkbox',{name:'确认整个多查询计划与合并顺序'}).check();const confirming=page.waitForResponse(r=>r.url().includes('/batches/')&&r.url().endsWith('/confirm'),{timeout:60000});await page.getByRole('button',{name:'确认执行多查询计划'}).click();const confirmedResponse=await confirming;const confirmed=await confirmedResponse.json();if(confirmedResponse.status()!==200||confirmed.phase!=='SUCCEEDED')throw Error('batch confirmation '+JSON.stringify({http:confirmedResponse.status(),phase:confirmed.phase,code:confirmed.error_code??confirmed.code}));
 await page.getByRole('table',{name:'多查询合并结果'}).waitFor();let result=null;for(let i=0;i<120;i++){const task=await page.evaluate(async id=>await(await fetch('/api/v1/agent/tasks/'+id)).json(),id);if(task.phase==='SUCCEEDED'&&task.batch_result){result=task;break;}await page.waitForTimeout(500);}if(!result||!result.sql_executed||result.batch_result.rows[0][1]!=='11325')throw Error('no authoritative batch QA data');
 await page.screenshot({path:out+'/batch-desktop.png',fullPage:true});await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('mobileoverflow');await page.screenshot({path:out+'/batch-mobile.png',fullPage:true});
 if(errors.length)throw Error('runtimeerror');await fs.writeFile(out+'/batch-ui-results.json',JSON.stringify({status:'passed',checks:['actualSDKmodelproposal','actualReactAPIandMCP','explicitWholePlanConfirmation','noSingleQueryBypass','visibleCanonicalPeriodScopes','authoritativeTwoQueryQAMergePublication','noMobileOverflow','noJSerrors'],scope:'owned disposable fixture, no actual provider/defaultruntime',errors},null,2));await page.evaluate(()=>clearInterval(window.batchPoll));console.log('SDK new-query batch UI checks passed');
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
        (target/'batch-ui-command.txt').write_text(r.stdout+r.stderr,encoding='utf-8');print(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError('batch UI failed')
    finally:
        vite.terminate();vite.wait(timeout=15);api.should_exit=True;thread.join(20);server.shutdown();server.server_close();gw.join(10)
        if thread.is_alive():raise RuntimeError('fixture API did not close')

if __name__=='__main__':run(Path(__file__).resolve().parent)
