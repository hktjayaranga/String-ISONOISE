"""Exact pytest invocation, only as the contained child of the authorized bridge."""
import os
import sys
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load, require, new_json, sha
from .gate import authorize


def main():
    m, _, policy = authorize('SYNTHETIC', post_execution=True)
    root = Path(m['output_root'])
    snap = load(root / 'host_readiness.json')['snapshot']
    require(Path('/proc/self/cgroup').read_text().strip() ==
            '0::' + m['host_binding']['control_group'] + '/fixture/worker' and
            os.getppid() == snap['controller_pid'] and os.getuid() == m['host_binding']['service_uid'],
            'Not the authorized contained synthetic child')
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    os.environ['PYTEST_ADDOPTS'] = ''
    # The reused strict subprocess adapter intentionally starts with a minimal environment.
    # Restore bounded numerical-library threads before pytest/test module imports.
    os.environ.update(policy['thread_environment'])
    import pytest
    new_json(root / 'versions.json', {'python': sys.version, 'python_executable_resolved': str(Path(sys.executable).resolve()),
                                     'pytest': pytest.__version__, 'test_file_sha256': sha(m['test_file']),
                                     'thread_environment': {k: os.environ[k] for k in policy['thread_environment']}})
    return pytest.main(m['pytest_arguments'])


if __name__ == '__main__': raise SystemExit(main())
