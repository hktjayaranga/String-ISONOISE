"""Full mixed-producer independent audit after authorized generation, not approval."""
import argparse
import json
from .common import *
from .authorization import require_generation
from .verifier import inspect,dataset_entry,reused_entries
from .supervision import phase
from . import VERSION


def verify(dataset,output,authorization):
    _,plan=require_generation(authorization)
    data=strict_read(dataset)
    if data.get('scope')!=CANDIDATE or data.get('subject_count')!=TOTAL or data.get('production_dataset_approved') is not False:
        raise ValueError('Requires exact real provisional candidates, never disposable/synthetic evidence')
    required={'schema_version','generator_version','scope','status','subject_count','cohort_sha256',
        'authorization','authorization_sha256','preserved_subjects','fresh_subjects','subjects',
        'production_dataset_approved','final_execution_authorized'}
    if set(data)!=required or data['schema_version']!=18 or data['generator_version']!=VERSION or data['status']!='INDEPENDENTLY_VERIFIED_CANDIDATES_NOT_APPROVED':
        raise ValueError('Malformed/incomplete dataset schema or producer version')
    if data['preserved_subjects']!=REUSED or data['fresh_subjects']!=FRESH:raise ValueError('Wrong reused/fresh population accounting')
    if data.get('authorization')!=str(Path(authorization).resolve()) or data.get('authorization_sha256')!=sha(authorization):
        raise ValueError('Dataset authorization mismatch')
    if data.get('cohort_sha256')!=sha(COHORT) or data.get('final_execution_authorized') is not False:
        raise ValueError('Wrong cohort/final authorization')
    subjects,_=inventory();expected=[key(s) for s in subjects]
    if [(s['family'],s['subject_id']) for s in data['subjects']]!=expected or len(set(expected))!=TOTAL:
        raise ValueError('Missing, duplicate, deferred, extra or reordered subject')
    reused={(e['family'],e['subject_id']):e for e in reused_entries(plan)}
    output=safe_audit(output);output.mkdir(parents=True,exist_ok=False)
    completed=[]
    for i,row in enumerate(data['subjects']):
        identity=(row['family'],row['subject_id']);folder=Path(row['receipt_path']).resolve().parent
        package=inspect(folder,authorization=authorization)
        entry=reused[identity] if identity in reused else dataset_entry(folder)
        if row!=entry:raise ValueError('Dataset references differ from immutable producer artifacts')
        result=phase(package['request'],'external_verify',output/('%03d'%i),continuation_authorization=authorization)
        completed.append(dict(subject=list(identity),**result));append(output/'subjects.jsonl',completed[-1])
        if result['status']!='COMPLETED':
            report=dict(status='FAIL_UNLABELLED_NO_RETRY',dataset_sha256=sha(dataset),completed=completed,
                production_dataset_approved=False,final_execution_authorized=False)
            create(output/'report.json',report);return report
    report=dict(status='PASS_CANDIDATE_DATA_AUDIT_NOT_APPROVAL',subjects_checked=TOTAL,
        noise_assignments_checked=TOTAL*90,dataset_sha256=sha(dataset),completed=completed,
        production_dataset_approved=False,final_execution_authorized=False)
    create(output/'report.json',report);return report


def main():
    p=argparse.ArgumentParser();p.add_argument('dataset');p.add_argument('--output',required=True);p.add_argument('--authorization',required=True);a=p.parse_args()
    try:
        r=verify(a.dataset,a.output,a.authorization);print(json.dumps(dict(status=r['status'],report=str(Path(a.output)/'report.json'))))
        if r['status']!='PASS_CANDIDATE_DATA_AUDIT_NOT_APPROVAL':raise SystemExit(2)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='FAIL_CLOSED',reason=str(exc),production_dataset_approved=False)));raise SystemExit(2)


if __name__=='__main__':main()
