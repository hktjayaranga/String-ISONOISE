"""Selected production learner: raw character 1–2 counts, lengths, Decision Tree."""

from dataclasses import dataclass
from typing import Mapping

import numpy as np
from scipy.sparse import hstack
from sklearn.tree import DecisionTreeClassifier

from ..models import Label, ProgramInput, validate_training
from ..exceptions import InvalidEvidence
from .. import runtime_environment
from .context import Grammar2FixContext
from .detection_features import ExactCharacterCounts, SELECTED_NGRAM_RANGE, length_features


def classifier_parameters():
    """Frozen B3 parameters, not experiment configuration knobs."""
    return dict(
        criterion="gini",
        splitter="best",
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        min_weight_fraction_leaf=0.0,
        max_features=None,
        random_state=17,
        max_leaf_nodes=None,
        min_impurity_decrease=0.0,
        class_weight=None,
        ccp_alpha=0.0,
        monotonic_cst=None,
    )


def detection_learner_metadata(*, environment=None):
    """Describe the frozen learner and actual runtime for reproducibility."""
    if environment is None:
        environment = runtime_environment.current_environment()
    return dict(
        learner_name="char_1_2_length_decision_tree",
        ngram_range=list(SELECTED_NGRAM_RANGE),
        raw_counts=True,
        component_lengths=True,
        serialized_length=True,
        tfidf=False,
        scaling=False,
        classifier="DecisionTreeClassifier",
        random_state=17,
        classifier_parameters=classifier_parameters(),
        sklearn_version=environment["scikit-learn"],
        required_sklearn_version=runtime_environment.REQUIRED_SKLEARN_VERSION,
    )


@dataclass(frozen=True)
class DetectionOracle:
    context: Grammar2FixContext
    vectorizer: ExactCharacterCounts
    classifier: DecisionTreeClassifier

    def matrix(self, inputs):
        inputs = list(inputs)
        strings = [self.context.serialize(x) for x in inputs]
        return hstack((self.vectorizer.transform(strings), length_features(inputs, strings)), format="csr")

    def predict_many(self, inputs):
        inputs = list(inputs)
        if not inputs:
            return []
        return [Label(value) for value in self.classifier.predict(self.matrix(inputs))]

    def __call__(self, x: ProgramInput) -> Label:
        return self.predict_many([x])[0]


def build_detection_oracle(T: Mapping[ProgramInput, Label], context: Grammar2FixContext) -> DetectionOracle:
    """Fit a fresh Tx-only vocabulary/tree on every OD, ON and OT rebuild.

    One-class evidence goes through native DecisionTreeClassifier.fit. Only the
    context serializer is used; fmin never constrains features or fitting.
    """
    validate_training(T)
    if not T:
        raise InvalidEvidence("DETECTION_ORACLE_EMPTY_TRAINING_SET")
    inputs = sorted(T)
    strings = [context.serialize(x) for x in inputs]
    vectorizer = ExactCharacterCounts(
        analyzer="char",
        ngram_range=SELECTED_NGRAM_RANGE,
        lowercase=False,
        strip_accents=None,
        binary=False,
        dtype=np.float64,
    )
    try:
        counts = vectorizer.fit_transform(strings)
    except ValueError as exc:
        raise InvalidEvidence(f"DETECTION_ORACLE_NGRAM_FEATURES_UNAVAILABLE: {exc}") from exc
    features = hstack((counts, length_features(inputs, strings)), format="csr")
    classifier = DecisionTreeClassifier(**classifier_parameters())
    classifier.fit(features, [T[x].value for x in inputs])
    return DetectionOracle(context, vectorizer, classifier)


update_detection_oracle = build_detection_oracle
BuildDetectionOracle = build_detection_oracle
UpdateDetectionOracle = update_detection_oracle
