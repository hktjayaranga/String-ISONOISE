"""Create-only, supervised non-final Python clean-evidence generation."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

from .bounded_quix import ROOT
from .common import create_json, finite_positive, sha, disposable_destination


def export_python(receipt, destination, *, seed, whole_timeout, oracle_timeout, production=None):
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root, verify_upstream
    from .packaging import verify_mirror, validate_generated_evidence
    verify_mirror(receipt)
    scope = 'DISPOSABLE_NONFINAL'
    if production is not None:
        from .approval import require_approval
        from .common import read
        require_approval(read(production['approval_path']), cohort_path=production['cohort_path'],
                         split_path=production['split_path'], protocol_path=production['protocol_path'])
        scope = 'PROVISIONAL_PRODUCTION_CLEAN_NOT_FROZEN'
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('Explicit uint32 seed required')
    whole_timeout, oracle_timeout = map(finite_positive, (whole_timeout, oracle_timeout))
    destination = disposable_destination(destination)
    destination.mkdir(parents=True, exist_ok=False)
    upstream = upstream_root()
    verify_upstream(upstream)
    with tempfile.TemporaryDirectory(prefix='v7-clean-work-') as tmp:
        working = Path(tmp) / 'grammar2fix'
        shutil.copytree(upstream, working, ignore=shutil.ignore_patterns('.git', '__pycache__', 'results'))
        settings = dict(subject=receipt['subject_identifier'], benchmark_type='QuixBugs',
            benchmark=receipt['mirror_root'], output=str(destination), seed=seed,
            run_id=('v7-disposable-python-clean' if production is None else 'v7-production-candidate-' + receipt['subject_identifier']),
            timeout=whole_timeout, oracle_timeout=oracle_timeout,
            f=receipt['protected_seed'], online_rate=0.0, noise_seed=None, allowed_characters=None,
            working_copy=str(working))
        settings_path = Path(tmp) / 'settings.json'
        create_json(settings_path, settings)
        create_json(destination / 'v7_generation_request.json', {
            **{k: v for k, v in settings.items() if k != 'working_copy'},
            'scope': scope,
            'adapter_sha256': sha(Path(__file__).with_name('clean_worker.py'))})
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED=str(seed))
        env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
        with (destination / 'generation.log').open('wb') as log:
            child = subprocess.Popen([sys.executable, '-m', 'tools.expanded_v7.clean_worker', str(settings_path)],
                                     stdout=log, stderr=log, env=env, start_new_session=True)
            try:
                child.wait(timeout=whole_timeout)
                status = 'COMPLETED' if child.returncode == 0 else 'WORKER_FAILED'
            except subprocess.TimeoutExpired:
                status = 'TIMEOUT'
            finally:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
        create_json(destination / 'generation_receipt.json', {
            'status': status, 'scope': scope, 'returncode': child.returncode,
            'whole_timeout': whole_timeout, 'oracle_timeout': oracle_timeout,
            'source_files': receipt['files'], 'seed': seed})
        if status != 'COMPLETED':
            return {'status': status, 'evidence': None}
    return validate_generated_evidence(destination, receipt)
