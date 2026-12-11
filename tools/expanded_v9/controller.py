"""Create-only fixed-evidence controller. Final mode fails closed before any writes."""
import argparse
import os
from pathlib import Path
import sys
import time
import traceback

from .common import *


def enumerate_units(cohort):
    rows=[]
    for s in cohort['subjects']:
        for rate in (.05,.1,.2):
            for repetition in range(1,31):
                identity=dict(subject_id=s['subject_identifier'],family=s['benchmark_family'],rate=rate,
                    repetition=repetition,seed=101*repetition,N=30,D=22,conditions=['NC','RND','SISON','FULL'])
                rows.append(dict(unit_id=digest(identity),**identity))
    if len({r['unit_id'] for r in rows})!=len(rows):raise ValueError('Duplicate unit ID')
    return rows


def authorize(campaign,subject_key=None):
    from tools.expanded_v7.approval import require_approval
    record=read(campaign['approval'])
    require_approval(record,cohort_path=campaign['cohort'],split_path=campaign['split'],protocol_path=campaign['protocol'])
    if record.get('scope')!='EXPANDED_200_FIXED_EVIDENCE' or record.get('final_execution_authorized') is not True:
        raise ValueError('Absent expanded final execution authorization')
    signature=record.get('signature')
    if not isinstance(signature,dict) or signature.get('format')!='external-human-attestation-v1' or not signature.get('researcher'):
        raise ValueError('Absent/invalid external researcher attestation')
    if not signature.get('evidence_path') or sha(signature['evidence_path'])!=signature.get('sha256'):
        raise ValueError('Invalid attestation evidence fingerprint')
    verify_bound_campaign(campaign,record)
    # The signing evidence is an externally recorded human authorization artifact, not a fabricated string.
    evidence=record.get('final_execution_authorization') or {}
    if not evidence.get('path') or sha(evidence['path'])!=evidence.get('sha256'):
        raise ValueError('Missing or invalid final authorization evidence')
    for name in ['parameters','implementation','production_dataset','unit_manifest','runtime_policy','environment']:
        binding=record.get('bindings',{}).get(name,{})
        if binding.get('approval_status')!='APPROVED' or not binding.get('path') or sha(binding['path'])!=binding.get('sha256'):
            raise ValueError('Unapproved/mismatched '+name)
        if campaign[name]!=binding['path']:raise ValueError('Campaign uses unbound '+name)
    if read(campaign['environment'])!=environment_snapshot() or campaign['environment_sha256']!=digest(environment_snapshot()):
        raise ValueError('Environment fingerprint mismatch')
    if campaign['algorithm_sha256']!=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}):
        raise ValueError('Frozen source algorithm identity mismatch')
    for f in read(campaign['implementation']):
        if sha(f['path'])!=f['sha256']:raise ValueError('Implementation fingerprint mismatch')
    cohort=read(campaign['cohort']);units=read(campaign['unit_manifest'])['units']
    if cohort.get('provenance')!='ARCHIVE_DERIVED' or len(cohort['subjects'])!=200:raise ValueError('Wrong final population')
    if units!=enumerate_units(cohort):raise ValueError('Corrupt or duplicate unit manifest')
    parameters=read(campaign['parameters'])
    if parameters['N']!=30 or parameters['D']!=22 or parameters['seeds']!=[101*i for i in range(1,31)] or parameters['noise_rates']!=[.05,.1,.2]:
        raise ValueError('Frozen parameter/grid mismatch')
    dataset=read(campaign['production_dataset'])
    if dataset.get('scope')!='APPROVED_PRODUCTION_TRAIN_ONLY' or len(dataset['subjects'])!=200:
        raise ValueError('Disposable/incomplete production evidence')
    subjects={(s['benchmark_family'],s['subject_identifier']):s for s in cohort['subjects']}
    if len(subjects)!=200 or len({(s['family'],s['subject_id']) for s in dataset['subjects']})!=200:
        raise ValueError('Duplicated dataset identity')
    if set(subjects)!={(s['family'],s['subject_id']) for s in dataset['subjects']}:raise ValueError('Dataset membership differs')
    from tools.expanded_v7.packaging import validate_generated_evidence,verify_mirror
    for s in dataset['subjects']:
        if subject_key is not None and (s['family'],s['subject_id'])!=subject_key:continue
        subject=subjects[s['family'],s['subject_id']]
        verify_source(subject)
        for artifact in s['artifacts']:
            if sha(artifact['path'])!=artifact['sha256']:raise ValueError('Production artifact fingerprint mismatch')
        required={str(Path(s['evidence'])/n) for n in ['context.json','manifest.json','evidence.jsonl','provenance.jsonl']}
        if not required<={a['path'] for a in s['artifacts']}:raise ValueError('Missing mandatory evidence fingerprints')
        verify_mirror(s['receipt']);validate_generated_evidence(s['evidence'],s['receipt'])
        verify_clean_reference_evidence(s)
        if digest(s['validation'])!=s['validation_sha256']:raise ValueError('Wrong validation manifest')
    policy=read(campaign['runtime_policy'])
    expected=dict(whole_unit_seconds=900,c_oracle_seconds=2,c_grace_seconds=2,levenshtein_seconds=2,
        other_quixbugs='remaining_unit_deadline',memory_bytes=1536*1024**2,process_limit=4096,
        automatic_retry=False,max_concurrent_units=1)
    if policy!=expected:raise ValueError('Runtime policy mismatch')
    return record


def verify_bound_campaign(campaign,record):
    binding=record.get('bindings',{}).get('campaign') or {}
    if binding.get('approval_status')!='APPROVED' or not binding.get('path') or sha(binding['path'])!=binding.get('sha256'):
        raise ValueError('Campaign/output destination lacks an approved fingerprint')
    if read(binding['path'])!=campaign:raise ValueError('Campaign or output root differs from approval')


def verify_source(subject):
    for p,h in [('buggy_program_path','buggy_sha256'),('golden_program_path','golden_sha256')]:
        if sha(subject[p])!=subject[h]:raise ValueError('Missing benchmark or bad source hash')
    from tools.expanded_v7.prepare import suite_hash
    if suite_hash(subject)!=subject['original_suite_sha256']:raise ValueError('Original suite fingerprint mismatch')


def verify_clean_reference_evidence(package):
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    if sha(package['clean_reference_evidence'])!=package['clean_reference_sha256']:raise ValueError('Clean reference audit fingerprint mismatch')
    rows=[__import__('json').loads(x) for x in Path(package['clean_reference_evidence']).read_text().splitlines()]
    truth=load_evidence(Path(package['evidence'])).T
    if len(rows)!=len(truth) or len({tuple(r['input']) for r in rows})!=len(rows):raise ValueError('Incomplete clean reference audit')
    for r in rows:
        x=tuple(r['input'])
        if x not in truth or r.get('status')!='MATCH' or r.get('recorded_label')!=truth[x].value or r.get('observed_label')!=truth[x].value:
            raise ValueError('Clean labels lack independent reference agreement')


def perform(settings,*,timeout,resume=False,fixture=False):
    output=Path(settings['output']).resolve()
    if settings['scope']=='APPROVED_FINAL':
        s=settings.get('subject')
        authorize(settings['campaign'],(s['benchmark_family'],s['subject_identifier']) if s else None)
        verify_final_settings(settings)
        if not output.is_relative_to(ROOT/'results/expanded-fixed-v9'):raise ValueError('Unsafe final output namespace')
    elif settings['scope']=='DISPOSABLE_NONFINAL_SMOKE':
        if not output.is_relative_to(OUT) and not output.is_relative_to(Path('/tmp')):raise ValueError('Unsafe disposable namespace')
    elif fixture and settings['scope']=='SYNTHETIC_TEST_DATA':
        if not output.is_relative_to(Path('/tmp')):raise ValueError('Fixture destination must be temporary')
    else:raise ValueError('Unrecognized execution scope')
    if output.exists():
        if not resume:raise FileExistsError('Duplicate unit, use explicit resume')
        claim=read(output/'claim.json')
        if claim['settings_sha256']!=digest(settings):raise ValueError('Resume configuration mismatch')
        if (output/'completion.json').is_file():
            completion=read(output/'completion.json')
            for a in completion['artifacts']:
                if sha(a['path'])!=a['sha256']:raise ValueError('Completed artifact changed')
            return completion
        # Never retry or overwrite an interrupted/unfinished claim automatically.
        return dict(status='INCOMPLETE',unit_id=settings['unit_id'],reason='Existing claim without durable completion; no automatic retry')
    output.mkdir(parents=True,exist_ok=False)
    create(output/'claim.json',dict(settings_sha256=digest(settings),unit_id=settings['unit_id'],status='CLAIMED'))
    create(output/'request.json',settings)
    command=settings.get('_fixture_command') if fixture else None
    execution=run(command or [sys.executable,'-m','tools.expanded_v9.controller','_worker',str(output/'request.json')],output/'worker.log',timeout)
    result_path=output/'result.json';status=execution['status'];reason=None
    if result_path.is_file():
        try:
            from .schema import validate
            validate(read(result_path))
            if status!='COMPLETED' or read(result_path)['status']!='COMPLETED':raise ValueError('Incomplete worker result')
        except Exception as exc:status='FAILED';reason=str(exc)
    else:
        status='INCOMPLETE' if status=='COMPLETED' else status
        reason='Worker did not publish a complete validated result'
    if status!='COMPLETED':
        subject=settings.get('subject',{})
        failure=dict(schema_version=9,scope=settings['scope'],unit_id=settings['unit_id'],subject_id=subject.get('subject_identifier','FIXTURE'),
            family=subject.get('benchmark_family','FIXTURE'),configuration=configuration(subject) if subject else 'FIXTURE',
            source_sha256=subject.get('buggy_sha256'),reference_sha256=subject.get('golden_sha256'),suite_sha256=subject.get('original_suite_sha256'),
            seed=settings.get('seed'),requested_rate=settings.get('rate'),algorithm_sha256=settings.get('algorithm_sha256'),
            environment_sha256=settings.get('environment_sha256'),status=status,runtime_seconds=execution['runtime_seconds'],
            metrics=None,failure_reason=reason or execution['status'],conditions={})
        for c in ['NC','RND','SISON','FULL']:
            calls=output/(c+'_trusted_calls.jsonl')
            observed=[__import__('json').loads(x) for x in calls.read_text().splitlines()] if calls.is_file() else []
            failure['conditions'][c]=dict(status='INCOMPLETE',actual_trusted_queries=None,metrics=None,
                partial_completed_trusted_queries=sum(x.get('event')=='RETURNED' for x in observed),
                attempted_calls=sum(x.get('event')=='STARTED' for x in observed),failure_reason=failure['failure_reason'])
        create(output/'failed_result.json',failure)
    artifacts=[dict(path=str(p),sha256=sha(p)) for p in sorted(output.rglob('*')) if p.is_file()]
    completion=dict(status=status,unit_id=settings['unit_id'],execution=execution,failure_reason=reason,artifacts=artifacts,
        metrics_available=status=='COMPLETED')
    create(output/'completion.json',completion)
    return completion


def worker(path):
    settings=read(path)
    worker_limits(int(settings['unit_timeout'])+30)
    if settings['scope']=='APPROVED_FINAL':
        authorize(settings['campaign'],(settings['subject']['benchmark_family'],settings['subject']['subject_identifier']));verify_final_settings(settings)
    elif settings['scope']!='DISPOSABLE_NONFINAL_SMOKE':raise ValueError('No synthetic scientific worker')
    try:
        from .unit import execute
        execute(settings)
    except Exception:
        (Path(settings['output'])/'failure_traceback.log').write_text(traceback.format_exc());raise


def verify_final_settings(settings):
    campaign=settings['campaign']
    units=read(campaign['unit_manifest'])['units']
    matches=[u for u in units if u['unit_id']==settings['unit_id']]
    if len(matches)!=1:raise ValueError('Unknown or duplicate final unit')
    u=matches[0];s=settings['subject']
    if (s['benchmark_family'],s['subject_identifier'],settings['seed'],settings['rate'])!=(u['family'],u['subject_id'],u['seed'],u['rate']):
        raise ValueError('Unit request differs from approved enumeration')
    dataset=read(campaign['production_dataset'])['subjects']
    d=next(x for x in dataset if (x['family'],x['subject_id'])==(u['family'],u['subject_id']))
    for k in ['receipt','evidence','validation','build']:
        if settings[k]!=d[k]:raise ValueError('Unit uses unapproved '+k)
    if settings['unit_timeout']!=900:raise ValueError('Wrong whole-unit deadline')


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['_worker','enumerate','run']);p.add_argument('path');p.add_argument('--resume',action='store_true');args=p.parse_args()
    if args.command=='_worker':return worker(args.path)
    if args.command=='enumerate':
        rows=enumerate_units(read(COHORT));create(Path(args.path),dict(scope='PROPOSED_UNAPPROVED',units=rows));print(len(rows));return
    campaign=read(args.path);authorize(campaign)
    parameters=read(campaign['parameters']);policy=read(campaign['runtime_policy'])
    cohort={(s['benchmark_family'],s['subject_identifier']):s for s in read(campaign['cohort'])['subjects']}
    data={(s['family'],s['subject_id']):s for s in read(campaign['production_dataset'])['subjects']}
    root=Path(campaign['output']).resolve()
    if not root.is_relative_to(ROOT/'results/expanded-fixed-v9'):raise ValueError('Historical namespace prohibited')
    for unit in read(campaign['unit_manifest'])['units']:
        subject=cohort[unit['family'],unit['subject_id']];d=data[unit['family'],unit['subject_id']]
        settings=dict(scope='APPROVED_FINAL',campaign=campaign,subject=subject,receipt=d['receipt'],evidence=d['evidence'],
            validation=d['validation'],build=d['build'],seed=unit['seed'],rate=unit['rate'],unit_id=unit['unit_id'],
            output=str(root/unit['unit_id']),unit_timeout=900,algorithm_sha256=campaign['algorithm_sha256'],environment_sha256=campaign['environment_sha256'])
        report=perform(settings,timeout=900,resume=args.resume)
        append(root/'campaign_checkpoints.jsonl',report)
        if report['status']!='COMPLETED':
            print('Stopped without retry:',report['unit_id'],report['status']);break


if __name__=='__main__':main()
