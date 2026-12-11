"""Independent complete-population audit. Re-executes every label, never trains."""
import argparse
from .common import *


def verify(dataset,output):
    data=strict_read(dataset)
    if data.get('scope')!=CANDIDATE or data.get('subject_count')!=196 or data.get('production_dataset_approved') is not False:
        raise ValueError('Requires all 196 fresh provisional candidates, not approved/disposable/synthetic data')
    if data.get('cohort_sha256')!=sha(COHORT):raise ValueError('Wrong cohort')
    subjects,splits=inventory();identities={key(s) for s in subjects}
    actual={(s['family'],s['subject_id']) for s in data['subjects']}
    if len(data['subjects'])!=196 or actual!=identities:raise ValueError('Missing, duplicate or extra subjects')
    output=safe_audit(output);output.mkdir(parents=True,exist_ok=False)
    from .verifier import inspect
    from .supervision import phase
    completed=[]
    for i,row in enumerate(data['subjects']):
        folder=Path(row['receipt_path']).resolve().parent
        for artifact in row['artifacts']:
            if sha(artifact['path'])!=artifact['sha256']:raise ValueError('Dataset artifact changed')
        package=inspect(folder)
        from .generate import dataset_entry
        if row!=dataset_entry(folder):raise ValueError('Dataset references differ from immutable package')
        result=phase(package['request'],'external_verify',output/('%03d'%i))
        completed.append(dict(subject=[row['family'],row['subject_id']],**result));append(output/'subjects.jsonl',completed[-1])
        if result['status']!='COMPLETED':
            report=dict(status='FAIL_UNLABELLED',dataset_sha256=sha(dataset),completed=completed,production_dataset_approved=False)
            create(output/'report.json',report);return report
    report=dict(status='PASS_CANDIDATE_DATA_AUDIT_NOT_APPROVAL',subjects_checked=196,
        dataset_sha256=sha(dataset),completed=completed,production_dataset_approved=False,final_execution_authorized=False)
    create(output/'report.json',report);return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('dataset');parser.add_argument('--output',required=True);a=parser.parse_args()
    try:
        result=verify(a.dataset,a.output);print(json.dumps(dict(status=result['status'],report=str(Path(a.output)/'report.json'))))
        if result['status']!='PASS_CANDIDATE_DATA_AUDIT_NOT_APPROVAL':raise SystemExit(2)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='FAIL_CLOSED',reason=str(exc),production_dataset_approved=False)));raise SystemExit(2)


if __name__=='__main__':main()
