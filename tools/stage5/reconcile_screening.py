#!/usr/bin/env python3
"""Reconcile approved clean screening without noise injection or parameter tuning.

Development decisions replay the unchanged learner on preserved validation labels;
final results come from independently checked completed screening attempts.
"""
import argparse
from collections import Counter
import csv
import fcntl
from pathlib import Path

from string_isonoise.experiment.runner import load_training, source_identity
from string_isonoise.io import read_json, read_labels
from string_isonoise.stage4.common import atomic, digest, hashes, now
from string_isonoise.stage5.allocation import load_allocation
from string_isonoise.stage5.handoff import read_handoff, require, subject_key
from string_isonoise.stage5.screening import assess, policy_for, summary


ERRORS = {'HANDOFF_INVALID', 'BENCHMARK_UNAVAILABLE', 'VALIDATION_EXECUTION_FAILED', 'INTERNAL_ERROR'}


def aggregate(records, allocation):
    assigned = {r['subject_key']: r for r in allocation['proposal']['subjects']}
    require(len(assigned) == len(allocation['proposal']['subjects']), 'Duplicate allocated identity')
    require(len(records) == len(assigned) and {r['subject_key'] for r in records} == set(assigned),
            'Incomplete or duplicate screening identities')
    groups = {}
    for r in records:
        a = assigned[r['subject_key']]
        require(r['allocation'] == a['allocation'] and r['group_id'] == a['group_id'], 'Allocation/group drift')
        require(r['outcome'] not in {'NOT_SCREENED', 'INTERRUPTED', 'DEVELOPMENT_METRICS_RECORDED'},
                'Unresolved screening record')
        require((r.get('accepted') is True) == (r['outcome'] == 'CLEAN_VALIDATION_ACCEPTED'),
                'Acceptance/outcome inconsistency')
        g = groups.setdefault(a['group_id'], dict(group_id=a['group_id'], allocation=a['allocation'], subjects=[]))
        require(g['allocation'] == a['allocation'], 'Related group crosses allocation boundary')
        g['subjects'].append(r)
    def stats(rows):
        accepted = [r for r in rows if r.get('accepted') is True]
        return dict(total=len(rows), accepted=len(accepted), outcomes=dict(Counter(r['outcome'] for r in rows)),
                    distinct_groups=len({r['group_id'] for r in rows}),
                    groups_with_accepted_subjects=len({r['group_id'] for r in accepted}),
                    one_class_training=sum(bool(r.get('one_class_training')) for r in rows),
                    accepted_class_support_one=sum(min(r['validation_support'].get(k, 0) for k in ('Pass','Fail')) == 1 for r in accepted),
                    accepted_without_noise_eligible_tests=sum(r.get('noise_eligible_count', 0) == 0 for r in accepted))
    group_rows = []
    for g in sorted(groups.values(), key=lambda g: g['group_id']):
        rows = g.pop('subjects')
        group_rows.append(dict(g, **stats(rows), subject_keys=sorted(r['subject_key'] for r in rows)))
    return dict(total=len(records), counts=dict(Counter(r['outcome'] for r in records)),
                by_allocation={a:stats([r for r in records if r['allocation']==a]) for a in ('development','reserved_final')},
                by_category={c:{a:stats([r for r in records if r['category']==c and r['allocation']==a])
                                for a in ('development','reserved_final')}
                             for c in ('checksum','syllables','codeflaws','quixbugs')},
                groups=group_rows, subjects=records,
                group_count_note='Groups with accepted subjects are not necessarily wholly accepted. IntroClass groups can span tasks; category group counts must not be summed.',
                eligibility_note='Clean-gate acceptance only. Noise feasibility, pilot protocol and Stage 6 readiness are not established.')


def reconcile(args):
    require(not args.output.exists(), 'Use a fresh output directory')
    allocation = load_allocation(args.allocation, args.handoff)
    criteria = policy_for(args.policy, args.allocation)
    require(criteria is not None, 'Approved clean criterion required')
    entries = {subject_key(e): e for e in read_handoff(args.handoff)}
    reports = {}
    for name, path, expected_group in [('development',args.development,'development'), ('final',args.final,'reserved_final')]:
        with (path/'.lock').open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            report = summary(path, write=False, revalidate=True)
            manifest = read_json(path/'manifest.json')['configuration']
            require(manifest['source_sha256']==source_identity(), 'Screening source changed')
            require(manifest['allocation_sha256']==digest(args.allocation) and manifest['handoff_sha256']==digest(args.handoff),
                    'Screening input mismatch')
            require(manifest['group']==expected_group, 'Wrong screening population')
            if name=='final':
                require(manifest['policy_sha256']==digest(args.policy) and manifest['criteria']==criteria, 'Final policy mismatch')
            reports[name] = {r['subject_key']:r for r in report['subjects']}
    records=[]
    for a in allocation['proposal']['subjects']:
        key=a['subject_key']; dev=a['allocation']=='development'
        old=reports['development' if dev else 'final'][key]
        require(old['outcome'] not in {'NOT_SCREENED','INTERRUPTED'}, f'Unfinished subject: {key}')
        row=dict(old)
        if dev and old['outcome'] not in ERRORS:
            evidence, context=load_training(entries[key]['settings'])
            validation=read_labels(Path(old['attempt'])/'validation-candidates.jsonl')
            fresh=assess(evidence.T,context,validation,criteria)
            for field in ('metrics','validation_support','training_labels','noise_eligible_count','overlap_removed'):
                require(fresh.get(field)==old.get(field), f'Development replay changed {field}: {key}')
            row.update(fresh)
            row['policy_application']='approved-policy replay on preserved development training and validation; original files unchanged'
        row.update(group_id=a['group_id'], category=a['subject_id'].split('/')[0] if a['benchmark']=='introclass' else a['benchmark'],
                   original_result_sha256=digest(Path(old['attempt'])/'result.json'),
                   original_outcome=old['outcome'])
        records.append(row)
    report=aggregate(records,allocation)
    report.update(created=now(),criteria=criteria,policy_sha256=digest(args.policy),allocation_sha256=digest(args.allocation),
                  handoff_sha256=digest(args.handoff),source_sha256=source_identity(),report_tool_sha256=digest(__file__),
                  development_manifest_sha256=digest(args.development/'manifest.json'),
                  final_manifest_sha256=digest(args.final/'manifest.json'),no_noise_experiments=True)
    args.output.mkdir(parents=True,exist_ok=False)
    atomic(args.output/'screening-report.json',report)
    atomic(args.output/'clean-accepted-subjects.json',{
        'status':'CLEAN_GATE_ACCEPTED_NOT_STAGE6_READY','criteria':criteria,'policy_sha256':digest(args.policy),
        'approved_screening_report':str((args.output/'screening-report.json').resolve()),
        'approved_screening_report_sha256':digest(args.output/'screening-report.json'),
        'subjects':[dict(entries[r['subject_key']],allocation=r['allocation'],group_id=r['group_id'],
                         screening_attempt=r['attempt'],screening_result_sha256=r['original_result_sha256'],
                         approved_outcome=r['outcome'],
                         clean_policy_sha256=digest(args.policy)) for r in records if r.get('accepted') is True]})
    fields=['subject_key','category','allocation','group_id','outcome','accepted','Pass_f1','Fail_f1','Pass_support','Fail_support',
            'one_class_training','one_class_collapse','overlap_removed','noise_eligible_count','reasons','attempt']
    with (args.output/'screening-report.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for r in records:
            flat={k:r.get(k) for k in fields}
            for label in ('Pass','Fail'):
                flat[label+'_f1']=r.get('metrics',{}).get(label,{}).get('f1')
                flat[label+'_support']=r.get('validation_support',{}).get(label,0) if 'validation_support' in r else None
            flat['reasons']='; '.join(r.get('reasons',[])) or r.get('reason','')
            writer.writerow(flat)
    atomic(args.output/'receipt.json',{'artifacts':hashes(args.output),'report_tool_sha256':digest(__file__)})
    return {k:report[k] for k in ['total','counts','by_allocation','by_category']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('handoff','allocation','policy','development','final','output'):
        p.add_argument('--'+name,type=Path,required=True)
    import json
    print(json.dumps(reconcile(p.parse_args()),indent=2))


if __name__=='__main__':main()
