"""Remove only pinned pytest convenience links in this fresh private attempt.

Run after the child exits and the private cgroup is empty. Never follow a link,
remove a target, ignore an unexpected link, or operate on a historical attempt.
"""
from pathlib import Path
import os
import stat
from tools.full_rq1_campaign_v3.common import load, new_json, require, sha


def scan(root, uid):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir() and
            not root.is_symlink() and root.stat().st_uid == uid == os.getuid(), 'Unsafe pytest scratch root')
    files, dirs, links = {}, {}, []
    for parent, names, filenames in os.walk(root, followlinks=False):
        for name in names + filenames:
            path = Path(parent) / name
            info = path.lstat(); relative = str(path.relative_to(root))
            require(info.st_uid == uid, 'Foreign-owned pytest artifact')
            if stat.S_ISLNK(info.st_mode):
                links.append({'path': relative, 'target': os.readlink(path), 'uid': info.st_uid,
                              'inode': info.st_ino, 'device': info.st_dev, 'mode': info.st_mode})
            elif stat.S_ISREG(info.st_mode): files[relative] = sha(path)
            elif stat.S_ISDIR(info.st_mode): dirs[relative] = {'uid': info.st_uid, 'mode': stat.S_IMODE(info.st_mode)}
            else: require(False, 'Special pytest artifact is not permitted')
    return {'regular_files': files, 'directories': dirs, 'links': sorted(links, key=lambda v: v['path'])}


def validate_links(root, links, expected, uid):
    root = Path(root)
    require(type(expected) is dict and bool(expected), 'Frozen pytest link allowlist required')
    for entry in links:
        name = entry['path']
        require(name in expected and Path(name).name == name and name.endswith('current') and
                expected[name] == name[:-7] + '0' and entry['uid'] == uid and
                stat.S_ISLNK(entry['mode']), 'Unexpected pytest symlink; do not remove it')
        target = root / expected[name]
        require(entry['target'] == str(target) and target.parent == root and
                target.is_dir() and not target.is_symlink() and target.stat().st_uid == uid,
                'Pytest symlink target is not the exact local numbered fixture')


def remove_current_links(root, expected, uid):
    root = Path(root)
    before = scan(root, uid)
    validate_links(root, before['links'], expected, uid)  # Validate every link before touching any.
    record = {'schema': 'pytest-current-link-cleanup-v1', 'root': str(root), 'uid': uid,
              'expected': expected, 'before': before, 'target_files_deleted': False}
    new_json(root.parent / 'pytest_artifacts_before.json', record)
    removed = []
    for entry in before['links']:
        path = root / entry['path']; current = path.lstat()
        require(stat.S_ISLNK(current.st_mode) and current.st_ino == entry['inode'] and
                current.st_dev == entry['device'] and current.st_uid == uid and
                os.readlink(path) == entry['target'], 'Pytest link changed after capture')
        path.unlink()  # Only the link inode, never the target or a directory tree.
        removed.append(entry['path'])
    after = scan(root, uid)
    require(not after['links'] and after['regular_files'] == before['regular_files'] and
            after['directories'] == before['directories'], 'Pytest artifacts changed or links remain')
    new_json(root.parent / 'pytest_artifacts_after.json',
             {'root': str(root), 'uid': uid, 'removed_links': removed, 'after': after,
              'target_files_deleted': False, 'before_record_sha256': sha(root.parent / 'pytest_artifacts_before.json')})


def verify_current_link_cleanup(root, expected, uid):
    """Read-only reconciliation: strict final no-link scan and unchanged full file map."""
    root = Path(root)
    before = load(root.parent / 'pytest_artifacts_before.json')
    after = load(root.parent / 'pytest_artifacts_after.json')
    require(before['schema'] == 'pytest-current-link-cleanup-v1' and
            before['root'] == after['root'] == str(root) and before['uid'] == after['uid'] == uid and
            before['expected'] == expected and before['target_files_deleted'] is False and
            after['target_files_deleted'] is False and
            after['before_record_sha256'] == sha(root.parent / 'pytest_artifacts_before.json'),
            'Pytest cleanup provenance mismatch')
    validate_links(root, before['before']['links'], expected, uid)
    current = scan(root, uid)
    require(not current['links'] and current == after['after'] and
            current['regular_files'] == before['before']['regular_files'] and
            current['directories'] == before['before']['directories'] and
            after['removed_links'] == [v['path'] for v in before['before']['links']],
            'Final pytest tree or removal ledger changed')
    return {'status': 'PYTEST_CURRENT_LINKS_RECONCILED', 'links_removed': len(after['removed_links']),
            'raw_regular_files_preserved': len(current['regular_files']), 'final_symlinks': 0}
