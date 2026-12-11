#!/usr/bin/env python3
"""Bounded Python oracle feasibility only; does not execute final conditions."""

import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
QUIX = Path('/home/thilina-jayaranga/Documents/QuixBugs')
sys.path.insert(0, str(ROOT / 'src'))
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle  # noqa: E402
from string_isonoise.grammar2fix.serialization import Serialization  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded_run(oracle, role, args):
    start=time.monotonic()
    try:
        kind,value=oracle.run(role,args)
        return dict(outcome=kind,value=value if kind=='returned' else None,
                    value_repr=repr(value)[:500],value_sha256=sha(repr(value).encode()),
                    elapsed_seconds=round(time.monotonic()-start,6))
    except Exception as exc:
        return dict(outcome=type(exc).__name__,message=str(exc)[:500],
                    elapsed_seconds=round(time.monotonic()-start,6))


def case_record(subject, oracle, args, expected, source, index):
    args=tuple(args) if isinstance(args,list) else (args,)
    codec=Serialization(len(args))
    try:
        serialized=codec.serialize(args)
        roundtrip=codec.deserialize(serialized)==args
        representation_error=None
    except Exception as exc:
        serialized=None;roundtrip=False;representation_error=type(exc).__name__+': '+str(exc)
    buggy=bounded_run(oracle,'buggy',args)
    golden=bounded_run(oracle,'golden',args)
    label=None
    if buggy['outcome']==golden['outcome']=='returned':
        label='PASS' if buggy['value']==golden['value'] else 'FAIL'
    return dict(subject_identifier=subject,input_components=list(args),input_identity_sha256=sha(json.dumps(args,ensure_ascii=False).encode()),
                input_source=source,input_index=index,expected_value=expected,
                serialized_sha256=sha(serialized.encode()) if serialized is not None else None,
                serialization_roundtrip=roundtrip,representation_error=representation_error,
                buggy=buggy,golden=golden,label=label,
                golden_matches_expected=golden['outcome']=='returned' and golden['value']==expected)


def main():
    output=[]
    for subject in ('lcs_length','longest_common_subsequence','levenshtein','is_valid_parenthesization'):
        path=QUIX/'json_testcases'/f'{subject}.json'
        cases=[json.loads(line) for line in path.read_text().splitlines()]
        oracle=QuixBugsOracle(QUIX,subject,timeout_seconds=0.5)
        records=[case_record(subject,oracle,args,expected,str(path),i) for i,(args,expected) in enumerate(cases)]
        for label in ('PASS','FAIL'):
            first=next((r for r in records if r['label']==label),None)
            if first is not None:
                extra=[case_record(subject,oracle,first['input_components'],first['expected_value'],str(path),first['input_index']) for _ in range(2)]
                first['repeat_stable']=all(r['label']==label and r['buggy'].get('value_sha256')==first['buggy'].get('value_sha256')
                                           and r['golden'].get('value_sha256')==first['golden'].get('value_sha256') for r in extra)
                first['repeat_records']=extra
        output.extend(records)
        print(subject,'cases',len(records),'labels',sum(r['label']=='PASS' for r in records),sum(r['label']=='FAIL' for r in records),
              'nonlabels',sum(r['label'] is None for r in records),flush=True)
    # Precommitted assessment candidate: append ten '(' to the original '((' seed.
    # It is not part of the original benchmark and must be reserved before any
    # future training run. The current assessment tests only the oracle.
    original={tuple(json.loads(line)[0]) for line in (QUIX/'json_testcases/is_valid_parenthesization.json').read_text().splitlines()}
    extra_input=('(('+'('*10,)
    assert extra_input not in original
    oracle=QuixBugsOracle(QUIX,'is_valid_parenthesization',timeout_seconds=0.5)
    extra=[case_record('is_valid_parenthesization',oracle,list(extra_input),False,
                       'assessment-derived: original failing (( plus 10 opening parentheses',None) for _ in range(3)]
    evidence=dict(input_components=list(extra_input),derivation='append ten opening parentheses to original labelled failing ((',
                  original_suite_nonoverlap=True,precondition_all_parentheses=True,
                  repeated_records=extra,stable=all(r['label']=='FAIL' and r['golden_matches_expected'] for r in extra),
                  future_training_nonoverlap='UNVERIFIED; must reserve before evidence generation and audit after')
    (OUT/'quixbugs_original_case_probes.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
    (OUT/'quixbugs_proposed_extra_holdout.json').write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    main()
