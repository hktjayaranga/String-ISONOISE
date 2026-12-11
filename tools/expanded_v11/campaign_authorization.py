"""Prospective V11 authorization: declared approved population and resource adapter.

Derived from the inspected V9 authorizer, preserving its source/data/signature
checks. Changes: explicit manifest population, V11 scope/namespace, and exact
resource-adapter binding. No decision is approved by this module.
"""
from .common import *
from tools.expanded_v9.controller import (enumerate_units,verify_bound_campaign,
    verify_source,verify_clean_reference_evidence)


def authorize(campaign,subject_key=None):
    from tools.expanded_v7.approval import require_approval
    record=read(campaign['approval'])
    require_approval(record,cohort_path=campaign['cohort'],split_path=campaign['split'],protocol_path=campaign['protocol'])
    expected_count=len(read(campaign['cohort'])['subjects'])
    if type(campaign.get('population_count')) is not int or campaign['population_count']!=expected_count or not 0<expected_count<=200:
        raise ValueError('Declared population does not match the approved manifest')
    if record.get('scope')!='EXPANDED_ARCHIVE_FIXED_EVIDENCE_V11' or record.get('final_execution_authorized') is not True:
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
    implementation=read(campaign['implementation'])
    bound={str(Path(f['path']).resolve()) for f in implementation}
    required=[Path(__file__).with_name(n) for n in ['execution_controller.py','execution_worker.py','campaign_authorization.py',
              'count_cache.py','memory.py','fit_metadata.py','supervision.py','worker_counted.py','worker.py','resource_policy.py']]
    required.extend(ROOT/n for n in ['tools/expanded_v9/unit.py','tools/expanded_v9/controller.py',
        'tools/expanded_v10/worker.py','tools/expanded_v10/verification.py','tools/expanded_v7/metrics.py',
        'tools/expanded_v7/bounded_quix.py','tools/expanded_v7/packaging.py'])
    if len(bound)!=len(implementation) or not {str(p.resolve()) for p in required}<=bound:
        raise ValueError('Missing mandatory V11 implementation fingerprints')
    cohort=read(campaign['cohort']);units=read(campaign['unit_manifest'])['units']
    if cohort.get('provenance')!='ARCHIVE_DERIVED' or len(cohort['subjects'])!=expected_count:raise ValueError('Wrong final population')
    if units!=enumerate_units(cohort):raise ValueError('Corrupt or duplicate unit manifest')
    parameters=read(campaign['parameters'])
    if parameters['N']!=30 or parameters['D']!=22 or parameters['seeds']!=[101*i for i in range(1,31)] or parameters['noise_rates']!=[.05,.1,.2]:
        raise ValueError('Frozen parameter/grid mismatch')
    dataset=read(campaign['production_dataset'])
    if dataset.get('scope')!='APPROVED_PRODUCTION_TRAIN_ONLY' or len(dataset['subjects'])!=expected_count:
        raise ValueError('Disposable/incomplete production evidence')
    subjects={(s['benchmark_family'],s['subject_identifier']):s for s in cohort['subjects']}
    if len(subjects)!=expected_count or len({(s['family'],s['subject_id']) for s in dataset['subjects']})!=expected_count:
        raise ValueError('Duplicated dataset identity')
    if set(subjects)!={(s['family'],s['subject_id']) for s in dataset['subjects']}:raise ValueError('Dataset membership differs')
    from tools.expanded_v7.packaging import validate_generated_evidence,verify_mirror
    from tools.expanded_v7.packaging import verify_split,source_input
    from tools.expanded_v7.common import label
    split_rows=read(campaign['split'])['subjects']
    split_map={(s['benchmark_family'],s['subject_identifier']):s for s in split_rows}
    if len(split_map)!=len(split_rows) or set(split_map)!=set(subjects):raise ValueError('Approved split membership differs')
    for s in dataset['subjects']:
        if subject_key is not None and (s['family'],s['subject_id'])!=subject_key:continue
        subject=subjects[s['family'],s['subject_id']]
        verify_source(subject)
        split=split_map[s['family'],s['subject_id']]
        checked=verify_split(subject,split)
        if set(checked['training'])!={tuple(x) for x in s['receipt']['training_inputs']} or tuple(s['receipt']['protected_seed'])!=checked['protected_seed']:
            raise ValueError('Production receipt differs from approved training/seed split')
        heldout={source_input(r):label(r['label']) for r in split['validation']}
        actual={tuple(r['input']):label(r['label']) for r in s['validation']}
        if len(actual)!=len(s['validation']) or actual!=heldout:raise ValueError('Unapproved held-out inputs/labels')
        for artifact in s['artifacts']:
            if sha(artifact['path'])!=artifact['sha256']:raise ValueError('Production artifact fingerprint mismatch')
        required={str(Path(s['evidence'])/n) for n in ['context.json','manifest.json','evidence.jsonl','provenance.jsonl']}
        if not required<={a['path'] for a in s['artifacts']}:raise ValueError('Missing mandatory evidence fingerprints')
        verify_mirror(s['receipt']);validate_generated_evidence(s['evidence'],s['receipt'])
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        fresh_root=ROOT/'data/expanded-production-candidates-v11'
        e=load_evidence(Path(s['evidence']))
        if not Path(s['evidence']).resolve().is_relative_to(fresh_root) or not Path(s['receipt']['mirror_root']).resolve().is_relative_to(fresh_root) or not e.metadata['run_id'].startswith('v11-production-candidate-'):
            raise ValueError('Fresh production candidate provenance required; disposable evidence is forbidden')
        verify_clean_reference_evidence(s)
        if digest(s['validation'])!=s['validation_sha256']:raise ValueError('Wrong validation manifest')
    policy=read(campaign['runtime_policy'])
    expected=dict(whole_unit_seconds=900,c_oracle_seconds=2,c_grace_seconds=2,levenshtein_seconds=2,
        other_quixbugs='remaining_unit_deadline',memory_bytes=1536*1024**2,process_limit=4096,
        automatic_retry=False,max_concurrent_units=1)
    from .resource_policy import mode
    selected=mode(policy.get('memory_management',{}).get('mode'))
    expected['memory_management']=dict(mode=selected,collection_interval_fits=100,max_entries=4096,max_features=250000)
    if policy!=expected:raise ValueError('Runtime policy mismatch')
    ids={s['subject_identifier'] for s in cohort['subjects']}
    from tools.expanded_v10.policy import CODE,CHECKSUM,verify_dataset_domains
    if ids&{CODE,CHECKSUM}:verify_dataset_domains(campaign,record)
    destination=Path(campaign['output']).resolve()
    if not destination.is_relative_to(ROOT/'results/expanded-fixed-v9/v11'):
        raise ValueError('Unsafe V11 final namespace')
    return record
