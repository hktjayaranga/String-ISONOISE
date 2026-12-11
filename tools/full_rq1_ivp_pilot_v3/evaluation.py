"""Post-learning held-out evaluation; never imported by the learning worker."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label
from tools.full_rq1_stage_c3_v1.contract import input_identity, require, sha
from tools.full_rq1_stage_c3_v1.verification import verify_predictions
from . import dataset as frozen


def evaluate(dataset_path: Path, graph_path: Path, output: Path) -> dict:
    require(dataset_path == frozen.DATASET and sha(dataset_path) == frozen.DATASET_SHA,
            "Exact prospective dataset binding changed")
    frozen.require_acceptance()
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    require(dataset.get("status") == "VERIFIED_FROZEN_PENDING_RESEARCHER_ACCEPTANCE" and
            dataset.get("validation_count") == 64 and
            dataset.get("canonical_identity") == "QuixBugs/is_valid_parenthesization",
            "Wrong frozen validation dataset")
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    oracle = CompleteOracle(graph, Serialization(1, "()"))
    validation = dataset["validation"]
    predictions = []
    for row in validation:
        identity = input_identity(row["input"])
        require(identity == row["input_sha256"], "Validation input changed")
        label = "PASS" if oracle(tuple(row["input"])) is Label.PASS else "FAIL"
        predictions.append({"input_sha256": identity, "predicted_label": label})
    metrics = verify_predictions(graph, validation, predictions, allowed_characters="()")
    require(metrics["n"] == 64, "Validation denominator changed")
    output.mkdir(parents=True, exist_ok=False)
    for name, value in (("predictions.json", predictions), ("metrics.json", metrics)):
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, sort_keys=True, indent=2)
            stream.write("\n")
    return {"dataset_sha256": sha(dataset_path), "graph_sha256": sha(graph_path),
            "predictions_sha256": sha(output / "predictions.json"),
            "metrics_sha256": sha(output / "metrics.json"), "n": 64}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.dataset, args.graph, args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
