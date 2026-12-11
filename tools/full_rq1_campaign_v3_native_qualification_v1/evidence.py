"""Immutable reporting, scheduling reconciliation and audit-only counts.

No scheduler launches a process; existing V3 scientific runner is unchanged.
"""
from pathlib import Path
from .core import (ARMS, checked_ref, digest, exact_keys, inventory, load,
                   new_json, require, unlinked)


def seal_report(output, manifest_ref, result):
    checked_ref(manifest_ref)
    output = unlinked(output)
    require(output.parent.is_dir(), 'Evidence parent must already exist')
    output.mkdir(exist_ok=False)
    new_json(output/'manifest_binding.json', manifest_ref)
    new_json(output/'result.json', result)
    new_json(output/'file_inventory.json', inventory(output))
    return {'path': str(output), 'inventory_sha256': digest(inventory(output))}


def verify_report(output, manifest_ref):
    output = unlinked(output)
    checked_ref(manifest_ref)
    require(load(output/'manifest_binding.json') == manifest_ref, 'Report manifest changed')
    expected = load(output/'file_inventory.json')
    require(expected == inventory(output), 'Evidence missing/changed/added')
    result = load(output/'result.json')
    return {'status': 'IMMUTABLE_REPORT_RECONCILED', 'result': result,
            'execution_success_inferred': False}


def verify_manifest(manifest):
    exact_keys(manifest, ('schema', 'roster', 'files', 'implementation', 'output_root',
                         'mode', 'maximum_candidates', 'resource_policy'), 'Manifest fields changed')
    require(manifest['schema'] == 'native-static-qualification-manifest-v1' and
            manifest['mode'] == 'READ_ONLY_STATIC' and
            type(manifest['maximum_candidates']) is int and 0 < manifest['maximum_candidates'] <= 348,
            'Only bounded static mode supported')
    checked_ref(manifest['roster'])
    roster = load(manifest['roster']['path'])
    require(manifest['roster']['sha256'] ==
            '588ed9ff7f6351c412baa167a822e96bac65ea4dd4771652fc9c80e35899fec0' and
            roster['candidate_count'] == len(roster['candidate_rows']) == 348 and
            manifest['maximum_candidates'] == 348,
            'Exact approved static candidate frame required')
    require(type(manifest['files']) is list and type(manifest['implementation']) is list and
            bool(manifest['files']) and bool(manifest['implementation']), 'Pinned dependency inventory required')
    for ref in manifest['files'] + manifest['implementation']:
        checked_ref(ref)
    package = Path(__file__).resolve().parent
    from .core import sha
    expected = {str(p): sha(p) for p in package.glob('*.py')}
    actual = {r['path']: r['sha256'] for r in manifest['implementation']}
    require(len(actual) == len(manifest['implementation']) and actual == expected,
            'Complete current additive implementation binding required')
    checked_ref(manifest['resource_policy'])
    unlinked(manifest['output_root'])
    return {'status': 'STATIC_MANIFEST_BINDINGS_RECONCILED', 'execution_authorized': False,
            'host_isolation_verified': False}


def query_accounting(events):
    require(type(events) is list, 'Query events required')
    cache, counts = {}, {'logical_queries': len(events), 'cached_queries': 0,
                         'new_trusted_labels': 0, 'new_noise_flips': 0, 'unlabelled': 0}
    for e in events:
        exact_keys(e, ('input_sha256', 'outcome', 'cached', 'truth', 'answer', 'noise_flipped', 'protected'),
                   'Query accounting fields changed')
        from .core import check_hash
        check_hash(e['input_sha256'])
        require(all(type(e[k]) is bool for k in ('cached', 'noise_flipped', 'protected')), 'Invalid flags')
        key = e['input_sha256']
        if e['outcome'] != 'DEFINED':
            from .contracts import UNLABELLED
            require(e['outcome'] in UNLABELLED and e['truth'] is None and e['answer'] is None and
                    not e['noise_flipped'] and not e['cached'], 'Invalid outcome cannot acquire label/cache/noise')
            counts['unlabelled'] += 1
            continue
        require(e['truth'] in {'PASS', 'FAIL'} and e['answer'] in {'PASS', 'FAIL'}, 'Semantic label absent')
        if e['cached']:
            require(key in cache and cache[key] == (e['truth'], e['answer'], e['protected']) and
                    not e['noise_flipped'], 'Repeated label changed or injected noise twice')
            counts['cached_queries'] += 1
        else:
            require(key not in cache and e['noise_flipped'] == (e['truth'] != e['answer']) and
                    (not e['protected'] or not e['noise_flipped']), 'First-unique/protected-noise rule violated')
            cache[key] = (e['truth'], e['answer'], e['protected'])
            counts['new_trusted_labels'] += 1
            counts['new_noise_flips'] += int(e['noise_flipped'])
    return counts


def remaining_after_checkpoint(job_ids, checkpoint, resume_review=None):
    require(len(job_ids) == len(set(job_ids)), 'Duplicate scheduled ID')
    require(set(checkpoint) <= set(job_ids) and all(v in {'VERIFIED', 'FAILED', 'INCOMPLETE'}
            for v in checkpoint.values()), 'Unknown/nonterminal checkpoint entry')
    remaining = [j for j in job_ids if j not in checkpoint]
    if checkpoint:
        from .core import require_personal_review
        require_personal_review(resume_review, 'APPROVED_CHECKPOINT_RESUME_ONLY', digest(checkpoint))
        require(resume_review.get('remaining_job_ids') == remaining, 'Resume changes permitted pending IDs')
    return remaining  # FAILED and INCOMPLETE are terminal; never automatically retried.


def pilot_coverage(records, families):
    require(bool(families) and len(families) == len(set(families)), 'Represented family set required')
    require(len({(r['family'], r['arm']) for r in records}) == len(records), 'Duplicate pilot family/arm')
    good = {(r['family'], r['arm']) for r in records if r['status'] == 'VERIFIED'}
    needed = {(f, a) for f in families for a in ARMS}
    complete = good == needed and len(records) == len(needed) and all(r['status'] == 'VERIFIED' for r in records)
    return {'coverage_complete': complete, 'status': 'REVIEW_REQUIRED' if complete else 'NO_GO',
            'pilot_go_authorized': False}
