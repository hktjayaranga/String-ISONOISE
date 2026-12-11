"""Independent clean evidence admission, distinct from clean detection eligibility."""
from pathlib import Path
from ..exceptions import InvalidEvidence, UpstreamError
from ..grammar2fix.dfa_adapter import verify_upstream, upstream_root
from ..grammar2fix.evidence_loader import load_evidence
from ..grammar2fix.complete_oracle import CompleteOracle
from ..grammar2fix.serialization import Serialization
from ..io import read_json, read_jsonl, read_labels
from ..models import Label
from .common import hashes, digest

REQUIRED = ('evidence.jsonl', 'context.json', 'provenance.jsonl', 'manifest.json',
            'complete_oracle.json', 'upstream_predictions.jsonl', 'online_noise.jsonl', 'instrumentation.json', 'request.json')
REPLAY = ('evidence.jsonl', 'provenance.jsonl', 'online_noise.jsonl', 'complete_oracle.json', 'upstream_predictions.jsonl')


def require(condition, message):
    if not condition:
        raise InvalidEvidence(message)


def raw_label(oracle, x, family, repeats=2):
    outputs = [(oracle.run('buggy', x), oracle.run('golden', x)) for _ in range(repeats)]
    if any(pair != outputs[0] for pair in outputs):
        raise UpstreamError(f'Nonrepeatable trusted execution: {x!r}')
    buggy, golden = outputs[0]
    if family == 'QuixBugs':
        # Admission is stricter than historical exception-as-Fail semantics.
        if buggy[0] != 'returned' or golden[0] != 'returned':
            raise UpstreamError(f'Program exception cannot establish Stage 4 trusted behaviour: {x!r}')
        buggy, golden = buggy[1], golden[1]
    return Label.PASS if buggy == golden else Label.FAIL


def structural(directory, family, subject, seed):
    for name in REQUIRED:
        require((directory / name).is_file(), f'Missing evidence artifact: {name}')
    record = load_evidence(directory)
    m, manifest = record.metadata, record.manifest
    require(m['subject'] == subject and m['benchmark_type'] == family and m['run_seed'] == seed,
            'Evidence identity or seed mismatch')
    require(manifest['seed'] == seed and manifest['online_rate'] == 0 and manifest['injected_mistakes'] == 0
            and manifest['returned_mistakes'] == 0, 'Evidence must be entirely clean')
    for key in ['benchmark_identity', 'benchmark_path', 'run_id', 'grammar2fix_commit']:
        require(bool(m.get(key)), f'Missing metadata: {key}')
    require(record.T[record.context.f] == Label.FAIL, 'Initial seed is not labelled Fail')
    events = read_jsonl(directory / 'online_noise.jsonl')
    provenance = record.provenance
    require(provenance[0].stage == 'trusted_seed' and provenance[0].input == record.context.f,
            'Missing trusted seed provenance')
    require(len(events) == len(provenance) - 1 == manifest['learning_calls'], 'Query accounting mismatch')
    require(sum(not e['cache_hit'] for e in events) == manifest['new_learning_queries'], 'Cache accounting mismatch')
    seen = {record.context.f}
    branch_minima = {}
    for e, p in zip(events, provenance[1:]):
        x = tuple(e['input'])
        require(p.input == x and p.query_order == e['query_order'] and p.cache_hit == e['cache_hit'],
                'Query/provenance mismatch')
        require(e['true_label'] == e['recorded_label'] == record.T[x].value and not e['injected_now']
                and not e['returned_mistake'], 'Conflicting clean query labels')
        require(e['new_input'] == (x not in seen), 'Unique query accounting mismatch')
        seen.add(x)
        require(p.stage in {'delta_debugging', 'handling_special_cases', 'character_class_finding', 'grammar_extension'},
                f'Unknown learning provenance stage: {p.stage}')
        require(bool(p.branch_id) and bool(p.branch_fmin), 'Missing branch context')
        if p.branch_id in branch_minima:
            require(branch_minima[p.branch_id] == p.branch_fmin, 'Conflicting branch minima')
        branch_minima[p.branch_id] = p.branch_fmin
    require(branch_minima.get('initial') == record.context.fmin, 'Initial fmin differs from minimization provenance')
    require(sum(e['new_input'] for e in events) == manifest['eligible_unique_inputs'], 'Unique count mismatch')
    data = read_json(directory / 'complete_oracle.json')
    require(data['multiple_inputs'] == m['multiple_inputs'] and bool(data['parsers']), 'Invalid complete oracle context')
    require(all(p['fmin'] in branch_minima.values() for p in data['parsers']), 'Unrecorded complete oracle branch')
    return record, branch_minima


def verify_clean(directory, *, family, subject, seed, oracle, repeats=2):
    verify_upstream()
    directory = Path(directory)
    before = hashes(directory)
    record, branches = structural(directory, family, subject, seed)
    instrumentation = read_json(directory / 'instrumentation.json')
    require(instrumentation['original_sha256'] == digest(upstream_root() / instrumentation['source_file']),
            'Instrumentation does not match pinned driver')
    benchmark = oracle.spec.root if hasattr(oracle, 'spec') else oracle.benchmark
    require(Path(record.metadata['benchmark_path']).resolve() == benchmark.resolve(), 'Benchmark root mismatch')
    source_hashes = record.metadata['benchmark_identity']['sha256']
    require(bool(source_hashes) and all(digest(benchmark / name) == value for name, value in source_hashes.items()),
            'Exported benchmark hashes do not match source data')
    request = read_json(directory / 'request.json')
    require(request['seed'] == seed and request['online_rate'] == 0 and request['noise_seed'] is None,
            'Inconsistent clean learning request')
    if hasattr(oracle, 'spec'):
        identity = oracle.spec.identity()
        for key in ('build', 'execution', 'sha256'):
            require(identity[key] == record.metadata['benchmark_identity'][key],
                    f'C source/build/execution identity mismatch: {key}')
        require(request.get('c_kill_grace_seconds', 0.1) == oracle.spec.kill_grace_seconds,
                'C termination grace differs from learning request')
    for x, label in record.T.items():
        require(raw_label(oracle, x, family, repeats) == label, f'Independent trusted label mismatch: {x!r}')
    # Match pinned DeltaMinimize's missing-second-component padding exactly.
    minima = {}
    for branch, fmin in branches.items():
        x = tuple(fmin.split('_')) if record.context.multiple_inputs else (fmin,)
        if record.context.multiple_inputs and len(x) == 1:
            x += ('',)
        require(x in record.T and record.T[x] == Label.FAIL, f'Minimum lacks recorded failing query: {branch}')
        require(raw_label(oracle, x, family, repeats) == Label.FAIL, f'Minimum does not fail: {branch}')
        minima[branch] = list(x)
    codec = Serialization(len(record.context.f), record.metadata.get('allowed_characters'))
    complete = CompleteOracle(read_json(directory / 'complete_oracle.json'), codec)
    predictions = read_labels(directory / 'upstream_predictions.jsonl')
    require(bool(predictions), 'No live upstream predictions')
    for x, label in predictions.items():
        require(complete(x) == label, f'Complete oracle replay differs: {x!r}')
    require(hashes(directory) == before, 'Evidence changed during verification')
    verify_upstream()
    return dict(structural_validation=True, trusted_labels=len(record.T), execution_repeats=repeats,
                complete_oracle_predictions=len(predictions), branch_minima=minima,
                original_paper_parity='not_claimed', evidence_sha256=before)


def verify_repeat(first, second):
    for name in REPLAY:
        require((first / name).read_bytes() == (second / name).read_bytes(), f'Seeded learning replay differs: {name}')
