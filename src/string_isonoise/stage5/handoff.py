"""Read-only admission of audited Stage 4 evidence into experiment configuration.

No compilation, validation execution, learner training or noise injection occurs.
Historical campaign source hashes are preserved. New Stage 5 source is recorded
separately rather than pretending that preparation runs the old campaign code.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path

from ..configuration import resolve_path
from ..exceptions import ConfigurationError, InvalidEvidence, RepresentationError
from ..io import read_json
from ..experiment.runner import load_training, source_identity
from ..grammar2fix.dfa_adapter import verify_upstream
from ..oracle.c_trusted_oracle import resolve_c_subject, _INTRO, _CODE
from ..oracle.trusted_oracle import CANDIDATES, validate_execution_timeout
from ..runtime_environment import current_environment
from ..stage4.campaign import check_completion
from ..stage4.common import digest, fingerprint, now
from ..stage4.verification import structural, verify_repeat

FAMILIES = {"quixbugs": "QuixBugs", "introclass": "IntroClass", "codeflaws": "Codeflaws"}


def require(value, reason):
    if not value:
        raise ConfigurationError(reason)


def subject_key(entry):
    family, subject = entry["benchmark"], entry["subject_id"]
    require(family in FAMILIES, "Unknown benchmark family")
    if family == "quixbugs":
        valid = subject in CANDIDATES
    else:
        valid = (_INTRO if family == "introclass" else _CODE).fullmatch(subject)
    require(valid, "Malformed benchmark subject identity")
    return f"{family}:{subject}"


def read_handoff(path):
    entries = read_json(Path(path))
    require(isinstance(entries, list) and entries, "Handoff must be a nonempty list")
    keys = [subject_key(e) for e in entries]
    require(len(set(keys)) == len(keys), "Duplicate benchmark-qualified handoff identity")
    return entries


def verify_entry(entry, campaign_identity):
    key = subject_key(entry)
    settings = entry["settings"]
    family = FAMILIES[entry["benchmark"]]
    require(settings["subject"] == entry["subject_id"] and settings["benchmark_type"] == family,
            "Handoff/settings subject identity mismatch")
    evidence = Path(entry["evidence"]).resolve()
    require(evidence == Path(settings["evidence"]).resolve(), "Evidence path mismatch")
    for name, filename in (("context", "context.json"), ("provenance", "provenance.jsonl")):
        require(Path(entry[name]).resolve() == evidence / filename, f"Wrong {name} path")
    completion_path = Path(entry["completion_manifest"])
    require(completion_path.resolve() == evidence.parent / "completion.json", "Wrong completion path")
    require(digest(completion_path) == entry["completion_sha256"], "Completion hash mismatch")
    check_completion(evidence.parent, campaign_identity)
    status = read_json(evidence.parent / "status.json")
    require(status["status"] == "EVIDENCE_VERIFIED" and status["subject_id"] == entry["subject_id"]
            and status["benchmark"] == entry["benchmark"], "Subject not verified by Stage 4")
    audit_path = Path(entry["independent_audit"])
    audit, receipt = read_json(audit_path), read_json(audit_path.parent / "receipt.json")
    require(digest(audit_path) == receipt["result_sha256"]
            and digest(audit_path.parent / "execution.log") == receipt["log_sha256"], "Audit receipt hash mismatch")
    require(audit["outcome"] == "PASS", "Independent Stage 4 verification did not pass")
    require(audit["details"]["handoff"] == {k: v for k, v in entry.items() if k != "independent_audit"},
            "Handoff differs from independent verification record")
    clean, _ = structural(evidence, family, entry["subject_id"], settings["seed"])
    require(clean.metadata["benchmark_identity"] == entry["source_reference_identity"],
            "Source/reference identity mismatch")
    require(Path(settings["benchmark"]).resolve() == Path(clean.metadata["benchmark_path"]).resolve(),
            "Benchmark path differs from audited evidence")
    request = read_json(evidence / "request.json")
    require(settings["oracle_execution_timeout_seconds"] == request["oracle_timeout"],
            "Oracle timeout differs from audited execution policy")
    validate_execution_timeout(settings["oracle_execution_timeout_seconds"])
    if family != "QuixBugs":
        grace = validate_execution_timeout(settings.get("c_kill_grace_seconds", 0.1))
        require(grace == request.get("c_kill_grace_seconds", 0.1)
                == clean.metadata["benchmark_identity"]["execution"]["watchdog_kill_grace_seconds"],
                "C termination grace differs from audited execution policy")
    _, context = load_training(settings)  # existing source, binary and representation checks
    if family != "QuixBugs":
        require(settings.get("c_build_root") == request["c_build_root"], "Wrong C build root")
        spec = resolve_c_subject(family, Path(settings["benchmark"]), settings["subject"],
                                 build_root=settings["c_build_root"],
                                 kill_grace_seconds=settings.get("c_kill_grace_seconds", 0.1))
        for field, path in (("buggy_executable", spec.buggy_binary), ("reference_executable", spec.golden_binary),
                            ("buggy_source", spec.buggy_source), ("reference_source", spec.golden_source),
                            ("build_manifest", spec.build_dir / "build.json")):
            require(Path(entry["build"][field]).resolve() == path.resolve(), f"Wrong C {field}")
        require(entry["build"]["binary_sha256"] == clean.metadata["benchmark_identity"]["build"]["binary_sha256"],
                "Executable identity mismatch")
    else:
        require(entry["build"] is None and not settings.get("c_build_root"), "Unexpected QuixBugs C build")
    verify_repeat(evidence, evidence.parent / "repeat")
    counts = Counter(y.value for y in clean.T.values())
    return dict(subject_key=key, benchmark=entry["benchmark"], subject_id=entry["subject_id"],
                outcome="HANDOFF_VALID", evidence=str(evidence), training_size=len(clean.T),
                training_labels=dict(sorted(counts.items())), one_class_training=len(counts) == 1,
                arity=len(context.f), completion_sha256=entry["completion_sha256"],
                stage5_screening="NOT_RUN_PENDING_ALLOCATION_AND_POLICY_APPROVAL")


def audit_handoff(path, campaign):
    """Account for each entry; failures remain explicit and never become admissions."""
    verify_upstream()
    entries = read_handoff(path)
    frozen = read_json(Path(campaign) / "campaign-manifest.json")
    require(fingerprint({k: frozen[k] for k in ("config", "inventory", "source", "selection")})
            == frozen["identity"], "Frozen campaign manifest mismatch")
    summary = read_json(Path(path).parent / "audit-summary.json")
    expected = {(r["benchmark"], r["subject_id"]) for r in summary["audit_results"] if r["outcome"] == "PASS"}
    actual = {(e["benchmark"], e["subject_id"]) for e in entries}
    require(actual == expected and len(entries) == summary["audited_pass"], "Audited cohort membership mismatch")
    ready = read_json(Path(campaign) / "stage5-ready.json")
    require(actual == {(r["benchmark"], r["subject_id"]) for r in ready}, "Stage 4 ready membership mismatch")
    require(current_environment() == frozen["source"]["environment"], "Stage 4 Python/dependency environment changed")
    records = []
    for entry in entries:
        try:
            result = verify_entry(entry, frozen["identity"])
        except (ConfigurationError, InvalidEvidence, RepresentationError, ValueError, OSError, KeyError) as exc:
            result = dict(subject_key=subject_key(entry), benchmark=entry["benchmark"],
                          subject_id=entry["subject_id"], outcome="HANDOFF_INVALID",
                          reason=f"{type(exc).__name__}: {exc}")
        records.append(result)
    return dict(schema_version=1, handoff=str(Path(path).resolve()), handoff_sha256=digest(path),
                campaign_identity=frozen["identity"], current_source_sha256=source_identity(),
                environment=current_environment(), completed=now(), subjects=records,
                counts=dict(Counter(r["outcome"] for r in records)),
                one_class_training=sum(r.get("one_class_training", False) for r in records),
                validation_queries=0, model_fits=0, noise_experiments=0)


def mixed_subjects(path, development, final):
    """Construct configuration for an explicitly supplied allocation, never choose it."""
    entries = {subject_key(e): e for e in read_handoff(path)}
    result = dict(benchmark_type="Mixed", stage4_handoff=str(Path(path).resolve()),
                  stage4_handoff_sha256=digest(path), pilot_subjects=list(development), final_subjects=list(final),
                  subject_bindings={k: deepcopy(e["settings"]) for k, e in entries.items()},
                  candidate_subjects={k: deepcopy(e["settings"]["representation"]) for k, e in entries.items()},
                  runs={k: [dict(evidence=e["evidence"], validation=None)] for k, e in entries.items()})
    validate_mixed_subjects(result)
    return result


def validate_mixed_subjects(config, group=None):
    require(digest(resolve_path(config["stage4_handoff"])) == config["stage4_handoff_sha256"], "Handoff hash changed")
    entries = {subject_key(e): e for e in read_handoff(resolve_path(config["stage4_handoff"]))}
    require(set(config["subject_bindings"]) == set(config["candidate_subjects"]) == set(entries),
            "Mixed candidate membership mismatch")
    pilot, final = config.get("pilot_subjects", []), config.get("final_subjects", [])
    require(not set(pilot) & set(final), "Pilot and final subjects overlap")
    require(len(pilot) == len(set(pilot)) and len(final) == len(set(final))
            and set(pilot + final) <= set(entries), "Unknown or duplicate allocated subject")
    if group:
        require(bool(config.get(group + "_subjects")), f"Explicit {group}_subjects allocation required")
    for key, entry in entries.items():
        require(config["subject_bindings"][key] == entry["settings"], "Binding differs from audited handoff")
        require(config["candidate_subjects"][key] == entry["settings"]["representation"], "Representation changed")
        runs = config.get("runs", {}).get(key)
        require(isinstance(runs, list) and len(runs) == 1, "Use exactly one audited learning run per subject")
        require(resolve_path(runs[0]["evidence"]) == Path(entry["evidence"]).resolve(), "Unverified evidence run")
    return config
