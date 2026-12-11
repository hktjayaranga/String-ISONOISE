"""Independent journal hash-chain, prospective noise reconstruction and input sealing."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
A=ROOT/'assessments/final-experiment-95-v1-20261106'; OLD=ROOT/'assessments/post-12-scientific-decision-v1-20261106'
def read(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,v): (HERE/n).write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
from tools.expanded_v9.common import digest
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
from string_isonoise.io import evidence_digest,json_value
from string_isonoise.randomness import derive_seed
proposal=read(OLD/'MATCHED_36_PROPOSAL_v1.json'); packages={(s['family'],s['subject_id']):s for s in read(A/'accepted_production_dataset_95_PENDING.json')['subjects']}
noise=[]
for u in proposal['units']:
    s=packages[u['family'],u['subject_id']]; e=load_evidence(Path(s['evidence']))
    seed=derive_seed(u['seed'],'noise',evidence_digest(e.T),u['rate']); assert seed==u['noise_seed']
    m=plan_noise(e.T,e.context,subject=u['subject_id'],run_id=e.metadata['run_id'],rate=u['rate'],seed=seed)
    t=apply_manifest(e.T,e.context,m)
    assert m.number_applied==u['actual_flips'] and len(m.eligible)==u['mutable_count']
    noise.append(dict(unit_id=u['unit_id'],manifest=json_value(m)))
# Journal chaining and terminal file binding; no source/learning replay.
out=ROOT/'data/full-rq1-seven-subject-failure-aware-campaign-v1-001'; log=[json.loads(l) for l in (out/'outcomes.jsonl').read_text().splitlines()]
prev='0'*64; starts={}; terms={}
for i,r in enumerate(log):
    assert r['sequence']==i and r['previous_sha256']==prev
    assert digest({k:v for k,v in r.items() if k!='row_sha256'})==r['row_sha256']; prev=r['row_sha256']
    if r['event']=='START':
        assert r['job_id'] not in starts; starts[r['job_id']]=r
    if r['event']=='TERMINAL':
        assert r['job_id'] not in terms; terms[r['job_id']]=r
        p=out/'runs'/r['job_id']/'terminal.json'; assert sha(p)==r['terminal_sha256']
assert starts.keys()==terms.keys()
learn={k:v for k,v in terms.items() if starts[k]['job']['phase']!='PREFLIGHT'}
counts=Counter(r['status'] for r in learn.values())
assert dict(counts)==read(ROOT/'results/rq1-seven-subject-final-v1-20261122/FINAL_AUDIT_RECEIPT.json')['terminal_counts']
save('SUPPLEMENTAL_CHECKS.json',dict(status='PASS',noise_assignment_reconstructions=noise,rq1_journal_rows=len(log),rq1_start_and_terminal_pairs=len(starts),rq1_learning_terminal_counts=dict(counts),rq1_metadata_imports=len(terms)-len(learn),rq1_terminal_hashes_checked=len(terms),source_or_learning_executed=False))
# Exact inputs read or relied upon by this audit, including underlying frozen packages and all sealed RQ1 inputs.
paths=set()
for directory in [A,OLD,ROOT/'results/rq1-seven-subject-final-v1-20261122']:
    paths.update(p for p in directory.rglob('*') if p.is_file() and p.suffix not in {'.zip','.pdf','.png','.svg','.pyc'})
for s in packages.values():
    paths.update(Path(x['path']) for x in s['artifacts']); paths.add(Path(s['producer_provenance']['package'])/'package_manifest.json')
for name in ['EVIDENCE_INPUT_SHA256.json','PROTECTED_INPUT_SHA256.json']:
    paths.update(Path(p) for p in read(ROOT/'results/rq1-seven-subject-final-v1-20261122'/name))
paths.update(Path(x['path']) for x in read(A/'controller_implementation_95_PENDING.json'))
paths.update(p for p in (ROOT/'results/expanded-fixed-v9/v11/final-selection-95-v1-20261106').rglob('*') if p.is_file())
for p in [ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex',ROOT/'assessments/scientific-scope-closure-v8-20261104/scientific_scope_reconciliation.md', ROOT/'assessments/scientific-scope-closure-v8-20261104/RQ1_to_RQ4_experiment_coverage_matrix.md']:
    paths.add(p)
save('INPUT_SHA256.json',{str(p):sha(p) for p in sorted(paths)})
print(json.dumps(dict(status='PASS',matched_assignments=len(noise),rq1_terminal_counts=dict(counts),input_fingerprints=len(paths))))
