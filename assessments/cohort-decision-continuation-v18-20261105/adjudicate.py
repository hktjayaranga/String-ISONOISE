"""Targeted existing-input checks only. No learner or production generation."""
import copy
import json
import time
from pathlib import Path
from tools.expanded_v16.common import OUT as V16, ROOT, inventory, key, read, sha, digest, create, append
from tools.expanded_v7.packaging import source_input, verify_split
from tools.expanded_v13.mirror import prepare
from tools.expanded_v13.build import build
from tools.expanded_v13.runtime import RawExecutions
from tools.expanded_v13.resources import POLICY

D=Path(__file__).resolve().parent
V17=ROOT/'assessments/source-domain-closure-v17-20261105'


def safe(x,capacity):
    return len(x)==1 and 1<=len(x[0])<capacity and all(33<=ord(c)<=126 for c in x[0])


def main():
    subjects,splits=inventory();mapping={key(s):s for s in subjects}
    rows=read(V17/'final_remaining_185_domain_inventory.json')['subjects']
    checked=[];amendments=[]
    for row in rows:
        if row['classification']!='CONFIRMED_DOMAIN_CONFLICT':continue
        identity=tuple(row['subject']);subject=mapping[identity]
        assert all(sha(subject[r+'_program_path'])==subject[r+'_sha256'] for r in ('buggy','golden'))
        findings=[f for f in row['findings'] if f.get('counterexample_count',0)]
        query_unsafe=any(x['origin']=='V4_DISPOSABLE_SAVED_QUERY_NOT_PRODUCTION'
                         for f in findings for x in f['counterexamples'])
        if query_unsafe or any(f['kind']!='UNBOUNDED_STRING_READ' for f in findings):
            checked.append(dict(subject=list(identity),recommendation='DEFER',
                justification='Concrete unsafe frozen-generation query; split-only amendment cannot remove that query without changing learning or silently skipping it.',
                source_fingerprints={r:subject[r+'_sha256'] for r in ('buggy','golden')},findings=findings))
            continue
        capacities={f['capacity_bytes'] for f in findings};assert capacities=={100}
        original=splits[identity];amended=copy.deepcopy(original);removed=[];kept=[]
        for v in original['validation']:
            x=source_input(v)
            (kept if safe(x,100) else removed).append(v)
        amended['validation']=kept
        assert removed and all(len(source_input(x)[0])==100 for x in removed)
        assert all(safe(source_input(x),100) for x in original['training'])
        assert {x['label'].upper() for x in kept}=={'PASS','FAIL'}
        verify_split(subject,amended)
        query=Path(original['clean_evidence_path'])/'provenance.jsonl'
        q=[json.loads(l) for l in query.read_text().splitlines()]
        assert all(safe(tuple(v['input']),100) for v in q),identity
        folder=D/'disposable'/('split-'+digest(identity)[:16]);folder.mkdir(parents=True,exist_ok=False)
        receipt=prepare(subject,amended,folder/'source_mirror')
        compiled=build(subject,receipt,folder/'build',POLICY)
        by_input={source_input(r):r['label'].capitalize() for r in amended['training']+amended['validation']}
        query_values={tuple(r['input']) for r in q};values=sorted(set(by_input)|query_values)
        backend=RawExecutions(subject,receipt,compiled,POLICY,lambda v:append(folder/'raw_program_executions.jsonl',v))
        started=time.monotonic();checks=[];failure=None
        for x in values:
            try:
                outcomes=[dict(buggy=backend.execute('buggy',x),golden=backend.execute('golden',x)) for _ in range(2)]
                if outcomes[0]!=outcomes[1]:raise ValueError('Unstable output')
                observed='Pass' if outcomes[0]['buggy']==outcomes[0]['golden'] else 'Fail'
                if x in by_input and observed!=by_input[x]:raise ValueError('Existing retained label disagreement')
                v=dict(input=list(x),input_identity_sha256=digest(list(x)),observed_label=observed,
                       expected_label=by_input.get(x),repeats=outcomes,status='VERIFIED_SOURCE_DEFINED_OBSERVATION')
                checks.append(v);append(folder/'checks.jsonl',v)
            except Exception as exc:
                failure=dict(reason=str(exc),input=list(x),record=getattr(exc,'record',None),label=None);break
        decision='RETAIN_WITH_D2_SPLIT_AND_FAIL_CLOSED_DOMAIN_APPROVAL' if failure is None else 'BLOCKED_TARGETED_CHECK_FAILURE'
        record=dict(subject=list(identity),recommendation=decision,
            justification='Only removed source-unsafe 100-character heldout cases; original training/seed and saved frozen queries remain unchanged and source-defined in these checks.',
            source_fingerprints={r:subject[r+'_sha256'] for r in ('buggy','golden')},removed_validation=removed,
            retained_validation=kept,domain='One nonempty ASCII 33..126 component, 1..99 bytes; existing echo-option rejection retained. Any future violation aborts unlabelled, never skipped.',
            original_split_sha256=digest(original),amended_split_sha256=digest(amended),
            retained_class_counts={c:sum(x['label'].upper()==c for x in kept) for c in ('PASS','FAIL')},
            previous_queries=dict(path=str(query),sha256=sha(query),records=len(q),all_source_domain_valid=True),
            checked_distinct_inputs=len(checks),raw_program_executions=len(checks)*4,elapsed_seconds=time.monotonic()-started,
            failure=failure,evidence=str(folder))
        checked.append(record);amendments.append(dict(subject=list(identity),split=amended,record=record))
        create(folder/'report.json',record)
        print(json.dumps(dict(subject=list(identity),recommendation=decision,inputs=len(checks),failure=failure)),flush=True)
    create(D/'24_subject_adjudication.json',dict(status='COMPLETED_TARGETED_NONFINAL',subjects=checked))
    create(D/'split_amendments_PROPOSED.json',dict(status='PENDING_RESEARCHER_APPROVAL',subjects=amendments))
    print(json.dumps(dict(subjects=len(checked),retention_proposals=len(amendments),defer=sum(x['recommendation']=='DEFER' for x in checked))),flush=True)


if __name__=='__main__':main()
