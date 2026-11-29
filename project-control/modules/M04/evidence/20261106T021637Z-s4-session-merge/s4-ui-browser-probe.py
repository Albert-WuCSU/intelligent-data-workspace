"""Disposable real API + mounted real React merge panel QA on synthetic MCP data.
Never reloads default ports or reads default data/credentials; child processes
belong only to this fixture and are stopped after the check.
"""
from pathlib import Path
import sys,threading,socket,time,subprocess,os,json
import uvicorn
ROOT=Path(__file__).resolve().parents[5]
sys.path[:0]=[str(ROOT/'services/api/src'),str(ROOT/'services/api/tests'),str(ROOT/'scripts')]
from test_merge_tasks import _http_records
from test_sdk_s2_coordinator import setup_time
from dev import node_path,frontend_environment
import asyncio

def port():
    s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p

def run(target):
    from uuid import uuid4
    fixture=target/('synthetic-'+str(uuid4()));fixture.mkdir(exist_ok=False)
    app,sdk,body=setup_time(fixture);a,b=asyncio.run(_http_records(sdk,body))
    apiport,webport=port(),port()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=apiport,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    env=frontend_environment(os.environ);env['PLAYWRIGHT_EXECUTABLE_PATH']='C:/Program Files/Google/Chrome/Application/chrome.exe'
    vite=subprocess.Popen([node_path(),str(ROOT/'apps/web/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port',str(webport),'--strictPort'],cwd=ROOT/'apps/web',env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    code=r'''
import {chromium} from './apps/web/node_modules/@playwright/test/index.mjs';import fs from 'node:fs/promises';
const api=process.argv[1],web=process.argv[2],taskId=process.argv[3],out=process.argv[4];
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH,headless:true});
const page=await browser.newPage({viewport:{width:1280,height:1080}});let mergeId='';const errors=[];
page.on('pageerror',e=>errors.push(e.message));
await page.route('**/api/v1/**',async route=>{const headers={...route.request().headers()};delete headers.origin;const response=await route.fetch({url:api+new URL(route.request().url()).pathname,headers});await route.fulfill({response})});
try{
 await page.goto(web);
 await page.evaluate(async id=>{const React=await import('/node_modules/.vite/deps/react.js');const ReactDOM=await import('/node_modules/.vite/deps/react-dom_client.js');const Panel=(await import('/src/MergeTaskPanel.tsx')).default;const task=await (await fetch('/api/v1/agent/tasks/'+id)).json();document.body.replaceChildren();const div=document.createElement('div');div.style.cssText='max-width:1000px;margin:30px auto;padding:20px';document.body.append(div);(ReactDOM.createRoot??ReactDOM.default.createRoot)(div).render((React.createElement??React.default.createElement)(Panel,{task}));},taskId);
 await page.getByRole('button',{name:'查看本会话可比较结果'}).click();
 await page.locator('select[aria-label="另一已发布结果"]').selectOption({index:1});
 await page.locator('select[aria-label="结果计算方式"]').selectOption('sum_disjoint');
 const proposed=page.waitForResponse(r=>r.url().endsWith('/api/v1/agent/merges')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'核验合并口径'}).click();const proposedResponse=await proposed;const payload=await proposedResponse.json();if(proposedResponse.status()!==200)throw Error('fixture merge response '+proposedResponse.status()+' '+payload.code);mergeId=payload.id;
 if(!(await page.getByRole('button',{name:'确认计算已有结果'}).isDisabled()))throw Error('Confirmation must be explicit');
 await page.getByRole('checkbox',{name:'确认已有结果合并口径'}).check();await page.getByRole('button',{name:'确认计算已有结果'}).click();
 await page.getByRole('table',{name:'已有结果合并数据'}).waitFor();
 if(!(await page.getByRole('table',{name:'已有结果合并数据'}).innerText()).includes('11325'))throw Error('Actual aggregate merge gold mismatch');
 await page.screenshot({path:out+'/merge-panel-desktop.png',fullPage:true});
 await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('Mobile overflow');
 await page.screenshot({path:out+'/merge-panel-mobile.png',fullPage:true});if(errors.length)throw Error('Runtime error');
 await fs.writeFile(out+'/browser-results.json',JSON.stringify({status:'passed',checks:['actual-react-and-api','existing-task-selection','no-implicit-confirmation','real-synthetic-MCP-QA-11325','responsive-no-overflow','no-js-error'],scope:'disposable synthetic fixture; not real user study or default service verification',errors},null,2));
 console.log('Merge UI actual API checks passed');
}finally{await browser.close()}
'''
    try:
        for _ in range(120):
            if server.started:
                try:
                    with socket.create_connection(('127.0.0.1',webport),timeout=.2):break
                except OSError:pass
            time.sleep(.1)
        r=subprocess.run([node_path(),'--input-type=module','-e',code,f'http://127.0.0.1:{apiport}',f'http://127.0.0.1:{webport}',a.task.id,str(target)],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
        (target/'browser-command.txt').write_text(r.stdout+r.stderr,encoding='utf-8');print(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError('browser check failed')
    finally:
        vite.terminate();vite.wait(timeout=15);server.should_exit=True;thread.join(20)
        if thread.is_alive():raise RuntimeError('fixture server did not close')

if __name__=='__main__':run(Path(__file__).resolve().parent)
