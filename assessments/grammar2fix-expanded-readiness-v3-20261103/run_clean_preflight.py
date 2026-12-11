#!/usr/bin/env python3
"""Four bounded, isolated, non-final Grammar2Fix clean-evidence compatibility probes."""

import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.grammar2fix.baseline import export_evidence  # noqa: E402
from string_isonoise.grammar2fix.evidence_loader import load_evidence  # noqa: E402
from string_isonoise.core.trusted_set import general_inputs  # noqa: E402

SUBJECTS = (
    ("Codeflaws", "113-A-bug-683826-683913"),
    ("IntroClass Checksum", "checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/010"),
    ("IntroClass Syllables", "syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000"),
    ("QuixBugs", "longest_common_subsequence"),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    split_file = OUT / "prospective_train_validation_splits.json"
    split_sha = sha(split_file)
    splits = {(x["benchmark_family"], x["subject_identifier"]): x for x in json.loads(split_file.read_text())["subjects"]}
    rows = {(x["benchmark_family"], x["subject_identifier"]): x for x in json.loads((V2 / "subject_feasibility_inventory.json").read_text())}
    handoff = json.loads((ROOT / "results/stage4/final-audit-g2f600/corpus/stage5-handoff.json").read_text())
    handoff_by_id = {(x["benchmark"], x["subject_id"]): x for x in handoff}
    plan = []
    for family, sid in SUBJECTS:
        split = splits[(family, sid)]
        protected = split["protected_failing_input"]
        assert protected and split["two_class_validation"] and split["canonical_overlap_count"] == 0
        f = protected.get("input_components") if family == "QuixBugs" else [Path(protected["input_path"]).read_text().rstrip("\n")]
        kind = "quixbugs" if family == "QuixBugs" else "codeflaws" if family == "Codeflaws" else "introclass"
        old = handoff_by_id[(kind, sid)]
        row = rows[(family, sid)]
        slug = hashlib.sha256((family + ":" + sid).encode()).hexdigest()[:24]
        plan.append({"benchmark_family": family, "subject_identifier": sid, "source_sha256": row["buggy_sha256"],
                     "golden_sha256": row["golden_sha256"], "split_sha256": split_sha,
                     "protected_input_path": protected["input_path"], "protected_input_sha256": protected["input_sha256"],
                     "f": f, "seed": 17, "run_id": "v3-nonfinal-clean-" + slug,
                     "benchmark": old["settings"]["benchmark"] if isinstance(old["settings"], dict) else None,
                     "c_build_root": old["build"]["build_root"] if family != "QuixBugs" else None,
                     "output": str(OUT / "disposable_clean_evidence" / slug),
                     "timeout_seconds": 60, "oracle_timeout_seconds": 2})
    plan_path = OUT / "clean_preflight_plan.json"
    assert not plan_path.exists()
    plan_path.write_text(json.dumps({"purpose": "non-final compatibility probe", "split_sha256": split_sha,
                                     "subjects": plan}, indent=2) + "\n")
    results = []
    for item in plan:
        started = time.monotonic()
        target = Path(item["output"])
        try:
            export_evidence(subject=item["subject_identifier"], benchmark=Path(item["benchmark"]),
                            benchmark_type="QuixBugs" if item["benchmark_family"] == "QuixBugs" else
                            "Codeflaws" if item["benchmark_family"] == "Codeflaws" else "IntroClass",
                            output=target, seed=item["seed"], run_id=item["run_id"], timeout=item["timeout_seconds"],
                            f=tuple(item["f"]), oracle_timeout=item["oracle_timeout_seconds"],
                            c_build_root=item["c_build_root"])
            evidence = load_evidence(target)
            split = splits[(item["benchmark_family"], item["subject_identifier"])]
            validation_values = {tuple(x["input_components"]) if item["benchmark_family"] == "QuixBugs" else
                                 (Path(x["input_path"]).read_text().rstrip("\n"),) for x in split["validation"]}
            overlap = sorted(x for x in evidence.T if x in validation_values)
            result = {"outcome": "EVIDENCE_LOADED", "training_count": len(evidence.T),
                      "mutable_count": len(general_inputs(evidence.T, evidence.context)),
                      "protected_f_matches_plan": list(evidence.context.f) == item["f"],
                      "validation_overlap_count": len(overlap),
                      "validation_overlap_inputs": [list(x) for x in overlap],
                      "evidence_jsonl_sha256": sha(target / "evidence.jsonl"),
                      "context_sha256": sha(target / "context.json"),
                      "manifest_sha256": sha(target / "manifest.json")}
        except Exception as exc:
            result = {"outcome": "PREFLIGHT_FAILED", "exception_type": type(exc).__name__,
                      "exception": str(exc), "failure_file": str(target / "failure.json") if (target / "failure.json").exists() else None}
        result.update({"benchmark_family": item["benchmark_family"], "subject_identifier": item["subject_identifier"],
                       "elapsed_seconds": round(time.monotonic() - started, 3), "output": str(target)})
        results.append(result)
        (OUT / "clean_preflight_results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(item["benchmark_family"], item["subject_identifier"], result["outcome"], result.get("training_count"),
              result["elapsed_seconds"], flush=True)


if __name__ == "__main__":
    main()
