"""Same frozen-learner builds with exact per-document count replay."""
import sys
from .common import *
from .count_cache import replay_document_counts


if __name__=='__main__':
    from .microbench import main
    with replay_document_counts() as stats:
        main()
        create(Path(sys.argv[2])/'count_replay.json',stats)
