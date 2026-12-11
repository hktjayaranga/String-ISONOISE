import pytest
from string_isonoise.models import Label, LabelledTest, training_set
from string_isonoise.grammar2fix.query_recorder import QueryRecorder
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.exceptions import InvalidEvidence


def test_conflicting_duplicate():
    with pytest.raises(InvalidEvidence):
        training_set([LabelledTest(("x",), Label.PASS), LabelledTest(("x",), Label.FAIL)])
    assert len(training_set([LabelledTest(("x",), Label.PASS)] * 2)) == 1


def test_nonempty_fmin():
    with pytest.raises(InvalidEvidence):
        Grammar2FixContext.from_input(("x",), "")


def test_prescan_excluded_and_separate_provenance(tmp_path):
    q = QueryRecorder("fixture", 0)
    q.record(("pre_scan_only",), Label.PASS, False)
    q.begin(("a",))
    q.branch_count = 0
    q.record(("b",), Label.PASS, False)
    q.minimized("a", 1)
    q.export(tmp_path, benchmark="fixture", benchmark_identity={}, run_id="unit", settings={})
    e = load_evidence(tmp_path)
    assert e.T == {("a",): Label.FAIL, ("b",): Label.PASS}
    assert len(e.provenance) == 2
    assert "stage" not in (tmp_path / "evidence.jsonl").read_text()


def test_online_protection_cache_and_rejected_as_clean(tmp_path):
    q = QueryRecorder("fixture", 0, online_rate=1, noise_seed=10)
    assert q.record(("scan",), Label.PASS, False) is Label.PASS
    q.begin(("a",))
    q.branch_count = 0
    assert q.record(("a",), Label.FAIL, False) is Label.FAIL
    assert q.record(("b",), Label.PASS, False) is Label.FAIL
    assert q.record(("b",), Label.PASS, True) is Label.FAIL
    q.minimized("a", 1)
    q.export(tmp_path, benchmark="fixture", benchmark_identity={}, run_id="unit", settings={})
    assert sum(e["injected_now"] for e in q.events) == 1
    with pytest.raises(InvalidEvidence, match="clean"):
        load_evidence(tmp_path)
