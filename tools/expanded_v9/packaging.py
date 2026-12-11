"""Extend disposable output containment to V9; reuse the unchanged V7 algorithms."""
from contextlib import contextmanager
from pathlib import Path
from .common import OUT


def destination(path):
    path=Path(path).resolve()
    if not path.is_relative_to(OUT) and not path.is_relative_to(Path('/tmp')):
        raise ValueError('V9 disposable evidence must be contained in V9 or /tmp')
    return path


@contextmanager
def namespace():
    # These are path-containment hooks in this isolated process, not scientific learners/oracles.
    from tools.expanded_v7 import packaging,clean_export
    old_a,old_b=packaging.disposable_destination,clean_export.disposable_destination
    packaging.disposable_destination=clean_export.disposable_destination=destination
    try:yield
    finally:packaging.disposable_destination,clean_export.disposable_destination=old_a,old_b


def prepare(subject,split,output):
    from tools.expanded_v7.packaging import prepare_subject
    with namespace():return prepare_subject(subject,split,output)


def generate(receipt,output):
    from tools.expanded_v7.packaging import validate_generated_evidence
    if receipt['benchmark_family']=='QuixBugs':
        from tools.expanded_v7.clean_export import export_python
        with namespace():return export_python(receipt,output,seed=17,whole_timeout=60,oracle_timeout=2)
    from string_isonoise.grammar2fix.baseline import export_evidence
    from .common import family_type
    build=Path(output).parent/'build'
    export_evidence(subject=receipt['subject_identifier'],benchmark=Path(receipt['mirror_root']),
        benchmark_type=family_type(receipt),output=destination(output),seed=17,run_id='v9-disposable-clean',
        timeout=60,f=tuple(receipt['protected_seed']),oracle_timeout=2,c_build_root=build,c_kill_grace_seconds=2)
    return validate_generated_evidence(output,receipt)
