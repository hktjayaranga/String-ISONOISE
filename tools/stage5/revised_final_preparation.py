"""Final-only preparation primitives. Importing this module never runs a subject.

There is deliberately no command-line entry point. A later, separately reviewed
preparation action must invoke prepare_approved_package explicitly. This module
does not grant execution or publication approval.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path

from string_isonoise.core.trusted_set import general_inputs, trusted_inputs
from string_isonoise.exceptions import ConfigurationError, InfeasibleNoise
from string_isonoise.experiment.noise_injection import apply_manifest, plan_noise
from string_isonoise.experiment.runner import fingerprint
from string_isonoise.grammar2fix.dfa_adapter import upstream_root, verify_upstream
from string_isonoise.io import evidence_digest, json_value, read_json
from string_isonoise.models import canonical_id
from string_isonoise.oracle.c_trusted_oracle import c_test_files, resolve_c_subject
from string_isonoise.randomness import derive_seed
from string_isonoise.runtime_environment import validate_runtime_environment
from string_isonoise.stage4.campaign import check_completion
from string_isonoise.stage4.common import digest
from string_isonoise.stage4.verification import structural, verify_repeat
from string_isonoise.stage5.handoff import read_handoff, subject_key
from tools.stage5 import revised_final_protocol_gate as gate


ROOT = Path(__file__).resolve().parents[2]
FINAL_PREPARATION = ROOT / "results/stage5/g2f600/revised-reserved-final-preparation"
PREPARATION_APPROVAL = ROOT / "docs/protocol-records/stage5-revised-final-preparation-approval.json"
SUCCESSOR_PREPARATION_APPROVAL = (
    ROOT / "docs/protocol-records/stage5-revised-final-preparation-kernel-transition-approval.json"
)
PREPARATION_SCOPE = "revised-stage5-reserved-final-preparation-only; no experiment execution"
PREDECESSOR_APPROVAL_SHA256 = "a07292d33f3c9d85d820a1f10b27ff1a347a28360fa2275bd615ca426ae9ef4b"
PREDECESSOR_PREPARATION_SHA256 = "ba5302c59e4a2ef4e191c728a711563bc64fc5eff67cbfe9aa1aeb86e7214969"
PREDECESSOR_AUDITOR_SHA256 = "0c0de9b6062c3bfd4854ce31b1e77e3e1a3fd417996ef873be51f373cb89194d"
HISTORICAL_PLATFORM = "Linux-7.0.0-38-generic-x86_64-with-glibc2.43"
LIVE_PLATFORM = "Linux-7.0.0-42-generic-x86_64-with-glibc2.43"
PHASE1_GATE_SHA256 = "25288b1d085cd69e78f0c6ad6741a3ac2ece1446f4bca3f30503c5edb683a7a1"
GRAMMAR2FIX_MANIFEST_SHA256 = "ca0aff1625e88b1412b06eddff508c92bac08172af8c3166b3d8d3acdc527d0f"
HISTORICAL_WATCHDOG = {
    "watchdog_path": "/usr/bin/timeout",
    "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02",
}
LIVE_WATCHDOG = {
    "watchdog_path": "/usr/bin/gnutimeout",
    "watchdog_sha256": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766",
}


def require(condition, reason):
    if not condition:
        raise ConfigurationError(reason)


def canonical_bytes(value):
    return (json.dumps(json_value(value), sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def sha_bytes(value):
    return sha256(value).hexdigest()


def current_preparation_bindings():
    """The future approval binds reviewed code, never a hash embedded in that code."""
    return {"protocol_sha256": gate.PROTOCOL_SHA256,
            "protocol_approval_sha256": gate.APPROVAL_SHA256,
            "phase1_gate_sha256": PHASE1_GATE_SHA256,
            "development_parameter_freeze_sha256": gate.DEVELOPMENT_FREEZE_SHA256,
            "development_scientific_source_identity": gate.DEVELOPMENT_SOURCE_IDENTITY,
            "preparation_code_sha256": sha_bytes(gate._regular_bytes(Path(__file__))),
            "independent_auditor_sha256": sha_bytes(gate._regular_bytes(
                ROOT / "tools/stage5/audit_revised_final_preparation.py")),
            "output": str(FINAL_PREPARATION)}


def predecessor_preparation_bindings():
    """Reconstruct the immutable first approval's original code and output bindings."""
    return {**current_preparation_bindings(),
            "preparation_code_sha256": PREDECESSOR_PREPARATION_SHA256,
            "independent_auditor_sha256": PREDECESSOR_AUDITOR_SHA256,
            "output": str(ROOT / "results/stage5/g2f600/revised-reserved-final-preparation")}


def successor_preparation_bindings():
    return {**current_preparation_bindings(),
            "predecessor_approval_sha256": PREDECESSOR_APPROVAL_SHA256,
            "historical_platform": HISTORICAL_PLATFORM,
            "live_platform": LIVE_PLATFORM,
            "historical_watchdog": HISTORICAL_WATCHDOG,
            "live_watchdog": LIVE_WATCHDOG}


def preparation_approval_statement(bindings):
    return ("I approve create-only preparation of the revised Stage 5 reserved-final "
            "3,960-unit evidence package, without executing any unit, using preparation "
            f"code SHA-256 {bindings['preparation_code_sha256']} and independent auditor "
            f"SHA-256 {bindings['independent_auditor_sha256']}, bound to approved protocol "
            f"SHA-256 {bindings['protocol_sha256']} and Phase 1 gate SHA-256 "
            f"{bindings['phase1_gate_sha256']}. This authorizes preparation only; "
            "it does not authorize reserved-final execution.")


def validate_preparation_approval(record, bindings):
    require(isinstance(record, dict) and set(record) ==
            {"schema_version", "status", "approved_by", "source", "statement",
             "scope", "bindings"} and
            type(record["schema_version"]) is int and record["schema_version"] == 1 and
            record["status"] == "APPROVED_REVISED_STAGE5_FINAL_PREPARATION_ONLY" and
            record["approved_by"] == "researcher" and
            record["source"] == "direct user message in this chat" and
            record["scope"] == PREPARATION_SCOPE and
            record["bindings"] == bindings and
            record["statement"] == preparation_approval_statement(bindings),
            "Missing, stale or mismatched Phase 2 preparation authorization")


def successor_approval_statement(bindings):
    return ("I approve create-only revised Stage 5 reserved-final preparation using "
            f"preparation code SHA-256 {bindings['preparation_code_sha256']} and independent "
            f"auditor SHA-256 {bindings['independent_auditor_sha256']}, succeeding immutable "
            f"preparation approval SHA-256 {bindings['predecessor_approval_sha256']}. "
            f"Only the recorded C platform transition from {bindings['historical_platform']} "
            f"to {bindings['live_platform']} is permitted in addition to the separately bound "
            "historical uutils and live GNU watchdog identities. All other C identities "
            "remain strictly checked. This authorizes preparation only and does not "
            "authorize reserved-final execution.")


def validate_successor_approval(record, bindings):
    require(isinstance(record, dict) and set(record) ==
            {"schema_version", "status", "approved_by", "source", "statement",
             "scope", "bindings"} and
            type(record["schema_version"]) is int and record["schema_version"] == 1 and
            record["status"] == "APPROVED_REVISED_STAGE5_FINAL_PREPARATION_KERNEL_TRANSITION_ONLY" and
            record["approved_by"] == "researcher" and
            record["source"] == "direct user message in this chat" and
            record["scope"] == PREPARATION_SCOPE and
            record["bindings"] == bindings and
            record["statement"] == successor_approval_statement(bindings),
            "Missing, stale or mismatched kernel-transition preparation authorization")


def _approval_json(path):
    raw = gate._regular_bytes(path)
    try:
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=gate._unique_pairs,
                            parse_constant=gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed Phase 2 preparation authorization") from exc
    return record, sha_bytes(raw)


def require_preparation_approval():
    predecessor, predecessor_hash = _approval_json(PREPARATION_APPROVAL)
    require(predecessor_hash == PREDECESSOR_APPROVAL_SHA256,
            "Original preparation approval identity changed")
    validate_preparation_approval(predecessor, predecessor_preparation_bindings())
    successor, successor_hash = _approval_json(SUCCESSOR_PREPARATION_APPROVAL)
    validate_successor_approval(successor, successor_preparation_bindings())
    return successor_hash


def dependency_identity():
    """Bind the approved runtime and pinned Grammar2Fix source without running it."""
    environment = validate_runtime_environment()
    root = upstream_root()
    manifest = root.parent / "grammar2fix.sha256.json"
    require(digest(manifest) == GRAMMAR2FIX_MANIFEST_SHA256,
            "Pinned Grammar2Fix manifest identity changed")
    verify_upstream(root)
    return {"runtime_environment": environment,
            "grammar2fix_manifest_sha256": GRAMMAR2FIX_MANIFEST_SHA256}


@dataclass(frozen=True)
class BoundRun:
    binding: dict
    training: dict
    context: object


def verify_c_provenance(saved, live):
    """Keep historical uutils and current GNU identities distinct."""
    require(isinstance(saved, dict) and isinstance(live, dict), "Missing C identity")
    old, new = saved.get("execution"), live.get("execution")
    require(isinstance(old, dict) and isinstance(new, dict), "Missing C execution identity")
    require(all(old.get(k) == v for k, v in HISTORICAL_WATCHDOG.items()),
            "Historical C watchdog differs from audited uutils provenance")
    require(all(new.get(k) == v for k, v in LIVE_WATCHDOG.items()),
            "Live C watchdog differs from approved GNU provenance")
    require(old.get("platform") == HISTORICAL_PLATFORM and
            new.get("platform") == LIVE_PLATFORM,
            "Unapproved C kernel-bearing platform transition")
    without_allowed = lambda row: {k: v for k, v in row.items()
                                   if k not in ("watchdog_path", "watchdog_sha256", "platform")}
    require(without_allowed(old) == without_allowed(new),
            "Unapproved C execution-environment difference")
    require(saved.get("sha256") == live.get("sha256") and
            saved.get("build") == live.get("build") and
            saved.get("family") == live.get("family") and
            saved.get("subject") == live.get("subject"),
            "C source, tests or build changed from Stage 4 evidence")


def validation_inputs_without_outputs(spec):
    """Use the existing C test-file convention, reading inputs but no oracle output."""
    return tuple(dict.fromkeys((inp.read_text(encoding="utf-8").rstrip("\n"),)
                               for inp, _ in c_test_files(spec)))


def verify_validation_separation(training, inputs):
    require(bool(inputs) and len(set(inputs)) == len(inputs),
            "Validation candidate inputs are missing or duplicated")
    held_out = tuple(x for x in inputs if x not in training)
    require(bool(held_out), "No held-out validation input remains after overlap removal")
    return {"validation_candidate_inputs_sha256": fingerprint([list(x) for x in inputs]),
            "validation_candidate_count": len(inputs),
            "heldout_validation_inputs_sha256": fingerprint([list(x) for x in held_out]),
            "heldout_validation_count": len(held_out),
            "validation_overlap_removed": len(inputs) - len(held_out)}


def verify_bound_runs(metadata):
    """Read-only Stage 4 provenance verification for later authorized preparation.

    This function is never invoked by this implementation task's real-data tests.
    It hashes existing evidence and validation *inputs*; it runs no C executable.
    """
    final = gate.validate_subject_metadata(metadata)
    handoff = Path(metadata["stage4_handoff"])
    require(digest(handoff) == metadata["stage4_handoff_sha256"],
            "Stage 4 handoff identity changed")
    entries = read_handoff(handoff)
    indexed = {subject_key(entry): entry for entry in entries}
    require(set(final) <= set(indexed), "Reserved-final Stage 4 handoff is incomplete")
    verified = {}
    for key in final:
        entry = indexed[key]
        settings = metadata["subject_bindings"][key]
        evidence_path = Path(entry["evidence"])
        require(entry["settings"] == settings and
                evidence_path.resolve() == Path(metadata["runs"][key][0]["evidence"]).resolve() and
                Path(settings["evidence"]).resolve() == evidence_path.resolve(),
                "Bound baseline settings or evidence path changed")
        completion = Path(entry["completion_manifest"])
        require(completion.resolve() == evidence_path.parent / "completion.json" and
                digest(completion) == entry["completion_sha256"],
                "Stage 4 completion identity changed")
        completed = read_json(completion)
        check_completion(evidence_path.parent, completed["campaign_identity"])
        audit_path = Path(entry["independent_audit"])
        audit = read_json(audit_path)
        receipt = read_json(audit_path.parent / "receipt.json")
        require(audit.get("outcome") == "PASS" and
                digest(audit_path) == receipt.get("result_sha256") and
                digest(audit_path.parent / "execution.log") == receipt.get("log_sha256") and
                audit.get("details", {}).get("handoff") ==
                {k: v for k, v in entry.items() if k != "independent_audit"},
                "Stage 4 independent audit provenance changed")
        record, _ = structural(evidence_path, settings["benchmark_type"],
                               settings["subject"], settings["seed"])
        verify_repeat(evidence_path, evidence_path.parent / "repeat")
        saved = record.metadata["benchmark_identity"]
        require(saved == entry["source_reference_identity"] and
                record.metadata["run_id"] and
                record.metadata["subject"] == settings["subject"],
                "Stage 4 baseline identity changed")
        spec = resolve_c_subject(settings["benchmark_type"], Path(settings["benchmark"]),
                                 settings["subject"], build_root=settings["c_build_root"],
                                 kill_grace_seconds=settings["c_kill_grace_seconds"])
        live = spec.identity()  # hashes current C inputs/build and GNU executable; does not run them
        verify_c_provenance(saved, live)
        validation = validation_inputs_without_outputs(spec)
        validation_binding = verify_validation_separation(record.T, validation)
        trusted_inputs(record.T, record.context)
        binding = {
            "subject_key": key, "run_id": record.metadata["run_id"],
            "evidence_path": str(evidence_path.resolve()),
            "evidence_sha256": evidence_digest(record.T),
            "completion_sha256": entry["completion_sha256"],
            "stage4_audit_sha256": digest(audit_path),
            "stage4_handoff_sha256": metadata["stage4_handoff_sha256"],
            **validation_binding,
            "training_count": len(record.T),
            "eligible_count": len(general_inputs(record.T, record.context)),
            "historical_watchdog_sha256": HISTORICAL_WATCHDOG["watchdog_sha256"],
            "live_watchdog_sha256": LIVE_WATCHDOG["watchdog_sha256"],
            "benchmark_identity_sha256": fingerprint(saved),
        }
        verified[key] = BoundRun(binding, record.T, record.context)
    return verified


def _base_identity(binding, rate, repetition, seed, config):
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
        "N": 30, "D": 22, "conditions": list(gate.CONDITIONS),
        "whole_unit_timeout_seconds": 900, "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "approved_protocol_sha256": gate.PROTOCOL_SHA256,
        "protocol_approval_sha256": gate.APPROVAL_SHA256,
        "development_parameter_freeze_sha256": gate.DEVELOPMENT_FREEZE_SHA256,
        "development_scientific_source_identity": gate.DEVELOPMENT_SOURCE_IDENTITY,
    }


def build_plan(config, runs):
    """Pure deterministic planner; production caller first uses the Phase 1 gate."""
    required = {"final_subjects", "noise_rates", "seeds", "repetitions", "planned_units",
                "N", "D", "conditions", "whole_unit_timeout_seconds",
                "oracle_execution_timeout_seconds", "c_kill_grace_seconds"}
    require(isinstance(config, dict) and required <= set(config) and
            config["N"] == 30 and config["D"] == 22 and
            config["conditions"] == gate.CONDITIONS and
            config["whole_unit_timeout_seconds"] == 900 and
            config["oracle_execution_timeout_seconds"] == 2 and
            config["c_kill_grace_seconds"] == 2 and
            config["repetitions"] == len(config["seeds"]) and
            len(set(config["seeds"])) == len(config["seeds"]) and
            len(set(config["final_subjects"])) == len(config["final_subjects"]) and
            len(set(config["noise_rates"])) == len(config["noise_rates"]) and
            set(config["final_subjects"]) == set(runs) and
            config["planned_units"] == len(config["final_subjects"]) *
            len(config["noise_rates"]) * len(config["seeds"]),
            "Invalid final-only planning configuration or bound runs")
    units, seeds_by_scope, paths = [], {}, {}
    for subject in config["final_subjects"]:
        binding = runs[subject].binding
        require(binding["subject_key"] == subject and binding["evidence_sha256"] ==
                evidence_digest(runs[subject].training), "Bound training identity changed")
        require(binding["historical_watchdog_sha256"] == HISTORICAL_WATCHDOG["watchdog_sha256"] and
                binding["live_watchdog_sha256"] == LIVE_WATCHDOG["watchdog_sha256"],
                "Bound C watchdog identity changed")
        for rate in config["noise_rates"]:
            for repetition, seed in enumerate(config["seeds"], 1):
                identity = _base_identity(binding, rate, repetition, seed, config)
                unit_id = fingerprint(identity)
                noise_seed = derive_seed(seed, "noise", binding["evidence_sha256"], rate)
                scope = (subject, binding["run_id"], binding["evidence_sha256"], rate)
                previous = seeds_by_scope.setdefault(scope, {}).setdefault(noise_seed, unit_id)
                require(previous == unit_id, "Derived noise-seed collision within approved provenance scope")
                manifest_path = "noise-manifests/" + fingerprint(
                    [subject, binding["run_id"], binding["evidence_sha256"], rate, noise_seed]) + ".json"
                previous_path = paths.setdefault(manifest_path, unit_id)
                require(previous_path == unit_id, "Manifest-path collision between distinct final units")
                units.append({**identity, "unit_id": unit_id, "noise_seed": noise_seed,
                              "sison_seed": derive_seed(seed, "sison"),
                              "rnd_seed": derive_seed(seed, "random"),
                              "manifest_path": manifest_path,
                              "unit_output": "raw/" + unit_id})
    require(len(units) == config["planned_units"] and
            len({u["unit_id"] for u in units}) == len(units),
            "Final unit grid is incomplete or duplicated")
    return {"schema_version": 1, "status": "PREPARATION_ONLY_NOT_EXECUTION_AUTHORIZATION",
            "planned_units": len(units), "configuration": config,
            "dependencies": dependency_identity(), "units": units}


def prepare_manifests(plan, runs):
    """Construct immutable manifest bytes in memory; no filesystem writes."""
    files, duplicate_index, cross_rate_index = {}, defaultdict(list), defaultdict(list)
    distinct_sets, prepared_counts, infeasible_counts = (defaultdict(set), defaultdict(int),
                                                         defaultdict(int))
    for unit in plan["units"]:
        run = runs[unit["subject_key"]]
        cell = (unit["subject_key"], unit["requested_rate"])
        require(run.binding["evidence_sha256"] == evidence_digest(run.training),
                "Training changed before noise preparation")
        try:
            manifest = plan_noise(run.training, run.context, subject=unit["subject_key"],
                                  run_id=unit["run_id"], rate=unit["requested_rate"],
                                  seed=unit["noise_seed"])
            apply_manifest(run.training, run.context, manifest)
        except InfeasibleNoise as exc:
            infeasible_counts[cell] += 1
            unit.update(manifest_status="INFEASIBLE_NOISE", manifest_sha256=None,
                        execution_eligible=False, unit_output=None,
                        infeasible_reason=str(exc), selected_input_ids=[], actual_flips=0,
                        eligible_count=len(general_inputs(run.training, run.context)),
                        realized_eligible_rate=None, full_training_fraction=None)
            continue
        path = unit["manifest_path"]
        require(path not in files, "Manifest path reused by distinct final units")
        raw = canonical_bytes(manifest)
        files[path] = raw
        selected = sorted(canonical_id(change.input) for change in manifest.selected)
        distinct_sets[cell].add(tuple(selected))
        prepared_counts[cell] += 1
        eligible = len(manifest.eligible)
        unit.update(manifest_status="PREPARED", manifest_sha256=sha_bytes(raw),
                    execution_eligible=True,
                    infeasible_reason=None, selected_input_ids=selected,
                    actual_flips=manifest.number_applied, eligible_count=eligible,
                    realized_eligible_rate=manifest.number_applied / eligible,
                    full_training_fraction=manifest.number_applied / len(run.training))
        duplicate_index[(unit["subject_key"], unit["requested_rate"], tuple(selected))].append(
            unit["unit_id"])
        cross_rate_index[(unit["subject_key"], tuple(selected))].append(
            (unit["requested_rate"], unit["unit_id"]))
    duplicates = [dict(subject_key=subject, requested_rate=rate,
                       selected_input_ids=list(selected), unit_ids=sorted(ids))
                  for (subject, rate, selected), ids in duplicate_index.items() if len(ids) > 1]
    plan["duplicate_assignment_groups"] = sorted(
        duplicates, key=lambda row: (row["subject_key"], row["requested_rate"], row["unit_ids"]))
    plan["cross_rate_duplicate_groups"] = sorted(
        [dict(subject_key=subject, selected_input_ids=list(selected),
              rates=sorted({rate for rate, _ in rows}),
              unit_ids=sorted(unit_id for _, unit_id in rows))
         for (subject, selected), rows in cross_rate_index.items()
         if len({rate for rate, _ in rows}) > 1],
        key=lambda row: (row["subject_key"], row["selected_input_ids"], row["unit_ids"]))
    plan["distinct_assignment_counts"] = [
        dict(subject_key=subject, requested_rate=rate,
             prepared_units=prepared_counts[(subject, rate)],
             infeasible_units=infeasible_counts[(subject, rate)],
             distinct_assignments=len(distinct_sets[(subject, rate)]))
        for subject in plan["configuration"]["final_subjects"]
        for rate in plan["configuration"]["noise_rates"]
    ]
    return files


def _write_exclusive(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def publish_package(output, plan, manifests, *, approval_sha256=None):
    """Create only. A partial directory is preserved if interrupted."""
    output = Path(output)
    if output.resolve(strict=False) == FINAL_PREPARATION.resolve(strict=False):
        metadata, count = gate.require_final_protocol_approval()
        require(count == 3960 and
                plan.get("configuration") == gate.approved_configuration(metadata["final_subjects"]),
                "Production preparation plan differs from approved final grid")
        require(approval_sha256 == require_preparation_approval(),
                "Production publication lacks reviewed Phase 2 authorization")
    require(not output.exists() and not output.is_symlink(), "Final preparation output already exists")
    require(all(Path(name).parts[:1] == ("noise-manifests",) and
                len(Path(name).parts) == 2 and not Path(name).is_absolute()
                for name in manifests), "Unsafe final manifest path")
    output.mkdir(exist_ok=False)
    (output / "noise-manifests").mkdir(exist_ok=False)
    for name, raw in sorted(manifests.items()):
        _write_exclusive(output / name, raw)
    plan_raw = canonical_bytes(plan)
    _write_exclusive(output / "experiment-plan.json", plan_raw)
    index = {"schema_version": 1, "status": "PREPARED_REQUIRES_INDEPENDENT_AUDIT",
             "planned_units": plan["planned_units"],
             "plan_sha256": sha_bytes(plan_raw),
             "manifest_sha256": {name: sha_bytes(raw) for name, raw in sorted(manifests.items())},
             "preparation_code_sha256": digest(Path(__file__)),
             "phase1_gate_sha256": PHASE1_GATE_SHA256,
             "preparation_approval_sha256": approval_sha256,
             "execution_authorized": False}
    _write_exclusive(output / "package-index.json", canonical_bytes(index))
    return index


def prepare_approved_package():
    """Future explicit action only; no CLI and no final execution capability."""
    require(digest(Path(gate.__file__)) == PHASE1_GATE_SHA256,
            "Independently reviewed Phase 1 gate changed")
    metadata, count = gate.require_final_protocol_approval()
    require(count == 3960, "Phase 1 approved grid changed")
    approval_sha256 = require_preparation_approval()
    runs = verify_bound_runs(metadata)
    config = gate.approved_configuration(metadata["final_subjects"])
    gate.validate_proposed_configuration(config, metadata)
    plan = build_plan(config, runs)
    manifests = prepare_manifests(plan, runs)
    require(approval_sha256 == require_preparation_approval(),
            "Phase 2 authorization changed during preparation")
    return publish_package(FINAL_PREPARATION, plan, manifests,
                           approval_sha256=approval_sha256)
