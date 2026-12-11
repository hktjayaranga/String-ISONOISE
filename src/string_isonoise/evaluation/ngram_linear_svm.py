"""Development-only ngram_linear_svm. No experiment, oracle, program, or validation dependencies."""
from dataclasses import dataclass
import re
import time
import warnings

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.svm import LinearSVC

from ..models import Label, validate_training

DEVELOPMENT_RANGES = {
    "char-1": (1, 1), "char-2": (2, 2), "char-3": (3, 3),
    "char-1-2": (1, 2), "char-1-3": (1, 3),
}


class UnsupportedNgramLinearSVMTraining(ValueError):
    """ngram_linear_svm cannot fit this Tx; callers must not silently substitute another learner."""


class ExactCharacterCounts(CountVectorizer):
    """Use sklearn's char-count implementation without its whitespace replacement.

    sklearn 1.7.2 _char_ngrams calls _white_spaces.sub before extracting counts.
    A never-matching regex disables only that step; tests lock exact whitespace,
    case, punctuation and separator behavior. No second serialization is used.
    """
    _white_spaces = re.compile(r"(?!)")


@dataclass(frozen=True)
class NgramLinearSVMConfig:
    ngram_range: tuple[int, int]  # Mandatory: no scientifically selected default.
    seed: int = 17

    def __post_init__(self):
        if self.ngram_range not in DEVELOPMENT_RANGES.values():
            raise ValueError("Use one of the five predeclared development n-gram ranges")
        if type(self.seed) is not int:
            raise ValueError("An explicit integer seed is required")

    def classifier_parameters(self):
        # Fixed before measurement. Primal solver avoids dimension-dependent auto
        # switching. Raw feature scales; no C/class-weight/solver/scaler tuning.
        return dict(C=1.0, penalty="l2", loss="squared_hinge", dual=False,
                    tol=1e-4, max_iter=1000, fit_intercept=True,
                    intercept_scaling=1, class_weight=None, multi_class="ovr",
                    random_state=self.seed, verbose=0)


def length_feature_names(context):
    return [f"component_{i + 1}_length" for i in range(len(context.f))] + ["serialized_length"]


def length_features(inputs, serialized):
    return csr_matrix(np.asarray([[*(len(s) for s in x), len(s)]
                                 for x, s in zip(inputs, serialized)], dtype=np.float64))


@dataclass
class NgramLinearSVMOracle:
    context: object
    config: NgramLinearSVMConfig
    vectorizer: ExactCharacterCounts
    classifier: LinearSVC
    fit_record: dict

    def matrix(self, inputs):
        strings = [self.context.serialize(x) for x in inputs]
        return hstack((self.vectorizer.transform(strings), length_features(inputs, strings)), format="csr")

    def predict_many(self, inputs):
        inputs = list(inputs)
        if not inputs:
            return []
        # Explicit repository Label -> string class -> repository Label round trip.
        return [Label(value) for value in self.classifier.predict(self.matrix(inputs))]

    def __call__(self, x):
        return self.predict_many([x])[0]


def build_ngram_linear_svm(T, context, *, config):
    """Fits fresh vocabulary and classifier only on Tx; matches learner(T, context)."""
    started = time.perf_counter()
    validate_training(T)
    if len(set(T.values())) != 2:
        raise UnsupportedNgramLinearSVMTraining(
            f"NGRAM_LINEAR_SVM_REQUIRES_TWO_CLASSES: size={len(T)}, classes={sorted(y.value for y in set(T.values()))}"
        )
    inputs = sorted(T)
    strings = [context.serialize(x) for x in inputs]
    vectorizer = ExactCharacterCounts(analyzer="char", ngram_range=config.ngram_range,
                                     lowercase=False, strip_accents=None, binary=False,
                                     dtype=np.float64)
    feature_start = time.perf_counter()
    try:
        counts = vectorizer.fit_transform(strings)
    except ValueError as exc:
        raise UnsupportedNgramLinearSVMTraining(f"NGRAM_LINEAR_SVM_NGRAM_FEATURES_UNAVAILABLE: {exc}") from exc
    feature_seconds = time.perf_counter() - feature_start
    assembly_start = time.perf_counter()
    features = hstack((counts, length_features(inputs, strings)), format="csr")
    assembly_seconds = time.perf_counter() - assembly_start
    classifier = LinearSVC(**config.classifier_parameters())
    classifier_start = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        classifier.fit(features, [T[x].value for x in inputs])
    classifier_seconds = time.perf_counter() - classifier_start
    assert set(classifier.classes_) == {Label.PASS.value, Label.FAIL.value}
    record = dict(
        training_examples=len(T), true_pass=sum(y is Label.PASS for y in T.values()),
        true_fail=sum(y is Label.FAIL for y in T.values()),
        vocabulary_size=len(vectorizer.vocabulary_), length_features=length_feature_names(context),
        number_length_features=len(length_feature_names(context)), feature_dimension=features.shape[1],
        sparse_shape=list(features.shape), sparse_nnz=features.nnz, ngram_nnz=counts.nnz,
        ngram_range=config.ngram_range, seed=config.seed, scaling="raw counts and lengths; none",
        classifier_class="sklearn.svm.LinearSVC", classifier_parameters=classifier.get_params(),
        class_mapping={y.value: y.value for y in Label},
        warnings=[dict(category=w.category.__name__, message=str(w.message)) for w in captured],
        n_iter=int(classifier.n_iter_), vectorizer_fit_transform_seconds=feature_seconds,
        feature_assembly_seconds=assembly_seconds,
        classifier_training_seconds=classifier_seconds,
        total_build_seconds=time.perf_counter() - started,
    )
    return NgramLinearSVMOracle(context, config, vectorizer, classifier, record)
