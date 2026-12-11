from string_isonoise.grammar2fix.dfa_adapter import load_dfa, verify_upstream
from string_isonoise.evaluation.pta_rpni_candidate import build_pta_rpni_candidate
from string_isonoise.models import Label


def test_actual_code_and_direct_equivalence(context, evidence):
    verify_upstream()
    DFA = load_dfa()
    assert DFA.gen_dfa.__code__.co_filename.endswith("external/grammar2fix/DFA_Grammar/DFA.py")
    direct = DFA()
    direct.gen_dfa(sorted(["aa", "a", "c"]))
    direct = DFA.conv_rpni_merge(direct, ["b"], "a")
    adapter = build_pta_rpni_candidate(evidence, context)
    for s in ["", "a", "aa", "b", "c", "abc", "z", "cccc"]:
        assert (adapter((s,)) is Label.FAIL) == direct.isAccepting(s)


def test_portable_snapshot_excludes_only_generated_bytecode(tmp_path):
    import shutil
    import pytest
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root
    from string_isonoise.exceptions import UpstreamError

    original = upstream_root()
    copy = tmp_path / "grammar2fix"
    shutil.copytree(original, copy, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(original.parent / "grammar2fix.sha256.json", tmp_path / "grammar2fix.sha256.json")
    verify_upstream(copy)
    (copy / "DFA_Grammar/DFA.py").write_text("changed source")
    with pytest.raises(UpstreamError, match="Pinned source changed"):
        verify_upstream(copy)
