"""Read every V11 payload; verify bytes, formats, references and scientific inputs.

This module never edits V11, learns a model, invokes a benchmark or runs a unit.
"""
from collections import Counter
import csv
import io
import re
import stat
import zipfile
import xml.etree.ElementTree as ET
from .common import *


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    files=sorted(p for p in V11.rglob('*') if p.is_file())
    snapshot={str(p.relative_to(V11)):sha(p) for p in files}
    create(OUT/'V11_before.json',snapshot)
    expected=read(V11/'V11_artifact_fingerprints.json')['files']
    expected_map={r['path']:r['sha256'] for r in expected}
    if len(expected_map)!=len(expected):raise ValueError('Duplicate fingerprint entry')
    mismatch=[n for n,h in expected_map.items() if snapshot.get(n)!=h]
    unexpected=set(snapshot)-set(expected_map)-{'V11_artifact_fingerprints.json'}
    missing=set(expected_map)-set(snapshot)
    formats=[];errors=[]
    for path in files:
        name=str(path.relative_to(V11));row=dict(path=name,bytes=path.stat().st_size,sha256=snapshot[name])
        try:
            if path.suffix=='.json':
                value=strict_json(path.read_text());row.update(format='JSON',valid=True)
            elif path.suffix=='.jsonl':
                lines=path.read_text().splitlines()
                for line in lines:
                    if not line.strip():raise ValueError('Empty JSONL observation')
                    strict_json(line)
                row.update(format='JSONL',valid=True,rows=len(lines))
            elif path.suffix=='.csv':
                rows=list(csv.reader(io.StringIO(path.read_text(),newline='')))
                if not rows or not rows[0] or len(set(rows[0]))!=len(rows[0]):raise ValueError('Missing/duplicate CSV columns')
                if any(len(r)!=len(rows[0]) for r in rows[1:]):raise ValueError('Inconsistent CSV row width')
                row.update(format='CSV',valid=True,rows=len(rows)-1,columns=rows[0])
            elif path.suffix=='.xml':ET.parse(path);row.update(format='XML',valid=True)
            else:row.update(format='RAW_BYTES',valid=True)
        except Exception as exc:row.update(valid=False,error=type(exc).__name__+': '+str(exc));errors.append(row)
        formats.append(row)
    create(OUT/'every_V11_file_integrity_and_format.json',dict(files=formats,file_count=len(files),
        fingerprint_mismatches=mismatch,missing=sorted(missing),unexpected=sorted(unexpected),
        format_errors=errors,status='PASS' if not (mismatch or missing or unexpected or errors) else 'FAIL'))
    if mismatch or missing or unexpected or errors:raise ValueError('V11 payload integrity/format failure')
    invariants();references(files);evidence();preservation()
    make_zip(snapshot)
    create(OUT/'package_audit_completed.json',dict(status='PASS_FOR_FILESYSTEM_AND_NEW_ZIP_SNAPSHOT',
        supplied_original_v11_zip='NOT_AVAILABLE',files=len(files),scientific_units_executed=0,
        note='Pending approvals, disposable deviation and archived superseded records remain explicit.'))
    print('V11_PACKAGE_READBACK_PASS',len(files),'FILES')


def invariants():
    original=read(COHORT)['subjects']
    proposed=read(V11/'exact_cohort_manifest_196_PROPOSED.json')['subjects']
    rows=read(V11/'updated_compatibility_inventory_200.json')['subjects']
    key=lambda s:(s.get('benchmark_family',s.get('family')),s.get('subject_identifier',s.get('subject_id')))
    original_map={key(s):s for s in original};proposed_map={key(s):s for s in proposed}
    assert len(original_map)==len(original)==200 and len(proposed_map)==len(proposed)==196
    assert len(rows)==len({key(s) for s in rows})==200
    deferred=set(original_map)-set(proposed_map)
    named={('Codeflaws','123-A-bug-1869815-1869826'),('Codeflaws','393-A-bug-13915086-13915488'),
      ('Codeflaws','393-A-bug-14052177-14052206'),('IntroClass Checksum',
       'checksum/a0e3fdae706d528dcf146cbad986ba9fd834440a7b500e32f04fad073e955a46e481c713ee118432f3fd5dfa1a63fc1caefd648a56a389e40e6362dfd51625b0/005')}
    assert deferred==named
    assert {key(s) for s in rows if s['proposed_cohort_status']=='PROPOSED_EXCLUDE_PENDING_APPROVAL'}==deferred
    counts=Counter(s['benchmark_family'] for s in proposed)
    assert counts=={'Codeflaws':78,'IntroClass Syllables':80,'IntroClass Checksum':34,'QuixBugs':4}
    configs={configuration(s) for s in proposed}
    assert len(configs)==128
    from tools.expanded_v9.controller import verify_source,enumerate_units
    from tools.expanded_v7.packaging import verify_split
    source_checks=[]
    for subject in original:
        verify_source(subject)
        source_checks.append(dict(family=subject['benchmark_family'],subject_id=subject['subject_identifier'],
            buggy_path=subject['buggy_program_path'],buggy_sha256=sha(subject['buggy_program_path']),
            reference_path=subject['golden_program_path'],reference_sha256=sha(subject['golden_program_path']),
            original_suite_sha256=subject['original_suite_sha256']))
    for identity,subject in proposed_map.items():
        for field in ('buggy_sha256','golden_sha256','original_suite_sha256'):
            assert subject[field]==original_map[identity][field]
    split=read(V11/'exact_split_plan_196_PROPOSED.json')['subjects']
    split_map={key(s):s for s in split};assert len(split)==len(split_map)==196 and set(split_map)==set(proposed_map)
    split_checks=[]
    for identity,subject in proposed_map.items():
        check=verify_split(subject,split_map[identity])
        split_checks.append(dict(family=identity[0],subject_id=identity[1],training=len(check['training']),
            validation=len(check['validation']),protected_seed=list(check['protected_seed']),overlap=0))
    units=read(V11/'unit_manifest_PROPOSED_NOT_AUTHORIZED.json')['units']
    generated=enumerate_units(dict(subjects=proposed))
    assert units==generated and len(units)==len({u['unit_id'] for u in units})==17640
    assert all(u['N']==30 and u['D']==22 and u['seed']==101*u['repetition'] and u['conditions']==['NC','RND','SISON','FULL'] for u in units)
    with (V11/'updated_compatibility_inventory_200.csv').open() as f:csv_rows=list(csv.DictReader(f))
    assert len(csv_rows)==200
    assert [{k:str(v) for k,v in r.items()} for r in rows]==csv_rows
    record=read(V11/'researcher_approval_record_PENDING.json')
    assert len(record['decisions'])==7 and all(d['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL' and d['chosen_option'] is None and d['human_authorization_evidence'] is None for d in record['decisions'])
    for name in ('cohort','split','parameters','runtime_policy','implementation','protocol','label_policy','unit_manifest','preparation_plan'):
        b=record['bindings'][name];assert sha(b['path'])==b['sha256']
    for r in read(V11/'implementation_manifest_PROPOSED.json'):assert sha(r['path'])==r['sha256']
    create(OUT/'exact_identity_source_split_and_unit_checks.json',dict(status='PASS',original=200,proposed=196,
        configurations=128,additional_duplicate_identities=68,units=17640,family_counts=dict(counts),
        deferrals=[dict(family=f,subject_id=s) for f,s in sorted(deferred)],
        source_checks=source_checks,split_checks=split_checks,unit_manifest_sha256=sha(V11/'unit_manifest_PROPOSED_NOT_AUTHORIZED.json')))


def references(files,output_name='all_embedded_file_reference_checks.json'):
    """Inventory references, keeping active bindings distinct from historical hashes."""
    entries=[]
    def walk(value,origin,pointer=''):
        if isinstance(value,dict):
            if isinstance(value.get('path'),str) and re.fullmatch('[a-f0-9]{64}',str(value.get('sha256',''))):
                p=Path(value['path'])
                if not p.is_absolute():p=(V11 if origin=='V11_artifact_fingerprints.json' else ROOT)/p
                row=dict(origin=origin,pointer=pointer,path=str(p),expected=value['sha256'],exists=p.is_file())
                row['matches']=p.is_file() and sha(p)==value['sha256']
                row['context']='ARCHIVED_SUPERSEDED' if origin.startswith('corrections/') else 'SAVED_EXECUTION_OR_DOCUMENT_REFERENCE'
                entries.append(row)
            for k,v in value.items():walk(v,origin,pointer+'/'+str(k))
        elif isinstance(value,list):
            for i,v in enumerate(value):walk(v,origin,pointer+'/'+str(i))
    for p in files:
        name=str(p.relative_to(V11))
        if p.suffix=='.json':walk(strict_json(p.read_text()),name)
        elif p.suffix=='.jsonl':
            for i,line in enumerate(p.read_text().splitlines()):walk(strict_json(line),name,'line'+str(i+1))
    discrepancies=[r for r in entries if not r['matches']]
    # Every mandatory current approval and completion reference is enforced below;
    # old drafting fingerprints and removed synthetic temp paths remain auditable.
    critical=[]
    for r in discrepancies:
        if r['origin']=='researcher_approval_record_PENDING.json' and r['pointer'].startswith('/bindings/'):
            critical.append(r)
        if r['origin'].endswith('/completion.json') and r['pointer'].startswith('/artifacts/'):
            critical.append(r)
    create(OUT/output_name,dict(references=entries,
        discrepancies=discrepancies,critical_current_reference_failures=critical,
        note='Archived correction records retain superseded hashes; ephemeral negative-test paths are not current production bindings. Historical implementation-only hashes need separate provenance interpretation.'))
    if critical:raise ValueError('Current immutable reference failure')


def evidence():
    tests=[]
    for xml_name,log_name,expected_count in [('FINAL_targeted_regression_tests.xml','FINAL_targeted_regression_tests.log',229),('FINAL_new_dispatch_regression_tests.xml','FINAL_new_dispatch_regression_tests.log',9)]:
        cases=list(ET.parse(V11/xml_name).getroot().iter('testcase'))
        assert len(cases)==expected_count and not any(child.tag in ('failure','error','skipped') for c in cases for child in c)
        log=(V11/log_name).read_text();assert re.search(r'\b'+str(expected_count)+r' passed\b',log)
        tests.append(dict(xml=str(V11/xml_name),xml_sha256=sha(V11/xml_name),log=str(V11/log_name),log_sha256=sha(V11/log_name),passed=len(cases)))
    from tools.expanded_v10.verification import audit_completed
    completed=[];failed=[]
    for p in sorted(V11.rglob('completion.json')):
        receipt=read(p)
        for artifact in receipt.get('artifacts',[]):assert sha(artifact['path'])==artifact['sha256']
        if receipt['status']=='COMPLETED':completed.append(dict(output=str(p.parent),**audit_completed(p.parent)))
        elif (p.parent/'failed_result.json').exists():
            row=read(p.parent/'failed_result.json');assert row['metrics'] is None
            failed.append(dict(output=str(p.parent),status=receipt['status']))
    equivalence=read(V11/'three_target_feature_tree_prediction_equivalence.json')['subjects']
    assert sum(s['variants'] for s in equivalence)==270
    assert all(c['equal'] and c['expected_sha256']==c['actual_sha256'] for s in equivalence for c in s['comparisons'])
    affected=read(V11/'completed_affected_subject_equivalence.json')['comparisons']
    for c in affected:
        first=Path(c['first_output']);second=Path(c['second_output'])
        assert read(first/'raw_evidence_bundle.json')==read(second/'raw_evidence_bundle.json')
        assert read(first/'trace.json')==read(second/'trace.json')
    create(OUT/'test_raw_results_and_equivalence_checks.json',dict(status='PASS',test_reports=tests,
        completed_disposable_raw_audits=completed,incomplete_unlabelled_outputs=failed,
        temporary_feature_equivalence_comparisons=270,
        scope='Saved 270 comparison receipts verified; new deterministic algorithm-equivalence tests are executed separately.'))


def preservation():
    snapshot=read(V11/'protected_before.json');bad=[]
    for name,h in snapshot.items():
        p=ROOT/name
        if not p.is_file() or sha(p)!=h:bad.append(name)
    seven=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    checked=[]
    for unit in seven['units']:
        for f in unit['files']:
            p=Path(unit['canonical_path'])/f['relative_path']
            checked.append(dict(path=str(p),expected=f['expected_sha256'],matches=p.is_file() and sha(p)==f['expected_sha256']))
    assert not bad and len(checked)==98 and all(x['matches'] for x in checked)
    create(OUT/'historical_preservation_check.json',dict(status='PASS',protected_files=len(snapshot),
        changed=bad,previous_units=7,original_expected_file_checks=checked))


def make_zip(snapshot):
    destination=OUT/'V11_filesystem_snapshot_NEWLY_CREATED.zip'
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name in sorted(snapshot):
            info=zipfile.ZipInfo(V11.name+'/'+name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=(stat.S_IFREG|0o644)<<16
            archive.writestr(info,(V11/name).read_bytes())
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        names=archive.namelist();assert len(names)==len(set(names))==len(snapshot)
        for entry in archive.infolist():
            assert not entry.filename.startswith('/') and '..' not in Path(entry.filename).parts
            relative=str(Path(entry.filename).relative_to(V11.name))
            import hashlib
            assert hashlib.sha256(archive.read(entry)).hexdigest()==snapshot[relative]
    create(OUT/'zip_integrity_check.json',dict(status='PASS_NEW_SNAPSHOT',path=str(destination),
        sha256=sha(destination),members=len(snapshot),crc_and_all_uncompressed_sha256_match=True,
        supplied_v11_zip='NOT_AVAILABLE',external_benchmark_references='NOT_BUNDLED',
        note='A verified new snapshot of the actual V11 directory. Not a verification of an unavailable original archive.'))


if __name__=='__main__':main()
