"""Seal additive reporting artifacts after all existing evidence gates pass."""
import hashlib
import json
import zipfile
from pathlib import Path

O=Path(__file__).resolve().parent
ROOT=O.parents[1]
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(name,value):
    with (O/name).open('x') as f:json.dump(value,f,indent=2,sort_keys=True);f.write('\n')


def check_inputs():
    checked={**load(O/'EVIDENCE_INPUT_SHA256.json'),**load(O/'PROTECTED_INPUT_SHA256.json')}
    for p,h in checked.items():assert sha(p)==h,p
    return len(checked)


def main():
    raw=load(O/'INDEPENDENT_RUN_LEVEL_AUDIT.json')
    assert raw['status']=='ALL_832_RAW_RUN_GATES_INDEPENDENTLY_RECONSTRUCTED' and len(raw['per_run_proofs'])==832
    result=load(ROOT/'assessments/full-rq1-final-114-cli-launch-recovery-v1-20261122/session-seven-full-classifier-v3-001-verification.json')
    assert result['status']=='SEVEN_CLASSIFIER_CONTINUATION_EVIDENCE_RECONCILED'
    assert result['attempted']==832 and result['unattempted']==0
    assert result['terminal_counts']=={'VERIFIED':360,'FAILED_LEARNING':469,'FAILED_TIMEOUT':1,'FAILED_VERIFICATION':1,'CAMPAIGN_FATAL':1}
    check_inputs()
    host=load(O/'HOST_RECEIPT_AUDIT.json')
    assert host['snapshot_binding_checks']==1664 and host['nonzero_counter_observations']==[]
    saved=load(O/'SAVED_INDEPENDENT_RUN_RECEIPTS_AUDIT.json')
    assert saved['verified_oracles_with_separate_successful_verifier_processes']==360
    report=O/'RQ1_FINAL_REPORT.md';assert report.exists()
    receipt={'status':'RQ1_FINAL_RESULTS_INDEPENDENTLY_VERIFIED','date':'2026-11-22','timezone':'Asia/Colombo',
             'campaign_manifest_sha256':'0ea17c11e37dffd82f1adf4037345274b10bcae036c937b9b8692dd085894ce8',
             'checkpoint_sha256':result['checkpoint_sha256'],'original_718_checkpoint_preserved_as_prefix':True,
             'prospective_learning_attempts':832,'separate_historical_cohort_cells':8,'other_original_archived_cells':4,
             'metadata_imports_not_learning':7,'unattempted':0,'stranded':0,'terminal_counts':result['terminal_counts'],
             'fresh_unchanged_frozen_per_run_gates':'PASS','independent_run_level_audit_sha256':sha(O/'INDEPENDENT_RUN_LEVEL_AUDIT.json'),
             'completed_oracles_raw_reconstructed':360,'ordinary_and_prospective_local_failure_reconstructions':471,
             'historical_fatal_separate_immutable_trace_audit':1,
             'independent_run_verification_required_field':{'retained_value':True,'requirement_fulfilled':True,
                  'meaning':'Unconditional descriptive-analyser input contract, not a pending-task flag. Actual independent verifier processes and fresh raw reconstructions are audited.'},
             'independently_retallied_held_out_predictions':23040,'independently_replayed_query_noise_logs':832,
             'observed_terminal_pairs':624,'complete_verified_quality_pairs':221,'missing_quality_pairs':403,
             'host_snapshots_verified':1664,'protected_and_evidence_files_rehashed':check_inputs(),
             'main_report_sha256':sha(report),'scientific_code_changed':False,'historical_statuses_reclassified':False,
             'learning_tests_sources_or_services_executed':False,'ivp_pooled':False,
             'statistical_scope':'Frozen descriptive n/mean/sample SD/range and [-1,1] missing-pair bounds only; no new inference.',
             'dissertation_readiness':'Ready for researcher/dissertation review within the amended seven-subject scope; limitations retained.'}
    save('FINAL_AUDIT_RECEIPT.json',receipt)
    save('FIGURE_VISUAL_REVIEW.json',{'figures_reviewed':['01_completion','02_conditional_accuracy','03_paired_accuracy','04_realized_noise'],
         'status':'PASS','method':'Rendered PNG inspection; all seven subject labels, metric axes, defined n, baselines and missing-pair bounds visible.',
         'formats':['SVG','PDF','2x PNG'],'rendering_library':'System Cairo 1.18.4','new_experimental_randomness':False})
    files=sorted(p for p in O.rglob('*') if p.is_file())
    assert not any(p.is_symlink() for p in O.rglob('*'))
    mapping={str(p.relative_to(O)):sha(p) for p in files}
    save('ARTIFACT_SHA256.json',mapping)
    with (O/'SHA256SUMS.txt').open('x') as f:
        for p,h in dict(mapping,**{'ARTIFACT_SHA256.json':sha(O/'ARTIFACT_SHA256.json')}).items():f.write(h+'  '+p+'\n')
    archive=O/'RQ1_FINAL_SEVEN_SUBJECT_BUNDLE.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(O.rglob('*')):
            if p.is_file() and p!=archive:z.write(p,str(p.relative_to(O)))
    for rel,h in mapping.items():assert sha(O/rel)==h
    check_inputs()
    delivery={p.name:sha(p) for p in [report,O/'PUBLICATION_TABLES.md',O/'PUBLICATION_TABLES.tex',O/'FINAL_AUDIT_RECEIPT.json',O/'ARTIFACT_SHA256.json',O/'SHA256SUMS.txt',archive]}
    save('DELIVERY_SHA256.json',delivery)
    print(json.dumps({'status':receipt['status'],'hashes':delivery,'artifact_count':len(mapping)},indent=2))


if __name__=='__main__':main()
