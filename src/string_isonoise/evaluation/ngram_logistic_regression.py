"""Development-only Logistic Regression using the unchanged SVM feature helpers."""

from dataclasses import dataclass
import time
import warnings

import numpy as np
from scipy.sparse import hstack
from sklearn.linear_model import LogisticRegression

from ..models import Label, validate_training
from .ngram_linear_svm import (
    DEVELOPMENT_RANGES,
    ExactCharacterCounts,
    length_features,
    length_feature_names,
)


class UnsupportedNgramLogisticRegressionTraining(ValueError):
    """The current Tx cannot train this binary learner. No fallback is supplied."""


@dataclass(frozen=True)
class NgramLogisticRegressionConfig:
    ngram_range: tuple[int, int]
    seed: int = 17

    def __post_init__(self):
        if self.ngram_range not in DEVELOPMENT_RANGES.values():
            raise ValueError("Use one of the five predeclared development n-gram ranges")
        if type(self.seed) is not int:
            raise ValueError("An integer seed is required")

    def classifier_parameters(self):
        return dict(
            C=1.0,
            penalty="l2",
            solver="liblinear",
            dual=False,
            tol=1e-4,
            max_iter=1000,
            fit_intercept=True,
            intercept_scaling=1,
            class_weight=None,
            random_state=self.seed,
            verbose=0,
            warm_start=False,
            n_jobs=None,
            l1_ratio=None,
            multi_class="deprecated",
        )


@dataclass
class NgramLogisticRegressionOracle:
    context: object
    config: NgramLogisticRegressionConfig
    vectorizer: ExactCharacterCounts
    classifier: LogisticRegression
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


def build_ngram_logistic_regression(T, context, *, config):
    """Fresh Tx-only count vocabulary, original lengths, standard binary predict."""
    started = time.perf_counter()
    validate_training(T)
    if len(set(T.values())) != 2:
        raise UnsupportedNgramLogisticRegressionTraining(
            f"NGRAM_LOGISTIC_REGRESSION_REQUIRES_TWO_CLASSES: size={len(T)}, "
            f"classes={sorted(y.value for y in set(T.values()))}"
        )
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
        raise UnsupportedNgramLogisticRegressionTraining(
            f"NGRAM_LOGISTIC_REGRESSION_NGRAM_FEATURES_UNAVAILABLE: {exc}"
        ) from exc
    feature_seconds = time.perf_counter() - feature_start
    assembly_start = time.perf_counter()
    features = hstack((counts, length_features(inputs, strings)), format="csr")
    assembly_seconds = time.perf_counter() - assembly_start
    classifier = LogisticRegression(**config.classifier_parameters())
    classifier_start = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        classifier.fit(features, [T[x].value for x in inputs])
    classifier_seconds = time.perf_counter() - classifier_start
    assert set(classifier.classes_) == {Label.PASS.value, Label.FAIL.value}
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
        classifier_class="sklearn.linear_model.LogisticRegression",
        classifier_parameters=classifier.get_params(),
        class_mapping={y.value: y.value for y in Label},
        class_order=classifier.classes_.tolist(),
        warnings=[dict(category=w.category.__name__, message=str(w.message)) for w in captured],
        n_iter=classifier.n_iter_.tolist(),
        vectorizer_fit_transform_seconds=feature_seconds,
        feature_assembly_seconds=assembly_seconds,
        classifier_training_seconds=classifier_seconds,
        total_build_seconds=time.perf_counter() - started,
    )
    return NgramLogisticRegressionOracle(context, config, vectorizer, classifier, record)
