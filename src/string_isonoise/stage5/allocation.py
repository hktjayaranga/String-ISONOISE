"""Performance-blind allocation proposals. Never grant researcher approval."""
from collections import Counter, defaultdict
from pathlib import Path

from ..io import read_json
from ..stage4.common import atomic, digest, fingerprint, now
from .handoff import subject_key, require


def historical_exposure(results_root):
    """Conservatively flag saved pre-Stage-4 learning contexts; never read scores."""
    found = defaultdict(list)
    for path in sorted(Path(results_root).rglob('context.json')):
        relative = path.relative_to(results_root)
        if relative.parts[0] in {'stage4', 'stage5'}:
            continue
        value = read_json(path)
        if 'subject' not in value:
            continue
        row = dict(benchmark=value.get('benchmark_type', 'QuixBugs').lower(), subject_id=value['subject'])
        key = subject_key(row)
        found[key].append(dict(path=str(path.resolve()), sha256=digest(path),
                               reason='pre_stage4_development_context; conservative exposure'))
    return dict(sorted(found.items()))


def related_groups(entries):
    """Connected components of documented repository/problem IDs and identical buggy source.

    IntroClass groups a student's repository across revisions AND assignments.
    Codeflaws groups contest/problem identifiers, not defect submission numbers.
    Exact duplicate buggy source joins components; reference reuse alone does not.
    """
    indexed = {subject_key(e): e for e in entries}
    require(len(indexed) == len(entries), 'Duplicate allocation candidate')
    parent = {key: key for key in indexed}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    tags = defaultdict(list)
    for key, e in indexed.items():
        family, sid = e['benchmark'], e['subject_id']
        if family == 'introclass':
            tags['introclass_repository:' + sid.split('/')[1]].append(key)
        elif family == 'codeflaws':
            tags['codeflaws_problem:' + sid.split('-bug-')[0]].append(key)
        if e['build']:
            tags[family + '_identical_buggy_source:' + digest(e['build']['buggy_source'])].append(key)
    for keys in tags.values():
        for key in keys[1:]:
            a, b = sorted((root(keys[0]), root(key)))
            parent[b] = a
    components = defaultdict(list)
    for key in sorted(indexed):
        components[root(key)].append(key)
    return [dict(group_id=fingerprint(keys), subjects=keys,
                 relationships=sorted(tag for tag, members in tags.items() if len(members) > 1 and set(members) <= set(keys)))
            for _, keys in sorted(components.items())]


def proposal(entries, exposure, handoff_sha256, *, additional_groups=None, seed=None):
    """Historical groups only by default; optional explicit counts/seed are proposals.

    No evidence-label counts, validation results or detection scores are arguments.
    The deterministic rank is SHA256([seed, group_id]); no global RNG state.
    """
    groups = related_groups(entries)
    indexed = {subject_key(e): e for e in entries}
    exposed = set(exposure) & set(indexed)
    historical_groups = {g['group_id'] for g in groups if set(g['subjects']) & exposed}
    selected = set(historical_groups)
    if additional_groups:
        require(type(seed) is int and 0 <= seed < 2**32, 'Explicit uint32 allocation seed required')
        require(set(additional_groups) <= {'introclass', 'codeflaws'}, 'Unknown allocation family')
        for family, count in additional_groups.items():
            pool = [g for g in groups if g['group_id'] not in selected
                    and indexed[g['subjects'][0]]['benchmark'] == family]
            require(type(count) is int and 0 <= count < len(pool), 'Keep at least one reserved group per family')
            selected.update(g['group_id'] for g in sorted(pool, key=lambda g: fingerprint([seed, g['group_id']]))[:count])
    assignments = []
    for g in groups:
        for key in g['subjects']:
            e = indexed[key]
            assignments.append(dict(subject_key=key, benchmark=e['benchmark'], subject_id=e['subject_id'],
                group_id=g['group_id'], allocation='development' if g['group_id'] in selected else 'reserved_final',
                historical_exposure=key in exposed,
                reason='historical_exposure' if key in exposed else 'related_to_historical_development'
                if g['group_id'] in historical_groups else 'additional_development_group'
                if g['group_id'] in selected else 'reserved_without_performance_inspection'))
    return dict(schema_version=1, status='PROPOSED_REQUIRES_RESEARCHER_APPROVAL', approval=None,
                handoff_sha256=handoff_sha256, seed=seed, additional_groups=additional_groups or {},
                procedure='repository/problem/exact-source connected groups; historical groups in development; SHA256 rank for extras',
                groups=groups, historical_exposure=exposure, subjects=sorted(assignments, key=lambda r:r['subject_key']),
                counts=dict(Counter(r['allocation'] for r in assignments)),
                group_count=len(groups), historical_groups=len(historical_groups),
                by_benchmark={f:dict(Counter(r['allocation'] for r in assignments if r['benchmark']==f))
                              for f in sorted({r['benchmark'] for r in assignments})})


def freeze_allocation(proposal_path, handoff_path, output, approval):
    """Persist an explicitly authorized proposal without reallocating subjects."""
    from .handoff import read_handoff
    proposal_path, handoff_path, output = map(Path, (proposal_path, handoff_path, output))
    require(not output.exists(), 'Allocation output already exists; never overwrite a freeze')
    proposed = read_json(proposal_path)
    expected = proposal(read_handoff(handoff_path), proposed['historical_exposure'], digest(handoff_path),
                        additional_groups=proposed['additional_groups'], seed=proposed['seed'])
    require(proposed == expected, 'Proposal no longer matches its handoff, history or grouping rule')
    require(approval.get('approved_by') == 'researcher' and bool(approval.get('statement')),
            'Explicit researcher approval record required')
    frozen = dict(schema_version=1, status='FROZEN_APPROVED_ALLOCATION', proposal=proposed,
                  proposal_sha256=digest(proposal_path), proposal_path=str(proposal_path.resolve()),
                  handoff=str(handoff_path.resolve()), approval=approval, frozen_at=now(),
                  allocator_sha256=digest(__file__))
    output.mkdir(parents=True, exist_ok=False)
    atomic(output / 'subject-allocation.json', frozen)
    atomic(output / 'receipt.json', {'allocation_sha256': digest(output / 'subject-allocation.json')})
    return frozen


def load_allocation(path, handoff_path):
    """Verify the freeze and related-group/historical exclusions without reading scores."""
    from .handoff import read_handoff
    path = Path(path)
    frozen = read_json(path)
    require(read_json(path.parent / 'receipt.json')['allocation_sha256'] == digest(path), 'Allocation hash mismatch')
    require(frozen['status'] == 'FROZEN_APPROVED_ALLOCATION'
            and frozen['approval'].get('approved_by') == 'researcher'
            and bool(frozen['approval'].get('statement')), 'Unapproved allocation')
    proposed = frozen['proposal']
    require(digest(handoff_path) == proposed['handoff_sha256'], 'Allocation handoff changed')
    require(digest(frozen['proposal_path']) == frozen['proposal_sha256'], 'Approved proposal changed')
    require(proposal(read_handoff(handoff_path), proposed['historical_exposure'], digest(handoff_path),
                     additional_groups=proposed['additional_groups'], seed=proposed['seed']) == proposed,
            'Allocation violates approved grouping or history')
    return frozen
