"""Create-only, subject-isolated candidate campaign. No final-unit entry point."""
import csv
import datetime
import io
import json
import os
import re
import signal
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.expanded_v9.common import append, env


class CampaignStop(RuntimeError):
    pass


def now():
    return datetime.datetime.now(ZoneInfo('Asia/Colombo')).isoformat()


def run_separate(command, stdout_path, stderr_path, timeout):
    """Same finite process-group/wait4 supervision as v11, with separate streams."""
    if not isinstance(timeout, (float, int)) or timeout <= 0:
        raise ValueError('Finite positive timeout required')
    started = time.monotonic()
    child = None
    usage = None
    status = 'LAUNCH_ERROR'
    reaped = False
    with Path(stdout_path).open('xb') as stdout, Path(stderr_path).open('xb') as stderr:
        try:
            launch_env = env()
            launch_env['STRING_ISONOISE_V9_PARENT_PID'] = str(os.getpid())
            child = subprocess.Popen(command, stdout=stdout, stderr=stderr,
                                     start_new_session=True, env=launch_env,
                                     cwd=Path(__file__).resolve().parents[2])
            while True:
                pid, code, receipt = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    child.returncode = os.waitstatus_to_exitcode(code)
                    usage = receipt
                    reaped = True
                    status = 'COMPLETED' if child.returncode == 0 else 'PROCESS_FAILED'
                    break
                remaining = timeout - (time.monotonic() - started)
                if remaining <= 0:
                    status = 'TIMEOUT'
                    break
                time.sleep(min(0.02, remaining))
        except KeyboardInterrupt:
            status = 'INTERRUPTED'
        except OSError as exc:
            stderr.write(str(exc).encode())
            status = 'LAUNCH_ERROR'
        finally:
            if child:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                if not reaped:
                    _, code, usage = os.wait4(child.pid, 0)
                    child.returncode = os.waitstatus_to_exitcode(code)
    return dict(status=status, returncode=child.returncode if child else None,
                runtime_seconds=time.monotonic()-started, timeout_seconds=timeout,
                argv=command, stdout=str(stdout_path), stderr=str(stderr_path),
                resources=dict(peak_rss_kib=usage.ru_maxrss,
                               user_cpu_seconds=usage.ru_utime,
                               system_cpu_seconds=usage.ru_stime,
                               kind='WAIT4_PER_CHILD_DESCENDANT_MAX_NOT_AGGREGATE_CAP') if usage else None)


def preflight(plan):
    """Bounded recorded-input review of all 98; no source execution."""
    import production_v4 as p
    from tools.expanded_v7.packaging import source_input, verify_split
    from tools.expanded_v18.common import source_domain
    manifest = p.read(p.BASE/'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json')
    if manifest['subject_count'] != 98 or len(manifest['subjects']) != 98:
        raise CampaignStop('Frozen 98-subject manifest count changed')
    if len({s['configuration_identity'] for s in manifest['subjects']}) != 93:
        raise CampaignStop('Frozen 93-configuration identity changed')
    targets = plan['reuse'] + plan['fresh']
    identities = [tuple(x['subject']) for x in targets]
    if len(targets) != 98 or len(set(identities)) != 98 or len(plan['reuse']) != 23 or len(plan['fresh']) != 75:
        raise CampaignStop('Continuation plan population changed')
    if set(identities) != {(s['benchmark_family'], s['subject_identifier']) for s in manifest['subjects']}:
        raise CampaignStop('Continuation plan differs from frozen cohort')
    if plan['output'] != str(p.OUTPUT) or plan.get('failure_policy') != 'CONTINUE_ON_SUBJECT_FAILURE' or plan.get('max_subject_attempts') != 1:
        raise CampaignStop('Unbound failure policy or namespace')
    sources = {(s['benchmark_family'], s['subject_identifier']): s for s in p.read(p.BASE/'bound_source_subjects.json')['subjects']}
    base_domains = p.read(p.BASE/'source_domains.json')['subjects']
    fresh_domains = {tuple(x['subject']): x['domain'] for x in plan['fresh']}
    conflicts = []
    for target in targets:
        key = tuple(target['subject'])
        source = sources[key]
        selected = next(s for s in manifest['subjects'] if (s['benchmark_family'],s['subject_identifier']) == key)
        for role in ('buggy', 'golden'):
            if p.sha(source[role+'_program_path']) != source[role+'_sha256'] or source[role+'_sha256'] != selected[role+'_sha256']:
                raise CampaignStop('Source/reference fingerprint mismatch: '+str(key))
        split = p.bound_split(key)
        verify_split(source, split)
        domain = fresh_domains.get(key, base_domains.get(key[1]))
        if domain is not None:
            for part in ('training', 'validation'):
                for row in split[part]:
                    value = source_input(row)
                    okay = p.read_domain(value, domain['reads']) if 'reads' in domain else source_domain(value, domain)
                    if not okay:
                        conflicts.append(dict(subject=list(key), part=part, input=row.get('input_path')))
            value = source_input(split['protected_failing_input'])
            okay = p.read_domain(value, domain['reads']) if 'reads' in domain else source_domain(value, domain)
            if not okay:
                conflicts.append(dict(subject=list(key), part='protected', input=split['protected_failing_input'].get('input_path')))
    prior=p.read(p.ROOT/'assessments/final-production-boundary-v3-20261106/focused_98_compatibility_scan.json')
    if prior['subject_count']!=98 or prior['manifest_sha256']!=p.sha(p.BASE/'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json'):
        raise CampaignStop('Prior focused compatibility review binding changed')
    return dict(status='PASS' if not conflicts else 'RECORDED_CONFLICTS', subjects=98,
                configurations=93, reused=23, fresh=75, unattempted_from_v2=74,
                prior_potential_source_risks=prior['category_counts']['POTENTIAL_SOURCE_RISK_NO_RECORDED_CONFLICT'],
                recorded_domain_conflicts=conflicts,
                warning='Finite recorded-input review; future generated queries require runtime guards')


def failure_category(stage, process, result):
    """Classify a terminal subject result without manufacturing a semantic label."""
    execution = result.get('execution') or {}
    reason = str(result.get('reason', ''))
    if process.get('status') == 'TIMEOUT' or execution.get('status') == 'TIMEOUT':
        return 'FAILED_TIMEOUT'
    if process.get('returncode') in (-6,-11):
        return 'FAILED_EXECUTION'
    if execution.get('status') == 'INVALID_INPUT' or 'RECORDED_SOURCE_READ_DOMAIN_REJECTION' in reason:
        return 'FAILED_GUARD'
    if stage == 'verification':
        return 'FAILED_VERIFICATION'
    if stage == 'build':
        return 'FAILED_COMPILATION'
    if 'VALIDATION' in reason.upper() or 'SPLIT' in reason.upper() or 'LEAKAGE' in reason.upper():
        return 'FAILED_VALIDATION'
    if 'NOISE' in reason.upper() or 'ASSIGNMENT' in reason.upper() or 'INFEASIBLE' in reason.upper():
        return 'FAILED_NOISE'
    if execution.get('status') in ('UNLABELLED_EXECUTION', 'CRASH', 'UNDEFINED_EXECUTION') or 'UNDEFINED' in reason.upper():
        return 'FAILED_EXECUTION'
    return 'FAILED_OTHER'


def shared_failure(process, result):
    reason = str(result.get('reason', '')).lower()
    if process.get('status') in ('LAUNCH_ERROR', 'INTERRUPTED'):
        return True
    if process.get('returncode') == -9 and process.get('status')!='TIMEOUT':
        return True
    if process.get('status') == 'PROCESS_FAILED' and not result and process.get('returncode') not in (-6,-11):
        return True
    return any(term in reason for term in ('no space left on device', 'read-only file system',
                                           'permission denied', 'authorization', 'fingerprint changed',
                                           'module not found', 'modulenotfounderror', 'importerror',
                                           'memoryerror', 'cannot allocate memory',
                                           'resource temporarily unavailable', 'too many open files'))


def noise_summary_data(n, evidence, subject):
    if n.get('status') != 'PASS' or n.get('units_checked') != 90 or len(n.get('units', [])) != 90:
        raise ValueError('Incomplete verified noise replay')
    from string_isonoise.experiment.noise_injection import plan_noise
    selected_counts=defaultdict(Counter)
    signature_rates=defaultdict(set)
    by_rate = defaultdict(lambda: dict(assignments=0, actual_flips=0, mutable_counts=[]))
    for unit in n['units']:
        manifest=plan_noise(evidence.T,evidence.context,subject=subject,
                            run_id=evidence.metadata['run_id'],rate=unit['requested_rate'],
                            seed=unit['noise_seed'])
        selected=tuple(sorted(c.input for c in manifest.selected))
        signature_rates[selected].add(unit['requested_rate'])
        for value in selected:selected_counts[unit['requested_rate']][value]+=1
        v = by_rate[str(unit['requested_rate'])]
        v['assignments'] += 1
        v['actual_flips'] += unit['actual_flips']
        v['mutable_counts'].append(unit['mutable_count'])
    return dict(verified_assignments=90, alias_repetitions=n['alias_repetitions'],
                repeated_assignment_signatures=90-n['distinct_assignments'],
                repeated_selected_input_occurrences=sum(count-1 for group in selected_counts.values() for count in group.values()),
                cross_rate_assignment_alias_signatures=sum(len(rates)>1 for rates in signature_rates.values()),
                infeasible_assignments=0, requested_and_realized={k: dict(assignments=v['assignments'],
                actual_flips=v['actual_flips'], mutable_count_range=[min(v['mutable_counts']),max(v['mutable_counts'])])
                for k,v in by_rate.items()})


def noise_summary(folder):
    import production_v4 as p
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    folder=Path(folder)
    n = p.read(folder/'noise_90.json')
    evidence=load_evidence(folder/'evidence')
    subject=p.read(folder/'request.json')['subject']['subject_identifier']
    return noise_summary_data(n,evidence,subject)


def _entry(target, manifest, origin):
    import production_v4 as p
    key = tuple(target['subject'])
    row = next(x for x in manifest['subjects'] if (x['benchmark_family'],x['subject_identifier']) == key)
    split = p.bound_split(key)
    domain = target.get('domain') if origin == 'FRESH' else p.read(p.BASE/'source_domains.json')['subjects'].get(key[1])
    return dict(subject=list(key), benchmark_family=key[0], configuration_identity=row['configuration_identity'],
                buggy_sha256=row['buggy_sha256'], golden_sha256=row['golden_sha256'],
                split_sha256=p.digest(split), domain_sha256=p.digest(domain), origin=origin,
                attempt_identifier=None, start_timestamp=None, end_timestamp=None,
                status='NOT_ATTEMPTED', failure_category=None, failed_stage=None,
                failing_input=None, failing_input_utf8_bytes=None, exit_code=None,
                timeout_seconds=None, stdout_path=None, stderr_path=None,
                traceback_path=None, evidence_hashes={}, verification_result='NOT_RUN',
                verified_noise_assignments=0, requested_and_realized_noise={},
                repeated_assignment_signatures=0, alias_repetitions=0,
                repeated_selected_input_occurrences=0,cross_rate_assignment_alias_signatures=0,
                infeasible_assignments=0, researcher_review_required=False)


def _append_outcome(root, row):
    append(Path(root)/'OUTCOME_EVENTS_APPEND_ONLY.jsonl', dict(event='SUBJECT_TERMINAL',**row))


def _reuse_rows(plan, manifest):
    import production_v4 as p
    from tools.expanded_v18.verifier import inspect as inspect_original
    from production_v2 import inspect_new as inspect_v2
    rows = []
    for target in plan['reuse']:
        row = _entry(target, manifest, 'REUSED_'+target['kind'])
        folder = Path(target['package'])
        if p.sha(folder/'package_manifest.json') != target['manifest_sha256']:
            raise CampaignStop('Reused package manifest changed: '+str(target['subject']))
        if target['kind'] == 'ORIGINAL_VERIFIED':
            inspect_original(folder)
            from tools.expanded_v13.noise_contract import verify_noise
            from string_isonoise.grammar2fix.evidence_loader import load_evidence
            evidence = load_evidence(folder/'evidence')
            noise = verify_noise(evidence, subject=target['subject'][1])
            summary = noise_summary_data(noise,evidence,target['subject'][1])
        elif target['kind'] == 'V2_COMPLETED_VERIFIED':
            inspect_v2(folder)
            summary = noise_summary(folder)
        else:
            raise CampaignStop('Unknown reuse provenance')
        row.update(status='VERIFIED', verification_result='ORIGINAL_BINDING_REVALIDATED',
                   package_path=str(folder), evidence_hashes={'package_manifest.json':target['manifest_sha256']},
                   verified_noise_assignments=summary['verified_assignments'],
                   requested_and_realized_noise=summary['requested_and_realized'],
                   repeated_assignment_signatures=summary['repeated_assignment_signatures'],
                   alias_repetitions=summary['alias_repetitions'],
                   repeated_selected_input_occurrences=summary['repeated_selected_input_occurrences'],
                   cross_rate_assignment_alias_signatures=summary['cross_rate_assignment_alias_signatures'],
                   infeasible_assignments=summary['infeasible_assignments'])
        rows.append(row)
    return rows


def _failure_row(row, folder, stage, process, result):
    import production_v4 as p
    execution = result.get('execution') or {}
    value = execution.get('input')
    category = failure_category(stage, process, result)
    row.update(end_timestamp=now(), status=category, failure_category=category,
               failed_stage=stage, failure_reason=result.get('reason') or process.get('status'),
               failing_input=value, failing_input_utf8_bytes=len(value[0].encode('utf-8')) if value and isinstance(value[0],str) else None,
               exit_code=process.get('returncode'), timeout_seconds=process.get('timeout_seconds'),
               stdout_path=process.get('stdout'), stderr_path=process.get('stderr'),
               traceback_path=str(folder/(stage+'_traceback.txt')) if (folder/(stage+'_traceback.txt')).exists() else None,
               evidence_hashes={str(x.relative_to(folder)):p.sha(x) for x in folder.rglob('*') if x.is_file()},
               verification_result='NOT_VERIFIED', researcher_review_required=True)
    p.create(folder/'subject_failure.json', dict(status=category, reason=row['failure_reason'], stage=stage,
           input=value, process=process, worker_result=result, no_retry=True, semantic_label=None))
    row['failure_evidence_path']=str(folder/'subject_failure.json')
    row['evidence_hashes']['subject_failure.json']=p.sha(folder/'subject_failure.json')
    external=row.get('external_audit_path')
    if external and Path(external).exists():row['evidence_hashes'][external]=p.sha(external)
    return row


def _external_verify(folder, row, req, index):
    import production_v4 as p
    p.authorize(req['authorization'])
    p.inspect_new(folder)
    auditout = p.OUT/'independent_production_audits'/('subject-'+str(index).zfill(3)+'-'+p.digest(req['subject']['subject_identifier'])[:12])
    auditout.mkdir(parents=True, exist_ok=False)
    before = p.files(folder)
    external = dict(req, audit_output=str(auditout), stage_seconds=600, stage='external_audit')
    request_path = auditout/'external_request.json'
    p.create(request_path, external)
    process = run_separate([str(p.ROOT/'.venv/bin/python'),str(p.OUT/'engineering_v4.py'),str(request_path),'external_audit'],
                           auditout/'external.stdout.log',auditout/'external.stderr.log',600)
    p.create(auditout/'external_process.json', process)
    result_path = auditout/'external_audit_result.json'
    row['external_audit_path']=str(result_path)
    result = p.read(result_path) if result_path.exists() else {}
    if shared_failure(process,result):
        raise CampaignStop('Shared external verifier failure: '+str(result.get('reason') or process['status']))
    if process['status']=='TIMEOUT':
        raise TimeoutError('Independent external audit timed out')
    if process['status']!='COMPLETED' or result.get('status')!='PASS':
        raise ValueError('Independent external audit failed: '+str(result.get('reason') or process['status']))
    if p.files(folder)!=before:
        raise CampaignStop('External verifier modified completed package')
    row['external_audit_path']=str(result_path)
    row['external_audit_sha256']=p.sha(result_path)
    return row


def _fresh_row(target, index, manifest, path):
    import production_v4 as p
    row = _entry(target, manifest, 'FRESH')
    identity = tuple(target['subject'])
    folder = Path(target['output'])
    folder.mkdir(parents=True, exist_ok=False)
    row.update(attempt_identifier=folder.name, start_timestamp=now(), package_path=str(folder))
    if folder.is_relative_to(p.OUTPUT):
        append(p.OUTPUT/'OUTCOME_EVENTS_APPEND_ONLY.jsonl',dict(event='ATTEMPT_STARTED',
               subject=list(identity),attempt_identifier=folder.name,
               start_timestamp=row['start_timestamp'],package_path=str(folder),no_automatic_retry=True))
    started = time.monotonic()
    subject = next(x for x in p.read(p.BASE/'bound_source_subjects.json')['subjects']
                   if (x['benchmark_family'],x['subject_identifier']) == identity)
    split = p.bound_split(identity)
    req = dict(subject=subject,split=split,output=str(folder),scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',
               resources=p.POLICY,run_id='v11-production-candidate-v13-final-selection-'+p.digest(identity)[:12],
               compiler=target['compiler'],domain=target['domain'],authorization=str(Path(path).resolve()),
               authorization_sha256=p.sha(path),generator_version=p.VERSION)
    p.create(folder/'request.json',req)
    for stage, allotted in [('prepare',60),('build',180),('learn',600),('audit',600)]:
        p.authorize(path)
        from tools.expanded_v7.packaging import verify_split
        verify_split(subject,split)
        seconds=min(allotted,1500-(time.monotonic()-started))
        if seconds<=0:
            result=dict(status='UNLABELLED_FAILURE',reason='Whole-subject 1500-second generation limit exceeded',label=None)
            process=dict(status='TIMEOUT',returncode=None,timeout_seconds=1500,stdout=None,stderr=None)
            return _failure_row(row,folder,stage,process,result)
        stage_req=dict(req,stage_seconds=seconds,stage=stage)
        request_path=folder/(stage+'_request.json')
        p.create(request_path,stage_req)
        process=run_separate([str(p.ROOT/'.venv/bin/python'),str(p.OUT/'engineering_v4.py'),str(request_path),stage],
                             folder/(stage+'.stdout.log'),folder/(stage+'.stderr.log'),seconds)
        p.create(folder/(stage+'_process.json'),process)
        result_path=folder/(stage+'_result.json')
        result=p.read(result_path) if result_path.exists() else {}
        if shared_failure(process,result):
            raise CampaignStop('Shared worker failure at '+str(identity)+'/'+stage+': '+str(result.get('reason') or process['status']))
        if process['status']!='COMPLETED' or result.get('status')!='PASS':
            return _failure_row(row,folder,stage,process,result)
    p.create(folder/'package_manifest.json',dict(generator_version=p.VERSION,status='CANDIDATE_NOT_APPROVED',
             artifacts=p.files(folder),source_sha256=subject['buggy_sha256'],
             reference_sha256=subject['golden_sha256'],split_sha256=p.digest(split)))
    p.create(folder/'package_completion.json',dict(status='VERIFIED_CANDIDATE_NOT_APPROVED',
             manifest_sha256=p.sha(folder/'package_manifest.json'),production_dataset_approved=False))
    try:
        _external_verify(folder,row,req,index)
        noise=noise_summary(folder)
    except CampaignStop:
        raise
    except TimeoutError as exc:
        result=dict(status='UNLABELLED_FAILURE',reason=str(exc),label=None)
        process=dict(status='TIMEOUT',returncode=None,timeout_seconds=600,stdout=None,stderr=None)
        return _failure_row(row,folder,'verification',process,result)
    except OSError as exc:
        raise CampaignStop('Shared output/resource failure during independent audit: '+str(exc)) from exc
    except Exception as exc:
        p.authorize(path)
        result=dict(status='UNLABELLED_FAILURE',reason=str(exc),label=None)
        process=dict(status='PROCESS_FAILED',returncode=None,timeout_seconds=600,stdout=None,stderr=None)
        return _failure_row(row,folder,'verification',process,result)
    row.update(status='VERIFIED',end_timestamp=now(),verification_result='INDEPENDENT_EXTERNAL_AUDIT_PASS',
               evidence_hashes={'package_manifest.json':p.sha(folder/'package_manifest.json'),
                                'external_audit_result.json':row['external_audit_sha256']},
               verified_noise_assignments=noise['verified_assignments'],
               requested_and_realized_noise=noise['requested_and_realized'],
               repeated_assignment_signatures=noise['repeated_assignment_signatures'],
               alias_repetitions=noise['alias_repetitions'],
               repeated_selected_input_occurrences=noise['repeated_selected_input_occurrences'],
               cross_rate_assignment_alias_signatures=noise['cross_rate_assignment_alias_signatures'],
               infeasible_assignments=noise['infeasible_assignments'])
    return row


def _report(root, rows, plan, fatal=None, historical_preserved=True, science_unchanged=True):
    import production_v4 as p
    targets=plan['reuse']+plan['fresh']
    identities=[tuple(x['subject']) for x in targets]
    byid={tuple(x['subject']):x for x in rows}
    manifest=p.read(p.BASE/'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json')
    complete=[byid.get(tuple(t['subject']),_entry(t,manifest,'FRESH' if t in plan['fresh'] else 'REUSED_'+t['kind'])) for t in targets]
    if len(complete)!=98 or len(set(identities))!=98:
        raise CampaignStop('Outcome population changed')
    counts=Counter(x['status'] for x in complete)
    failed=[x for x in complete if x['status'].startswith('FAILED_')]
    verified=[x for x in complete if x['status']=='VERIFIED']
    output=dict(schema_version='1.0',scope='CANDIDATE_PRODUCTION_ONLY_NOT_DATASET_ACCEPTANCE',
                frozen_selected_subjects=98,subjects_accounted_for=len(complete),
                reused_packages_verified=sum(x['status']=='VERIFIED' and x.get('origin','').startswith('REUSED') for x in complete),
                fresh_packages_verified=sum(x['status']=='VERIFIED' and x.get('origin')=='FRESH' for x in complete),
                total_verified_packages=len(verified),failed_subjects=len(failed),
                not_attempted_subjects=counts['NOT_ATTEMPTED'],subject_failures_by_category=dict(sorted((k,v) for k,v in counts.items() if k.startswith('FAILED_'))),
                exact_failed_subjects=[x['subject'] for x in failed],
                failure_evidence_paths={x['subject'][0]+'/'+x['subject'][1]:x.get('failure_evidence_path') for x in failed},
                total_planned_noise_assignments=8820,
                total_verified_noise_assignments=sum(x.get('verified_noise_assignments',0) for x in verified),
                infeasible_assignments=sum(x.get('infeasible_assignments',0) for x in verified),
                repeated_assignment_signatures=sum(x.get('repeated_assignment_signatures',0) for x in verified),
                alias_repetitions=sum(x.get('alias_repetitions',0) for x in verified),
                repeated_selected_input_occurrences=sum(x.get('repeated_selected_input_occurrences',0) for x in verified),
                cross_rate_assignment_alias_signatures=sum(x.get('cross_rate_assignment_alias_signatures',0) for x in verified),
                validation_leakage_check='PASS_FOR_VERIFIED_PACKAGES',
                historical_evidence_preserved=historical_preserved,scientific_algorithms_unchanged=science_unchanged,
                unauthorized_retries=0,ready_for_full_98_subject_dataset_acceptance=len(verified)==98 and fatal is None and historical_preserved and science_unchanged,
                focused_preflight_path=str(p.OUT/'preflight_98.json'),
                prior_potential_source_risks=p.read(p.OUT/'preflight_98.json')['prior_potential_source_risks'],
                campaign_fatal_blocker=fatal,subjects=complete)
    p.create(Path(root)/'ALL_98_PRODUCTION_OUTCOMES.json',output)
    stream=io.StringIO()
    writer=csv.writer(stream)
    writer.writerow(['Subject ID','Benchmark family','Failure category','Exact cause','Failed stage','Evidence path','Researcher review required'])
    for x in failed:
        writer.writerow([x['subject'][1],x['subject'][0],x['status'],x.get('failure_reason'),x.get('failed_stage'),
                         x.get('failure_evidence_path'),x.get('researcher_review_required',True)])
    csv_path=Path(root)/'ALL_98_FAILED_SUBJECTS.csv'
    with csv_path.open('x') as f:f.write(stream.getvalue());f.flush();os.fsync(f.fileno())
    table='\n'.join('| '+ ' | '.join(str(v).replace('|','/') for v in [x['subject'][1],x['subject'][0],x['status'],x.get('failure_reason'),x.get('failed_stage'),x.get('failure_evidence_path'),'YES'])+' |' for x in failed)
    markdown=(f"# All 98 production outcomes\n\nCampaign fatal blocker: {fatal or 'NONE'}\n\n"
              f"Frozen selected: 98; accounted: 98; reused verified: {output['reused_packages_verified']}; fresh verified: {output['fresh_packages_verified']}; total verified: {len(verified)}.\n\n"
              f"Failed: {len(failed)}; not attempted: {counts['NOT_ATTEMPTED']}; failure categories: {output['subject_failures_by_category']}.\n\n"
              f"Planned noise assignments: 8,820; verified: {output['total_verified_noise_assignments']}; infeasible among verified: {output['infeasible_assignments']}; repeated assignment signatures: {output['repeated_assignment_signatures']}; repeated selected-input occurrences: {output['repeated_selected_input_occurrences']}; dose aliases: {output['alias_repetitions']}; cross-rate alias signatures: {output['cross_rate_assignment_alias_signatures']}.\n\n"
              "Focused preflight: 98 source/split bindings checked; 43 previously disclosed potential source risks remain. Runtime guards remain active.\n\n"
              f"Historical evidence preserved: {'YES' if historical_preserved else 'NO'}; scientific algorithms unchanged: {'YES' if science_unchanged else 'NO'}; unauthorized retries: 0; full 98-subject dataset ready for acceptance: {'YES' if output['ready_for_full_98_subject_dataset_acceptance'] else 'NO'}.\n\n"
              "Failed subjects\n\n| Subject ID | Family | Category | Exact cause | Stage | Evidence | Researcher review |\n|---|---|---|---|---|---|---|\n"
              + table + "\n\nRecommended next scientific action: review all failed subjects and the verified dataset; do not change the frozen cohort or run final scientific units automatically.\n")
    report=Path(root)/'ALL_98_PRODUCTION_OUTCOME_REPORT.md'
    with report.open('x') as f:f.write(markdown);f.flush();os.fsync(f.fileno())
    return output


def historical_snapshot():
    import production_v4 as p
    root=p.ROOT/'data/expanded-production-candidates-v11'
    directories=[root/x for x in ('v14-0-196-candidate-generation-001',
                 'v15-0-195-candidate-continuation-002','final-selection-98-20261105',
                 'final-selection-98-auth-v2-20261106')]
    directories.append(p.ROOT/'results/historical')
    protected=[]
    for directory in directories:
        if not directory.is_dir():raise CampaignStop('Historical evidence directory missing: '+str(directory))
        protected.extend(x for x in directory.rglob('*') if x.is_file())
    protected.extend((p.BASE/'FINAL_348_RESEARCHER_APPROVAL_PENDING.json',
                      p.ROOT/'assessments/final-production-authorization-v2-20261106/AUTH_V2_RESEARCHER_APPROVAL_PENDING.json',
                      p.OUT.parent/'final-production-boundary-v3-20261106/AUTH_V3_RESEARCHER_APPROVAL_PENDING.json'))
    return {str(x):p.sha(x) for x in sorted(protected)}


def science_unchanged():
    import production_v4 as p
    try:
        bindings=p.read(p.BASE/'frozen_implementation_bindings.json')
        return all(p.sha(path)==expected for path,expected in bindings.items())
    except (OSError,ValueError,KeyError):
        return False


def generate(path):
    import production_v4 as p
    checked=p.check(path,new_attempt=True)
    plan=p.read(p.OUT/'production_plan.json')
    before=historical_snapshot()
    p.OUTPUT.mkdir(parents=True,exist_ok=False)
    p.create(p.OUTPUT/'claim.json',dict(approval_path=str(Path(path).resolve()),approval_sha256=p.sha(path),
             plan_sha256=p.sha(p.OUT/'production_plan.json'),failure_policy='CONTINUE_ON_SUBJECT_FAILURE',
             max_subject_attempts=1,final_execution_authorized=False))
    import fcntl
    lock=(p.OUTPUT/'campaign.lock').open('x')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p.create(p.OUTPUT/'HISTORICAL_BEFORE.json',dict(file_count=len(before),files=before))
    manifest=p.read(p.BASE/'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json')
    rows=[]
    fatal=None
    unclassified_reasons=Counter()
    active_target=None
    try:
        for row in _reuse_rows(plan,manifest):
            rows.append(row)
            _append_outcome(p.OUTPUT,row)
        for index,target in enumerate(plan['fresh']):
            active_target=target
            p.authorize(path)
            row=_fresh_row(target,index,manifest,path)
            rows.append(row)
            _append_outcome(p.OUTPUT,row)
            active_target=None
            if row['status']=='FAILED_OTHER':
                reason=row.get('failure_reason')
                unclassified_reasons[reason]+=1
                if unclassified_reasons[reason]>=2:
                    raise CampaignStop('Repeated identical unclassified failure suggests shared infrastructure: '+str(reason))
    except (CampaignStop,KeyboardInterrupt,OSError,ValueError) as exc:
        fatal=str(exc)
        if active_target is not None and Path(active_target['output']).exists() and tuple(active_target['subject']) not in {tuple(x['subject']) for x in rows}:
            partial=_entry(active_target,manifest,'FRESH')
            partial.update(status='FAILED_OTHER',failure_category='FAILED_OTHER',
                           failure_reason='Campaign-wide stop during this attempt: '+fatal,
                           attempt_identifier=Path(active_target['output']).name,
                           start_timestamp=datetime.datetime.fromtimestamp(Path(active_target['output']).stat().st_ctime,ZoneInfo('Asia/Colombo')).isoformat(),
                           package_path=active_target['output'],end_timestamp=now(),
                           researcher_review_required=True)
            rows.append(partial)
            p.create(Path(active_target['output'])/'campaign_abort_subject.json',
                     dict(status='FAILED_OTHER',campaign_wide_stop=True,reason=fatal,no_retry=True))
            partial['failure_evidence_path']=str(Path(active_target['output'])/'campaign_abort_subject.json')
            partial['evidence_hashes']['campaign_abort_subject.json']=p.sha(Path(active_target['output'])/'campaign_abort_subject.json')
            _append_outcome(p.OUTPUT,partial)
        p.create(p.OUTPUT/'CAMPAIGN_WIDE_STOP.json',dict(status='CAMPAIGN_WIDE_STOP',reason=fatal,
                 attempted=len([x for x in rows if x.get('origin')=='FRESH']),no_automatic_resume=True))
    historical_preserved=True
    try:
        after=historical_snapshot()
        p.create(p.OUTPUT/'HISTORICAL_AFTER.json',dict(file_count=len(after),files=after))
        if after!=before:
            historical_preserved=False
            fatal=fatal or 'Historical evidence changed during campaign'
        if preflight(plan)['recorded_domain_conflicts']:
            fatal=fatal or 'Recorded source-domain conflict after campaign'
        p.authorize(path)
    except Exception as exc:
        historical_preserved=False
        fatal=fatal or 'Final shared integrity check failed: '+str(exc)
    science_ok=science_unchanged()
    if not science_ok:
        fatal=fatal or 'Frozen scientific implementation changed during campaign'
    if fatal and not (p.OUTPUT/'CAMPAIGN_WIDE_STOP.json').exists():
        p.create(p.OUTPUT/'CAMPAIGN_WIDE_STOP.json',dict(status='CAMPAIGN_WIDE_STOP',reason=fatal,
                 attempted=len([x for x in rows if x.get('origin')=='FRESH']),no_automatic_resume=True))
    report=_report(p.OUTPUT,rows,plan,fatal,historical_preserved,science_ok)
    lock.close()
    return dict(status='CAMPAIGN_WIDE_STOP' if fatal else 'ALL_SUBJECTS_ACCOUNTED',
                verified=report['total_verified_packages'],failed=report['failed_subjects'],
                not_attempted=report['not_attempted_subjects'],
                verified_noise_assignments=report['total_verified_noise_assignments'],
                final_execution_authorized=False)


def verify_completed(path,destination):
    import production_v4 as p
    p.check(path)
    if not p.OUTPUT.exists():
        raise ValueError('No V4 campaign output to verify')
    destination=Path(destination).resolve()
    if not destination.is_relative_to(p.OUT/'independent_production_audits'):
        raise ValueError('Unbound verification destination')
    destination.mkdir(parents=True,exist_ok=False)
    outcome=p.read(p.OUTPUT/'ALL_98_PRODUCTION_OUTCOMES.json')
    results=[]
    for row in outcome['subjects']:
        if row['status']!='VERIFIED':continue
        folder=Path(row['package_path'])
        if row.get('origin','').startswith('REUSED'):
            from tools.expanded_v18.verifier import inspect as inspect_original
            from production_v2 import inspect_new as inspect_v2
            (inspect_original if row['origin']=='REUSED_ORIGINAL_VERIFIED' else inspect_v2)(folder)
        else:p.inspect_new(folder)
        results.append(dict(subject=row['subject'],manifest_sha256=p.sha(folder/'package_manifest.json')))
    p.create(destination/'completed_package_reverification.json',dict(status='PASS',count=len(results),results=results,
             failed_subjects=outcome['failed_subjects'],not_attempted_subjects=outcome['not_attempted_subjects'],
             dataset_accepted=False,final_execution_authorized=False))
    return dict(status='PASS_FOR_COMPLETED_ONLY',count=len(results),final_execution_authorized=False)
