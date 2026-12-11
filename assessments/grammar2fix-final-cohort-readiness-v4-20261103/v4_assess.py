#!/usr/bin/env python3
"""Disposable v4 split freeze, bounded clean preflights, and readiness audit.

This script never invokes NC/RND/SISON/FULL or writes a reserved-final path.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
V3 = OUT.parent / "grammar2fix-expanded-readiness-v3-20261103"
sys.path.insert(0, str(ROOT / "src"))

from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import plan_noise, apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, build_c_subject


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, value) -> None:
    assert not path.exists(), f"create-only artifact already exists: {path}"
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def key(row):
    return (row["benchmark_family"], row["subject_identifier"])


def iid(row):
    return row["canonical_input_sha256"]


def source_inputs(row):
    return tuple(row["input_components"]) if "input_components" in row else (Path(row["input_path"]).read_text(encoding="utf-8").rstrip("\n"),)


def freeze() -> None:
    v3_manifest = json.loads((V3 / "proposed_expanded_cohort_manifest.json").read_text())["subjects"]
    v3_splits = {key(x): x for x in json.loads((V3 / "prospective_train_validation_splits.json").read_text())["subjects"]}
    v3_options = {key(x): x for x in json.loads((V3 / "collision_free_validation_options.json").read_text())}
    frozen = []
    collision_ledger = []
    augmentation_ledger = []
    for subject in v3_manifest:
        family, sid = key(subject)
        old = v3_splits[family, sid]
        if sid == "is_valid_parenthesization":
            old = json.loads((V3 / "quix_ivp_prospective_split_amendment.json").read_text())
        if sid == "levenshtein":
            old = json.loads((V3 / "quix_levenshtein_conditional_split_draft.json").read_text())
            old["protected_failing_input"] = next(x for x in old["training"] if x["label"] == "FAIL")
        training = [dict(x) for x in old["training"]]
        validation = [dict(x) for x in old["validation"]]
        removed = []
        added = []
        if subject["proposed_cohort_tier"] == "CONDITIONAL_COLLISION_FILTER":
            option = v3_options[family, sid]
            collision_ids = set(option["collision_input_sha256"])
            removed = [x for x in validation if iid(x) in collision_ids]
            validation = [x for x in validation if iid(x) not in collision_ids]
            assert {iid(x) for x in removed} == collision_ids
            assert Counter(x["label"] for x in validation)["PASS"] > 0
            assert Counter(x["label"] for x in validation)["FAIL"] > 0
            collision_ledger.append({"benchmark_family": family, "subject_identifier": sid,
                                     "removed_original_heldout_cases": removed,
                                     "original_validation_count": len(old["validation"]),
                                     "proposed_validation_count": len(validation),
                                     "selection_basis": "v3 development clean T input identity only; no model predictions or accuracy used"})
        if subject["proposed_cohort_tier"] == "FIXED_SPLIT_NOISE_PREFLIGHT_READY" and len(validation) == 2:
            protected = old["protected_failing_input"]
            available = [x for x in training if iid(x) != iid(protected)]
            for label in ("FAIL", "PASS"):
                choices = sorted((x for x in available if x["label"] == label), key=iid)
                if choices:
                    added.append(choices[0])
                    available = [x for x in available if iid(x) != iid(choices[0])]
            add_ids = {iid(x) for x in added}
            training = [x for x in training if iid(x) not in add_ids]
            validation += added
            augmentation_ledger.append({"benchmark_family": family, "subject_identifier": sid,
                                        "added_original_cases": added,
                                        "additional_pass_available": any(x["label"] == "PASS" for x in added),
                                        "additional_fail_available": any(x["label"] == "FAIL" for x in added),
                                        "rule": "lexicographically smallest canonical original input in each available class other than protected seed"})
        train_ids = {iid(x) for x in training if x.get("canonical_input_sha256")}
        val_ids = {iid(x) for x in validation if x.get("canonical_input_sha256")}
        assert not train_ids & val_ids, (family, sid)
        assert old["protected_failing_input"] in training, (family, sid)
        assert Counter(x["label"] for x in validation)["FAIL"] > 0
        assert Counter(x["label"] for x in validation)["PASS"] > 0
        frozen.append({"benchmark_family": family, "subject_identifier": sid,
                       "original_paper_membership": subject["original_paper_membership"],
                       "v3_tier": subject["proposed_cohort_tier"],
                       "buggy_sha256": subject["buggy_sha256"], "golden_sha256": subject["golden_sha256"],
                       "original_suite_sha256": subject["original_test_suite_sha256"],
                       "protected_failing_input": old["protected_failing_input"],
                       "training": training, "validation": validation,
                       "removed_validation": removed, "new_validation_from_original_train": added,
                       "training_labels": dict(Counter(x["label"] for x in training)),
                       "validation_labels": dict(Counter(x["label"] for x in validation)),
                       "conditional_requirements": subject["conditional_requirements"],
                       "rule": "v4 prospective identity-only split; no held-out label enters disposable train-only G2F suite"})
    assert len(frozen) == 187 and len({key(x) for x in frozen}) == 187
    assert len(collision_ledger) == 50 and len(augmentation_ledger) == 105
    dump(OUT / "prospective_validation_split_freeze.json", {
        "status": "DRAFT_NOT_APPROVED", "schema_version": 1,
        "basis_v3_manifest_sha256": sha(V3 / "proposed_expanded_cohort_manifest.json"),
        "basis_v3_split_sha256": sha(V3 / "prospective_train_validation_splits.json"),
        "selection_uses_model_outcomes": False,
        "subjects": frozen})
    dump(OUT / "collision_identity_ledger_50.json", collision_ledger)
    dump(OUT / "original_validation_augmentation_105.json", augmentation_ledger)
    print("frozen", len(frozen), "collision subjects", len(collision_ledger), "augmented", len(augmentation_ledger))


def mirror_c(subject: dict, tag: str = "") -> tuple[Path, Path, dict]:
    fam, sid = key(subject)
    original = Path("/home/thilina-jayaranga/Documents/codeflaws" if fam == "Codeflaws" else "/home/thilina-jayaranga/Documents/IntroClass")
    mirror = OUT / "disposable_train_only_benchmarks" / hashlib.sha256((fam + ":" + sid + tag).encode()).hexdigest()[:20]
    if mirror.exists():
        raise RuntimeError("Disposable mirror already exists")
    if fam == "Codeflaws":
        selected = [Path(subject["buggy_program_path"]) if "buggy_program_path" in subject else Path(original / sid / f"{sid.split('-')[0]}-{sid.split('-')[1]}-{sid.split('-')[3]}.c"),
                    Path(subject["golden_program_path"]) if "golden_program_path" in subject else Path(original / sid / f"{sid.split('-')[0]}-{sid.split('-')[1]}-{sid.split('-')[4]}.c")]
        for x in subject["training"]:
            p = Path(x["input_path"])
            selected.extend([p, p.with_name(p.name.replace("input", "output"))])
    else:
        assignment, student, version = sid.split("/")
        selected = [original / assignment / student / version / f"{assignment}.c",
                    original / assignment / "tests" / f"{assignment}.c"]
        for x in subject["training"]:
            p = Path(x["input_path"])
            selected.extend([p, p.with_name(p.name.replace("in", "out"))])
    copied = {}
    for p in sorted(set(selected)):
        relative = p.relative_to(original)
        target = mirror / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        assert sha(p) == sha(target)
        copied[str(relative)] = sha(p)
    return mirror, original, copied


def mirror_quix(subject: dict, tag: str = "") -> tuple[Path, Path, dict]:
    sid = subject["subject_identifier"]
    original = Path("/home/thilina-jayaranga/Documents/QuixBugs")
    mirror = OUT / "disposable_train_only_benchmarks" / hashlib.sha256(("QuixBugs:" + sid + tag).encode()).hexdigest()[:20]
    if mirror.exists():
        raise RuntimeError("Disposable mirror already exists")
    copied = {}
    for folder in ("python_programs", "correct_python_programs"):
        p = original / folder / (sid + ".py")
        target = mirror / folder / p.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        assert sha(p) == sha(target)
        copied[str(p.relative_to(original))] = sha(p)
    source = original / "json_testcases" / (sid + ".json")
    lines = source.read_text().splitlines()
    indices = sorted(int(x["input_path"].rsplit("#", 1)[1]) for x in subject["training"])
    target = mirror / "json_testcases" / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines[i] for i in indices) + "\n")
    copied[str(source.relative_to(original))] = sha(source)
    return mirror, original, copied


def probe_one(subject: dict, split_sha: str, tag: str = "") -> dict:
    family, sid = key(subject)
    started = time.monotonic()
    slug = hashlib.sha256((family + ":" + sid + tag).encode()).hexdigest()[:20]
    output = OUT / "disposable_clean_evidence" / slug
    record = {"benchmark_family": family, "subject_identifier": sid,
              "split_freeze_sha256": split_sha, "output": str(output),
              "seed": 17, "run_id": "v4-nonfinal-" + slug,
              "whole_timeout_seconds": 60, "oracle_timeout_seconds": 2,
              "command": "export_evidence(subject, train_only_mirror, seed=17, timeout=60, oracle_timeout=2, fixed_f)",
              "result": None}
    try:
        if family == "QuixBugs":
            mirror, original, copied = mirror_quix(subject, tag)
            benchmark_type = "QuixBugs"
            build_root = None
        else:
            mirror, original, copied = mirror_c(subject, tag)
            benchmark_type = "Codeflaws" if family == "Codeflaws" else "IntroClass"
            build_root = OUT / "disposable_c_builds"
            spec = resolve_c_subject(benchmark_type, mirror, sid, build_root=build_root, require_binaries=False)
            build_c_subject(spec, timeout_seconds=30)
            record["build_manifest_sha256"] = sha(spec.build_dir / "build.json")
        record["original_root"] = str(original)
        record["mirror_root"] = str(mirror)
        record["copied_input_and_source_hashes"] = copied
        f = source_inputs(subject["protected_failing_input"])
        record["protected_f"] = list(f)
        export_evidence(subject=sid, benchmark=mirror, benchmark_type=benchmark_type,
                        output=output, seed=17, run_id=record["run_id"], timeout=60,
                        f=f, oracle_timeout=2, c_build_root=build_root)
        e = load_evidence(output)
        val = {source_inputs(x) for x in subject["validation"]}
        overlap = set(e.T) & val
        mutable = general_inputs(e.T, e.context)
        record.update({"result": "EVIDENCE_LOADED", "evidence_sha256": sha(output / "evidence.jsonl"),
                       "context_sha256": sha(output / "context.json"),
                       "training_count": len(e.T), "mutable_count": len(mutable),
                       "clean_labels": {"PASS": sum(x is Label.PASS for x in e.T.values()),
                                        "FAIL": sum(x is Label.FAIL for x in e.T.values())},
                       "protected_f_matches": tuple(e.context.f) == f,
                       "validation_overlap_count": len(overlap),
                       "validation_overlap_inputs": [list(x) for x in sorted(overlap)]})
        rates = []
        for rate in (.05, .10, .20):
            seed = derive_seed(17, "v4-nonfinal-noise", evidence_digest(e.T), rate)
            m = plan_noise(e.T, e.context, subject=sid, run_id=e.metadata["run_id"], rate=rate, seed=seed)
            replay = plan_noise(e.T, e.context, subject=sid, run_id=e.metadata["run_id"], rate=rate, seed=seed)
            applied = apply_manifest(e.T, e.context, m)
            rates.append({"requested_rate": rate, "requested_flips": m.number_requested,
                          "realized_flips": m.number_applied,
                          "realized_rate_over_mutable": m.number_applied / len(mutable) if mutable else None,
                          "realized_rate_over_all_training": m.number_applied / len(e.T),
                          "seed": seed, "deterministic_replay": m == replay,
                          "protected_unchanged": all(applied[x] == e.T[x] for x in set(e.T) - set(mutable)),
                          "training_identity_fixed": set(applied) == set(e.T)})
        record["noise_rates"] = rates
        record["three_distinct_realized_flip_counts"] = len({x["realized_flips"] for x in rates}) == 3
    except Exception as exc:
        record.update({"result": "PREFLIGHT_FAILED", "exception_type": type(exc).__name__,
                       "exception": str(exc), "failure_file": str(output / "failure.json") if (output / "failure.json").exists() else None})
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return record


def probes(limit: int | None) -> None:
    split_path = OUT / "prospective_validation_split_freeze.json"
    plan = json.loads(split_path.read_text())
    split_sha = sha(split_path)
    path = OUT / "bounded_clean_preflight_results.jsonl"
    done = {key(json.loads(line)) for line in path.read_text().splitlines()} if path.exists() else set()
    selected = plan["subjects"]
    assert len(selected) == 187  # Every proposed subject receives a new train-only preflight.
    n = 0
    for subject in selected:
        if key(subject) in done:
            continue
        record = probe_one(subject, split_sha)
        with path.open("a") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
        print(subject["benchmark_family"], subject["subject_identifier"], record["result"],
              record.get("validation_overlap_count"), record["elapsed_seconds"], flush=True)
        n += 1
        if limit is not None and n >= limit:
            break


def freeze_identity_amendments() -> None:
    """Replace added holdouts that v4 clean mutations reproduced; freeze before rerun."""
    base = json.loads((OUT / "prospective_validation_split_freeze.json").read_text())["subjects"]
    results = {key(x): x for x in (json.loads(z) for z in (OUT / "bounded_clean_preflight_results.jsonl").read_text().splitlines())}
    amendments = []
    for subject in base:
        result = results.get(key(subject))
        if not result or not result.get("validation_overlap_count"):
            continue
        assert subject["benchmark_family"].startswith("IntroClass"), key(subject)
        overlap = {tuple(x) for x in result["validation_overlap_inputs"]}
        assert all(x in {source_inputs(z) for z in subject["new_validation_from_original_train"]} for x in overlap)
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        e = load_evidence(Path(result["output"]))
        training = [dict(x) for x in subject["training"]]
        validation = [dict(x) for x in subject["validation"]]
        rejected = [x for x in validation if source_inputs(x) in overlap]
        validation = [x for x in validation if source_inputs(x) not in overlap]
        training.extend(rejected)
        replacements = []
        for item in rejected:
            choices = sorted((x for x in training if x["label"] == item["label"]
                              and source_inputs(x) not in e.T
                              and iid(x) != iid(subject["protected_failing_input"])), key=iid)
            if not choices:
                continue
            replacement = choices[0]
            training.remove(replacement)
            validation.append(replacement)
            replacements.append(replacement)
        amended = dict(subject)
        amended.update({"training": training, "validation": validation,
                        "new_validation_from_original_train": [x for x in subject["new_validation_from_original_train"] if x not in rejected] + replacements,
                        "training_labels": dict(Counter(x["label"] for x in training)),
                        "validation_labels": dict(Counter(x["label"] for x in validation)),
                        "identity_amendment_basis": "Only input overlap in v4 assessment clean T; no learner predictions or performance used",
                        "rejected_added_holdouts": rejected, "replacement_holdouts": replacements})
        assert not {source_inputs(x) for x in training} & {source_inputs(x) for x in validation}
        assert Counter(x["label"] for x in validation)["FAIL"] and Counter(x["label"] for x in validation)["PASS"]
        amendments.append(amended)
    lcs = next(x for x in base if x["subject_identifier"] == "longest_common_subsequence")
    prior = json.loads((V3 / "quix_lcs_historical_seed_plan.json").read_text())
    successful_f = tuple(prior["f"])
    assert prior["oracle_timeout_seconds"] == 2 and prior["whole_timeout_seconds"] == 60
    returned = next(x for x in lcs["validation"] if source_inputs(x) == successful_f)
    alternative_fail = next(x for x in lcs["training"] if source_inputs(x) == ("TATAGC", "TAGCAG"))
    lcs_amended = dict(lcs)
    lcs_amended["training"] = [x for x in lcs["training"] if x != alternative_fail] + [returned]
    lcs_amended["validation"] = [x for x in lcs["validation"] if x != returned] + [alternative_fail]
    lcs_amended["protected_failing_input"] = returned
    lcs_amended["new_validation_from_original_train"] = [x for x in lcs["new_validation_from_original_train"] if x != returned] + [alternative_fail]
    lcs_amended["training_labels"] = dict(Counter(x["label"] for x in lcs_amended["training"]))
    lcs_amended["validation_labels"] = dict(Counter(x["label"] for x in lcs_amended["validation"]))
    lcs_amended["identity_amendment_basis"] = "Use v3 independently verified original failing seed after v4 initial seed timeout; swap extra original FAIL before fresh clean generation"
    lcs_amended["rejected_added_holdouts"] = [returned]
    lcs_amended["replacement_holdouts"] = [alternative_fail]
    assert not {source_inputs(x) for x in lcs_amended["training"]} & {source_inputs(x) for x in lcs_amended["validation"]}
    amendments.append(lcs_amended)
    dump(OUT / "prospective_identity_amendments_before_rerun.json", {
        "status": "DRAFT_NOT_APPROVED", "basis_split_sha256": sha(OUT / "prospective_validation_split_freeze.json"),
        "basis_first_preflight_sha256": sha(OUT / "bounded_clean_preflight_results.jsonl"),
        "selection_uses_model_outcomes": False, "subjects": amendments})
    print("identity amendments frozen", len(amendments), "replacements", sum(len(x["replacement_holdouts"]) for x in amendments))


def probe_amendments() -> None:
    path = OUT / "prospective_identity_amendments_before_rerun.json"
    split_sha = sha(path)
    subjects = json.loads(path.read_text())["subjects"]
    target = OUT / "amended_clean_preflight_results.jsonl"
    done = {key(json.loads(line)) for line in target.read_text().splitlines()} if target.exists() else set()
    for subject in subjects:
        if key(subject) in done:
            continue
        result = probe_one(subject, split_sha, "-amended")
        with target.open("a") as f:
            f.write(json.dumps(result, sort_keys=True) + "\n")
        print(subject["benchmark_family"], subject["subject_identifier"], result["result"],
              result.get("validation_overlap_count"), result["elapsed_seconds"], flush=True)


def freeze_rate_alias_candidates() -> None:
    """Recheck the 13 v3 clean-ready subjects omitted solely for dose aliasing."""
    inventory = json.loads((V3 / "subject_readiness_inventory_348.json").read_text())
    old_manifest = {key(x) for x in json.loads((V3 / "proposed_expanded_cohort_manifest.json").read_text())["subjects"]}
    old_splits = {key(x): x for x in json.loads((V3 / "prospective_train_validation_splits.json").read_text())["subjects"]}
    chosen = [x for x in inventory if x["clean_evidence_ready"] and key(x) not in old_manifest]
    assert len(chosen) == 13
    rows = []
    for item in chosen:
        assert item["technically_ready"] and not item["noise_ready"] and not item["distinct_realized_flip_counts"]
        split = old_splits[key(item)]
        train = [dict(x) for x in split["training"]]
        validation = [dict(x) for x in split["validation"]]
        added = []
        if len(validation) == 2:
            for label in ("FAIL", "PASS"):
                choices = sorted((x for x in train if x["label"] == label and x != split["protected_failing_input"]), key=iid)
                if choices:
                    added.append(choices[0])
                    train.remove(choices[0])
            validation += added
        assert not {source_inputs(x) for x in train} & {source_inputs(x) for x in validation}
        rows.append({"benchmark_family": item["benchmark_family"], "subject_identifier": item["subject_identifier"],
                     "original_paper_membership": item["original_paper_membership"],
                     "v3_tier": "CONDITIONAL_RATE_ALIAS", "buggy_sha256": item["buggy_sha256"],
                     "golden_sha256": item["golden_sha256"], "original_suite_sha256": item["original_test_suite_sha256"],
                     "protected_failing_input": split["protected_failing_input"],
                     "training": train, "validation": validation, "removed_validation": [],
                     "new_validation_from_original_train": added,
                     "training_labels": dict(Counter(x["label"] for x in train)),
                     "validation_labels": dict(Counter(x["label"] for x in validation)),
                     "conditional_requirements": ["Researcher decision on requested 5% and 10% rates that realize the same flip count; report both requested and realized rates"],
                     "rule": "v3 fixed original split; add one original case per available validation class before new train-only evidence"})
    dump(OUT / "prospective_rate_alias_extension_freeze.json", {
        "status": "DRAFT_NOT_APPROVED", "basis_v3_inventory_sha256": sha(V3 / "subject_readiness_inventory_348.json"),
        "basis_v3_split_sha256": sha(V3 / "prospective_train_validation_splits.json"),
        "selection_uses_model_outcomes": False, "subjects": rows})
    print("rate alias extension frozen", len(rows))


def probe_rate_alias_candidates() -> None:
    path = OUT / "prospective_rate_alias_extension_freeze.json"
    target = OUT / "rate_alias_clean_preflight_results.jsonl"
    done = {key(json.loads(line)) for line in target.read_text().splitlines()} if target.exists() else set()
    for subject in json.loads(path.read_text())["subjects"]:
        if key(subject) in done:
            continue
        result = probe_one(subject, sha(path), "-rate-alias")
        with target.open("a") as f:
            f.write(json.dumps(result, sort_keys=True) + "\n")
        print(subject["benchmark_family"], subject["subject_identifier"], result["result"],
              result.get("validation_overlap_count"), result.get("three_distinct_realized_flip_counts"),
              result["elapsed_seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["freeze", "probes", "freeze-amendments", "probe-amendments",
                                           "freeze-rate-aliases", "probe-rate-aliases"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.action == "freeze":
        freeze()
    elif args.action == "probes":
        probes(args.limit)
    elif args.action == "freeze-amendments":
        freeze_identity_amendments()
    elif args.action == "probe-amendments":
        probe_amendments()
    elif args.action == "freeze-rate-aliases":
        freeze_rate_alias_candidates()
    else:
        probe_rate_alias_candidates()
