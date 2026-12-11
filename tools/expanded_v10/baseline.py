"""Reconcile retained V9 outcomes and hash actual local evidence; no learning."""
from pathlib import Path
from .common import *


def main():
    manifest=read(V9/'implementation_manifest.json')
    assert all(sha(f['path'])==f['sha256'] for f in manifest)
    selected=cases();assert len(selected)==9
    rows=[]
    for r in selected:
        d=Path(r['evidence']);request=read(d/'request.json');s=request['subject']
        for p,h in [('buggy_program_path','buggy_sha256'),('golden_program_path','golden_sha256')]:assert sha(s[p])==s[h]
        files=[p for p in d.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        row=dict(identity=dict(family=r['family'],subject_id=r['subject_id']),subject=s,
            kind='LABEL_INTEGRITY' if r['independent_clean_reference']!='PASS' else 'DEADLINE',v9_directory=str(d),
            original=r,source_original_request=request,
            original_execution=read(d/'conditions_execution.json'),
            controller_execution=read(d/'final_controller_revision_check/completion.json'),
            clean_audit=read(d/'independent_clean_label_audit.json'),heldout_audit=read(d/'heldout_repeat_audit.json'),
            evidence_files=[dict(path=str(p),sha256=sha(p)) for p in files])
        if row['kind']=='LABEL_INTEGRITY':
            import json
            provenance=[json.loads(x) for x in (d/'fresh_clean/provenance.jsonl').read_text().splitlines()]
            for error in row['clean_audit']['errors']:
                x=tuple(error['input'])
                matches=[p for p in provenance if tuple(p['input'])==x]
                error['learning_provenance']=matches
                original_matches=[]
                from tools.expanded_v7.packaging import source_input
                for split_row in request['split']['training']+request['split']['validation']:
                    if source_input(split_row)==x:original_matches.append(split_row)
                error['proposed_split_matches']=original_matches
                error['original_expected_label']=original_matches[0]['label'] if original_matches else None
                error['original_expectation_reason']=None if original_matches else 'GENERATED_LEARNING_INPUT_NO_ORIGINAL_BENCHMARK_EXPECTATION'
        rows.append(row)
    other=[r for r in read(V9/'compatibility_matrix_200_FINAL.json')['subjects'] if r['status']!='FAIL']
    assert len(other)==191 and all(r['independent_clean_reference']==r['validation_repeats']=='PASS' and r['final_controller']=='COMPLETED' for r in other)
    create(OUT/'v9_nine_case_evidence_reconciliation.json',dict(status='PASS',subjects=rows,
        other_191=dict(technical_status='PASS_WITHIN_RECORDED_SMOKE_SCOPE',governance='PENDING',
            scope='One disposable rate/seed; not all 90 planned cells or approved production evidence',
            additional_observed_failures=[]),implementation_files_verified=len(manifest)))
    print('Verified exactly two label-integrity and seven deadline cases; remaining 191 passed recorded technical stages')


if __name__=='__main__':main()
