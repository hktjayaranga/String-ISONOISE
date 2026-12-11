"""Disposable resource-management control using the intact V10 unit worker."""
import sys
from .common import *
from .memory import reclaim_between_fits


def main(path):
    settings = read(path)
    if settings.get('scope') != 'DISPOSABLE_NONFINAL_SMOKE':
        raise ValueError('V11 reclamation policy is not authorized for final execution')
    output = Path(settings['output'])
    from tools.expanded_v10.worker import main as original
    with reclaim_between_fits(record=lambda r: append(output/'reclamation.jsonl', r)) as stats:
        try:
            original(path)
        finally:
            create(output/'reclamation_summary.json', dict(**stats, interval=100,
                scope='DISPOSABLE_NONFINAL', learner_substituted=False, N=30, D=22))


if __name__ == '__main__': main(sys.argv[1])
