"""Disposable GC plus exact token-replay control; final use remains disabled."""
import sys
from .common import *
from .token_cache import replay_character_tokens


def main(path):
    settings=read(path)
    if settings.get('scope')!='DISPOSABLE_NONFINAL_SMOKE':raise ValueError('Token replay is not approved for final use')
    worker_limits(int(settings['unit_timeout'])+30)
    from .worker import main as run
    with replay_character_tokens() as stats:
        try:run(path)
        finally:create(Path(settings['output'])/'token_replay_summary.json',dict(**stats,
             max_entries=4096,max_tokens=250000,scope='DISPOSABLE_NONFINAL',fresh_vocabularies=True,fresh_trees=True))


if __name__=='__main__':main(sys.argv[1])
