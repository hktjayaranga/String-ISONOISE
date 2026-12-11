#!/usr/bin/env python3
"""Bounded non-final clean-evidence runs for all conflict-free prospectively split candidates."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
V2=OUT.parent/'grammar2fix-feasibility-v2-20261103'
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,build_c_subject

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def key(f,s):return f+':'+s
def make_plan():
    inventory=json.loads((V2/'subject_feasibility_inventory.json').read_text())
    splitfile=OUT/'prospective_train_validation_splits.json'
    splits={(x['benchmark_family'],x['subject_identifier']):x for x in json.loads(splitfile.read_text())['subjects']}
    conflicts={x['subject_identifier'] for x in json.loads((OUT/'full_expected_disagreement_review.json').read_text())}
    handoff=json.loads((ROOT/'results/stage4/final-audit-g2f600/corpus/stage5-handoff.json').read_text())
    hmap={(x['benchmark'],x['subject_id']):x for x in handoff}
    extras={'lcs_length','is_valid_parenthesization',
            'checksum/3b2376ab97bb5d1a5dbbf2b45cf062db320757549c761936d19df05e856de894e45695014cd8063cdc22148b13fa1803b3c9e77356931d66f4fbec0efacf7829/006'}
    rows=[]
    for r in inventory:
        fam,sid=r['benchmark_family'],r['subject_identifier']
        sp=splits[fam,sid]
        if sid=='is_valid_parenthesization':
            sp=json.loads((OUT/'quix_ivp_prospective_split_amendment.json').read_text())
        eligible=(r['technical_feasibility']=='READY' or sid in extras)
        if not eligible or not sp['protected_failing_input'] or not (sp.get('two_class_validation') or
                sp.get('validation_labels',{}).get('PASS',0)>0 and sp.get('validation_labels',{}).get('FAIL',0)>0):continue
        if fam=='Codeflaws' and sid in conflicts:continue
        slug=hashlib.sha256(key(fam,sid).encode()).hexdigest()[:24]
        kind='quixbugs' if fam=='QuixBugs' else 'codeflaws' if fam=='Codeflaws' else 'introclass'
        h=hmap.get((kind,sid))
        f=sp['protected_failing_input'].get('input_components') if fam=='QuixBugs' else [Path(sp['protected_failing_input']['input_path']).read_text().rstrip('\n')]
        root={'QuixBugs':'/home/thilina-jayaranga/Documents/QuixBugs',
              'Codeflaws':'/home/thilina-jayaranga/Documents/codeflaws',
              'IntroClass Checksum':'/home/thilina-jayaranga/Documents/IntroClass',
              'IntroClass Syllables':'/home/thilina-jayaranga/Documents/IntroClass'}[fam]
        rows.append({'benchmark_family':fam,'subject_identifier':sid,
                     'v2_status':r['technical_feasibility'],'source_sha256':r['buggy_sha256'],
                     'golden_sha256':r['golden_sha256'],
                     'split_sha256':sha(OUT/'quix_ivp_prospective_split_amendment.json') if sid=='is_valid_parenthesization' else sha(splitfile),
                     'protected_input_sha256':sp['protected_failing_input']['input_sha256'],
                     'f':f,'seed':17,'run_id':'v3-expanded-nonfinal-'+slug,
                     'benchmark':root,'c_build_root':h['build']['build_root'] if h and fam!='QuixBugs' else
                        None if fam=='QuixBugs' else '/tmp/string-isonoise-g2f-v3-expanded-build',
                     'needs_disposable_build':h is None and fam!='QuixBugs',
                     'output':str(OUT/'expanded_disposable_clean'/slug),
                     'whole_timeout_seconds':60,'oracle_timeout_seconds':2})
    assert len(rows)==222 and len({key(x['benchmark_family'],x['subject_identifier']) for x in rows})==222
    return {'schema_version':1,'purpose':'assessment-only, no reserved-final units or conditions',
            'prospective_split_sha256':sha(splitfile),'subjects':rows}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=None);args=parser.parse_args()
    planpath=OUT/'expanded_clean_preflight_plan.json'
    if planpath.exists():plan=json.loads(planpath.read_text())
    else:
        plan=make_plan();planpath.write_text(json.dumps(plan,indent=2)+'\n')
    resultpath=OUT/'expanded_clean_preflight_results.jsonl'
    done={key(x['benchmark_family'],x['subject_identifier']) for x in (json.loads(z) for z in resultpath.read_text().splitlines())} if resultpath.exists() else set()
    splitmap={(x['benchmark_family'],x['subject_identifier']):x for x in json.loads((OUT/'prospective_train_validation_splits.json').read_text())['subjects']}
    if (OUT/'quix_ivp_prospective_split_amendment.json').exists():splitmap['QuixBugs','is_valid_parenthesization']=json.loads((OUT/'quix_ivp_prospective_split_amendment.json').read_text())
    n=0
    for item in plan['subjects']:
        fam,sid=item['benchmark_family'],item['subject_identifier']
        if key(fam,sid) in done:continue
        start=time.monotonic();target=Path(item['output'])
        try:
            if item['needs_disposable_build']:
                spec=resolve_c_subject('Codeflaws' if fam=='Codeflaws' else 'IntroClass',Path(item['benchmark']),sid,
                                       build_root=Path(item['c_build_root']),require_binaries=False)
                build_c_subject(spec,timeout_seconds=30)
            export_evidence(subject=sid,benchmark=Path(item['benchmark']),
                            benchmark_type='QuixBugs' if fam=='QuixBugs' else 'Codeflaws' if fam=='Codeflaws' else 'IntroClass',
                            output=target,seed=item['seed'],run_id=item['run_id'],timeout=item['whole_timeout_seconds'],
                            f=tuple(item['f']),oracle_timeout=item['oracle_timeout_seconds'],c_build_root=item['c_build_root'])
            e=load_evidence(target)
            sp=splitmap[fam,sid]
            val={tuple(x['input_components']) if fam=='QuixBugs' else (Path(x['input_path']).read_text().rstrip('\n'),) for x in sp['validation']}
            record={'outcome':'EVIDENCE_LOADED','training_count':len(e.T),
                    'mutable_count':len(general_inputs(e.T,e.context)),
                    'protected_f_matches_plan':list(e.context.f)==item['f'],
                    'validation_overlap_count':len(set(e.T)&val),
                    'evidence_jsonl_sha256':sha(target/'evidence.jsonl'),
                    'context_sha256':sha(target/'context.json'),
                    'manifest_sha256':sha(target/'manifest.json')}
        except Exception as exc:
            record={'outcome':'PREFLIGHT_FAILED','exception_type':type(exc).__name__,'exception':str(exc),
                    'failure_file':str(target/'failure.json') if (target/'failure.json').exists() else None}
        record.update({'benchmark_family':fam,'subject_identifier':sid,
                       'elapsed_seconds':round(time.monotonic()-start,3),'output':str(target)})
        with resultpath.open('a') as fh:fh.write(json.dumps(record,sort_keys=True)+'\n')
        print(fam,sid,record['outcome'],record.get('training_count'),record['elapsed_seconds'],flush=True)
        n+=1
        if args.limit is not None and n>=args.limit:break
if __name__=='__main__':main()
