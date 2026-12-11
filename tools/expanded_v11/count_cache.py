"""Exact document-frequency replay for the frozen raw-count representation.

For each document, grouping repeated tokens by first encounter preserves both
vocabulary insertion order and the integer sum for each matrix cell. Each call
still constructs a NEW vocabulary and CSR matrix. No model is cached.
"""
from collections import Counter,OrderedDict
from contextlib import contextmanager
import hashlib
import inspect
from pathlib import Path

EXPECTED_UPSTREAM_METHOD_SHA256='7302a9c343e514c9d204a46e260223c08e2aa1e9ccb2267bb53838e00b37852d'
EXPECTED_UPSTREAM_MODULE_SHA256='876f0d334735f77174822fabff287fab5602ccff8973a5430ebc70548916da62'


@contextmanager
def replay_document_counts(*,max_entries=4096,max_features=250000):
    if any(type(n) is not int or n<1 for n in (max_entries,max_features)):
        raise ValueError('Invalid count replay resource bound')
    import numpy as np
    from scipy import sparse as sp
    import sklearn.feature_extraction.text as text
    from string_isonoise.core.detection_features import ExactCharacterCounts
    original=ExactCharacterCounts._count_vocab
    owned='_count_vocab' in ExactCharacterCounts.__dict__
    method_hash=hashlib.sha256(inspect.getsource(original).encode()).hexdigest()
    module_hash=hashlib.sha256(Path(text.__file__).read_bytes()).hexdigest()
    if method_hash!=EXPECTED_UPSTREAM_METHOD_SHA256 or module_hash!=EXPECTED_UPSTREAM_MODULE_SHA256:
        raise RuntimeError('Unverified upstream vectorizer implementation; count replay is disabled')
    expected=ExactCharacterCounts(analyzer='char',ngram_range=(1,2),lowercase=False,
                                  strip_accents=None,binary=False,dtype=np.float64).get_params()
    pattern=ExactCharacterCounts._white_spaces
    cache=OrderedDict();missing=object()
    stats=dict(hits=0,misses=0,evictions=0,cached_features=0,fallbacks=0,
               original_count_vocab_sha256=method_hash,upstream_module_sha256=module_hash)
    def count_vocab(self,raw_documents,fixed_vocab):
        if (type(self) is not ExactCharacterCounts or self.get_params()!=expected or self._white_spaces is not pattern
                or type(raw_documents) is not list or not all(type(d) is str for d in raw_documents)):
            stats['fallbacks']+=1
            return original(self,raw_documents,fixed_vocab)
        vocabulary=self.vocabulary_ if fixed_vocab else {}
        analyze=self.build_analyzer();j_indices=[];indptr=[0];values=text._make_int_array()
        for doc in raw_documents:
            grouped=cache.pop(doc,missing)
            if grouped is missing:
                stats['misses']+=1
                grouped=tuple(Counter(analyze(doc)).items())
                if len(grouped)<=max_features:
                    while cache and (len(cache)>=max_entries or stats['cached_features']+len(grouped)>max_features):
                        _,removed=cache.popitem(last=False)
                        stats['cached_features']-=len(removed);stats['evictions']+=1
                    cache[doc]=grouped;stats['cached_features']+=len(grouped)
            else:
                stats['hits']+=1;cache[doc]=grouped
            feature_counter={}
            for feature,count in grouped:
                index=vocabulary.get(feature,missing)
                if index is missing:
                    if fixed_vocab:continue
                    index=len(vocabulary);vocabulary[feature]=index
                feature_counter[index]=count
            j_indices.extend(feature_counter.keys());values.extend(feature_counter.values());indptr.append(len(j_indices))
        if not fixed_vocab and not vocabulary:
            raise ValueError('empty vocabulary; perhaps the documents only contain stop words')
        if indptr[-1]>np.iinfo(np.int32).max:
            if text._IS_32BIT:
                raise ValueError(('sparse CSR array has {} non-zero elements and requires 64 bit indexing, '
                                  'which is unsupported with 32 bit Python.').format(indptr[-1]))
            indices_dtype=np.int64
        else:indices_dtype=np.int32
        X=sp.csr_matrix((np.frombuffer(values,dtype=np.intc),np.asarray(j_indices,dtype=indices_dtype),
                         np.asarray(indptr,dtype=indices_dtype)),shape=(len(indptr)-1,len(vocabulary)),dtype=self.dtype)
        X.sort_indices()
        return vocabulary,X
    ExactCharacterCounts._count_vocab=count_vocab
    try:yield stats
    finally:
        if owned:ExactCharacterCounts._count_vocab=original
        else:del ExactCharacterCounts._count_vocab
        cache.clear()
