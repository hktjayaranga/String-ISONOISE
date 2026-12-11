"""Last-mile finite scope/ownership guard; delegates the frozen scientific worker."""
import os
import sys
import time
import traceback
from contextlib import contextmanager
from pathlib import Path
from tools.final_grid_v2.common import read, sha, digest, require, identity, utc
from tools.final_grid_v2.evidence_store import create
from .authorization import authorize_unit
from tools.final_grid_resourcewait_v1.domain import disposable, scope
from tools.final_grid_v2.resources import own_cgroup

@contextmanager
def observe_c_calls(folder):
    # Observe returned transport outcomes without changing arguments, results or exceptions.
    from string_isonoise.oracle import c_trusted_oracle as module
    from tools.expanded_v9.common import append
    original = module.bounded_run
    def observed(command, **kwargs):
        started = time.monotonic()
        try:
            result = original(command, **kwargs)
        except BaseException:
            raise
        invalid_utf8 = False
        if kwargs.get('program'):
            try:
                result.stdout.decode('utf-8')
            except UnicodeDecodeError:
                invalid_utf8 = True
        if kwargs.get('program') and (result.returncode or invalid_utf8):
            binary = Path(command[0]).resolve()
            append(folder/'c_execution_events.jsonl', dict(kind='C_INVALID_UTF8' if invalid_utf8 and not result.returncode else 'C_PROGRAM_EXIT', utc=utc(),
                   binary=str(binary), binary_sha256=sha(binary), role=binary.name,
                   returncode=result.returncode, elapsed_seconds=time.monotonic()-started,
                   stderr_sha256=__import__('hashlib').sha256(result.stderr).hexdigest()))
        return result
    module.bounded_run = observed
    try:
        yield
    finally:
        module.bounded_run = original

def validate_owner(settings, request, owner_path):
    c = settings['campaign']
    uid = settings['unit_id']
    folder = Path(settings['output'])
    require(Path(request).resolve() == folder.resolve()/'request.json', 'Wrong request location')
    meta = read(owner_path)
    require(Path(owner_path).resolve() == Path(c['epoch_root']).resolve()/'units'/uid/'owner.json', 'Wrong owner namespace')
    require(meta['worker'] == identity() and meta['supervisor'] == identity(os.getppid()), 'Wrong worker ownership')
    require(meta['cgroup'] == (None if disposable(c) else str(own_cgroup())), 'Worker outside owned cgroup')
    ticket = read(Path(c['epoch_root'])/'units'/uid/'ticket.json')
    require(ticket['request_sha256'] == sha(request) and ticket['campaign_sha256'] == digest(c), 'Request/campaign changed after dispatch')
    require(read(folder/'claim.json')['settings_sha256'] == digest(settings), 'Legacy claim mismatch')
    claim = read(Path(c['consumed_root'])/(uid+'.json'))
    require(claim['epoch_root'] == c['epoch_root'] and claim['unit_id'] == uid, 'Consumed in another epoch')
    # One-time worker-entry receipt prevents duplicated handshakes.
    create(Path(c['epoch_root'])/'units'/uid/'worker_entered.json', dict(worker=identity(), request_sha256=sha(request)))

def main(request, owner):
    settings = read(request)
    require(settings.get('scope') == scope(settings['campaign']), 'Worker accepts governed requests only')
    authorize_unit(settings['campaign'], settings['unit_id'], settings)
    validate_owner(settings, request, owner)
    folder = Path(settings['output'])
    try:
        if disposable(settings['campaign']):
            from .fixture_worker import main as inert
            return inert(request)
        from tools.final_95.worker import main as scientific_worker
        with observe_c_calls(folder):
            return scientific_worker(request)
    except BaseException as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        import resource
        cause = dict(address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)), error_type=type(exc).__name__, error_module=type(exc).__module__, reason=str(exc),
                     record=getattr(exc, 'record', None), utc=utc(), label=None, metrics=None,
                     traceback=[dict(file=f.filename, function=f.name, line=f.lineno) for f in frames])
        create(folder/'guard_failure.json', cause)
        raise

if __name__ == '__main__':
    main(*sys.argv[1:])
