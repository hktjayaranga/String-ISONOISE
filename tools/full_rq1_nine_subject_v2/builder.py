"""Static-only release assembly; refuses absent proofs, approvals or consumed IDs."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, digest, require, load, bound
from tools.full_rq1_campaign_v3.manifest import schedule
from .qualification import original_scope, compile_subset, extension
from .admission import SCHEMA, MODE, replay_files, verify_replay_manifest


def create(bindings, cohort_review, output_root):
    old, roster = original_scope(); compile_subset(bindings)
    subjects = [s for sid, s in roster.items() if sid in bindings]
    root = Path(output_root)
    require(not root.exists() and not root.is_symlink(), 'Create-only output already consumed')
    deps = dict(old['dependencies'], **extension(), **replay_files())
    unit = 'string-isonoise-nine-qualified-v2.service'; cg = '/system.slice/' + unit; base = '/sys/fs/cgroup' + cg
    host = {'service_unit': unit, 'control_group': cg, 'service_cgroup': base,
            'controller_cgroup': base + '/controller', 'fixture_cgroup': base + '/fixture', 'service_uid': 1000,
            'leaf_cgroups': {k: base + '/fixture/' + k for k in ('worker', 'call', 'evaluation')}}
    m = {'schema': SCHEMA, 'status': 'RELEASED_QUALIFIED_SUBSET_PENDING_PHASE_APPROVAL',
         'original_scope_sha256': digest(list(roster.values())), 'subjects': subjects,
         'qualification_bindings': bindings, 'plan': schedule(subjects),
         'planned_learning_runs': len(subjects) * 120, 'planned_comparisons': len(subjects) * 90,
         'implementation_sha256': old['implementation_sha256'], 'extension_sha256': extension(),
         'oracle_replay_files': replay_files(), 'resource_policy': old['resource_policy'],
         'cohort_review': cohort_review,
         'required_cohort_confirmation': f"I approve only the exact native-qualified original-subject subset bound to {digest([subjects, bindings])}, preserving source contracts, datasets, seeds, consumed outcomes and the sixteen-run pilot GO gate; no learning or historical reuse is authorized.",
         'dependencies': deps, 'python_path': old['python_path'], 'upstream_root': old['upstream_root'],
         'output_root': str(root), 'host_readiness_root': str(root.parent / (root.name + '-readiness')),
         'host_binding': host, 'concurrency': 1, 'no_automatic_retry': True,
         'worker_contracts': {}}
    for s in subjects:
        sid = s['canonical_identity']
        m['worker_contracts'][sid] = dict(old['worker_contracts'][sid], dependencies=deps, host_binding=host,
            qualification_sha256=digest(bindings[sid]), oracle_replay_mode=MODE, replay_extension=extension())
    verify_replay_manifest(m)
    return m
