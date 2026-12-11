"""Deterministic archived GI cohort and separately reported stage union."""
import csv
import hashlib
import json
from pathlib import Path
from ..grammar2fix.candidate_inventory import read_from_source, extract_candidates
from ..oracle.c_trusted_oracle import resolve_c_subject, c_test_files, codeflaws_metadata
from ..oracle.trusted_oracle import CANDIDATES
from ..exceptions import ConfigurationError
from .common import atomic, digest, fingerprint

FAMILIES = {'quixbugs': 'QuixBugs', 'introclass': 'IntroClass', 'codeflaws': 'Codeflaws'}


def inspect_subject(row, roots):
    kind, sid = row['benchmark'], row['subject_id']
    root = Path(roots[kind])
    result = dict(root=str(root), files={}, status='DISCOVERED', reason=None)
    try:
        if kind == 'quixbugs':
            if sid not in CANDIDATES:
                raise ConfigurationError(f'Unsupported QuixBugs ID: {sid}')
            files = [root / folder / (sid + ext) for folder, ext in
                     [('python_programs', '.py'), ('correct_python_programs', '.py'), ('json_testcases', '.json')]]
            cases = [json.loads(line) for line in files[-1].read_text().splitlines() if line.strip()]
            arity = 1 if sid == 'is_valid_parenthesization' else 2
            if not cases or any(not isinstance(c, list) or len(c) != 2 or
                                len(c[0]) != arity or not all(isinstance(x, str) for x in c[0]) for c in cases):
                raise ConfigurationError('Malformed QuixBugs test cases or unsupported input representation')
            result['test_count'] = len(cases)
        else:
            spec = resolve_c_subject(FAMILIES[kind], root, sid, require_binaries=False)
            pairs = c_test_files(spec)
            files = [spec.buggy_source, spec.golden_source] + [p for pair in pairs for p in pair]
            result['test_count'] = len(pairs)
            if kind == 'codeflaws':
                metadata = codeflaws_metadata(root)
                files.append(metadata)
                matches = [line for line in metadata.read_text().splitlines() if line.split() and line.split()[0] == sid]
                if not matches:
                    raise ConfigurationError('Subject absent from Codeflaws defect metadata')
                result['metadata_rows'] = matches
        for p in files:
            if not p.resolve().is_relative_to(root.resolve()):
                raise ConfigurationError(f'File escapes benchmark root: {p}')
            result['files'][str(p.relative_to(root))] = digest(p)
    except FileNotFoundError as exc:
        result.update(status='MISSING_DATA', reason=str(exc))
    except (ConfigurationError, ValueError, UnicodeError, OSError) as exc:
        result.update(status='BLOCKED', reason=str(exc))
        # Resolvers distinguish malformed subjects from unavailable files in diagnostics.
        if not root.is_dir() or any(word in str(exc).lower() for word in ['missing', 'does not exist', 'not found']):
            result['status'] = 'MISSING_DATA'
    return result


def make_inventory(archive, roots):
    memberships, archives, counts = {}, {}, {}
    for stage in ['GI', 'BG', 'HSC', 'CCF', 'GE']:
        counts[stage] = {}
        for kind in FAMILIES:
            rel = f'results/{stage}/results_{kind}.csv'
            raw = read_from_source(Path(archive), rel)
            archives[rel] = hashlib.sha256(raw).hexdigest()
            entries = extract_candidates(raw, kind)
            counts[stage][kind] = len(entries)
            if kind == 'introclass':
                counts[stage].update({a: sum(e['assignment'] == a for e in entries) for a in ['checksum', 'syllables']})
            for entry in entries:
                key = (kind, entry['subject_id'])
                memberships.setdefault(key, []).append(rel)
    candidates, other = [], []
    for (kind, sid), sources in sorted(memberships.items()):
        row = dict(benchmark=kind, subject_id=sid, archive_records=sources)
        if any('/GI/' in s for s in sources):
            row.update(inspect_subject(row, roots))
            candidates.append(row)
        else:
            other.append(row)
    repair = read_from_source(Path(archive), 'results/codeflaws_repair/results_codeflaws.csv')
    report = dict(schema_version=1, population='archived_GI_unique_identities', archive=str(Path(archive).resolve()),
                  roots=roots, archive_sha256=archives, stage_counts=counts, candidates=candidates,
                  other_stage_only=other, union_count=len(memberships),
                  GE_codeflaws_equals_repair=(hashlib.sha256(repair).hexdigest() == archives['results/GE/results_codeflaws.csv']))
    report['inventory_sha256'] = fingerprint(report)
    return report


def validate_inventory(report):
    body = dict(report)
    expected = body.pop('inventory_sha256')
    if fingerprint(body) != expected or report['population'] != 'archived_GI_unique_identities':
        raise ValueError('Inventory fingerprint or population mismatch')
    keys = [(r['benchmark'], r['subject_id']) for r in report['candidates']]
    if keys != sorted(set(keys)):
        raise ValueError('Inventory must have unique sorted compound identities')


def write_inventory(report, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name in ['candidate-inventory.json', 'candidate-inventory.csv', 'inventory-summary.json']:
        if (output / name).exists():
            raise FileExistsError(output / name)
    atomic(output / 'candidate-inventory.json', report)
    with (output / 'candidate-inventory.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['benchmark', 'subject_id', 'status', 'reason', 'archive_records', 'source_file_count'])
        for r in report['candidates']:
            writer.writerow([r['benchmark'], r['subject_id'], r['status'], r['reason'], ';'.join(r['archive_records']), len(r['files'])])
    atomic(output / 'inventory-summary.json', {k: v for k, v in report.items() if k != 'candidates'})
