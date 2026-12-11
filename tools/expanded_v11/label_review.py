"""Source-safe seed/split proposals and raw bounded program probes, not relabels."""
import base64
from collections import Counter
import subprocess
from .common import *


def main():
    from tools.expanded_v7.packaging import source_input,verify_split
    from tools.expanded_v10.policy import CODE,CHECKSUM,source_defined
    from tools.expanded_v10.labels import run_pair
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,bounded_run
    old=read(V10/'trusted_input_domain_policy_PROPOSED.json')['subjects']
    cohort=read(COHORT)
    split=read(SPLIT)
    reports=[]
    for index, previous in enumerate(old):
        sid=previous['subject_id'];subject=next(s for s in cohort['subjects'] if s['subject_identifier']==sid)
        plan=next(s for s in split['subjects'] if s['subject_identifier']==sid)
        removed=[]
        for field in ['training','validation']:
            removed.extend(dict(split=field,row=row,input=list(source_input(row)),reason='SOURCE_UNDEFINED_BRANCH_OR_DOMAIN')
                           for row in plan[field] if not source_defined(source_input(row),sid))
            plan[field]=[row for row in plan[field] if source_defined(source_input(row),sid)]
        if sid==CODE:
            plan['protected_failing_input']=next(row for row in plan['training'] if source_input(row)==('abc',))
        checked=verify_split(subject,plan)
        reports.append(dict(subject=subject,proposal=plan,removed=removed,split_check=checked,
                            old_seed=previous['retained_disposable_context']['f'],new_seed=checked['protected_seed']))
    # Freeze candidate identities before any new execution. No model outcomes are
    # inspected in this source-derived proposal; original V4/V10 files are untouched.
    split.update(status='PROPOSED_NOT_APPROVED_V11',scientific_approval=False,
                 amendment='Only the two documented source-safety cases; source-driven removal list is retained separately')
    create(OUT/'source_safe_split_200_PROPOSED.json',split)
    create(OUT/'two_label_case_plan_before_execution.json',dict(subjects=reports,
        scope='DISPOSABLE_NONFINAL_SOURCE_DIAGNOSTICS',normal_repetitions=3,sanitizer_repetitions=1,
        split_sha256=sha(OUT/'source_safe_split_200_PROPOSED.json'),policy_status='PENDING_RESEARCHER_APPROVAL'))
    results=[]
    for index, record in enumerate(reports):
        subject=record['subject'];sid=subject['subject_identifier'];family='Codeflaws' if sid==CODE else 'IntroClass'
        origin_index='010' if sid==CODE else '110'
        origin=ROOT/'assessments/pre-execution-compatibility-v9-20261104/subject_smokes'/origin_index
        request=read(origin/'request.json');receipt=read(origin/'receipt.json')
        spec=resolve_c_subject(family,receipt['original_root'],sid,build_root=origin/'original_build',kill_grace_seconds=2)
        out=OUT/'label_cases'/str(index);out.mkdir(parents=True)
        binaries={};builds=[]
        for role,key in [('buggy','buggy_program_path'),('golden','golden_program_path')]:
            exe=out/(role+'_ubsan_DIAGNOSTIC_ONLY')
            command=['gcc','-std=c99','-fsanitize=undefined,bounds','-fno-sanitize-recover=all',subject[key],'-o',str(exe),'-lm']
            p=bounded_run(command,timeout=20)
            builds.append(dict(role=role,command=command,returncode=p.returncode,stderr=p.stderr.decode(errors='replace')))
            if p.returncode==0:binaries[role]=exe
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        e=load_evidence(origin/'fresh_clean')
        originals={source_input(row):row for row in request['split']['training']+request['split']['validation']}
        values=set(e.T)|set(originals)|{tuple(record['old_seed']),tuple(record['new_seed'])}
        values.add((' ',));values.add(('',))
        rows=[]
        for x in sorted(values):
            samples=[run_pair(spec,x) for _ in range(3)]
            safe=source_defined(x,sid) and '\0' not in x[0]
            labels={r['label'] for r in samples}
            semantic=next(iter(labels)) if safe and len(labels)==1 and None not in labels else None
            diagnostics={}
            stdin=base64.b64decode(samples[0]['serialized_stdin_base64'])
            for role,exe in binaries.items():
                try:
                    p=bounded_run([str(exe)],input=stdin,timeout=2,program=True,kill_grace_seconds=2)
                    diagnostics[role]=dict(returncode=p.returncode,stdout_base64=base64.b64encode(p.stdout).decode(),
                        stderr=p.stderr.decode(errors='replace'))
                except subprocess.TimeoutExpired:diagnostics[role]=dict(status='TIMEOUT',semantic_label=None)
            expected=None
            if x in originals and originals[x].get('input_path'):
                ip=Path(originals[x]['input_path'])
                ep=ip.with_name(ip.name.replace('input','output')) if sid==CODE else ip.with_suffix('.out')
                if ep.is_file():expected=dict(path=str(ep),sha256=sha(ep),bytes_base64=base64.b64encode(ep.read_bytes()).decode(),
                    golden_exact_bytes_match=all(base64.b64decode(s['executions']['golden'].get('stdout_base64',''))==ep.read_bytes() for s in samples))
            row=dict(input=list(x),input_identity=digest(list(x)),source_defined_candidate=safe,
                original_row=originals.get(x),original_expected=expected,
                previous_generated_label=e.T[x].value if x in e.T else None,
                observed_mechanical_comparisons=dict(Counter(str(s['label']) for s in samples)),
                independently_supported_label=semantic,unavailable_reason=None if semantic else 'SOURCE_UNDEFINED_OR_UNSTABLE_EXECUTION',
                raw_samples=samples,sanitizer_diagnostics=diagnostics,
                provenance='ORIGINAL_BENCHMARK' if x in originals else 'EXISTING_GENERATED_EVIDENCE' if x in e.T else 'DIAGNOSTIC_ONLY')
            append(out/'input_probes.jsonl',row);rows.append(row)
        proposed_inputs={tuple(x) for x in record['split_check']['training']+record['split_check']['validation']}
        required=[r for r in rows if tuple(r['input']) in proposed_inputs]
        all_labels_match=all(r['independently_supported_label'] and r['independently_supported_label'].upper()==r['original_row']['label'].upper() for r in required)
        row=dict(subject_id=sid,family=subject['benchmark_family'],source=subject,
            status='BLOCKED_PENDING_RESEARCHER_APPROVAL',source_safe_original_split_verification='PASS' if all_labels_match else 'FAIL',
            new_seed=list(record['new_seed']),old_seed=record['old_seed'],removed_split_rows=record['removed'],
            proposed_training_count=len(record['proposal']['training']),proposed_validation_count=len(record['proposal']['validation']),
            proposed_validation_classes=dict(Counter(r['label'] for r in record['proposal']['validation'])),
            probed_distinct_inputs=len(rows),builds=builds,all_proposed_labels_reproduced=all_labels_match,
            sanitizer_limit='UBSan does not establish absence of uninitialized reads; checksum whitespace is excluded on source/control-flow evidence.',
            probes=str(out/'input_probes.jsonl'),source_programs_changed=False,historical_labels_changed=False)
        create(out/'resolution.json',row);results.append(row)
        print(sid,row['source_safe_original_split_verification'],len(rows),flush=True)
    create(OUT/'two_label_case_results.json',dict(subjects=results,approval_status='PENDING_RESEARCHER_APPROVAL'))


if __name__=='__main__':main()
