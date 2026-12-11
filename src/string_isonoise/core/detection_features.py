"""Frozen production features; exact copy of the evaluated B3 representation.

Historical feature helpers remain untouched so pilot artifacts stay reproducible.
There is no production range selection, normalization, TF-IDF or scaling.
"""

import re

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import CountVectorizer

SELECTED_NGRAM_RANGE = (1, 2)


class ExactCharacterCounts(CountVectorizer):
    """Disable sklearn's whitespace collapsing; preserve every serialized character."""

    _white_spaces = re.compile(r"(?!)")


def length_feature_names(context):
    return [f"component_{i + 1}_length" for i in range(len(context.f))] + ["serialized_length"]


def length_features(inputs, serialized):
    return csr_matrix(
        np.asarray([[*(len(s) for s in x), len(s)] for x, s in zip(inputs, serialized)], dtype=np.float64)
    )
