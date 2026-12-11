"""Opt-in experiment supervision; no changes to scientific unit computation."""
import fcntl
import math
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
from ..exceptions import ConfigurationError
from ..io import read_json
from ..stage4.common import atomic, digest, now

_DEADLINE_FD = 'STRING_ISONOISE_UNIT_DEADLINE_FD'
_SUPERVISOR_PID = 'STRING_ISONOISE_UNIT_SUPERVISOR_PID'


def worker_deadline():
    """Consume the finite deadline passed by the live audited-unit supervisor."""
    from ..oracle.trusted_oracle import UnitDeadline, _guard_parent
    try:
        fd = int(os.environ.pop(_DEADLINE_FD))
        supervisor_pid = int(os.environ.pop(_SUPERVISOR_PID))
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError('Untimed QuixBugs worker lacks supervisor deadline capability') from exc
    _guard_parent(supervisor_pid)  # Kill the unit worker if its supervisor exits unexpectedly.
    try:
        if os.getppid() != supervisor_pid or os.getsid(0) != os.getpid() or \
           not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ConfigurationError('Untimed QuixBugs worker is not in its audited supervisor session')
        os.set_blocking(fd, False)  # A fabricated empty pipe must not hang the worker.
        raw = os.read(fd, 64)
    except OSError as exc:
        raise ConfigurationError('Cannot read audited supervisor deadline') from exc
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
    try:
        return UnitDeadline(float(raw.decode('ascii')))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ConfigurationError('Invalid audited supervisor deadline') from exc


def worker_supervisor():
    """Require a live audited parent for workers with individually bounded oracles."""
    from ..oracle.trusted_oracle import _guard_parent
    try:
        supervisor_pid = int(os.environ.pop(_SUPERVISOR_PID))
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError('Audited worker lacks its supervisor identity') from exc
    _guard_parent(supervisor_pid)
    if os.getppid() != supervisor_pid or os.getsid(0) != os.getpid():
        raise ConfigurationError('Audited worker is not in its supervisor session')


def _terminate_group(worker):
    try:
        os.killpg(worker.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass  # The group may already have exited at the deadline.
    worker.wait()  # Reap the direct worker even if it exited before SIGKILL.


def artifacts(output):
    return {p.name: digest(p) for p in sorted(output.iterdir())
            if p.is_file() and p.name not in {'receipt.json', '.lock'}}


def verify(output, settings, timeout):
    from .runner import fingerprint
    receipt = read_json(output / 'receipt.json')
    if receipt['artifacts'] != artifacts(output) or receipt['settings_sha256'] != fingerprint(settings) or receipt['timeout_seconds'] != timeout:
        raise ConfigurationError('Audited unit artifacts/settings/timeout changed')
    result = read_json(output / 'result.json')
    if result['configuration_sha256'] != fingerprint(settings) or result['settings'] != settings:
        raise ConfigurationError('Audited unit result identity changed')
    if receipt.get('noise_manifest'):
        if digest(receipt['noise_manifest']) != receipt['noise_sha256']:
            raise ConfigurationError('Audited unit noise manifest changed')
    return result


def run(settings, timeout):
    from ..stage5.noise_policy import check_if_revised
    check_if_revised(settings)
    from .runner import fingerprint, source_identity
    no_individual_timeout = settings.get('oracle_execution_timeout_seconds', object()) is None
    if no_individual_timeout and (
        isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or
        not math.isfinite(timeout) or timeout <= 0 or timeout > 900 or
        ('whole_unit_timeout_seconds' in settings and settings['whole_unit_timeout_seconds'] != timeout)
    ):
        raise ConfigurationError('Untimed QuixBugs requires its finite, matching whole-unit timeout')
    output = Path(settings['unit_output']); output.mkdir(parents=True, exist_ok=True)
    with (output / '.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ConfigurationError('Another worker owns this unit') from exc
        if source_identity() != settings['source_sha256']:
            raise ConfigurationError('Implementation changed after experiment planning')
        if (output / 'receipt.json').exists():
            return verify(output, settings, timeout)
        if artifacts(output):
            raise ConfigurationError(f'Unreceipted interrupted unit preserved at {output}; explicit recovery required')
        atomic(output / 'settings.json', settings)
        started = now(); clock = time.monotonic()
        deadline = clock + timeout if no_individual_timeout else None
        env = dict(os.environ, PYTHONHASHSEED=str(settings['seed']), PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH'] = str(Path(__file__).resolve().parents[2]) + os.pathsep + env.get('PYTHONPATH', '')
        env.pop(_DEADLINE_FD, None)
        env[_SUPERVISOR_PID] = str(os.getpid())
        read_fd = write_fd = None
        if deadline is not None:
            read_fd, write_fd = os.pipe()
            os.write(write_fd, f'{deadline:.17g}'.encode('ascii'))
            env[_DEADLINE_FD] = str(read_fd)
        expired = False
        try:
            with (output / 'worker.log').open('w') as stream:
                worker = subprocess.Popen([sys.executable, '-m', 'string_isonoise.cli', '_unit', str(output / 'settings.json')], stdout=stream, stderr=subprocess.STDOUT, env=env, start_new_session=True,
                                          **({'pass_fds': (read_fd,)} if read_fd is not None else {}))
                try:
                    worker.wait(timeout=timeout if deadline is None else max(0, deadline-time.monotonic()))
                    expired = deadline is not None and time.monotonic() >= deadline
                    if deadline is not None:
                        # Also remove any child left in the unit group after a normal worker exit.
                        _terminate_group(worker)
                except subprocess.TimeoutExpired:
                    expired = True
                    _terminate_group(worker)
                except BaseException:
                    _terminate_group(worker)
                    raise  # Preserve partial files; never retry silently.
        finally:
            if read_fd is not None:
                os.close(read_fd)
                os.close(write_fd)
        result_path = output / 'result.json'
        if expired or worker.returncode or not result_path.exists():
            if result_path.exists():
                result_path.rename(output / 'partial-result.json')
            atomic(result_path, dict(outcome='timeout' if expired else 'worker_failure',
                settings=settings, configuration_sha256=fingerprint(settings), seed=settings['seed'],
                worker_exit_code=worker.returncode, runtime_seconds=time.monotonic()-clock))
        result = read_json(result_path)
        receipt = dict(started=started, completed=now(), elapsed_seconds=time.monotonic()-clock,
                       worker_exit_code=worker.returncode, timeout_seconds=timeout,
                       settings_sha256=fingerprint(settings), artifacts=artifacts(output))
        if result.get('noise_manifest'):
            receipt.update(noise_manifest=result['noise_manifest'], noise_sha256=digest(result['noise_manifest']))
        atomic(output / 'receipt.json', receipt)
        return verify(output, settings, timeout)
