"""Create-only train-only mirrors. Default output is explicitly disposable."""
from pathlib import Path
import hashlib
import json
import shutil

from .common import InvalidEvidence, components, create_json, label, sha, disposable_destination


def source_input(row):
    if 'input_components' in row:
        value = components(row['input_components'])
        path = row.get('input_path', '')
        if '/json_testcases/' in path and '#' in path:
            source, index = path.rsplit('#', 1)
            raw = json.loads(Path(source).read_text().splitlines()[int(index)])
            if tuple(raw[0]) != value:
                raise InvalidEvidence('QuixBugs input differs from original indexed test')
        if row.get('provenance_sha256') and sha(row['provenance']) != row['provenance_sha256']:
            raise InvalidEvidence('Generated case provenance changed')
        return value
    path = Path(row['input_path'])
    if sha(path) != row['input_sha256']:
        raise InvalidEvidence('Original raw input hash mismatch')
    return (path.read_text(encoding='utf-8').rstrip('\n'),)


def verify_split(subject, split):
    for path, digest in [('buggy_program_path', 'buggy_sha256'), ('golden_program_path', 'golden_sha256')]:
        if sha(subject[path]) != subject[digest]:
            raise InvalidEvidence('Source/reference hash mismatch')
    if (subject['benchmark_family'], subject['subject_identifier']) != (split['benchmark_family'], split['subject_identifier']):
        raise InvalidEvidence('Subject/split identity mismatch')
    training = [source_input(x) for x in split['training']]
    validation = [source_input(x) for x in split['validation']]
    if len(set(training)) != len(training) or len(set(validation)) != len(validation):
        raise InvalidEvidence('Duplicate split observations')
    if set(training) & set(validation):
        raise InvalidEvidence('Training/validation leakage')
    seed = source_input(split['protected_failing_input'])
    from string_isonoise.grammar2fix.serialization import Serialization
    codec = Serialization(len(seed))
    for value in training + validation:
        if codec.deserialize(codec.serialize(value)) != value:
            raise InvalidEvidence('Non-injective input serialization')
    labelled = {source_input(x): label(x['label']) for x in split['training']}
    if seed not in labelled or labelled[seed] != 'FAIL':
        raise InvalidEvidence('Missing protected failing seed')
    if {label(x['label']) for x in split['validation']} != {'PASS', 'FAIL'}:
        raise InvalidEvidence('Held-out class support missing')
    for row in split['training'] + split['validation']:
        label(row['label'])
    return {'status': 'PASS', 'training': training, 'validation': validation, 'protected_seed': seed}


def prepare_subject(subject, split, output):
    checked = verify_split(subject, split)
    output = disposable_destination(output)
    output.mkdir(parents=True, exist_ok=False)
    family, sid = subject['benchmark_family'], subject['subject_identifier']
    if family == 'QuixBugs':
        original = Path(subject['original_test_suite_path']).parents[1]
    elif family == 'Codeflaws':
        original = Path(subject['buggy_program_path']).parents[1]
    else:
        original = Path(subject['golden_program_path']).parents[2]
    sources = [Path(subject[x]) for x in ('buggy_program_path', 'golden_program_path')]
    selected = list(sources)
    if family == 'QuixBugs':
        lines = Path(subject['original_test_suite_path']).read_text().splitlines()
        chosen = []
        for row in split['training']:
            path = row.get('input_path', '')
            if not path.startswith(str(original / 'json_testcases')) or '#' not in path:
                raise InvalidEvidence('Training cases must be original QuixBugs rows')
            chosen.append(lines[int(path.rsplit('#', 1)[1])])
        target = output / 'json_testcases' / (sid + '.json')
        target.parent.mkdir(parents=True)
        target.write_text('\n'.join(chosen) + '\n')
    else:
        for row in split['training']:
            p = Path(row['input_path'])
            q = p.with_name(p.name.replace('input', 'output')) if family == 'Codeflaws' else p.with_name(p.name.replace('in', 'out'))
            if not q.is_file():
                raise InvalidEvidence('Missing original expected output')
            selected.extend([p, q])
    for path in sorted(set(selected)):
        rel = path.relative_to(original)
        dest = output / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        if sha(path) != sha(dest):
            raise InvalidEvidence('Copied source/input differs')
    files = {str(p.relative_to(output)): sha(p) for p in sorted(output.rglob('*')) if p.is_file()}
    receipt = {
        'schema_version': 7, 'status': 'DISPOSABLE_NONFINAL_TRAIN_ONLY',
        'subject_identifier': sid, 'benchmark_family': family,
        'original_root': str(original), 'mirror_root': str(output.resolve()),
        'files': files, 'protected_seed': list(checked['protected_seed']),
        'training_inputs': [list(x) for x in checked['training']],
        'validation_inputs': [list(x) for x in checked['validation']],
        'subject_source': subject,
        'content_sha256': hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
    }
    create_json(output / 'preparation_receipt.json', receipt)
    return receipt


def verify_mirror(receipt):
    root = Path(receipt['mirror_root'])
    observed = {str(p.relative_to(root)): sha(p) for p in root.rglob('*')
                if p.is_file() and p.name != 'preparation_receipt.json'}
    if observed != receipt['files']:
        raise InvalidEvidence('Mirror file hashes or membership changed')
    if {tuple(x) for x in receipt['training_inputs']} & {tuple(x) for x in receipt['validation_inputs']}:
        raise InvalidEvidence('Mirror split leakage')
    # Independently inspect the actual input files supplied to Grammar2Fix.
    if receipt['benchmark_family'] == 'QuixBugs':
        path = root / 'json_testcases' / (receipt['subject_identifier'] + '.json')
        actual = [tuple(json.loads(line)[0]) for line in path.read_text().splitlines()]
    else:
        pattern = 'input-*' if receipt['benchmark_family'] == 'Codeflaws' else '*.in'
        actual = [tuple([p.read_text().rstrip('\n')]) for p in root.rglob(pattern)]
    if len(actual) != len(set(actual)) or set(actual) != {tuple(x) for x in receipt['training_inputs']}:
        raise InvalidEvidence('Actual mirror input files differ from the training split')
    return {'status': 'PASS', 'actual_training_count': len(actual)}


def validate_generated_evidence(directory, receipt):
    """Inspect a newly generated artifact without model-performance acceptance."""
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.trusted_set import general_inputs
    from string_isonoise.models import Label
    e = load_evidence(Path(directory))
    if Path(e.metadata['benchmark_path']).resolve() != Path(receipt['mirror_root']).resolve():
        raise InvalidEvidence('Evidence was not generated against the declared train-only mirror')
    for relative, expected in e.metadata['benchmark_identity'].get('sha256', {}).items():
        if sha(Path(receipt['mirror_root']) / relative) != expected:
            raise InvalidEvidence('Evidence source/input fingerprint no longer matches mirror')
    if set(e.T) & {tuple(x) for x in receipt['validation_inputs']}:
        raise InvalidEvidence('Generated mutation/learning evidence overlaps validation')
    if e.context.f != tuple(receipt['protected_seed']) or e.T[e.context.f] is not Label.FAIL:
        raise InvalidEvidence('Generated trusted seed mismatch')
    if e.metadata['subject'] != receipt['subject_identifier']:
        raise InvalidEvidence('Evidence subject mismatch')
    return {'status': 'PASS', 'training_count': len(e.T), 'mutable_count': len(general_inputs(e.T, e.context)),
            'classes': sorted({v.value for v in e.T.values()})}


def generate_disposable(receipt, destination, *, seed, whole_timeout, oracle_timeout, runner=None):
    """Explicit non-final export; production generation is deliberately not authorized here."""
    from string_isonoise.grammar2fix.baseline import export_evidence
    from .common import finite_positive
    verify_mirror(receipt)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise InvalidEvidence('Explicit uint32 clean-generation seed required')
    finite_positive(whole_timeout)
    finite_positive(oracle_timeout)
    destination = disposable_destination(destination)
    if receipt['benchmark_family'] == 'QuixBugs':
        from .clean_export import export_python
        return export_python(receipt, destination, seed=seed, whole_timeout=whole_timeout,
                             oracle_timeout=oracle_timeout)
    family = 'Codeflaws' if receipt['benchmark_family'] == 'Codeflaws' else 'IntroClass'
    build = Path(destination).parent / 'build'
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, build_c_subject
    spec = resolve_c_subject(family, receipt['mirror_root'], receipt['subject_identifier'], build_root=build, require_binaries=False)
    build_c_subject(spec, timeout_seconds=30)
    (runner or export_evidence)(subject=receipt['subject_identifier'], benchmark=Path(receipt['mirror_root']),
        benchmark_type=family, output=Path(destination), seed=seed, run_id='v7-disposable-clean',
        timeout=whole_timeout, f=tuple(receipt['protected_seed']), oracle_timeout=oracle_timeout,
        c_build_root=build)
    return validate_generated_evidence(destination, receipt)
