"""Exact raw representation, checked independently and against frozen B3 helpers."""

from collections import Counter

import numpy as np
from scipy.sparse import hstack

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.core.detection_features import (
    ExactCharacterCounts,
    SELECTED_NGRAM_RANGE,
    length_features,
    length_feature_names,
)
from string_isonoise.core.detection_oracle import build_detection_oracle
from string_isonoise.evaluation.ngram_decision_tree import NgramDecisionTreeConfig, build_ngram_decision_tree
from string_isonoise.models import Label


def test_exact_counts_case_punctuation_whitespace_separator_lengths():
    x = ("AAa!  \t\n", "B?")
    context = Grammar2FixContext.from_input(x, "A")
    model = build_detection_oracle({x: Label.FAIL, ("ab", "c"): Label.PASS}, context)
    s = context.serialize(x)
    expected = Counter(s[i : i + n] for n in (1, 2) for i in range(len(s) - n + 1))
    counts = model.vectorizer.transform([s]).toarray()[0]
    actual = {name: counts[index] for name, index in model.vectorizer.vocabulary_.items() if counts[index]}
    assert actual == expected
    assert actual["A"] == 2 and actual["a"] == 1 and actual[" "] == 2
    assert actual["  "] == 1 and actual["\t\n"] == 1 and actual["_"] == 1
    assert model.vectorizer.ngram_range == SELECTED_NGRAM_RANGE == (1, 2)
    assert type(model.vectorizer) is ExactCharacterCounts
    assert not model.vectorizer.lowercase and not model.vectorizer.binary
    assert model.vectorizer.strip_accents is None
    assert model.matrix([x]).toarray()[0, -3:].tolist() == [len(x[0]), len(x[1]), len(s)]
    assert length_feature_names(context) == ["component_1_length", "component_2_length", "serialized_length"]
    assert all(1 <= len(name) <= 2 for name in model.vectorizer.vocabulary_)


def test_production_b3_feature_and_label_parity(monkeypatch):
    from sklearn.tree import DecisionTreeClassifier

    context = Grammar2FixContext.from_input(("A  a!", "B\t\n"), "A")
    T = {context.f: Label.FAIL, ("aa", "?"): Label.PASS, ("", "zz"): Label.FAIL}
    fits = []
    original = DecisionTreeClassifier.fit

    def fit(self, X, y, *args, **kwargs):
        fits.append((X.copy(), list(y)))
        return original(self, X, y, *args, **kwargs)

    monkeypatch.setattr(DecisionTreeClassifier, "fit", fit)
    left = build_detection_oracle(T, context)
    right = build_ngram_decision_tree(T, context, config=NgramDecisionTreeConfig((1, 2)))
    (X, y), (Y, z) = fits
    assert X.shape == Y.shape and X.nnz == Y.nnz and (X != Y).nnz == 0 and y == z
    assert left.vectorizer.vocabulary_ == right.vectorizer.vocabulary_
    inputs = sorted(T) + [("Ωonly validation", "new")]
    assert left.predict_many(inputs) == right.predict_many(inputs)
    assert (left.matrix(inputs) != right.matrix(inputs)).nnz == 0
    strings = [context.serialize(x) for x in inputs]
    assembled = hstack((left.vectorizer.transform(strings), length_features(inputs, strings)), format="csr")
    assert (left.matrix(inputs) != assembled).nnz == 0
    assert X.dtype == np.float64
