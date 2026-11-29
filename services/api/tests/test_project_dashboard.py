"""Read-only progress diagram contract/security tests on synthetic state copies."""
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('project_dashboard',ROOT/'scripts/project_dashboard.py')
dashboard=importlib.util.module_from_spec(spec);spec.loader.exec_module(dashboard)


def state(tmp_path):
    root=tmp_path/'project';base=root/'project-control';(base/'dashboard').mkdir(parents=True)
    for name in ('layout.json','template.html'):
        (base/'dashboard'/name).write_bytes((ROOT/'project-control/dashboard'/name).read_bytes())
    config=json.loads((ROOT/'project-control/dashboard/layout.json').read_text(encoding='utf-8'))
    p=dict(project={'id':'universal-data-agent'},revision=1,updated_at='2026-11-05T00:00:00+00:00',
           active_module='M04',decisions=[],release_gates=[{'status':'not_run'}],working_state=[],
           next_action={'description':'synthetic'},modules=[dict(id=m['id'],status='active' if m['id']=='M04' else 'pending',
           maturity='not_verified',approvals={'delivery':None},audit={'verdict':'not_run'},
           implementation_items=[],tests=[],evidence=[]) for m in config['modules']])
    # Entirely synthetic fixture. No real history, decisions, notes or evidence copied.
    (base/'progress.json').write_text(json.dumps(p),encoding='utf-8')
    return root,p


def save(root,p):
    (root/'project-control/progress.json').write_text(json.dumps(p),encoding='utf-8')


def test_safe_projection_has_no_raw_history_or_secret_fields(tmp_path):
    root,p=state(tmp_path)
    p['working_state']=['SYNTHETIC_PRIVATE_SENTINEL']
    p['next_action']['description']='SYNTHETIC_PRIVATE_SENTINEL'
    p['modules'][0]['name']='SYNTHETIC_PRIVATE_SENTINEL'
    p['updated_at']='SYNTHETIC_PRIVATE_SENTINEL'
    save(root,p)
    snapshot=dashboard.build_snapshot(root)
    html=dashboard.render(snapshot,root)
    assert 'SYNTHETIC_PRIVATE_SENTINEL' not in html
    assert 'working_state' not in snapshot and 'decisions' not in snapshot
    assert snapshot['updated_at']==''
    assert snapshot['accepted_modules']==0 # Missing copied evidence must not glow.


def synthetic_evidence(root,module,test_id,source_path):
    code=root/source_path;code.parent.mkdir(parents=True,exist_ok=True);code.write_text('synthetic code',encoding='utf-8')
    folder=root/'project-control/modules/M04/evidence/synthetic';folder.mkdir(parents=True,exist_ok=True)
    result=folder/'results.json';result.write_text('{}',encoding='utf-8')
    (folder/'sources.json').write_text(json.dumps({source_path:hashlib.sha256(code.read_bytes()).hexdigest()}),encoding='utf-8')
    module['evidence'].append(dict(id='synthetic-proof',path=result.relative_to(root).as_posix(),sha256=hashlib.sha256(result.read_bytes()).hexdigest(),stale=False))
    module['tests'].append(dict(id=test_id,status='passed',exit_code=0,evidence_id='synthetic-proof'))


def test_step_requires_done_test_evidence_and_unchanged_source(tmp_path):
    root,p=state(tmp_path);module=next(m for m in p['modules'] if m['id']=='M04')
    definition=dict(items=['synthetic-item'],tests=['synthetic-test'],source_paths=['services/api/src/synthetic.py'])
    assert dashboard.checked_step(root,module,definition)=='pending'
    module['implementation_items'].append(dict(id='synthetic-item',status='done'))
    synthetic_evidence(root,module,'synthetic-test',definition['source_paths'][0])
    assert dashboard.checked_step(root,module,definition)=='done'
    (root/definition['source_paths'][0]).write_text('changed source',encoding='utf-8')
    assert dashboard.checked_step(root,module,definition)=='recheck'
    module['evidence'][-1]['stale']=True
    assert dashboard.checked_step(root,module,definition)=='recheck'


def test_all_items_done_never_closes_module_without_acceptance(tmp_path):
    root,p=state(tmp_path);module=next(m for m in p['modules'] if m['id']=='M04')
    for item in module['implementation_items']:item['status']='done'
    save(root,p)
    current=next(m for m in dashboard.build_snapshot(root)['modules'] if m['id']=='M04')
    assert current['status']=='active'


def test_module_glow_requires_delivery_and_valid_audit(tmp_path):
    root,p=state(tmp_path);module=next(m for m in p['modules'] if m['id']=='M04')
    module['status']='closed';module['approvals']['delivery']='synthetic-delivery'
    p['decisions'].append(dict(id='synthetic-delivery'))
    synthetic_evidence(root,module,'synthetic-test','services/api/src/synthetic.py')
    module['audit']=dict(verdict='pass',evidence_id='synthetic-proof')
    save(root,p)
    assert next(m for m in dashboard.build_snapshot(root)['modules'] if m['id']=='M04')['status']=='accepted'
    module['approvals']['delivery']=None;save(root,p)
    assert next(m for m in dashboard.build_snapshot(root)['modules'] if m['id']=='M04')['status']=='recheck'


def test_outside_evidence_and_non_report_files_are_never_read(tmp_path):
    root,p=state(tmp_path)
    outside=tmp_path/'private.json';outside.write_text('synthetic-private',encoding='utf-8')
    evidence=dict(path='../private.json',sha256=hashlib.sha256(outside.read_bytes()).hexdigest(),stale=False)
    assert not dashboard.evidence_ok(root,evidence)
    assert not dashboard.evidence_ok(root,dict(path='secret.pdf',sha256='a'*64,stale=False))
    with pytest.raises(ValueError):dashboard.within(root,'../private.json')


def test_generated_static_snapshot_has_safe_script_encoding(tmp_path):
    root,p=state(tmp_path);config=json.loads((root/'project-control/dashboard/layout.json').read_text(encoding='utf-8'))
    config['title']='</script><script>syntheticInjection()</script>'
    (root/'project-control/dashboard/layout.json').write_text(json.dumps(config),encoding='utf-8')
    dashboard.generate(root)
    html=(root/'project-control/dashboard/index.html').read_text(encoding='utf-8')
    assert '</script><script>syntheticInjection()' not in html
    assert '\\u003c/script' in html


def test_loopback_server_updates_snapshots_and_cannot_serve_project(tmp_path):
    import threading
    from urllib.request import build_opener,ProxyHandler
    from urllib.error import HTTPError
    root,p=state(tmp_path);server=dashboard.create_server(root,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    opener=build_opener(ProxyHandler({}))
    try:
        with opener.open(base+'/status.json',timeout=3) as response:
            assert json.loads(response.read())['revision']==1
            assert response.headers['Cache-Control']=='no-store'
        p['revision']=2;save(root,p)
        with opener.open(base+'/status.json',timeout=3) as response:
            assert json.loads(response.read())['revision']==2
        assert json.loads((root/'project-control/dashboard/status.json').read_text(encoding='utf-8'))['revision']==2
        with pytest.raises(HTTPError) as error:opener.open(base+'/project-control/progress.json',timeout=3)
        assert error.value.code==404
    finally:
        server.shutdown();server.server_close();thread.join(3)
