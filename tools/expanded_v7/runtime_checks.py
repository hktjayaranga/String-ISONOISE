"""Checks of future saved contracts/manifests and disposable runtime evidence."""
from pathlib import Path

from .common import InvalidEvidence, read, sha
from .metrics import report_unit
from .query_recording import audit_actual_queries


def contract(row):
    if row.get('N') != 30 or row.get('D') != 22 or row.get('predicted_set') != 'union_suspicious':
        raise InvalidEvidence('Unapproved detector parameters or predicted set')
    if row.get('rate') not in (.05, .10, .20) or type(row.get('repetition')) is not int or not 1 <= row['repetition'] <= 30:
        raise InvalidEvidence('Wrong rate/repetition cell')
    if row.get('seed') != 101 * row['repetition'] or row.get('whole_unit_timeout_seconds') != 900:
        raise InvalidEvidence('Seed mapping or whole-unit deadline mismatch')
    if row.get('conditions') != ['NC', 'RND', 'SISON', 'FULL'] or row.get('performance_screening') is not False:
        raise InvalidEvidence('Condition allocation or clean-performance gate mismatch')
    family = row.get('benchmark_family')
    if family == 'QuixBugs':
        expected = 2 if row.get('subject_identifier') == 'levenshtein' else None
        if row.get('oracle_timeout_seconds') != expected or row.get('supervised') is not True:
            raise InvalidEvidence('Python oracle deadline policy mismatch')
    elif family in ('Codeflaws', 'IntroClass Checksum', 'IntroClass Syllables'):
        if row.get('oracle_timeout_seconds') != 2 or row.get('kill_grace_seconds') != 2:
            raise InvalidEvidence('C direct-oracle limit or kill grace mismatch')
    else:
        raise InvalidEvidence('Unknown benchmark family')
    return 'PASS'


def noise_on_evidence(evidence, manifest, *, seed, rate, subject):
    from string_isonoise.experiment.noise_injection import apply_manifest
    from string_isonoise.randomness import derive_seed
    from string_isonoise.io import evidence_digest
    expected = derive_seed(seed, 'noise', evidence_digest(evidence.T), rate)
    if manifest.seed != expected or manifest.rate != rate or manifest.subject != subject:
        raise InvalidEvidence('Saved noise provenance/seed mismatch')
    if manifest.run_id != evidence.metadata['run_id']:
        raise InvalidEvidence('Noise manifest belongs to another clean run')
    if evidence.metadata.get('subject', subject) != subject:
        raise InvalidEvidence('Noise evidence belongs to another benchmark identity')
    noisy = apply_manifest(evidence.T, evidence.context, manifest)
    actual = sum(noisy[x] != evidence.T[x] for x in noisy)
    if actual != manifest.number_applied:
        raise InvalidEvidence('Saved noise dose does not match actual changed labels')
    return actual


def validate_runtime(inputs, *, subject_keys, fixture=False):
    # Hash approved adapter files and independently reconstruct the toy fixture's metrics/call budgets.
    for item in inputs['implementation_files']:
        if sha(item['path']) != item['sha256']:
            raise InvalidEvidence('Execution/reporting adapter changed')
    if not inputs['implementation_files']:
        raise InvalidEvidence('Missing implementation fingerprint binding')
    fixture_path = inputs['fixture_bundle']['path']
    if sha(fixture_path) != inputs['fixture_bundle']['sha256']:
        raise InvalidEvidence('Runtime evidence fixture changed')
    bundle = read(fixture_path)
    measured = report_unit(bundle)
    if measured['status'] != 'COMPLETED':
        raise InvalidEvidence('Incomplete verification fixture')
    audit_actual_queries(inputs['query_fixture']['SISON'], inputs['query_fixture']['RND'],
                         reported_sison=inputs['query_fixture']['reported_sison'],
                         reported_rnd=inputs['query_fixture']['reported_rnd'], eligible=bundle['eligible'])
    contracts = inputs['contracts']
    cells = set()
    for row in contracts:
        contract(row)
        key = row['benchmark_family'], row['subject_identifier']
        cell = key, row['rate'], row['seed']
        if key not in subject_keys or cell in cells:
            raise InvalidEvidence('Unknown/duplicate prepared execution cell')
        cells.add(cell)
    if not fixture:
        expected = {(key, rate, 101*i) for key in subject_keys for rate in (.05,.10,.20) for i in range(1,31)}
        if cells != expected:
            raise InvalidEvidence('Prepared execution grid is incomplete')
    saved = inputs['noise_records']
    seen = set()
    for row in saved:
        cell = (row['benchmark_family'], row['subject_identifier']), row['rate'], row['seed']
        if cell in seen or cell not in cells:
            raise InvalidEvidence('Saved noise is duplicated or outside the prepared grid')
        seen.add(cell)
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        from string_isonoise.experiment.noise_injection import load_manifest
        if sha(row['manifest_path']) != row['manifest_sha256']:
            raise InvalidEvidence('Saved corruption manifest changed')
        noise_on_evidence(load_evidence(Path(row['evidence_path'])), load_manifest(row['manifest_path']),
                          seed=row['seed'], rate=row['rate'], subject=row['subject_identifier'])
    if not fixture and seen != cells:
        raise InvalidEvidence('Actual saved production noise manifests are incomplete')
    return {'status': 'PASS', 'prepared_cells': len(cells), 'saved_noise_checked': len(seen),
            'fixture_query_and_reporting': 'PASS', 'actual_final_query_budgets': 'NOT_TESTED'}
