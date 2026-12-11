"""The same microbenchmark, adding only bounded pure token replay."""
import sys
from .common import *
from .token_cache import replay_character_tokens


if __name__=='__main__':
    from .microbench import main
    with replay_character_tokens() as stats:
        main()
        create(Path(sys.argv[2])/'token_replay.json',stats)

