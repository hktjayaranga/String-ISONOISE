"""Disposable exact-count replay plus GC; final policy activation is absent."""
import sys
from .common import *
from .count_cache import replay_document_counts


def main(path):
    settings=read(path)
    if settings.get('scope')!='DISPOSABLE_NONFINAL_SMOKE':raise ValueError('Count replay is not approved for final use')
    # Apply the existing limits and parent-death guard before importing sklearn.
    worker_limits(int(settings['unit_timeout'])+30)
    from .worker import main as run
    from .fit_metadata import observe_fit_matrices
    with replay_document_counts() as stats, observe_fit_matrices(lambda row:append(Path(settings['output'])/'fit_matrix_metadata.jsonl',row)):
        try:run(path)
        finally:create(Path(settings['output'])/'count_replay_summary.json',dict(**stats,max_entries=4096,
             max_features=250000,scope='DISPOSABLE_NONFINAL',fresh_vocabularies=True,fresh_matrices=True,fresh_trees=True))


if __name__=='__main__':main(sys.argv[1])
