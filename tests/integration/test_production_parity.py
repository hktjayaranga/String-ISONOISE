"""Saved development evidence only. Missing local artifacts are explicitly skipped."""

from pathlib import Path

import pytest

from string_isonoise.evaluation.production_parity import verify_production_parity

ROOT = Path(__file__).resolve().parents[2]


def test_saved_b3_char_1_2_production_parity():
    source = ROOT / "results/raw/clean-detection-smoke/seed-17-verified"
    b3 = ROOT / "results/raw/ngram_decision_tree-development"
    if not source.exists() or not b3.exists():
        pytest.skip("Frozen local B3 artifacts required; run verify_production_parity.py with their paths")
    report = verify_production_parity(source, b3)
    assert report["parity"]
    assert set(report["subjects"]) == {
        "lcs_length",
        "longest_common_subsequence",
        "is_valid_parenthesization",
    }
    assert all(row["parity"] for row in report["subjects"].values())
