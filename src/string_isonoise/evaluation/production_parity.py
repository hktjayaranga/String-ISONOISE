"""Replay only selected B3 char-1-2 from saved evidence; never select or tune a learner."""

from pathlib import Path
from unittest.mock import patch

from sklearn.tree import DecisionTreeClassifier
from .. import runtime_environment

from ..core.detection_oracle import build_detection_oracle, detection_learner_metadata
from ..exceptions import UnsuitableValidation
from ..io import evidence_digest, json_value, read_json, read_jsonl
from .clean_validation import validate_clean
from .ngram_decision_tree import NgramDecisionTreeConfig, build_ngram_decision_tree, tree_fingerprint
from .ngram_linear_svm_development import load_frozen, query_free_guard, sha

SUBJECTS = ("lcs_length", "longest_common_subsequence", "is_valid_parenthesization")


def verify_artifact_index(root):
    """Read-only integrity verification; never repair stored hashes."""
    files = read_json(root / "artifact_index.json")["files"]
    for name, digest in files.items():
        assert sha(root / name) == digest, f"Frozen artifact changed: {root / name}"
    return len(files)


def verify_subject(source, b3_root, subject):
    evidence, _, _, suite = load_frozen(source, subject)
    T, context = evidence.T, evidence.context
    saved = read_json(b3_root / subject / "metrics.json")
    assert evidence_digest(T) == saved["provenance"]["Tclean_sha256"]
    assert evidence_digest(suite) == saved["provenance"]["validation_sha256"]
    for name, digest in saved["provenance"]["source_files"].items():
        assert sha(name) == digest, f"Saved source evidence changed: {name}"
    before = evidence_digest(T)
    fits = []
    original = DecisionTreeClassifier.fit

    def observed(self, X, y, *args, **kwargs):
        fits.append((X.copy(), list(y)))
        return original(self, X, y, *args, **kwargs)

    with patch.object(DecisionTreeClassifier, "fit", observed):
        production = build_detection_oracle(T, context)
        reference = build_ngram_decision_tree(T, context, config=NgramDecisionTreeConfig((1, 2)))
    (left, labels), (right, reference_labels) = fits
    assert labels == reference_labels == [T[x].value for x in sorted(T)]
    assert left.shape == right.shape and left.nnz == right.nnz and (left != right).nnz == 0
    replay = next(
        r for r in read_json(b3_root / subject / "reproducibility.json") if r["configuration"] == "char-1-2"
    )
    assert production.vectorizer.vocabulary_ == reference.vectorizer.vocabulary_ == replay["vocabulary"]
    assert tree_fingerprint(production.classifier) == tree_fingerprint(reference.classifier)
    assert tree_fingerprint(production.classifier) == replay["tree_fingerprint"]
    record = saved["variants"]["char-1-2"]["fit_record"]
    assert list(left.shape) == record["sparse_shape"]
    assert left.shape[1] == record["feature_dimension"] and left.nnz == record["sparse_nnz"]
    assert production.classifier.get_params() == record["classifier_parameters"]
    splits = {}
    for name, data, path in (
        ("training", T, b3_root / subject / "char-1-2/training_cases.jsonl"),
        ("held_out", suite, b3_root / subject / "per_case_predictions.jsonl"),
    ):
        rows = [r for r in read_jsonl(path) if r["configuration"] == "char-1-2"]
        assert len(rows) == len(data) and {tuple(r["input"]) for r in rows} == set(data)
        assert all(data[tuple(r["input"])].value == r["true_label"] for r in rows)
        inputs = [tuple(r["input"]) for r in rows]
        actual = production.predict_many(inputs)
        assert actual == reference.predict_many(inputs)
        assert [y.value for y in actual] == [r["ngram_decision_tree_prediction"] for r in rows]
        lm, rm = production.matrix(inputs), reference.matrix(inputs)
        assert lm.shape == rm.shape and lm.nnz == rm.nnz and (lm != rm).nnz == 0
        splits[name] = dict(cases=len(rows), labels_equal=True, predictions_equal=True, matrix_equal=True)
    # Exercise the current clean gate without inventing acceptance thresholds.
    try:
        gate, held = validate_clean(T, context, suite, criteria=None, final=False)
        assert held == suite
        clean = dict(status="evaluated", **gate)
    except UnsuitableValidation as exc:
        clean = dict(status="UnsuitableValidation", reason=str(exc))
    assert evidence_digest(T) == before
    return dict(
        subject=subject,
        Tclean_sha256=before,
        validation_sha256=evidence_digest(suite),
        feature_dimension=left.shape[1],
        sparse_shape=list(left.shape),
        sparse_nnz=left.nnz,
        vocabulary_size=len(production.vectorizer.vocabulary_),
        vocabulary_equal=True,
        training_matrix_equal=True,
        training_labels_equal=True,
        tree_equal=True,
        tree_fingerprint=tree_fingerprint(production.classifier),
        splits=splits,
        clean_validation=clean,
        parity=True,
    )


def verify_production_parity(source: Path, b3_root: Path):
    """Require frozen artifacts and pinned sklearn; discrepancies stop validation."""
    environment = runtime_environment.validate_runtime_environment()
    configuration = read_json(b3_root / "configuration.json")
    assert configuration["sklearn"] == environment["scikit-learn"]
    verified = verify_artifact_index(b3_root)
    # The pilot learner/feature code must match its original frozen source.
    for name in ("ngram_decision_tree.py", "ngram_linear_svm.py", "ngram_logistic_regression.py"):
        hashes = [digest for p, digest in configuration["source_hashes"].items() if Path(p).name == name]
        assert len(hashes) == 1 and sha(Path(__file__).with_name(name)) == hashes[0]
    with query_free_guard():
        subjects = {s: verify_subject(source, b3_root, s) for s in SUBJECTS}
    timeout = read_json(source / "levenshtein/diagnostic.json")
    assert timeout["run"]["outcome"] == "timeout"
    return json_value(
        dict(
            kind="production_integration_parity_not_learner_selection",
            learner=detection_learner_metadata(),
            b3_artifacts_verified=verified,
            subjects=subjects,
            levenshtein="BLOCKED_EXISTING_BASELINE_TIMEOUT",
            parity=True,
            final_experiments_run=False,
            labels_regenerated=False,
        )
    )
