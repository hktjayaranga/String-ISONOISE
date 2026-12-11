"""Process-local oracle injection into the unchanged Grammar2Fix instrumentation."""
import json
from pathlib import Path
import sys

from .bounded_quix import run_python
from .common import create_json


def main():
    from string_isonoise.grammar2fix import baseline_worker
    from string_isonoise.exceptions import UpstreamError
    settings = json.loads(Path(sys.argv[1]).read_text())

    class StrictOracle:
        def __init__(self, benchmark, subject, *, timeout_seconds):
            self.benchmark, self.subject, self.timeout = Path(benchmark), subject, timeout_seconds

        def run(self, role, value):
            directory = 'python_programs' if role == 'buggy' else 'correct_python_programs'
            result = run_python(self.benchmark / directory / (self.subject + '.py'), self.subject,
                                value, timeout=self.timeout)
            if result['status'] != 'RETURNED':
                create_json(Path(settings['output']) / 'strict_oracle_failure.json', result)
                raise UpstreamError('V7 unlabelled Python execution: ' + result['status'])
            return 'returned', result['value']

    # Only this disposable child sees the adapter; no legacy file is edited.
    baseline_worker.QuixBugsOracle = StrictOracle
    baseline_worker.run(settings)


if __name__ == '__main__':
    main()
