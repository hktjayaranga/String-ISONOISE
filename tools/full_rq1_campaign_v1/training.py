"""Deterministic source-only training snapshots; never generate or label inputs."""
import json
from pathlib import Path
from .common import *
from .compatibility import suite_sha256


def original_cases(row):
    path=Path(row['original_test_suite_path'])
    require(suite_sha256(row)==row['original_test_suite_sha256'],'Original suite changed')
    if row['benchmark_family']=='QuixBugs':
        cases=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        require(all(isinstance(r[0],list) and all(type(x) is str for x in r[0]) for r in cases),'Canonical Python input representation changed')
        return cases
    inputs=sorted(p for p in path.iterdir() if p.is_file() and
                  ('input-' in p.name if row['benchmark_family']=='Codeflaws' else p.name.endswith('in') and '_' not in p.name))
    result=[]
    for inp in inputs:
        out=inp.with_name(inp.name.replace('input','output') if row['benchmark_family']=='Codeflaws' else inp.name.replace('in','out'))
        result.append([[inp.read_text().rstrip('\n')],out.read_text()])
    return result


def prepare(identities,output):
    ranked=load(RANKED)['ranked_candidates'];lookup={r['canonical_identity']:dict(r,benchmark_family=f) for f,rows in ranked.items() for r in rows}
    require(len(identities)==len(set(identities)) and all(i in lookup for i in identities),'Invalid source-only subject inventory')
    folder=Path(output);folder.mkdir(parents=True,exist_ok=False);bindings={}
    for identity in identities:
        row=lookup[identity];path=folder/(digest(identity)[:24]+'.json')
        new_json(path,{'canonical_identity':identity,'original_suite_path':row['original_test_suite_path'],
                       'original_suite_sha256':row['original_test_suite_sha256'],
                       'case_order':'Original JSON line order; C filenames sorted before snapshot',
                       'expected_outputs_are_not_semantic_labels':True,'cases':original_cases(row)})
        bindings[identity]={'path':str(path.resolve()),'sha256':sha(path)}
    new_json(folder/'training_bindings.json',bindings)
    return bindings
