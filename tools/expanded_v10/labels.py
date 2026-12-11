"""Bounded raw-output evidence on exact problematic inputs; never relabel evidence."""
import base64
from collections import Counter
from pathlib import Path
import tempfile

from .common import *


def run_pair(spec,value):
    from string_isonoise.oracle.c_trusted_oracle import bounded_run
    import subprocess
    echo=bounded_run(['echo',value[0]],timeout=2)
    result=dict(input=list(value),serialized_stdin_base64=base64.b64encode(echo.stdout).decode(),executions={})
    for role,binary in [('buggy',spec.buggy_binary),('golden',spec.golden_binary)]:
        try:
            with tempfile.TemporaryDirectory(prefix='v10-label-probe-') as cwd:
                p=bounded_run([str(binary)],input=echo.stdout,timeout=2,cwd=cwd,program=True,kill_grace_seconds=2)
            row=dict(status='RETURNED' if p.returncode==0 else 'CRASH',returncode=p.returncode,
                stdout_base64=base64.b64encode(p.stdout).decode(),stderr_base64=base64.b64encode(p.stderr).decode(),
                stdout_sha256=__import__('hashlib').sha256(p.stdout).hexdigest())
            try:row['text']=p.stdout.decode('utf-8').replace('\r\n','\n').replace('\r','\n')
            except UnicodeDecodeError:row.update(status='ENCODING_ERROR',text=None)
        except subprocess.TimeoutExpired:
            row=dict(status='TIMEOUT',text=None,timeout_seconds=2)
        result['executions'][role]=row
    b,g=[result['executions'][r] for r in ['buggy','golden']]
    result['label']=('Pass' if b['text']==g['text'] else 'Fail') if b['status']==g['status']=='RETURNED' else None
    result['comparison_policy']='Pinned C UTF-8 universal-newline stdout equality; no trim between program outputs'
    return result


def main():
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,c_test_files,bounded_run
    from tools.expanded_v7.packaging import source_input
    selected=[r for r in cases() if r['independent_clean_reference']!='PASS'];assert len(selected)==2
    reports=[]
    for index,r in enumerate(selected):
        origin=Path(r['evidence']);request=read(origin/'request.json');s=request['subject'];receipt=read(origin/'receipt.json')
        out=OUT/'label_cases'/f'{index:02d}';out.mkdir(parents=True,exist_ok=False)
        family='Codeflaws' if r['family']=='Codeflaws' else 'IntroClass'
        spec=resolve_c_subject(family,receipt['original_root'],r['subject_id'],build_root=origin/'original_build',kill_grace_seconds=2)
        expected=c_test_files(spec)
        original={}
        for inp,exp in expected:
            x=(inp.read_text(encoding='utf-8').rstrip('\n'),)
            original.setdefault(x,[]).append(dict(input_path=str(inp),input_sha256=sha(inp),expected_path=str(exp),expected_sha256=sha(exp),expected_text=exp.read_text()))
        affected=read(origin/'independent_clean_label_audit.json')['errors']
        inputs=[(tuple(e['input']),e['recorded_label'],'GENERATED_LEARNING_INPUT') for e in affected]
        for label in ['PASS','FAIL']:
            row=next(x for x in request['split']['training'] if x['label'].upper()==label)
            x=source_input(row)
            if x not in [v[0] for v in inputs]:inputs.append((x,'Pass' if label=='PASS' else 'Fail','ORIGINAL_CONTROL'))
        create(out/'probe_plan_before_execution.json',dict(subject_id=r['subject_id'],source_sha256=s['buggy_sha256'],
            reference_sha256=s['golden_sha256'],repetitions=10,timeout=2,comparison='Unchanged CProgramTrustedOracle-equivalent raw execution',
            cases=[dict(input=list(x),recorded_label=y,provenance=p) for x,y,p in inputs]))
        evidence=[]
        for x,y,provenance in inputs:
            samples=[run_pair(spec,x) for _ in range(10)]
            row=dict(input=list(x),input_identity=digest(list(x)),recorded_clean_label=y,provenance=provenance,
                original_expectations=original.get(x,[]),samples=samples,
                observed_labels=dict(Counter(str(v['label']) for v in samples)),
                distinct_outputs={role:len({v['executions'][role].get('stdout_sha256',v['executions'][role]['status']) for v in samples}) for role in ['buggy','golden']})
            evidence.append(row)
        if family=='Codeflaws':
            diag=out/'undefined_behaviour_diagnostics';diag.mkdir()
            diagnostic=[]
            for role,path in [('buggy',s['buggy_program_path']),('golden',s['golden_program_path'])]:
                exe=diag/role
                cmd=['gcc','-std=c99','-fsanitize=undefined,bounds','-fno-sanitize-recover=all',path,'-o',str(exe),'-lm']
                p=bounded_run(cmd,timeout=20)
                record=dict(role=role,compiler_command=cmd,compile_returncode=p.returncode,compile_stderr=p.stderr.decode(errors='replace'),
                    status='DIAGNOSTIC_ONLY_UNCHANGED_SOURCE_NOT_SCIENTIFIC_BUILD')
                if p.returncode==0:
                    z=bounded_run([str(exe)],input=b'#\n',timeout=2,program=True,kill_grace_seconds=2)
                    record.update(probe_input=['#'],returncode=z.returncode,stdout=z.stdout.decode(errors='replace'),stderr=z.stderr.decode(errors='replace'))
                diagnostic.append(record)
            create(out/'ubsan_diagnostics.json',diagnostic)
            cause='Generated non-lowercase characters index b[a[i]-a] outside the 26-element array in both source versions; reference behaviour is undefined there.'
            options=['Approve a valid lowercase input/token domain for trusted evidence/query labels; retain genuine bugs inside that domain and verify prospectively',
                'Keep unrestricted strings, abort unlabelled/unstable units and report missingness; this cannot guarantee every final unit has metrics',
                'Defer production for this identity without deleting it from the proposed manifest']
        else:
            cause='Whitespace-only input makes unchecked scanf(%s) reach EOF without assigning value; strlen(value) reads uninitialised storage in the buggy source. Golden reads characters and has defined whitespace behaviour.'
            options=['Approve rejection of empty/all-whitespace or overlong unsafe trusted-query inputs, preserving internal-space functional bug cases; verify no original semantic bug is lost',
                'Keep all strings, abort unstable/unlabelled units and report missingness; never change the recorded label to force agreement',
                'Defer production for this identity without silently excluding it']
        result=dict(subject_id=r['subject_id'],family=r['family'],source=s,status='REQUIRES_RESEARCHER_APPROVAL',
            technical_cause=cause,evidence=evidence,options=options,original_benchmark_modified=False,
            scientific_labels_modified=False,policy_applied=False,
            recommendation='Approve an explicit source-justified trusted-input domain prospectively; do not infer labels for undefined executions or retrospectively relabel frozen evidence')
        create(out/'label_integrity_resolution.json',result);reports.append(result)
    create(OUT/'two_label_integrity_resolution_records.json',dict(subjects=reports,issues_resolved=0,issues_remaining=2))
    print('Exact cases probed; both require input-domain policy approval, no source or label changed')


if __name__=='__main__':main()
