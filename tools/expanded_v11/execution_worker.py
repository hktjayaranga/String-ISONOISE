"""Governance-gated V11 final adapter; no authorization is manufactured here."""
import sys
from contextlib import nullcontext
from .common import *


def main(path):
    settings=read(path);worker_limits(int(settings['unit_timeout'])+30)
    if settings['scope']=='DISPOSABLE_NONFINAL_SMOKE':
        from .resource_policy import mode
        selected=mode(settings.get('resource_mode','EXACT_DOCUMENT_COUNT_REPLAY_GC'))
        if selected=='GC_ONLY':from .worker import main as disposable
        else:from .worker_counted import main as disposable
        return disposable(path)
    if settings['scope']!='APPROVED_FINAL':raise ValueError('Unsupported V11 execution scope')
    from .campaign_authorization import authorize
    subject=settings['subject']
    authorize(settings['campaign'],(subject['benchmark_family'],subject['subject_identifier']))
    from tools.expanded_v9.controller import verify_final_settings
    verify_final_settings(settings)
    import tools.expanded_v10.controller as previous
    from tools.expanded_v10.worker import main as original
    from .count_cache import replay_document_counts
    from .resource_policy import mode
    from .memory import reclaim_between_fits
    from .fit_metadata import observe_fit_matrices
    output=Path(settings['output']);old=previous.authorize
    selected=mode(read(settings['campaign']['runtime_policy'])['memory_management']['mode'])
    if settings.get('resource_mode',selected)!=selected:raise ValueError('Unapproved per-unit resource override')
    previous.authorize=authorize
    try:
        with (replay_document_counts() if selected=='EXACT_DOCUMENT_COUNT_REPLAY_GC' else nullcontext({'mode':'GC_ONLY','cache_enabled':False})) as counts, reclaim_between_fits(record=lambda r:append(output/'reclamation.jsonl',r)) as gc_stats, observe_fit_matrices(lambda r:append(output/'fit_matrix_metadata.jsonl',r)):
            try:original(path)
            finally:
                create(output/'count_replay_summary.json',counts)
                create(output/'reclamation_summary.json',gc_stats)
    finally:previous.authorize=old


if __name__=='__main__':main(sys.argv[1])
