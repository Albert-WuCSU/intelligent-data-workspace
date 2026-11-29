"""Read-only, public-safe project diagrams generated from validated PDCA state.

No raw history/decisions/notes/URLs/owner/data or model calls. --serve exposes
only this sanitized dashboard at loopback; never the project or evidence tree.
"""
import argparse
import hashlib
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import webbrowser
import threading
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / 'project-control/dashboard'
STATES = {'closed','active','pending','needs_recheck'}


def within(root, path):
    original=root/path
    current=original
    while current != root:
        if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):
            raise ValueError('linked project reference')
        if current == current.parent:raise ValueError('unsafe project reference')
        current=current.parent
    target=original.resolve()
    if root.resolve() not in target.parents or target.is_symlink():
        raise ValueError('unsafe project reference')
    return target


def evidence_ok(root, evidence):
    try:
        if not evidence or evidence.get('stale') or not isinstance(evidence.get('sha256'),str):return False
        if not evidence['path'].startswith('project-control/modules/') or '/evidence/' not in evidence['path'] or Path(evidence['path']).suffix not in ('.json','.md','.txt'):return False
        path=within(root,evidence['path'])
        if path.stat().st_size>4_000_000:return False
        return hashlib.sha256(path.read_bytes()).hexdigest()==evidence['sha256']
    except (KeyError,OSError,ValueError,TypeError):return False


def checked_step(root, module, definition):
    items={i['id']:i.get('status') for i in module.get('implementation_items',[])}
    tests={t['id']:t for t in module.get('tests',[])}
    evidences={e['id']:e for e in module.get('evidence',[])}
    if any(items.get(i)!='done' for i in definition['items']):return 'pending'
    if not definition['tests']:return 'pending'
    for id in definition['tests']:
        t=tests.get(id,{})
        if t.get('status')!='passed' or t.get('exit_code')!=0:return 'pending'
        evidence=evidences.get(t.get('evidence_id'))
        if not evidence_ok(root,evidence):return 'recheck'
        # Check only this step's files, not an unrelated global code fingerprint.
        if definition['source_paths']:
            try:
                proof=within(root,(within(root,evidence['path']).parent/'sources.json').relative_to(root))
                if proof.stat().st_size>2_000_000:return 'recheck'
                recorded=json.loads(proof.read_text(encoding='utf-8'))
                for path in definition['source_paths']:
                    actual=within(root,path)
                    if not actual.is_file() or hashlib.sha256(actual.read_bytes()).hexdigest()!=recorded.get(path):return 'recheck'
            except (OSError,ValueError,TypeError):return 'recheck'
    return 'done'


def build_snapshot(root=ROOT):
    root=Path(root).resolve()
    config=json.loads((root/'project-control/dashboard/layout.json').read_text(encoding='utf-8'))
    progress=json.loads((root/'project-control/progress.json').read_text(encoding='utf-8'))
    if progress.get('project',{}).get('id')!='universal-data-agent' or not isinstance(progress.get('revision'),int):
        raise ValueError('invalid project state')
    by_id={m['id']:m for m in progress['modules']}
    decisions={d['id'] for d in progress.get('decisions',[])}
    modules=[]
    for spec in config['modules']:
        m=by_id.get(spec['id'],{})
        state=m.get('status','pending')
        if state not in STATES:state='needs_recheck'
        audit=m.get('audit',{})
        accepted=bool(state=='closed' and m.get('approvals',{}).get('delivery') in decisions and audit.get('verdict')=='pass'
                      and evidence_ok(root,next((e for e in m.get('evidence',[]) if e['id']==audit.get('evidence_id')),None)))
        modules.append(dict(id=spec['id'],label=spec['label'],status='accepted' if accepted else ('recheck' if state in ('closed','needs_recheck') else state),
                            maturity=m.get('maturity') if m.get('maturity') in ('local_ready','not_verified','production_verified','staging_verified') else 'not_verified',
                            pending_items=sum(i.get('status')!='done' for i in m.get('implementation_items',[]))))
    m04=by_id.get('M04',{})
    steps=[]
    for definition in config['m04_steps']:
        steps.append(dict(id=definition['id'],label=definition['label'],kind=definition['kind'],status=checked_step(root,m04,definition)))
    try:
        stamp=datetime.fromisoformat(progress.get('updated_at',''))
        updated_at=stamp.isoformat() if stamp.utcoffset() is not None else ''
    except (ValueError,TypeError):updated_at=''
    baseline_steps={}
    for module,definitions in config.get('baseline_steps',{}).items():
        items={i['id']:i.get('status') for i in by_id.get(module,{}).get('implementation_items',[])}
        accepted=next((m['status']=='accepted' for m in modules if m['id']==module),False)
        baseline_steps[module]=[dict(id=d['id'],label=d['label'],status='done' if items.get(d['id'])=='done' and accepted else ('recheck' if items.get(d['id'])=='done' else 'pending')) for d in definitions]
    # Fixed fields and authored labels only. No progress/plan/decision free text.
    return dict(schema_version=1,revision=progress['revision'],updated_at=updated_at,
                active_module=progress.get('active_module') if progress.get('active_module') in by_id and progress.get('active_module') in {m['id'] for m in modules} else 'unknown',
                modules=modules,steps=steps,baseline_steps=baseline_steps,architecture=config['architecture'],title=config['title'],
                accepted_modules=sum(m['status']=='accepted' for m in modules),
                done_steps=sum(s['status']=='done' for s in steps),
                unverified_gates=sum(g.get('status')!='passed' for g in progress.get('release_gates',[])),
                scope_label='荧光仅表示已验收的本机交付范围；不代表完整 V2、企业生产或所有远期能力。')


def render(snapshot, root=ROOT):
    template=(Path(root)/'project-control/dashboard/template.html').read_text(encoding='utf-8')
    data=json.dumps(snapshot,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return template.replace('/*__SNAPSHOT__*/{}',data)


def publish_snapshot(data,root=ROOT):
    root=Path(root).resolve();target=root/'project-control/dashboard'
    html=render(data,root)
    for name,content in [('index.html',html),('status.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n')]:
        path=within(root,(target/name).relative_to(root));temporary=within(root,path.with_suffix(path.suffix+'.tmp').relative_to(root));temporary.write_text(content,encoding='utf-8',newline='\n');temporary.replace(path)
    return data


def generate(root=ROOT):
    return publish_snapshot(build_snapshot(root),root)


def create_server(root=ROOT, port=0):
    root=Path(root).resolve()
    update_lock=threading.Lock()
    last_snapshot=None
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            nonlocal last_snapshot
            if self.path not in ('/','/index.html','/status.json'):
                self.send_error(404);return
            try:
                with update_lock:
                    snapshot=build_snapshot(root)
                    stamp=hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()
                    if stamp!=last_snapshot:
                        publish_snapshot(snapshot,root)
                        last_snapshot=stamp
                body=(json.dumps(snapshot,ensure_ascii=False) if self.path=='/status.json' else render(snapshot,root)).encode('utf-8')
            except (ValueError,KeyError,OSError,TypeError):
                self.send_response(503);self.end_headers();self.wfile.write(b'Project status unavailable');return
            self.send_response(200)
            self.send_header('Content-Type','application/json; charset=utf-8' if self.path=='/status.json' else 'text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(body)
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)


def serve(root=ROOT, port=8765, open_browser=False):
    server=create_server(root,port)
    url=f'http://127.0.0.1:{server.server_port}'
    print('Dashboard:',url,flush=True)
    if open_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',default=str(ROOT));parser.add_argument('--serve',action='store_true');parser.add_argument('--open',action='store_true');parser.add_argument('--port',type=int,default=8765);args=parser.parse_args()
    generate(args.root)
    if args.serve:serve(args.root,args.port,args.open)
    else:print('Updated project-control/dashboard/index.html')
