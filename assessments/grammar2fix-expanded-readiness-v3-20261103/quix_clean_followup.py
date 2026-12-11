#!/usr/bin/env python3
"""Bounded, isolated QuixBugs clean-evidence follow-up; no final conditions."""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    splits_path = OUT / "prospective_train_validation_splits.json"
    splits = {x["subject_identifier"]: x for x in json.loads(splits_path.read_text())["subjects"] if x["benchmark_family"] == "QuixBugs"}
    items = []
    for sid, oracle_timeout, whole_timeout in (("lcs_length", 2, 60), ("levenshtein", 2, 60), ("longest_common_subsequence", 5, 60)):
        sp = splits[sid]
        assert sp["protected_failing_input"] and sp["canonical_overlap_count"] == 0 and sp["two_class_validation"]
        slug = hashlib.sha256((sid+"-followup-"+str(oracle_timeout)).encode()).hexdigest()[:24]
        items.append({"subject_identifier": sid, "f": sp["protected_failing_input"]["input_components"],
                      "protected_input_sha256": sp["protected_failing_input"]["input_sha256"],
                      "split_sha256": sha(splits_path), "seed": 17,
                      "run_id": "v3-nonfinal-followup-"+slug, "oracle_timeout_seconds": oracle_timeout,
                      "whole_timeout_seconds": whole_timeout,
                      "output": str(OUT / "disposable_clean_evidence" / slug)})
    plan = OUT / "quix_clean_followup_plan.json"
    assert not plan.exists()
    plan.write_text(json.dumps({"purpose":"non-final bounded clean-evidence feasibility", "subjects":items}, indent=2)+"\n")
    results=[]
    for item in items:
        started=time.monotonic(); target=Path(item["output"])
        try:
            export_evidence(subject=item["subject_identifier"], benchmark=Path("/home/thilina-jayaranga/Documents/QuixBugs"),
                            benchmark_type="QuixBugs", output=target, seed=item["seed"], run_id=item["run_id"],
                            timeout=item["whole_timeout_seconds"], f=tuple(item["f"]),
                            oracle_timeout=item["oracle_timeout_seconds"])
            e=load_evidence(target)
            val={tuple(x["input_components"]) for x in splits[item["subject_identifier"]]["validation"]}
            result={"outcome":"EVIDENCE_LOADED", "training_count":len(e.T),
                    "mutable_count":len(general_inputs(e.T,e.context)),
                    "protected_f_matches_plan":list(e.context.f)==item["f"],
                    "validation_overlap_count":len(set(e.T)&val),
                    "evidence_jsonl_sha256":sha(target/"evidence.jsonl"),
                    "context_sha256":sha(target/"context.json"),
                    "manifest_sha256":sha(target/"manifest.json")}
        except Exception as exc:
            result={"outcome":"PREFLIGHT_FAILED", "exception_type":type(exc).__name__,
                    "exception":str(exc), "failure_file":str(target/"failure.json") if (target/"failure.json").exists() else None}
        result.update({"subject_identifier":item["subject_identifier"],"oracle_timeout_seconds":item["oracle_timeout_seconds"],
                       "elapsed_seconds":round(time.monotonic()-started,3),"output":str(target)})
        results.append(result)
        (OUT/"quix_clean_followup_results.json").write_text(json.dumps(results,indent=2)+"\n")
        print(item["subject_identifier"],result["outcome"],result.get("training_count"),result["elapsed_seconds"],flush=True)

if __name__=="__main__": main()
