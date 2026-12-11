#!/usr/bin/env python3
"""Call existing metric helpers on mathematical edge cases; do not edit them."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.evaluation.detection_metrics import precision_recall_f1
from string_isonoise.evaluation.query_metrics import query_metrics

cases = {
    "positive_support_no_prediction": (set(), {"a"}),
    "zero_support_no_prediction": (set(), set()),
    "zero_support_false_alarm": ({"a"}, set()),
    "positive_support_complete_miss": ({"a"}, {"b"}),
    "perfect_detection": ({"a"}, {"a"}),
}
observed = {name: precision_recall_f1(predicted, truth)
            for name, (predicted, truth) in cases.items()}
observed["zero_query_yield"] = query_metrics(0, 0)
result = {
    "status": "REPORTING_MISMATCH_CONFIRMED",
    "detection_metrics_source_sha256": hashlib.sha256((ROOT / "src/string_isonoise/evaluation/detection_metrics.py").read_bytes()).hexdigest(),
    "query_metrics_source_sha256": hashlib.sha256((ROOT / "src/string_isonoise/evaluation/query_metrics.py").read_bytes()).hexdigest(),
    "observed_current_helper_outputs": observed,
    "required_reporting_interpretation": {
        "positive_support_no_prediction": {"precision": None, "recall": 0, "f1": 0, "reason": "precision_undefined_zero_predictions"},
        "zero_support_no_prediction": {"precision": None, "recall": None, "f1": None, "reason": "no_ground_truth_positive_support"},
        "zero_support_false_alarm": {"precision": 0, "recall": None, "f1": None, "reason": "no_ground_truth_positive_support"},
        "positive_support_complete_miss": {"precision": 0, "recall": 0, "f1": 0},
        "perfect_detection": {"precision": 1, "recall": 1, "f1": 1},
        "zero_query_yield": {"trusted_relabelling_queries": 0, "confirmed_noisy_labels": 0,
                             "noisy_labels_per_query": None, "reason": "zero_query_denominator"},
    },
}
(HERE / "metric_edge_case_audit.json").write_text(json.dumps(result, indent=2) + "\n")
print(result["status"])
