"""One Python call in an isolated session; JSON transport, no semantic error labels."""
import importlib.util
import json
import os
import resource
from pathlib import Path
import sys


def main():
    request, result = map(Path, sys.argv[1:])
    data = json.loads(request.read_text())
    # Parent-death protection uses the existing Linux guard without changing it.
    from string_isonoise.oracle.trusted_oracle import _guard_parent
    _guard_parent(data['parent_pid'])
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        spec = importlib.util.spec_from_file_location('_expanded_v7_subject', data['path'])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        value = getattr(module, data['subject'])(*data['input'])
        record = {'status': 'RETURNED', 'value': value}
        encoded = json.dumps(record, allow_nan=False)
    except BaseException as exc:
        encoded = json.dumps({'status': 'EXCEPTION', 'exception_type': type(exc).__name__,
                              'message': str(exc)[:2000]})
    result.write_text(encoded)


if __name__ == '__main__':
    main()
