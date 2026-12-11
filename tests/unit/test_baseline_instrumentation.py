import pytest
from string_isonoise.grammar2fix.baseline_worker import instrument_source
from string_isonoise.grammar2fix.dfa_adapter import upstream_root
from string_isonoise.exceptions import UpstreamError


def test_patch_is_minimal_and_anchored():
    source = (upstream_root() / "QuixBugs_GE.py").read_text()
    patched = instrument_source(source)
    assert source != patched
    assert patched.count("sison_recorder.begin(") == 1
    assert patched.count("sison_recorder.active=False") == 1
    assert patched.index("test_case_labels=np.array") < patched.index("sison_recorder.begin(")
    assert patched.index("sison_recorder.active=False") < patched.index("predicted_labels=[]")
    with pytest.raises(UpstreamError):
        instrument_source("wrong source")
