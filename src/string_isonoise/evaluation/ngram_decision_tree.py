"""Development-only Decision Tree using the unchanged SVM feature helpers."""

from dataclasses import dataclass
import time
import warnings

import numpy as np
from scipy.sparse import hstack
from sklearn.tree import DecisionTreeClassifier

from ..models import Label, validate_training
from .ngram_linear_svm import (
    DEVELOPMENT_RANGES,
    ExactCharacterCounts,
    length_features,
    length_feature_names,
)


class UnsupportedNgramDecisionTreeTraining(ValueError):
    """Empty evidence or unavailable count features; no fallback is supplied."""


@dataclass(frozen=True)
class NgramDecisionTreeConfig:
    ngram_range: tuple[int, int]
    seed: int = 17

    def __post_init__(self):
        if self.ngram_range not in DEVELOPMENT_RANGES.values():
            raise ValueError("Use one of the five predeclared development n-gram ranges")
        if type(self.seed) is not int:
            raise ValueError("An integer seed is required")

    def classifier_parameters(self):
        return dict(
            criterion="gini",
            splitter="best",
            max_depth=None,
            min_samples_split=2,
            min_samples_leaf=1,
            min_weight_fraction_leaf=0.0,
            max_features=None,
            random_state=self.seed,
            max_leaf_nodes=None,
            min_impurity_decrease=0.0,
            class_weight=None,
            ccp_alpha=0.0,
            monotonic_cst=None,
        )


@dataclass
class NgramDecisionTreeOracle:
    context: object
    config: NgramDecisionTreeConfig
    vectorizer: ExactCharacterCounts
    classifier: DecisionTreeClassifier
    fit_record: dict

    def matrix(self, inputs):
        strings = [self.context.serialize(x) for x in inputs]
        return hstack((self.vectorizer.transform(strings), length_features(inputs, strings)), format="csr")

    def predict_many(self, inputs):
        inputs = list(inputs)
        if not inputs:
            return []
        return [Label(value) for value in self.classifier.predict(self.matrix(inputs))]

    def __call__(self, x):
        return self.predict_many([x])[0]


def build_ngram_decision_tree(T, context, *, config):
    """Fresh Tx-only count vocabulary, original lengths, standard binary predict."""
    started = time.perf_counter()
    validate_training(T)
    if not T:
        raise UnsupportedNgramDecisionTreeTraining("NGRAM_DECISION_TREE_EMPTY_TRAINING_SET")
    # One-class evidence intentionally reaches the native classifier.fit below.
    inputs = sorted(T)
    strings = [context.serialize(x) for x in inputs]
    vectorizer = ExactCharacterCounts(
        analyzer="char",
        ngram_range=config.ngram_range,
        lowercase=False,
        strip_accents=None,
        binary=False,
        dtype=np.float64,
    )
    feature_start = time.perf_counter()
    try:
        counts = vectorizer.fit_transform(strings)
    except ValueError as exc:
        raise UnsupportedNgramDecisionTreeTraining(
            f"NGRAM_DECISION_TREE_NGRAM_FEATURES_UNAVAILABLE: {exc}"
        ) from exc
    feature_seconds = time.perf_counter() - feature_start
    assembly_start = time.perf_counter()
    features = hstack((counts, length_features(inputs, strings)), format="csr")
    assembly_seconds = time.perf_counter() - assembly_start
    classifier = DecisionTreeClassifier(**config.classifier_parameters())
    classifier_start = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        classifier.fit(features, [T[x].value for x in inputs])
    classifier_seconds = time.perf_counter() - classifier_start
    assert set(classifier.classes_) == {y.value for y in T.values()}
    record = dict(
        training_examples=len(T),
        true_pass=sum(y is Label.PASS for y in T.values()),
        true_fail=sum(y is Label.FAIL for y in T.values()),
        vocabulary_size=len(vectorizer.vocabulary_),
        length_features=length_feature_names(context),
        number_length_features=len(length_feature_names(context)),
        feature_dimension=features.shape[1],
        sparse_shape=list(features.shape),
        sparse_nnz=features.nnz,
        ngram_nnz=counts.nnz,
        ngram_range=config.ngram_range,
        seed=config.seed,
        scaling="raw counts and lengths; none",
        classifier_class="sklearn.tree.DecisionTreeClassifier",
        classifier_parameters=classifier.get_params(),
        class_mapping={y.value: y.value for y in Label},
        class_order=classifier.classes_.tolist(),
        learned_class_count=len(classifier.classes_),
        warnings=[dict(category=w.category.__name__, message=str(w.message)) for w in captured],
        **tree_complexity(classifier),
        one_class_training=len(classifier.classes_) == 1,
        one_class_behavior="NATIVE_CLASSIFIER_BEHAVIOUR" if len(classifier.classes_) == 1 else None,
        vectorizer_fit_transform_seconds=feature_seconds,
        feature_assembly_seconds=assembly_seconds,
        classifier_training_seconds=classifier_seconds,
        total_build_seconds=time.perf_counter() - started,
    )
    return NgramDecisionTreeOracle(context, config, vectorizer, classifier, record)


def tree_complexity(classifier):
    return dict(
        tree_depth=int(classifier.get_depth()),
        node_count=int(classifier.tree_.node_count),
        leaf_count=int(classifier.get_n_leaves()),
        split_feature_count=len(set(classifier.tree_.feature[classifier.tree_.feature >= 0].tolist())),
    )


def tree_fingerprint(classifier):
    import hashlib

    digest = hashlib.sha256()
    for values in (
        classifier.tree_.children_left,
        classifier.tree_.children_right,
        classifier.tree_.feature,
        classifier.tree_.threshold,
        classifier.tree_.value,
    ):
        digest.update(values.tobytes())
    return digest.hexdigest()


def feature_importance(model):
    names = model.vectorizer.get_feature_names_out().tolist() + length_feature_names(model.context)
    boundary = len(model.vectorizer.vocabulary_)
    used = set(model.classifier.tree_.feature.tolist())
    rows = [
        dict(
            index=i,
            name=name,
            kind="ngram" if i < boundary else "length",
            importance=float(model.classifier.feature_importances_[i]),
            used_in_split=i in used,
        )
        for i, name in enumerate(names)
    ]
    nonzero = sorted((r for r in rows if r["importance"] > 0), key=lambda r: (-r["importance"], r["index"]))
    return dict(
        nonzero=nonzero,
        top_ngram_features=[r for r in nonzero if r["kind"] == "ngram"][:10],
        length_features=[r for r in rows if r["kind"] == "length"],
        diagnostic_only=True,
    )
