from dataclasses import dataclass
from pathlib import Path
from .. import GRAMMAR2FIX_COMMIT
from ..models import TrainingSet, ProvenanceRecord
from ..core.context import Grammar2FixContext
from ..core.trusted_set import trusted_inputs
from ..exceptions import InvalidEvidence
from ..io import read_json, read_jsonl, read_labels, evidence_digest


@dataclass(frozen=True)
class EvidenceRecord:
    T: TrainingSet
    context: Grammar2FixContext
    metadata: dict
    provenance: tuple[ProvenanceRecord, ...]
    manifest: dict


def load_evidence(directory: Path) -> EvidenceRecord:
    metadata = read_json(directory / "context.json")
    manifest = read_json(directory / "manifest.json")
    if manifest.get("schema_version") != 1 or metadata.get("grammar2fix_commit") != GRAMMAR2FIX_COMMIT:
        raise InvalidEvidence("Unsupported evidence schema or wrong Grammar2Fix commit")
    if manifest.get("condition") != "clean" or manifest.get("scope") != "selected_learning_run":
        raise InvalidEvidence(
            "Tclean requires clean selected-learning evidence, never pre-scan or RQ1 noisy data"
        )
    context = Grammar2FixContext.from_input(
        tuple(metadata["f"]), metadata["fmin"], metadata.get("allowed_characters")
    )
    if metadata["multiple_inputs"] != context.multiple_inputs:
        raise InvalidEvidence("Context arity/flag mismatch")
    T = read_labels(directory / "evidence.jsonl")
    trusted_inputs(T, context)
    if manifest.get("evidence_sha256") != evidence_digest(T):
        raise InvalidEvidence("Evidence fingerprint differs from manifest")
    provenance = tuple(
        ProvenanceRecord(
            tuple(row["input"]),
            row["query_order"],
            row["stage"],
            row["branch_id"],
            row.get("branch_fmin"),
            row.get("cache_hit", False),
        )
        for row in read_jsonl(directory / "provenance.jsonl")
    )
    if any(p.stage in {"pre_scan", "evaluation"} or p.input not in T for p in provenance):
        raise InvalidEvidence("Provenance contains non-learning calls")
    if [p.query_order for p in provenance] != list(range(len(provenance))):
        raise InvalidEvidence("Query order must be consecutive from zero, including trusted seed")
    if {p.input for p in provenance} != set(T):
        raise InvalidEvidence("Every evidence input must have learning provenance")
    return EvidenceRecord(T, context, metadata, provenance, manifest)
