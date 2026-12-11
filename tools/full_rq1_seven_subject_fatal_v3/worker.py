"""Outer evidence capture only; the pinned base worker and learner remain unchanged."""
import argparse
import sys
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load, new_json
from .admission import worker_gate
from .verification import capture_bindings
from tools.full_rq1_seven_subject_fatal_v1.fingerprint import capture_exception


def run(settings_path, overlay_path):
    settings = load(settings_path)
    worker_gate(settings_path, overlay_path)
    from tools.full_rq1_seven_subject_v1.replay_worker import run as native_run
    try:
        return native_run(settings_path)
    except BaseException as exc:
        try:
            capture = capture_exception(exc, settings, capture_bindings(settings_path, overlay_path))
            if capture is not None:
                new_json(Path(settings['output']) / 'native_failure_capture.json', capture)
        except BaseException as capture_error:
            # No matching capture means the independent checker must stop globally.
            # Keep the original exception and traceback; never turn it into success.
            sys.stderr.write('FINGERPRINT_CAPTURE_FAILED: ' + type(capture_error).__name__ + '\n')
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument('settings'); p.add_argument('--overlay', required=True)
    a = p.parse_args(); run(a.settings, a.overlay)


if __name__ == '__main__':
    main()
