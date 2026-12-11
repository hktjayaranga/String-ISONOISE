"""Read-only reconciliation of frozen packages, 13 final units, and a proposed grid slice.

Writes only additive assessment receipts in this directory. It never launches a
scientific worker or mutates accepted evidence.
"""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.expanded_v10.verification import audit_completed
from tools.expanded_v11.common import digest

ROOT = Path(__file__).resolve().parents[2]
ASSESS = ROOT / "assessments/final-experiment-95-v1-20261106"
HERE = Path(__file__).resolve().parent
RESULTS = ROOT / "results/expanded-fixed-v9/v11/final-selection-95-v1-20261106"
RATES = (0.05, 0.1, 0.2)
SEEDS = (101, 202, 303)
FAMILIES = ("Codeflaws", "IntroClass Syllables", "IntroClass Checksum", "QuixBugs")


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def identity(value):
    return tuple(value)


def main():
    accepted_path = ROOT / "assessments/final-production-review-20261106/PROPOSED_ACCEPTED_DATASET_MANIFEST.json"
    assert sha(accepted_path) == "1fec49acbb0da089d71a59ea11c6af8786a0c71076bcc886ede1566232b1f45b"
    accepted = read(accepted_path)
    packages = read(ASSESS / "accepted_production_dataset_95_PENDING.json")["subjects"]
    grid = read(ASSESS / "unit_manifest_8550_PENDING.json")["units"]
    receipt = read(ASSESS / "FINITE_12_INDEPENDENT_VERIFICATION_v1.json")
    batch = read(ASSESS / "next_finite_batch_12_v1_PENDING.json")
    package_map = {(s["family"], s["subject_id"]): s for s in packages}
    accepted_map = {(s["benchmark_family"], s["subject_identifier"]): s for s in accepted["subjects"]}
    assert len(package_map) == len(accepted_map) == 95
    assert set(package_map) == set(accepted_map)
    assert len(grid) == 8550 and len({u["unit_id"] for u in grid}) == 8550
    assert len(receipt["units"]) == len(batch["unit_ids"]) == 12
    assert [u["unit_id"] for u in receipt["units"]] == batch["unit_ids"]

    validation = []
    artifact_count = 0
    for key, pkg in package_map.items():
        frozen = accepted_map[key]["frozen_selected_subject"]
        assert sha(frozen["buggy_program_path"]) == frozen["buggy_sha256"]
        assert sha(frozen["golden_program_path"]) == frozen["golden_sha256"]
        assert pkg["package_manifest_sha256"] == accepted_map[key]["production"]["package_manifest_sha256"]
        assert pkg["split_sha256"] == accepted_map[key]["production"]["source_split_sha256"]
        assert digest(pkg["validation"]) == pkg["validation_sha256"]
        assert sha(Path(pkg["producer_provenance"]["package"]) / "package_manifest.json") == pkg["package_manifest_sha256"]
        for item in pkg["artifacts"]:
            assert sha(item["path"]) == item["sha256"], item["path"]
            artifact_count += 1
        labels = Counter(v["label"] for v in pkg["validation"])
        assert set(labels) == {"Pass", "Fail"}
        ids = [identity(v["input"]) for v in pkg["validation"]]
        assert len(ids) == len(set(ids))
        assert set(ids) == {identity(v) for v in pkg["receipt"]["validation_inputs"]}
        assert not set(ids) & {identity(v) for v in pkg["receipt"]["training_inputs"]}
        training_path = Path(pkg["evidence"]) / "evidence.jsonl"
        training_rows = [json.loads(line) for line in training_path.read_text().splitlines()]
        training_ids = [identity(v["input"]) for v in training_rows]
        assert len(training_ids) == len(set(training_ids))
        assert not set(ids) & set(training_ids)
        assert {v["label"] for v in training_rows} <= {"Pass", "Fail"}
        validation.append(dict(family=key[0], subject_id=key[1],
                               configuration_identity=frozen["configuration_identity"],
                               total=len(ids), pass_count=labels["Pass"], fail_count=labels["Fail"],
                               minority_count=min(labels.values()), validation_sha256=pkg["validation_sha256"],
                               package_manifest_sha256=pkg["package_manifest_sha256"]))
    validation.sort(key=lambda x: (x["family"], x["configuration_identity"], x["subject_id"]))

    dirs = sorted(p for p in RESULTS.iterdir() if p.is_dir() and (p / "completion.json").exists())
    first_id = "aa036ed2f57acacf97a5e60941c355c3b861e3923ca5421179bf1f312de11411"
    expected_ids = {first_id, *batch["unit_ids"]}
    assert len(dirs) == 13 and {p.name for p in dirs} == expected_ids
    receipt_by_id = {u["unit_id"]: u for u in receipt["units"]}
    grid_map = {x["unit_id"]: x for x in grid}
    final_units = []
    for folder in dirs:
        complete = read(folder / "completion.json")
        assert complete["status"] == "COMPLETED" and complete["unit_id"] == folder.name
        for item in complete["artifacts"]:
            assert sha(item["path"]) == item["sha256"], item["path"]
        if folder.name == first_id:
            assert sha(folder / "completion.json") == "4cfac2c7ff9cee4705374e3d870ddd39f6bdde57a9e9f8db9125746ed7da419c"
        else:
            prior = receipt_by_id[folder.name]
            for name, key in (("completion.json", "completion_sha256"), ("result.json", "result_sha256"),
                              ("raw_evidence_bundle.json", "raw_sha256")):
                assert sha(folder / name) == prior[key]
        assert audit_completed(folder)["status"] == "PASS"
        result = read(folder / "result.json")
        raw = read(folder / "raw_evidence_bundle.json")
        g = grid_map[folder.name]
        assert result["unit_id"] == folder.name
        assert result["requested_rate"] == g["rate"] and result["seed"] == g["seed"]
        key = (g["family"], g["subject_id"])
        frozen = accepted_map[key]["frozen_selected_subject"]
        assert result["family"] == g["family"] and result["subject_id"] == g["subject_id"]
        assert result["source_sha256"] == frozen["buggy_sha256"]
        assert result["reference_sha256"] == frozen["golden_sha256"]
        assert result["validation_sha256"] == package_map[key]["validation_sha256"]
        truth = {identity(v["input"]): v["label"] for v in raw["validation"]}
        assert len(truth) == len(raw["validation"])
        assert set(truth) == {identity(v["input"]) for v in package_map[key]["validation"]}
        assert not set(truth) & {identity(v["input"]) for v in raw["clean_training"]}
        assert all(not set(truth) & {identity(v) for v in raw["queries"][c]} for c in ("RND", "SISON"))
        confusion = {}
        for name in ("NC", "RND", "SISON", "FULL"):
            pred = {identity(v["input"]): v["label"] for v in raw["validation_predictions"][name]}
            assert set(pred) == set(truth)
            counts = Counter((true, pred[x]) for x, true in truth.items())
            correct = counts[("Pass", "Pass")] + counts[("Fail", "Fail")]
            assert correct == sum(result["conditions"][name]["recovery"][label]["tp"]
                                  for label in ("PASS", "FAIL"))
            for label, tp0, fp0, fn0 in (("PASS", counts[("Pass", "Pass")], counts[("Fail", "Pass")],
                                         counts[("Pass", "Fail")]),
                                        ("FAIL", counts[("Fail", "Fail")], counts[("Pass", "Fail")],
                                         counts[("Fail", "Pass")])):
                observed = result["conditions"][name]["recovery"][label]
                assert (tp0, fp0, fn0) == tuple(observed[k] for k in ("tp", "fp", "fn"))
                p0 = tp0 / (tp0 + fp0) if tp0 + fp0 else None
                r0 = tp0 / (tp0 + fn0) if tp0 + fn0 else None
                f10 = 2 * p0 * r0 / (p0 + r0) if p0 is not None and r0 is not None and p0 + r0 else 0.0
                assert (p0 is None and observed["precision"] is None) or p0 == observed["precision"]
                assert (r0 is None and observed["recall"] is None) or r0 == observed["recall"]
                assert (f10 is None and observed["f1"] is None) or abs(f10 - observed["f1"]) < 1e-12
            confusion[name] = {"PP": counts[("Pass", "Pass")], "PF": counts[("Pass", "Fail")],
                               "FP": counts[("Fail", "Pass")], "FF": counts[("Fail", "Fail")]}
        flipped = {identity(v["input"]) for v in raw["corruption_manifest"]["selected"]}
        suspicious = {identity(v) for v in raw["predicted_noisy"]}
        assert {identity(v) for v in raw["queries"]["SISON"]} <= suspicious
        tp, fp, fn = len(flipped & suspicious), len(suspicious - flipped), len(flipped - suspicious)
        assert (tp, fp, fn) == tuple(result["conditions"]["SISON"]["detection"][k] for k in ("tp", "fp", "fn"))
        p = tp / (tp + fp) if tp + fp else None
        r = tp / (tp + fn) if tp + fn else None
        f1 = 2 * p * r / (p + r) if p is not None and r is not None and p + r else 0.0
        detection = result["conditions"]["SISON"]["detection"]
        assert p == detection["precision"] and r == detection["recall"] and abs(f1 - detection["f1"]) < 1e-12
        assert len(flipped) == raw["corruption_manifest"]["number_applied"]
        assert len(raw["queries"]["SISON"]) == len(raw["queries"]["RND"])
        dirs_count = Counter((v["old"], v["new"]) for v in raw["corruption_manifest"]["selected"])
        final_units.append(dict(unit_id=folder.name, family=g["family"], subject_id=g["subject_id"],
                                rate=g["rate"], seed=g["seed"], phase="FIRST" if folder.name == first_id else "FINITE_12",
                                completion_sha256=sha(folder / "completion.json"), result_sha256=sha(folder / "result.json"),
                                raw_sha256=sha(folder / "raw_evidence_bundle.json"), validation_count=len(truth),
                                validation_pass=sum(v == "Pass" for v in truth.values()),
                                validation_fail=sum(v == "Fail" for v in truth.values()),
                                detection=dict(tp=tp, fp=fp, fn=fn),
                                flip_directions={"PASS_TO_FAIL": dirs_count[("Pass", "Fail")],
                                                 "FAIL_TO_PASS": dirs_count[("Fail", "Pass")]},
                                queries={c: len(raw["queries"][c]) for c in ("RND", "SISON")},
                                corrected={c: result["conditions"][c]["corrected_noisy"] for c in ("RND", "SISON")},
                                confusion=confusion))

    # Prospective choice uses only accepted identities, configuration IDs, frozen
    # grid membership, and pre-execution 90-assignment package evidence.
    used_subjects = {(u["family"], u["subject_id"]) for u in final_units}
    used_configs = {accepted_map[k]["frozen_selected_subject"]["configuration_identity"] for k in used_subjects}
    grid_by_key = {(u["family"], u["subject_id"], u["rate"], u["seed"]): u for u in grid}
    matched = []
    matched_subjects = []
    for family in FAMILIES:
        eligible = []
        for row in validation:
            key = (row["family"], row["subject_id"])
            if row["family"] != family or key in used_subjects or row["configuration_identity"] in used_configs:
                continue
            pkg = package_map[key]
            artifacts = [x for x in pkg["artifacts"] if Path(x["path"]).name in
                         ("noise_90.json", "all_90_noise_replay.json")]
            if len(artifacts) != 1:
                continue
            noise = read(artifacts[0]["path"])
            if noise["status"] != "PASS" or noise["units_checked"] != 90:
                continue
            noise_by_key = {(x["requested_rate"], x["base_seed"]): x for x in noise["units"]}
            if any((rate, seed) not in noise_by_key or (family, row["subject_id"], rate, seed) not in grid_by_key
                   for rate in RATES for seed in SEEDS):
                continue
            eligible.append((row["configuration_identity"], row["subject_id"], row, artifacts[0], noise_by_key))
        assert eligible, family
        config, subject, row, evidence, by_key = min(eligible, key=lambda x: (x[0], x[1]))
        matched_subjects.append(dict(family=family, subject_id=subject, configuration_identity=config,
                                     validation_count=row["total"], validation_pass=row["pass_count"],
                                     validation_fail=row["fail_count"], package_manifest_sha256=row["package_manifest_sha256"],
                                     noise_evidence_path=evidence["path"], noise_evidence_sha256=evidence["sha256"],
                                     eligible_candidate_count=len(eligible)))
        for rate in RATES:
            for seed in SEEDS:
                g = grid_by_key[(family, subject, rate, seed)]
                n = by_key[(rate, seed)]
                assert g["unit_id"] not in expected_ids
                assert not (RESULTS / g["unit_id"]).exists()
                matched.append(dict(**g, configuration_identity=config, noise_evidence_sha256=evidence["sha256"],
                                    source_sha256=accepted_map[(family, subject)]["frozen_selected_subject"]["buggy_sha256"],
                                    reference_sha256=accepted_map[(family, subject)]["frozen_selected_subject"]["golden_sha256"],
                                    validation_sha256=row["validation_sha256"],
                                    package_manifest_sha256=row["package_manifest_sha256"],
                                    noise_seed=n["noise_seed"], actual_flips=n["actual_flips"],
                                    mutable_count=n["mutable_count"], dose_alias_in_repetition=n.get("dose_alias_in_repetition")))
    assert len(matched) == 36 and len({u["unit_id"] for u in matched}) == 36
    assert len({s["configuration_identity"] for s in matched_subjects}) == 4

    with (HERE / "VALIDATION_95_INVENTORY_v1.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(validation[0])); writer.writeheader(); writer.writerows(validation)
    report = dict(schema_version="1.0", scope="READ_ONLY_RESUMPTION_20261123",
                  accepted_manifest_sha256=sha(accepted_path), accepted_subjects=95,
                  package_artifact_hashes_verified=artifact_count, validation=validation,
                  completed_units=final_units, matched_subjects=matched_subjects,
                  matched_units=matched)
    (HERE / "FRESH_RAW_RECONCILIATION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    proposal = dict(schema_version="1.0", status="PROPOSED_NOT_AUTHORIZED", purpose="EXPLORATORY_MATCHED_FINITE_BATCH",
                    accepted_manifest_sha256=sha(accepted_path),
                    frozen_grid_sha256=sha(ASSESS / "unit_manifest_8550_PENDING.json"),
                    resource_policy_sha256="e4fe2a57b6660c9f37374bb545076cc7103af2b021a92649adb4403b5ae7acab",
                    selection_rule="For each family, among accepted subjects with no completed final unit and no previously executed configuration, complete 90-assignment package noise evidence and all nine requested grid cells, choose the lexicographically smallest (configuration_identity, subject_id); order family, rate 0.05/0.10/0.20, seed 101/202/303.",
                    completed_unit_exclusions=sorted(expected_ids), subjects=matched_subjects, unit_count=36, units=matched,
                    execution_authorized=False)
    (HERE / "RECONSTRUCTED_MATCHED_36_PROPOSAL.json").write_text(json.dumps(proposal, indent=2, sort_keys=True) + "\n")
    print(json.dumps(dict(accepted_subjects=95, package_artifact_hashes_verified=artifact_count,
                          completed_units=len(final_units), validation_count_range=[min(x["total"] for x in validation),
                          max(x["total"] for x in validation)], matched_subjects=matched_subjects,
                          matched_units=len(matched)), indent=2))


if __name__ == "__main__":
    main()
