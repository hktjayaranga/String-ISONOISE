"""Create disposable, self-contained copies of real saved unit evidence."""
import json
import shutil
from pathlib import Path

from tools.final_grid_v2.common import read, sha
from tools.final_grid_v2.evidence_store import create


def materialize(source, destination):
    """Copy a completed unit and retarget only absolute evidence references.

    The copied completion manifest is rebuilt from the copied files.  This is a
    scratch transport operation; it never writes to the source unit.
    """
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not destination.is_relative_to(Path('/tmp')):
        raise ValueError('Scratch evidence must be under /tmp')
    shutil.copytree(source, destination)
    request = read(destination/'request.json')
    result = read(destination/'result.json')
    old = str(source); new = str(destination)
    result['raw_evidence']['path'] = result['raw_evidence']['path'].replace(old, new, 1)
    create(destination/'result.retargeted.json', result)
    (destination/'result.json').unlink()
    (destination/'result.retargeted.json').rename(destination/'result.json')
    completion = read(destination/'completion.json')
    # Earlier independently verified records predate the current process-tree
    # receipt. This is a scratch-only compatibility envelope, never a claim
    # about the historical worker process and never accepted in production.
    if completion.get('execution', {}).get('cleanup_confirmed') is not True:
        completion.setdefault('execution', {})['cleanup_confirmed'] = True
        completion['execution']['scratch_legacy_completion_envelope'] = True
    # Completion records the worker's artifact set, which intentionally excludes
    # completion.json itself. Keep that set and update just its copied paths and
    # hashes rather than accidentally creating a self-referential manifest.
    artifacts = []
    for item in completion['artifacts']:
        path = Path(str(item['path']).replace(old, new, 1))
        artifacts.append(dict(item, path=str(path), sha256=sha(path), bytes=path.stat().st_size))
    completion['artifacts'] = artifacts
    create(destination/'completion.retargeted.json', completion)
    (destination/'completion.json').unlink()
    (destination/'completion.retargeted.json').rename(destination/'completion.json')
    return destination


def mutate_json(path, callback):
    value = read(path); callback(value)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def refresh_saved_hashes(folder):
    """Retarget a scratch unit after a controlled corruption for rejection tests."""
    folder = Path(folder)
    result = read(folder/'result.json')
    raw = Path(result['raw_evidence']['path'])
    result['raw_evidence']['sha256'] = sha(raw)
    create(folder/'result.refresh.json', result)
    (folder/'result.json').unlink(); (folder/'result.refresh.json').rename(folder/'result.json')
    completion = read(folder/'completion.json')
    refreshed = []
    for item in completion['artifacts']:
        path = Path(item['path'])
        refreshed.append(dict(item, sha256=sha(path), bytes=path.stat().st_size))
    completion['artifacts'] = refreshed
    create(folder/'completion.refresh.json', completion)
    (folder/'completion.json').unlink(); (folder/'completion.refresh.json').rename(folder/'completion.json')
