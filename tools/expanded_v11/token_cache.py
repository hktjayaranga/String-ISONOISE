"""Bounded replay of the frozen vectorizer's pure per-string analyzer output.

Every vocabulary, sparse matrix and tree is still freshly fitted. No features,
training rows, mutation calls, classifier parameters or labels are substituted.
Only repeated deterministic tokenization of an identical string is avoided.
"""
from collections import OrderedDict
from contextlib import contextmanager


@contextmanager
def replay_character_tokens(*, max_entries=4096, max_tokens=250000):
    if any(type(n) is not int or n < 1 for n in (max_entries,max_tokens)):
        raise ValueError('Invalid token replay resource bound')
    import numpy as np
    from string_isonoise.core.detection_features import ExactCharacterCounts
    original=ExactCharacterCounts.build_analyzer
    expected=ExactCharacterCounts(analyzer='char',ngram_range=(1,2),lowercase=False,
                                  strip_accents=None,binary=False,dtype=np.float64).get_params()
    pattern=ExactCharacterCounts._white_spaces
    cache=OrderedDict();stats=dict(hits=0,misses=0,evictions=0,cached_tokens=0,fallbacks=0)
    def build(self):
        analyzer=original(self)
        if type(self) is not ExactCharacterCounts or self.get_params()!=expected or self._white_spaces is not pattern:
            stats['fallbacks']+=1
            return analyzer
        def analyze(document):
            if type(document) is not str:return analyzer(document)
            if document in cache:
                stats['hits']+=1
                tokens=cache.pop(document);cache[document]=tokens
                return tokens
            stats['misses']+=1
            tokens=tuple(analyzer(document))
            if len(tokens)<=max_tokens:
                while cache and (len(cache)>=max_entries or stats['cached_tokens']+len(tokens)>max_tokens):
                    _,removed=cache.popitem(last=False)
                    stats['cached_tokens']-=len(removed);stats['evictions']+=1
                cache[document]=tokens;stats['cached_tokens']+=len(tokens)
            return tokens
        return analyze
    ExactCharacterCounts.build_analyzer=build
    try:yield stats
    finally:
        ExactCharacterCounts.build_analyzer=original
        cache.clear()

