"""Reuse pinned full Grammar2Fix instrumentation with strict audited oracle calls."""
import json
from pathlib import Path
import sys


def main():
    from string_isonoise.grammar2fix import baseline_worker
    from string_isonoise.grammar2fix.query_recorder import QueryRecorder
    from tools.expanded_v7.bounded_quix import StrictQuixOracle
    settings = json.loads(Path(sys.argv[1]).read_text())
    output = Path(settings['output'])
    forbidden = {tuple(x) for x in settings['held_out_inputs']}
    state = {'recorder': None, 'calls': 0}

    def log(row):
        with (output/'actual_oracle_calls.jsonl').open('a') as stream:
            stream.write(json.dumps(row, allow_nan=False)+'\n')

    class AuditedRecorder(QueryRecorder):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            state['recorder'] = self

    class AuditedOracle:
        def __init__(self, benchmark, subject, *, timeout_seconds):
            self.subject = subject
            self.backend = StrictQuixOracle(benchmark, subject, timeout_seconds=timeout_seconds)

        def run(self, role, value):
            value = tuple(value)
            if value in forbidden:
                (output/'blocked_validation_query.json').write_text(json.dumps({'input': value,
                    'status': 'BLOCKED_VALIDATION_COLLISION', 'label': None}))
                raise RuntimeError('Frozen held-out input requested by learning; no label supplied')
            recorder = state['recorder']
            phase = 'learning' if recorder and recorder.active else ('pre_scan' if recorder is None or recorder.f is None else 'evaluation')
            call_id = state['calls']
            state['calls'] += 1
            base = dict(call_id=call_id, role=role, input=list(value), phase=phase,
                        learning_stage=recorder.stage if recorder and recorder.active else None)
            log(dict(base, event='STARTED'))
            try:
                result = self.backend.run(role, value)
            except BaseException as exc:
                row = self.backend.records[-1] if self.backend.records else {}
                log(dict(base, event='UNLABELLED_EXECUTION', outcome=row.get('status', type(exc).__name__)))
                raise
            log(dict(base, event='RETURNED', value=result[1]))
            return result

    # Process-local hooks only; no source file or learning algorithm is changed.
    baseline_worker.QueryRecorder = AuditedRecorder
    baseline_worker.QuixBugsOracle = AuditedOracle
    baseline_worker.run(settings)


if __name__ == '__main__':
    main()
