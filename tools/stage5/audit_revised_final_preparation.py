"""Independent, read-only audit of a future reserved-final preparation package.

The audit reconstructs the grid and every noise assignment from verified clean
evidence. It never dispatches a worker or grants final execution approval.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.exceptions import ConfigurationError, InfeasibleNoise
from string_isonoise.experiment.noise_injection import apply_manifest, plan_noise
from string_isonoise.grammar2fix.dfa_adapter import upstream_root, verify_upstream
from string_isonoise.io import evidence_digest, json_value, read_json
from string_isonoise.models import Correction, Label, NoiseManifest, canonical_id
from string_isonoise.randomness import derive_seed
from string_isonoise.oracle.c_trusted_oracle import c_test_files, resolve_c_subject
from string_isonoise.runtime_environment import validate_runtime_environment
from string_isonoise.stage4.common import digest
from string_isonoise.stage4.campaign import check_completion
from string_isonoise.stage4.verification import structural, verify_repeat
from string_isonoise.stage5.handoff import subject_key
from tools.stage5 import revised_final_preparation as prep
from tools.stage5 import revised_final_protocol_gate as gate


def require(condition, reason):
    if not condition:
        raise ConfigurationError(reason)


def _canonical(value):
    return (json.dumps(json_value(value), sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def _fingerprint(value):
    return sha256(json.dumps(json_value(value), sort_keys=True).encode()).hexdigest()


def _dependency_identity():
    environment = validate_runtime_environment()
    root = upstream_root()
    manifest_hash = digest(root.parent / "grammar2fix.sha256.json")
    require(manifest_hash == "ca0aff1625e88b1412b06eddff508c92bac08172af8c3166b3d8d3acdc527d0f",
            "Pinned Grammar2Fix manifest changed")
    verify_upstream(root)
    return {"runtime_environment": environment,
            "grammar2fix_manifest_sha256": manifest_hash}


def _regular_json(path):
    raw = gate._regular_bytes(path)
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError(f"Malformed preparation JSON: {path}") from exc
    require(raw == _canonical(value), f"Noncanonical preparation JSON: {path}")
    return value, raw


@dataclass(frozen=True)
class AuditedRun:
    binding: dict
    training: dict
    context: object


def verify_bound_runs_independent(metadata):
    """Rebind Stage 4 evidence without calling the preparation verifier.

    Shared Stage 4 structural, completion, replay and C identity readers are
    read-only source-of-truth dependencies; this function checks their results
    against the pinned handoff and current C files independently.
    """
    final = gate.validate_subject_metadata(metadata)
    handoff_raw = gate._regular_bytes(metadata["stage4_handoff"])
    require(sha256(handoff_raw).hexdigest() == metadata["stage4_handoff_sha256"],
            "Independent Stage 4 handoff identity changed")
    try:
        entries = json.loads(handoff_raw.decode("utf-8"),
                             object_pairs_hook=gate._unique_pairs,
                             parse_constant=gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed Stage 4 handoff") from exc
    require(isinstance(entries, list), "Invalid Stage 4 handoff")
    indexed = {subject_key(entry): entry for entry in entries}
    require(len(indexed) == len(entries) and set(final) <= set(indexed),
            "Independent Stage 4 handoff is incomplete or duplicated")
    verified = {}
    for key in final:
        entry = indexed[key]
        settings = metadata["subject_bindings"][key]
        evidence_path = Path(entry["evidence"])
        require(entry["settings"] == settings and
                evidence_path.resolve() == Path(metadata["runs"][key][0]["evidence"]).resolve() and
                evidence_path.resolve() == Path(settings["evidence"]).resolve(),
                "Independent baseline evidence binding changed")
        completion_path = Path(entry["completion_manifest"])
        require(completion_path.resolve() == evidence_path.parent / "completion.json" and
                digest(completion_path) == entry["completion_sha256"],
                "Independent Stage 4 completion receipt changed")
        completion = read_json(completion_path)
        check_completion(evidence_path.parent, completion["campaign_identity"])
        status = read_json(evidence_path.parent / "status.json")
        require(status.get("status") == "EVIDENCE_VERIFIED" and
                status.get("subject_id") == entry["subject_id"] and
                status.get("benchmark") == entry["benchmark"],
                "Independent Stage 4 completion status changed")
        audit_path = Path(entry["independent_audit"])
        audit = read_json(audit_path)
        receipt = read_json(audit_path.parent / "receipt.json")
        require(audit.get("outcome") == "PASS" and
                digest(audit_path) == receipt.get("result_sha256") and
                digest(audit_path.parent / "execution.log") == receipt.get("log_sha256") and
                audit.get("details", {}).get("handoff") ==
                {k: v for k, v in entry.items() if k != "independent_audit"},
                "Independent Stage 4 audit provenance changed")
        record, _ = structural(evidence_path, settings["benchmark_type"],
                               settings["subject"], settings["seed"])
        verify_repeat(evidence_path, evidence_path.parent / "repeat")
        saved = record.metadata["benchmark_identity"]
        require(saved == entry["source_reference_identity"] and
                record.metadata["run_id"] and
                Path(record.metadata["benchmark_path"]).resolve() ==
                Path(settings["benchmark"]).resolve(),
                "Independent baseline identity changed")
        request = read_json(evidence_path / "request.json")
        require(request.get("seed") == settings["seed"] and
                request.get("online_rate") == 0 and
                request.get("noise_seed") is None and
                request.get("oracle_timeout") == settings["oracle_execution_timeout_seconds"] and
                request.get("c_kill_grace_seconds") == settings["c_kill_grace_seconds"] and
                request.get("c_build_root") == settings["c_build_root"],
                "Independent clean baseline request changed")
        spec = resolve_c_subject(settings["benchmark_type"], Path(settings["benchmark"]),
                                 settings["subject"], build_root=settings["c_build_root"],
                                 kill_grace_seconds=settings["c_kill_grace_seconds"])
        live = spec.identity()
        old_execution, new_execution = saved["execution"], live["execution"]
        old_watchdog = {"watchdog_path": "/usr/bin/timeout",
                        "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02"}
        new_watchdog = {"watchdog_path": "/usr/bin/gnutimeout",
                        "watchdog_sha256": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766"}
        strip_allowed = lambda row: {k: v for k, v in row.items()
                                     if k not in ("watchdog_path", "watchdog_sha256", "platform")}
        require(all(old_execution.get(k) == v for k, v in old_watchdog.items()) and
                all(new_execution.get(k) == v for k, v in new_watchdog.items()) and
                old_execution.get("platform") ==
                "Linux-7.0.0-38-generic-x86_64-with-glibc2.43" and
                new_execution.get("platform") ==
                "Linux-7.0.0-42-generic-x86_64-with-glibc2.43" and
                strip_allowed(old_execution) == strip_allowed(new_execution) and
                all(saved.get(k) == live.get(k) for k in ("sha256", "build", "family", "subject")),
                "Independent C source, build, platform or watchdog identity changed")
        candidates = tuple(dict.fromkeys((path.read_text(encoding="utf-8").rstrip("\n"),)
                                         for path, _ in c_test_files(spec)))
        held_out = tuple(x for x in candidates if x not in record.T)
        require(candidates and held_out, "Independent held-out validation is empty")
        binding = {"subject_key": key, "run_id": record.metadata["run_id"],
                   "evidence_path": str(evidence_path.resolve()),
                   "evidence_sha256": evidence_digest(record.T),
                   "completion_sha256": entry["completion_sha256"],
                   "stage4_audit_sha256": digest(audit_path),
                   "stage4_handoff_sha256": metadata["stage4_handoff_sha256"],
                   "validation_candidate_inputs_sha256": _fingerprint([list(x) for x in candidates]),
                   "validation_candidate_count": len(candidates),
                   "heldout_validation_inputs_sha256": _fingerprint([list(x) for x in held_out]),
                   "heldout_validation_count": len(held_out),
                   "validation_overlap_removed": len(candidates) - len(held_out),
                   "historical_watchdog_sha256": old_watchdog["watchdog_sha256"],
                   "live_watchdog_sha256": new_watchdog["watchdog_sha256"],
                   "benchmark_identity_sha256": _fingerprint(saved)}
        verified[key] = AuditedRun(binding, record.T, record.context)
    return verified


def require_preparation_approval_independent():
    def read_approval(path):
        raw = gate._regular_bytes(path)
        try:
            record = json.loads(raw.decode("utf-8"), object_pairs_hook=gate._unique_pairs,
                                parse_constant=gate._reject_json_constant)
        except (ValueError, UnicodeError) as exc:
            raise ConfigurationError("Malformed independent preparation authorization") from exc
        return record, sha256(raw).hexdigest()

    predecessor, predecessor_hash = read_approval(prep.PREPARATION_APPROVAL)
    require(predecessor_hash ==
            "a07292d33f3c9d85d820a1f10b27ff1a347a28360fa2275bd615ca426ae9ef4b",
            "Original preparation approval changed")
    original_bindings = {"protocol_sha256": gate.PROTOCOL_SHA256,
                "protocol_approval_sha256": gate.APPROVAL_SHA256,
                "phase1_gate_sha256": prep.PHASE1_GATE_SHA256,
                "development_parameter_freeze_sha256": gate.DEVELOPMENT_FREEZE_SHA256,
                "development_scientific_source_identity": gate.DEVELOPMENT_SOURCE_IDENTITY,
                "preparation_code_sha256":
                "ba5302c59e4a2ef4e191c728a711563bc64fc5eff67cbfe9aa1aeb86e7214969",
                "independent_auditor_sha256":
                "0c0de9b6062c3bfd4854ce31b1e77e3e1a3fd417996ef873be51f373cb89194d",
                "output": str(gate.ROOT / "results/stage5/g2f600/revised-reserved-final-preparation")}
    original_statement = (
        "I approve create-only preparation of the revised Stage 5 reserved-final "
        "3,960-unit evidence package, without executing any unit, using preparation "
        f"code SHA-256 {original_bindings['preparation_code_sha256']} and independent auditor "
        f"SHA-256 {original_bindings['independent_auditor_sha256']}, bound to approved protocol "
        f"SHA-256 {original_bindings['protocol_sha256']} and Phase 1 gate SHA-256 "
        f"{original_bindings['phase1_gate_sha256']}. This authorizes preparation only; "
        "it does not authorize reserved-final execution.")
    require(isinstance(predecessor, dict) and set(predecessor) ==
            {"schema_version", "status", "approved_by", "source", "statement",
             "scope", "bindings"} and
            type(predecessor["schema_version"]) is int and predecessor["schema_version"] == 1 and
            predecessor["status"] == "APPROVED_REVISED_STAGE5_FINAL_PREPARATION_ONLY" and
            predecessor["approved_by"] == "researcher" and
            predecessor["source"] == "direct user message in this chat" and
            predecessor["scope"] == "revised-stage5-reserved-final-preparation-only; no experiment execution" and
            predecessor["bindings"] == original_bindings and
            predecessor["statement"] == original_statement,
            "Original preparation approval no longer validates independently")

    successor, successor_hash = read_approval(prep.SUCCESSOR_PREPARATION_APPROVAL)
    bindings = {**original_bindings,
                "preparation_code_sha256": sha256(gate._regular_bytes(Path(prep.__file__))).hexdigest(),
                "independent_auditor_sha256": sha256(gate._regular_bytes(Path(__file__))).hexdigest(),
                "output": str(prep.FINAL_PREPARATION),
                "predecessor_approval_sha256": predecessor_hash,
                "historical_platform": "Linux-7.0.0-38-generic-x86_64-with-glibc2.43",
                "live_platform": "Linux-7.0.0-42-generic-x86_64-with-glibc2.43",
                "historical_watchdog": {
                    "watchdog_path": "/usr/bin/timeout",
                    "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02"},
                "live_watchdog": {
                    "watchdog_path": "/usr/bin/gnutimeout",
                    "watchdog_sha256": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766"}}
    statement = (
        "I approve create-only revised Stage 5 reserved-final preparation using "
        f"preparation code SHA-256 {bindings['preparation_code_sha256']} and independent "
        f"auditor SHA-256 {bindings['independent_auditor_sha256']}, succeeding immutable "
        f"preparation approval SHA-256 {bindings['predecessor_approval_sha256']}. "
        f"Only the recorded C platform transition from {bindings['historical_platform']} "
        f"to {bindings['live_platform']} is permitted in addition to the separately bound "
        "historical uutils and live GNU watchdog identities. All other C identities "
        "remain strictly checked. This authorizes preparation only and does not "
        "authorize reserved-final execution.")
    require(isinstance(successor, dict) and set(successor) ==
            {"schema_version", "status", "approved_by", "source", "statement",
             "scope", "bindings"} and
            type(successor["schema_version"]) is int and successor["schema_version"] == 1 and
            successor["status"] ==
            "APPROVED_REVISED_STAGE5_FINAL_PREPARATION_KERNEL_TRANSITION_ONLY" and
            successor["approved_by"] == "researcher" and
            successor["source"] == "direct user message in this chat" and
            successor["scope"] ==
            "revised-stage5-reserved-final-preparation-only; no experiment execution" and
            successor["bindings"] == bindings and
            successor["statement"] == statement,
            "Independent successor preparation authorization rejected")
    return successor_hash


def _identity(binding, rate, repetition, seed):
    return {
        "subject_key": binding["subject_key"], "run_id": binding["run_id"],
        "evidence_sha256": binding["evidence_sha256"],
        "completion_sha256": binding["completion_sha256"],
        "stage4_audit_sha256": binding["stage4_audit_sha256"],
        "stage4_handoff_sha256": binding["stage4_handoff_sha256"],
        "validation_candidate_inputs_sha256": binding["validation_candidate_inputs_sha256"],
        "validation_candidate_count": binding["validation_candidate_count"],
        "heldout_validation_inputs_sha256": binding["heldout_validation_inputs_sha256"],
        "heldout_validation_count": binding["heldout_validation_count"],
        "validation_overlap_removed": binding["validation_overlap_removed"],
        "benchmark_identity_sha256": binding["benchmark_identity_sha256"],
        "historical_watchdog_sha256": binding["historical_watchdog_sha256"],
        "live_watchdog_sha256": binding["live_watchdog_sha256"],
        "requested_rate": rate, "repetition_index": repetition, "base_seed": seed,
        "N": 30, "D": 22, "conditions": ["NC", "RND", "SISON", "FULL"],
        "whole_unit_timeout_seconds": 900, "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "approved_protocol_sha256": gate.PROTOCOL_SHA256,
        "protocol_approval_sha256": gate.APPROVAL_SHA256,
        "development_parameter_freeze_sha256": gate.DEVELOPMENT_FREEZE_SHA256,
        "development_scientific_source_identity": gate.DEVELOPMENT_SOURCE_IDENTITY,
    }


def audit_package(output, config, runs, *, approval_sha256=None):
    """Rebuild expected identities and manifests; trust neither plan nor index."""
    output = Path(output)
    require(output.is_dir() and not output.is_symlink(), "Missing final preparation directory")
    index, index_raw = _regular_json(output / "package-index.json")
    plan, plan_raw = _regular_json(output / "experiment-plan.json")
    require(index.get("schema_version") == 1 and
            index.get("status") == "PREPARED_REQUIRES_INDEPENDENT_AUDIT" and
            index.get("execution_authorized") is False and
            index.get("phase1_gate_sha256") == prep.PHASE1_GATE_SHA256 and
            index.get("preparation_code_sha256") == digest(Path(prep.__file__)) and
            index.get("preparation_approval_sha256") == approval_sha256 and
            index.get("plan_sha256") == sha256(plan_raw).hexdigest(),
            "Incomplete or altered final preparation index")
    require(plan.get("schema_version") == 1 and
            plan.get("status") == "PREPARATION_ONLY_NOT_EXECUTION_AUTHORIZATION" and
            plan.get("configuration") == config and
            plan.get("dependencies") == _dependency_identity() and
            plan.get("planned_units") == config["planned_units"] and
            isinstance(plan.get("units"), list) and
            len(plan["units"]) == config["planned_units"] and
            index.get("planned_units") == config["planned_units"] and
            set(config["final_subjects"]) == set(runs) and
            config["repetitions"] == len(config["seeds"]) and
            config["planned_units"] == len(config["final_subjects"]) *
            len(config["noise_rates"]) * len(config["seeds"]),
            "Final preparation plan does not cover the specified grid")
    require(len(set(config["final_subjects"])) == len(config["final_subjects"]) and
            len(set(config["noise_rates"])) == len(config["noise_rates"]) and
            len(set(config["seeds"])) == len(config["seeds"]) and
            config["N"] == 30 and config["D"] == 22 and
            config["conditions"] == ["NC", "RND", "SISON", "FULL"],
            "Invalid final grid or conditions")
    entries = list(output.rglob("*"))
    require(all(not p.is_symlink() for p in entries), "Unsafe symlink in final preparation package")
    all_files = {str(p.relative_to(output)) for p in entries if p.is_file()}
    all_dirs = {str(p.relative_to(output)) for p in entries if p.is_dir()}
    expected_files = {"experiment-plan.json", "package-index.json"}
    manifest_hashes, within_rate, cross_rate = {}, defaultdict(list), defaultdict(list)
    distinct_sets, prepared_counts, infeasible_counts = (defaultdict(set), defaultdict(int),
                                                         defaultdict(int))
    seeds_by_scope, paths, unit_ids = {}, set(), set()
    rows = iter(plan["units"])
    for subject in config["final_subjects"]:
        run = runs[subject]
        binding = run.binding
        require(binding["subject_key"] == subject and
                binding["evidence_sha256"] == evidence_digest(run.training) and
                binding["historical_watchdog_sha256"] ==
                "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02" and
                binding["live_watchdog_sha256"] ==
                "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766",
                "Bound clean evidence or C watchdog changed during independent audit")
        for rate in config["noise_rates"]:
            for repetition, seed in enumerate(config["seeds"], 1):
                unit = next(rows)
                cell = (subject, rate)
                identity = _identity(binding, rate, repetition, seed)
                token = _fingerprint(identity)
                noise_seed = derive_seed(seed, "noise", binding["evidence_sha256"], rate)
                scope = (subject, binding["run_id"], binding["evidence_sha256"], rate)
                prior = seeds_by_scope.setdefault(scope, {}).setdefault(noise_seed, token)
                require(prior == token, "Derived noise-seed collision in final plan")
                manifest_path = "noise-manifests/" + _fingerprint(
                    [subject, binding["run_id"], binding["evidence_sha256"], rate, noise_seed]) + ".json"
                require(manifest_path not in paths and token not in unit_ids,
                        "Duplicate unit or manifest path in final plan")
                paths.add(manifest_path)
                unit_ids.add(token)
                fixed = {**identity, "unit_id": token, "noise_seed": noise_seed,
                         "sison_seed": derive_seed(seed, "sison"),
                         "rnd_seed": derive_seed(seed, "random"),
                         "manifest_path": manifest_path, "unit_output": "raw/" + token}
                require(all(unit.get(k) == value for k, value in fixed.items()
                            if k != "unit_output") and
                        set(unit) == set(fixed) | {"manifest_status", "manifest_sha256",
                                                   "execution_eligible",
                                                   "infeasible_reason", "selected_input_ids",
                                                   "actual_flips", "eligible_count",
                                                   "realized_eligible_rate", "full_training_fraction"},
                        "Final unit identity, provenance or fields differ from approved grid")
                eligible = general_inputs(run.training, run.context)
                try:
                    expected_manifest = plan_noise(run.training, run.context,
                                                   subject=subject, run_id=binding["run_id"],
                                                   rate=rate, seed=noise_seed)
                    apply_manifest(run.training, run.context, expected_manifest)
                except InfeasibleNoise as exc:
                    infeasible_counts[cell] += 1
                    require(unit["manifest_status"] == "INFEASIBLE_NOISE" and
                            unit["execution_eligible"] is False and
                            unit["unit_output"] is None and
                            unit["manifest_sha256"] is None and
                            unit["infeasible_reason"] == str(exc) and
                            unit["selected_input_ids"] == [] and
                            unit["actual_flips"] == 0 and
                            unit["eligible_count"] == len(eligible) and
                            unit["realized_eligible_rate"] is None and
                            unit["full_training_fraction"] is None and
                            not (output / manifest_path).exists(),
                            "Infeasible noise unit was altered or acquired a manifest")
                    continue
                manifest_file = output / manifest_path
                manifest_row, raw = _regular_json(manifest_file)
                try:
                    manifest_row["eligible"] = tuple(tuple(x) for x in manifest_row["eligible"])
                    manifest_row["selected"] = tuple(
                        Correction(tuple(c["input"]), Label(c["old"]), Label(c["new"]))
                        for c in manifest_row["selected"]
                    )
                    loaded = NoiseManifest(**manifest_row)
                except (KeyError, TypeError, ValueError, IndexError) as exc:
                    raise ConfigurationError("Invalid final noise manifest") from exc
                require(loaded == expected_manifest, "Manifest differs from seeded approved noise")
                apply_manifest(run.training, run.context, loaded)
                require(raw == _canonical(loaded), "Noncanonical final noise manifest")
                manifest_hash = sha256(raw).hexdigest()
                selected = sorted(canonical_id(change.input) for change in loaded.selected)
                distinct_sets[cell].add(tuple(selected))
                prepared_counts[cell] += 1
                require(unit["manifest_status"] == "PREPARED" and
                        unit["execution_eligible"] is True and
                        unit["unit_output"] == fixed["unit_output"] and
                        unit["manifest_sha256"] == manifest_hash and
                        unit["infeasible_reason"] is None and
                        unit["selected_input_ids"] == selected and
                        unit["actual_flips"] == max(1, round(rate * len(eligible))) and
                        unit["eligible_count"] == len(eligible) and
                        unit["realized_eligible_rate"] == len(selected) / len(eligible) and
                        unit["full_training_fraction"] == len(selected) / len(run.training),
                        "Final noise rate, flip count or selection differs")
                manifest_hashes[manifest_path] = manifest_hash
                expected_files.add(manifest_path)
                within_rate[(subject, rate, tuple(selected))].append(token)
                cross_rate[(subject, tuple(selected))].append((rate, token))
    require(all_files == expected_files and all_dirs == {"noise-manifests"} and
            index.get("manifest_sha256") == dict(sorted(manifest_hashes.items())),
            "Missing, unexpected or changed final preparation artifacts")
    distinct_counts = [
        dict(subject_key=subject, requested_rate=rate,
             prepared_units=prepared_counts[(subject, rate)],
             infeasible_units=infeasible_counts[(subject, rate)],
             distinct_assignments=len(distinct_sets[(subject, rate)]))
        for subject in config["final_subjects"] for rate in config["noise_rates"]
    ]
    require(plan.get("distinct_assignment_counts") == distinct_counts,
            "Distinct-noise-assignment counts differ from independent reconstruction")
    duplicates = [dict(subject_key=subject, requested_rate=rate,
                       selected_input_ids=list(selected), unit_ids=sorted(ids))
                  for (subject, rate, selected), ids in within_rate.items() if len(ids) > 1]
    duplicates = sorted(duplicates, key=lambda row: (
        row["subject_key"], row["requested_rate"], row["unit_ids"]))
    require(plan.get("duplicate_assignment_groups") == duplicates,
            "Duplicate-noise-assignment reporting differs from independent reconstruction")
    cross_duplicates = sorted(
        [dict(subject_key=subject, selected_input_ids=list(selected),
              rates=sorted({rate for rate, _ in rows}),
              unit_ids=sorted(unit_id for _, unit_id in rows))
         for (subject, selected), rows in cross_rate.items()
         if len({rate for rate, _ in rows}) > 1],
        key=lambda row: (row["subject_key"], row["selected_input_ids"], row["unit_ids"]))
    require(plan.get("cross_rate_duplicate_groups") == cross_duplicates,
            "Cross-rate duplicate reporting differs from independent reconstruction")
    require(len(manifest_hashes) + sum(infeasible_counts.values()) == len(unit_ids),
            "Final preparation unit accounting is incomplete")
    return {"verdict": "PASS", "planned_units": len(unit_ids),
            "prepared_manifests": len(manifest_hashes),
            "infeasible_units": len(unit_ids) - len(manifest_hashes),
            "duplicate_assignment_groups": len(duplicates),
            "cross_rate_duplicate_groups": len(cross_duplicates),
            "package_index_sha256": sha256(index_raw).hexdigest(),
            "execution_authorized": False}


def audit_approved_package():
    """Future read-only production audit; not called during implementation."""
    require(digest(Path(gate.__file__)) == prep.PHASE1_GATE_SHA256,
            "Independently reviewed Phase 1 gate changed")
    metadata, count = gate.require_final_protocol_approval()
    require(count == 3960, "Phase 1 approved grid changed")
    approval_sha256 = require_preparation_approval_independent()
    runs = verify_bound_runs_independent(metadata)
    config = gate.approved_configuration(metadata["final_subjects"])
    gate.validate_proposed_configuration(config, metadata)
    return audit_package(prep.FINAL_PREPARATION, config, runs,
                         approval_sha256=approval_sha256)
