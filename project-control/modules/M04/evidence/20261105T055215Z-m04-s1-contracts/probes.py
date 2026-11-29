"""Additional isolated S1 boundary probes; run with --root project root."""
import argparse
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--root', required=True)
root = Path(parser.parse_args().root).resolve()
sys.path[:0] = [str(root / 'services/api/src'), str(root / 'services/api/tests')]
from pydantic import ValidationError
from data_workspace.agent_v2_contracts import S1Denied, validate_bundle, contract_hash
from test_agent_v2_contracts import bundle, replaced

results = []
def denies(name, fn, error, code=None):
    try:
        fn()
    except error as exc:
        if code and str(exc) != code:
            raise AssertionError(name) from None
        results.append({'id': name, 'status': 'passed'})
    else:
        raise AssertionError(name)

i, c, p, g = bundle()
for field, value in [('request_id', 'request-other'), ('request_hash', 'b' * 64)]:
    denies(field, lambda field=field,value=value: validate_bundle(i,c,p,replaced(g,**{field:value})), S1Denied, 'S1_REQUEST_STALE')
for value in (True, 0, 1, 'false'):
    denies('execution-enabled-' + repr(value), lambda value=value: replaced(p,execution_enabled=value), ValidationError)
denies('context-budget-over-plan',lambda: validate_bundle(i,replaced(c,token_budget=5000),replaced(p,context_hash=contract_hash(replaced(c,token_budget=5000))),g),S1Denied,'S1_BUDGET_DENIED')
denies('duplicate-context-fields',lambda: replaced(c,allowed_fields=[c.allowed_fields[0].model_dump(mode='json')]*2),ValidationError)
denies('unknown-source-context',lambda: replaced(c,allowed_fields=[{'source_ref':'other-source','field_ref':'field'}]),ValidationError)
a=p.nodes[0].model_dump(mode='json')
b={**a,'id':'n2','output':{**a['output'],'artifact_ref':'out2'}}
denies('task-count-over-budget',lambda:replaced(p,nodes=[a,b],budget={**p.budget.model_dump(mode='json'),'max_nodes':1}),ValidationError)
denies('model-version-number-not-string',lambda: replaced(g.binding,model_version=1),ValidationError)
denies('inline-reference-content',lambda: replaced(c.references[0],kind='result_rows'),ValidationError)
print(json.dumps({'checks':results,'model_calls':0,'ledger_mutations':0},indent=2))
