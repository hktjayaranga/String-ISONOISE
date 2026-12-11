import os
from pathlib import Path
import pytest
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.io import read_json, read_labels
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle


def test_real_quixbugs_export(tmp_path):
    benchmark = os.environ.get("QUIXBUGS_PATH")
    if not benchmark:
        pytest.skip("Set QUIXBUGS_PATH to existing benchmark; tests never download it")
    p = export_evidence(
        subject="is_valid_parenthesization",
        benchmark=Path(benchmark),
        output=tmp_path / "run",
        seed=17,
        run_id="test",
        timeout=60,
    )
    e = load_evidence(p)
    HR = QuixBugsOracle(Path(benchmark), "is_valid_parenthesization", timeout_seconds=5)
    assert all(HR(x) == y for x, y in e.T.items())
    assert all(p.stage not in {"pre_scan", "evaluation"} for p in e.provenance)
    OG = CompleteOracle(read_json(p / "complete_oracle.json"), Serialization(1))
    assert all(OG(x) == y for x, y in read_labels(p / "upstream_predictions.jsonl").items())
    p2 = export_evidence(
        subject="is_valid_parenthesization",
        benchmark=Path(benchmark),
        output=tmp_path / "repeat",
        seed=17,
        run_id="test",
        timeout=60,
    )
    assert (p / "evidence.jsonl").read_bytes() == (p2 / "evidence.jsonl").read_bytes()
    assert (p / "provenance.jsonl").read_bytes() == (p2 / "provenance.jsonl").read_bytes()


def test_real_online_noise_and_fixed_seed(tmp_path):
    benchmark = os.environ.get("QUIXBUGS_PATH")
    if not benchmark:
        pytest.skip("Set QUIXBUGS_PATH for online-noise integration smoke test")
    f = ("((",)
    outputs = []
    for name, rate in [("clean", 0.0), ("noisy", 0.1)]:
        outputs.append(
            export_evidence(
                subject="is_valid_parenthesization",
                benchmark=Path(benchmark),
                output=tmp_path / name,
                seed=17,
                run_id="rq1-integration-" + name,
                timeout=60,
                f=f,
                online_rate=rate,
                noise_seed=13,
            )
        )
    clean, noisy = outputs
    assert read_json(clean / "context.json")["f"] == read_json(noisy / "context.json")["f"] == list(f)
    report = read_json(noisy / "manifest.json")
    assert report["injected_mistakes"] > 0
    from string_isonoise.io import read_jsonl

    events = read_jsonl(noisy / "online_noise.jsonl")
    assert all(not e["injected_now"] for e in events if tuple(e["input"]) == f)
    assert report["injected_mistakes"] == sum(e["injected_now"] for e in events)
    # Exact seeded repeat; later queries are not forced to equal the clean trajectory.
    again = export_evidence(
        subject="is_valid_parenthesization",
        benchmark=Path(benchmark),
        output=tmp_path / "noisy-repeat",
        seed=17,
        run_id="rq1-integration-noisy",
        timeout=60,
        f=f,
        online_rate=0.1,
        noise_seed=13,
    )
    assert (again / "online_noise.jsonl").read_bytes() == (noisy / "online_noise.jsonl").read_bytes()
