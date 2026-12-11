"""Additive, approval-gated analysis of the completed revised Stage 5 campaign.

This module never starts an experimental unit. The launch-era adapter and selector
remain byte-identical; the compatibility adjustment exists only in memory.
"""

import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from string_isonoise.stage4.common import digest, now
from string_isonoise.stage5 import noise_policy
from tools.stage5 import audit_revised_timeout_900 as original_adapter
from tools.stage5 import revised_selection, revised_timeout_900
from tools.stage5.audit_revised_preparation import audit as audit_preparation


ROOT = Path(__file__).resolve().parents[2]
BASE = revised_timeout_900.REVISED_OUTPUT
ANALYSIS_APPROVAL = ROOT / "docs/protocol-records/stage5-postrun-analysis-approval.json"
SELECTION_APPROVAL = ROOT / "docs/protocol-records/stage5-postrun-selection-binding-approval.json"
AUDIT = BASE / "scientific-audit.json"
SELECTION_FREEZE = BASE / "selection-evidence-freeze.json"
REVISED_PROTOCOL = "uncapped-query-matched-benchmark-timeout-v2"
LEGACY_PROTOCOL = "uncapped-query-matched-v1"
SOURCE_SHA256 = "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d"

# These launch-era anchors are immutable. A new postrun approval cannot silently
# rebind to changed launch evidence, code, or approvals.
ORIGINAL_SHA256 = {
    "preparation_freeze": "0ad9776569eca72788c585708409f6b01720fd680f735c52674e93a0a4eb1ba0",
    "p1_approval": "edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58",
    "p2_approval": "f180752652f128e4a89f77d90ec964f8cfe9f3df3fa53e496372c58042e54b7a",
    "p3_approval": "5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328",
    "combined_approval": "02e70520523deb0d5e073a23388939d4ce68d622a82c539502f76760074b8809",
    "plan": "b767fa1b690e0b73b4ad06967c102e21f687877822425e38e09460b07d02cb7b",
    "noise_preflight": "e29cfa1b7993ca789f0404b6a09e94a6fca03022f9f82516aed99cb487a6923c",
    "noise_rate_preflight": "ae13309e8d27af7ba677ea981de9f30c46f64d8e6e9f24f7fab349b375f9c8c4",
    "original_adapter": "b49ee15b971347c656327561cbdb9ef0b03b5fa5bf958afedace67ef098b59c2",
    "historical_auditor": "a3031d907c5eecf3801a69c733ee355b4c3ecf410c36173987e5ca8c12ec0e2e",
    "original_selector": "3ccbd83e505532fa32829f85384b94da49f35ea42e25a8a61e2bf55fe3f23bf2",
    "selection_auditor": "5bbcf1582c668f421eeeb32a9b604c977a728028ba5204ad45348e82135d36e9",
    "timeout_policy": "642cb6cbfc5196047551e4a20d03102bb53924256212ec4e649a47984455b8c8",
    "selection_policy": "357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1",
    "noise_policy": "2f33c1f3d801bacd27492c7649b1fe1cb79ee175ef0c6e90413425c34943e1a3",
    "launcher": "6ab2de516cd1d92011f1d48ca4164a26df66e125540eedbeaaf5236d7fd643ac",
    "preparation_auditor": "9698c2988eccdbaf9c91675d62cf0a8ee4f8474439e47a984828e9b106096d1d",
    "development_subjects": "824e7af0819fb7609c0e739b4ab3a4a0bebee9d8aece49922bc998f4907b4aec",
    "subject_overrides": "555b758e0b50ce7461603fdb1ddbc23255fd28d3665160230062fb3b144fb4e9",
    "allocation": "0bdcc1c3f9e8ae3e1bad6caac19015f40ee677b39d8f7c9b020e9a074cc84f3d",
    "experiment_config": "a4a9dac6552adec745bb09b8eea454025188ce9543e2b8d8ee98b9ad3dc6611e",
    "gnu_watchdog": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766",
    "historical_watchdog": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02",
    "receipt_index": "8bc7eb7911efd67734243f3fc1fb4b8b2477edd90c6aa20cc066fd96df359af3",
}

ORIGINAL_PATHS = {
    "preparation_freeze": BASE / "preparation-freeze.json",
    "p1_approval": ROOT / "docs/protocol-records/stage5-problem1-selection-approval.json",
    "p2_approval": revised_timeout_900.P2_APPROVAL,
    "p3_approval": noise_policy.P3_APPROVAL,
    "combined_approval": noise_policy.APPROVAL,
    "plan": BASE / "experiment-plan.json",
    "noise_preflight": BASE / "noise-preflight.json",
    "noise_rate_preflight": BASE / "noise-rate-preflight.json",
    "original_adapter": ROOT / "tools/stage5/audit_revised_timeout_900.py",
    "historical_auditor": ROOT / "tools/stage5/audit_g2f600_pilot.py",
    "original_selector": ROOT / "tools/stage5/revised_selection.py",
    "selection_auditor": ROOT / "tools/stage5/audit_revised_selection.py",
    "timeout_policy": revised_timeout_900.POLICY_PATH,
    "selection_policy": revised_selection.POLICY_PATH,
    "noise_policy": noise_policy.POLICY,
    "launcher": ROOT / "tools/stage5/launch_revised_campaign.py",
    "preparation_auditor": ROOT / "tools/stage5/audit_revised_preparation.py",
    "development_subjects": revised_timeout_900.HISTORICAL_SUBJECTS,
    "subject_overrides": revised_timeout_900.REVISED_SUBJECT_OVERRIDES,
    "allocation": ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
    "experiment_config": revised_timeout_900.HISTORICAL_CONFIG,
    "gnu_watchdog": Path("/usr/bin/gnutimeout"),
    "historical_watchdog": Path("/usr/bin/timeout"),
}

_ORIGINAL_FACTORY = original_adapter.scientific_auditor
_FACTORY_LOCK = threading.Lock()


def _require_assertions_enabled():
    if sys.flags.optimize:
        raise ConfigurationError("Postrun scientific reconstruction requires Python assertions (no -O/-OO/PYTHONOPTIMIZE)")


def receipt_index_sha256():
    """Bind all and only the planned receipt bytes in a canonical index."""
    plan = json.loads(ORIGINAL_PATHS["plan"].read_text())
    units = plan["units"]
    raw = BASE.resolve() / "raw"
    if len(units) != 2700 or not raw.is_dir():
        raise ConfigurationError("Postrun receipt grid is incomplete")
    entries = []
    for unit in units:
        output = Path(unit["unit_output"])
        if output.is_symlink() or not output.resolve().is_relative_to(raw):
            raise ConfigurationError("Postrun unit is outside the revised raw namespace")
        receipt = output / "receipt.json"
        if receipt.is_symlink() or not receipt.is_file():
            raise ConfigurationError("Postrun unit lacks a regular terminal receipt")
        entries.append({"unit": str(output.resolve().relative_to(BASE.resolve())),
                        "receipt_sha256": digest(receipt)})
    names = {Path(entry["unit"]).name for entry in entries}
    if len(names) != 2700 or {path.name for path in raw.iterdir()} != names or any(
        not path.is_dir() or path.is_symlink() for path in raw.iterdir()
    ):
        raise ConfigurationError("Missing, duplicated, or unexpected raw unit")
    entries.sort(key=lambda entry: entry["unit"])
    payload = json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def current_analysis_bindings():
    """Compute exact launch and postrun-code identities; never mutate evidence."""
    if source_identity() != SOURCE_SHA256:
        raise ConfigurationError("Scientific source identity changed")
    found = {name: digest(path) for name, path in ORIGINAL_PATHS.items()}
    found["receipt_index"] = receipt_index_sha256()
    if found != ORIGINAL_SHA256:
        raise ConfigurationError("Original Stage 5 provenance changed")
    return {"scientific_source_identity": SOURCE_SHA256,
            "protocol_version": REVISED_PROTOCOL,
            **{name + "_sha256": value for name, value in found.items()},
            "postrun_code_sha256": digest(Path(__file__))}


def analysis_statement(bindings):
    return ("I approve read-only postrun scientific reconstruction of the revised "
            "Stage 5 development campaign bound to preparation-freeze SHA-256 "
            f"{bindings['preparation_freeze_sha256']} using postrun code SHA-256 "
            f"{bindings['postrun_code_sha256']}, and creation of scientific-audit.json "
            "only after complete verification. I do not authorize experiment "
            "execution, historical or reserved-final analysis, evidence replacement, "
            "or N/D selection.")


def validate_analysis_approval(record, bindings):
    expected = {"schema_version": 1,
                "status": "APPROVED_STAGE5_POSTRUN_SCIENTIFIC_ANALYSIS_ONLY",
                "approved_by": "researcher",
                "source": "direct user message in this chat",
                "statement": analysis_statement(bindings),
                "scopes": ["reconstruct_revised_development_units",
                           "create_scientific_audit_after_complete_verification"],
                "bindings": bindings}
    if record != expected:
        raise ConfigurationError("Missing or mismatched postrun analysis approval")


def require_analysis_approval():
    """Combine original production gates with a separate analysis-only decision."""
    noise_policy.require_approved_preflight()
    if audit_preparation(allow_results=True)["verdict"] != "PASS":
        raise ConfigurationError("Original revised preparation audit failed")
    bindings = current_analysis_bindings()
    if not ANALYSIS_APPROVAL.is_file():
        raise ConfigurationError("PENDING_POSTRUN_ANALYSIS_RESEARCHER_APPROVAL")
    validate_analysis_approval(json.loads(ANALYSIS_APPROVAL.read_text()), bindings)
    return {"analysis_approval_sha256": digest(ANALYSIS_APPROVAL), **bindings}


def corrected_scientific_auditor(*, protocol_version):
    """Reuse the approved adapter; restore the real tag only for training load."""
    _require_assertions_enabled()
    require_analysis_approval()
    if protocol_version != REVISED_PROTOCOL or revised_timeout_900.load_policy()["protocol_version"] != REVISED_PROTOCOL:
        raise ConfigurationError("Postrun analysis requires the revised development protocol")
    auditor = _ORIGINAL_FACTORY(protocol_version=protocol_version)
    original_load_training = auditor.load_training

    def load_revised_training(compatible):
        if compatible.get("protocol_version") != LEGACY_PROTOCOL:
            raise ConfigurationError("Unexpected historical-auditor compatibility settings")
        restored = {**compatible, "protocol_version": REVISED_PROTOCOL}
        revised_timeout_900.check_revised_settings(restored, revised_timeout_900.load_policy())
        noise_policy.require_approved_preflight(restored)
        return original_load_training(restored)

    auditor.load_training = load_revised_training
    return auditor


def _write_once(path, record):
    """Publish complete JSON atomically without replacing any existing evidence."""
    if path.exists():
        raise FileExistsError(path)
    data = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    fd, staging = tempfile.mkstemp(prefix=".scientific-audit-staging-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staging, path)
    except Exception:
        # Retain staging evidence for inspection after an unexpected failure.
        raise
    else:
        os.unlink(staging)


def create_scientific_audit():
    """Future explicitly authorized, create-only audit; never runs a worker."""
    _require_assertions_enabled()
    authorization = require_analysis_approval()
    if AUDIT.exists():
        raise FileExistsError(AUDIT)
    units = json.loads(ORIGINAL_PATHS["plan"].read_text())["units"]
    auditor = corrected_scientific_auditor(protocol_version=REVISED_PROTOCOL)
    paired, recovery_cache, training_cache = {}, {}, {}
    rows = [auditor.audit_unit(unit, paired, recovery_cache, training_cache) for unit in units]
    outcomes = dict(Counter(row["outcome"] for row in rows))
    if len(rows) != 2700 or len(paired) != 108 or outcomes != {"completed": 2700}:
        raise ConfigurationError("Postrun scientific reconstruction is incomplete")
    if require_analysis_approval() != authorization:
        raise ConfigurationError("Postrun authorization changed during reconstruction")
    report = {"verdict": "PASS", "completed": now(), "planned": 2700,
              "checked": len(rows), "outcomes": outcomes, "noise_instances": len(paired),
              "source_sha256": SOURCE_SHA256,
              "auditor_sha256": ORIGINAL_SHA256["historical_auditor"],
              "postrun_analysis_approval_sha256": authorization["analysis_approval_sha256"],
              "postrun_analysis_code_sha256": authorization["postrun_code_sha256"],
              "receipt_index_sha256": authorization["receipt_index_sha256"],
              "scope": "Persisted trace/query/label reconstruction and frozen-tree recovery fits; no trusted process or experimental unit rerun.",
              "rows": rows}
    _write_once(AUDIT, report)
    return report


def selection_statement(bindings):
    return ("I approve selection-evidence binding for the completed revised "
            "Stage 5 development campaign using scientific-audit SHA-256 "
            f"{bindings['scientific_audit_sha256']} and postrun analysis approval "
            f"SHA-256 {bindings['analysis_approval_sha256']}. This decision does "
            "not authorize experiment execution or an N/D selection in this task.")


def selection_bindings(authorization):
    if not AUDIT.is_file():
        raise ConfigurationError("Approved postrun scientific audit is absent")
    audit = json.loads(AUDIT.read_text())
    if (audit.get("verdict"), audit.get("planned"), audit.get("checked"),
            audit.get("noise_instances"), audit.get("outcomes")) != (
            "PASS", 2700, 2700, 108, {"completed": 2700}) or \
            not isinstance(audit.get("rows"), list) or len(audit["rows"]) != 2700:
        raise ConfigurationError("Postrun scientific audit is not complete")
    expected = {(unit["N"], unit["D"], unit["subject_key"], unit["rate"], unit["seed"])
                for unit in json.loads(ORIGINAL_PATHS["plan"].read_text())["units"]}
    try:
        observed = [(row["N"], row["D"], row["subject"], row["rate"], row["seed"])
                    for row in audit["rows"] if row["outcome"] == "completed"]
        unique = set(observed)
    except (KeyError, TypeError) as exc:
        raise ConfigurationError("Postrun scientific audit has malformed rows") from exc
    if len(observed) != 2700 or len(unique) != 2700 or unique != expected:
        raise ConfigurationError("Postrun scientific audit row identities differ from the frozen plan")
    if (audit.get("postrun_analysis_approval_sha256") != authorization["analysis_approval_sha256"] or
            audit.get("postrun_analysis_code_sha256") != authorization["postrun_code_sha256"] or
            audit.get("receipt_index_sha256") != authorization["receipt_index_sha256"] or
            audit.get("source_sha256") != SOURCE_SHA256 or
            audit.get("auditor_sha256") != ORIGINAL_SHA256["historical_auditor"]):
        raise ConfigurationError("Postrun scientific audit provenance differs")
    return {"analysis_approval_sha256": authorization["analysis_approval_sha256"],
            "postrun_code_sha256": authorization["postrun_code_sha256"],
            "scientific_audit_sha256": digest(AUDIT),
            "receipt_index_sha256": authorization["receipt_index_sha256"],
            "preparation_freeze_sha256": ORIGINAL_SHA256["preparation_freeze"],
            "plan_sha256": ORIGINAL_SHA256["plan"],
            "scientific_source_identity": SOURCE_SHA256}


def validate_selection_approval(record, bindings):
    expected = {"schema_version": 1,
                "status": "APPROVED_STAGE5_POSTRUN_SELECTION_EVIDENCE_BINDING",
                "approved_by": "researcher",
                "source": "direct user message in this chat",
                "statement": selection_statement(bindings),
                "scopes": ["bind_verified_postrun_scientific_evidence_only"],
                "bindings": bindings}
    if record != expected:
        raise ConfigurationError("Missing or mismatched selection-evidence approval")


def original_selection_sources():
    """Mirror the unchanged selector's exact sha256 map, with no extra key."""
    return {"plan": ORIGINAL_PATHS["plan"], "audit": AUDIT,
            "noise_preflight": ORIGINAL_PATHS["noise_preflight"],
            "allocation": ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
            "subjects_config": revised_timeout_900.HISTORICAL_SUBJECTS,
            "config": revised_timeout_900.HISTORICAL_CONFIG,
            "selection_policy": revised_selection.POLICY_PATH,
            "timeout_policy": revised_timeout_900.POLICY_PATH,
            "subject_timeout_overrides": revised_timeout_900.REVISED_SUBJECT_OVERRIDES,
            "scientific_auditor": ORIGINAL_PATHS["historical_auditor"],
            "audit_adapter": ORIGINAL_PATHS["original_adapter"]}


def require_selection_binding():
    """Verify the additive decision and freeze before any selection calculation."""
    authorization = require_analysis_approval()
    bindings = selection_bindings(authorization)
    if not SELECTION_APPROVAL.is_file():
        raise ConfigurationError("PENDING_POSTRUN_SELECTION_BINDING_RESEARCHER_APPROVAL")
    validate_selection_approval(json.loads(SELECTION_APPROVAL.read_text()), bindings)
    approval_sha256 = digest(SELECTION_APPROVAL)
    if not SELECTION_FREEZE.is_file():
        raise ConfigurationError("Approved postrun selection-evidence freeze is absent")
    expected = {"status": "APPROVED_SELECTION_EVIDENCE_BINDING",
                "protocol_version": REVISED_PROTOCOL,
                "source_sha256": SOURCE_SHA256,
                "sha256": {name: digest(path) for name, path in original_selection_sources().items()},
                "postrun": {**bindings, "selection_approval_sha256": approval_sha256}}
    if json.loads(SELECTION_FREEZE.read_text()) != expected:
        raise ConfigurationError("Postrun selection-evidence freeze differs")
    return expected["postrun"]


@contextmanager
def _scoped_corrected_factory():
    """The original loader imports this factory inside its function body."""
    if threading.active_count() != 1 or not _FACTORY_LOCK.acquire(blocking=False):
        raise ConfigurationError("Postrun factory replacement requires an isolated single-threaded call")
    try:
        if original_adapter.scientific_auditor is not _ORIGINAL_FACTORY:
            raise ConfigurationError("Original scientific-auditor factory changed")
        original_adapter.scientific_auditor = corrected_scientific_auditor
        try:
            yield
        finally:
            original_adapter.scientific_auditor = _ORIGINAL_FACTORY
    finally:
        _FACTORY_LOCK.release()


def load_postrun_official_evidence():
    """Apply only the authorized C compatibility adjustment to original checks."""
    _require_assertions_enabled()
    postrun = require_selection_binding()
    with _scoped_corrected_factory():
        units, rows, config, development, provenance = revised_selection.load_official_evidence()
    return units, rows, config, development, {**provenance, "postrun": postrun}


def select_postrun_official():
    """Future authorized entry point; never called during implementation."""
    units, rows, config, development, provenance = load_postrun_official_evidence()
    return revised_selection.select(
        units, rows, candidates=config["ND_candidates"], development_subjects=development,
        expected_rates=config["noise_rates"], expected_seeds=config["seeds"],
        provenance=provenance, historical_diagnostic_only=True)


def audit_postrun_official(report):
    """Independently check a future selection report against the same evidence."""
    from tools.stage5.audit_revised_selection import audit_selection

    units, rows, config, development, provenance = load_postrun_official_evidence()
    if report.get("provenance") != provenance:
        raise ConfigurationError("Postrun selection report provenance differs")
    return audit_selection(
        units, rows, report, revised_selection.load_policy(),
        development_subjects=development, expected_rates=config["noise_rates"],
        expected_seeds=config["seeds"], candidates=config["ND_candidates"])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Approval-gated revised Stage 5 postrun analysis")
    parser.add_argument("action", choices=["create-scientific-audit"])
    args = parser.parse_args(argv)
    if args.action == "create-scientific-audit":
        report = create_scientific_audit()
        print(f"{report['verdict']} {report['checked']}/{report['planned']}")


if __name__ == "__main__":
    main()
