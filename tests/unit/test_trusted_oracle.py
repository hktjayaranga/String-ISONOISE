import multiprocessing
import os
import signal
import time

import pytest

from string_isonoise.oracle.trusted_oracle import (
    QuixBugsOracle, UnitDeadline, UnitDeadlineExceeded,
)
from string_isonoise.exceptions import ConfigurationError, OracleExecutionTimeout, UpstreamError
from string_isonoise.models import Label

SUBJECT = "is_valid_parenthesization"


def make_oracle(tmp_path, buggy, golden, timeout=2, unit_deadline=None):
    for directory, body in (("python_programs", buggy), ("correct_python_programs", golden)):
        path = tmp_path / directory / f"{SUBJECT}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"def {SUBJECT}(s):\n" + "\n".join("    " + line for line in body.splitlines()))
    return QuixBugsOracle(tmp_path, SUBJECT, timeout_seconds=timeout,
                          unit_deadline=unit_deadline)


@pytest.mark.parametrize(
    "buggy,golden,label",
    [
        ("return len(s)", "return len(s)", Label.PASS),
        ("return len(s)", "return len(s) + 1", Label.FAIL),
        ('raise ValueError("same error")', 'raise ValueError("same error")', Label.FAIL),
        ('raise ValueError("error")', "return len(s)", Label.FAIL),
        ("return len(s)", 'raise ValueError("error")', Label.FAIL),
        ("raise SystemExit(0)", "return len(s)", Label.FAIL),
    ],
)
def test_output_equality_and_exception_semantics(tmp_path, buggy, golden, label):
    assert make_oracle(tmp_path, buggy, golden)(("abc",)) is label


@pytest.mark.parametrize("role", ["buggy", "golden"])
@pytest.mark.parametrize("ignore_terminate", [False, True])
def test_timeout_is_never_a_label_and_child_is_reaped(tmp_path, role, ignore_terminate):
    pid_file = tmp_path / "pid"
    slow = "import os, time, signal\n"
    if ignore_terminate:
        slow += "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    slow += f"open({str(pid_file)!r}, 'w').write(str(os.getpid()))\ntime.sleep(20)\nreturn len(s)"
    bodies = {"buggy": "return len(s)", "golden": "return len(s)"}
    bodies[role] = slow
    oracle = make_oracle(tmp_path, **bodies, timeout=1)
    before = {p.pid for p in multiprocessing.active_children()}
    started = time.monotonic()
    with pytest.raises(OracleExecutionTimeout) as caught:
        oracle(("abc",))
    assert time.monotonic() - started < 10  # Broad bound, not a scheduling assertion.
    exc = caught.value
    assert (exc.subject, exc.implementation_role, exc.program_input, exc.timeout_seconds) == (
        SUBJECT,
        role,
        ("abc",),
        1,
    )
    assert exc.as_record()["outcome"] == "OracleExecutionTimeout"
    assert "label" not in exc.as_record()
    assert {p.pid for p in multiprocessing.active_children()} == before
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)


@pytest.mark.parametrize("body", ["return lambda: 1", "import os\nos._exit(9)"])
def test_worker_or_transport_failure_is_not_a_label(tmp_path, body):
    with pytest.raises(UpstreamError, match="worker"):
        make_oracle(tmp_path, body, "return len(s)")(("abc",))


def test_loading_failure_is_infrastructure_error(tmp_path):
    with pytest.raises(UpstreamError):
        QuixBugsOracle(tmp_path, SUBJECT, timeout_seconds=2)(("abc",))


def test_input_is_copied(tmp_path):
    oracle = make_oracle(tmp_path, "s.append('child')\nreturn s", "s.append('child')\nreturn s")
    x = (["original"],)
    assert oracle(x) is Label.PASS
    assert x == (["original"],)


@pytest.mark.parametrize("timeout", [0, -1, True, "1", float("nan"), float("inf")])
def test_explicit_positive_timeout_required(tmp_path, timeout):
    with pytest.raises(ConfigurationError, match="oracle_execution_timeout_seconds"):
        QuixBugsOracle(tmp_path, SUBJECT, timeout_seconds=timeout)


def test_explicit_no_individual_timeout_allows_slow_synthetic_quixbugs_call(tmp_path):
    body = "import time\ntime.sleep(2.2)\nreturn len(s)"
    deadline = UnitDeadline(time.monotonic() + 8)
    oracle = make_oracle(tmp_path, body, "return len(s)", timeout=None,
                         unit_deadline=deadline)
    def outer_limit(_signum, _frame):
        raise TimeoutError("synthetic outer limit")

    previous = signal.signal(signal.SIGALRM, outer_limit)
    signal.alarm(8)
    try:
        assert oracle.run("buggy", ("abc",)) == ("returned", 3)
        assert oracle(("abc",)) is Label.PASS
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def test_unbounded_direct_construction_and_invalid_deadlines_are_rejected(tmp_path):
    with pytest.raises(ConfigurationError, match="bounded unit deadline"):
        QuixBugsOracle(tmp_path, SUBJECT, timeout_seconds=None)
    for end in (float("inf"), time.monotonic() + 901):
        with pytest.raises(ConfigurationError, match="finite unit deadline"):
            UnitDeadline(end)


def test_subsequent_calls_share_one_deadline_and_never_fabricate_label(tmp_path):
    deadline = UnitDeadline(time.monotonic() + 2)
    oracle = make_oracle(tmp_path, "import time\ntime.sleep(0.35)\nreturn len(s)",
                         "return len(s)", timeout=None, unit_deadline=deadline)
    assert oracle.run("buggy", ("abc",)) == ("returned", 3)
    time.sleep(max(0, deadline.end_monotonic - time.monotonic() - 0.1))
    with pytest.raises(UnitDeadlineExceeded):
        oracle(("abc",))


def test_each_implementation_gets_its_own_window(tmp_path):
    body = "import time\ntime.sleep(0.8)\nreturn s"
    assert make_oracle(tmp_path, body, body, timeout=1.5)(("abc",)) is Label.PASS


def test_large_result_transport_does_not_block_child_join(tmp_path):
    # Larger than an OS pipe buffer; joining before draining a Pipe would deadlock.
    body = "return s * 1000000"
    assert make_oracle(tmp_path, body, body)(("abc",)) is Label.PASS


def test_execution_occurs_outside_parent(tmp_path):
    body = f"import os\nassert os.getpid() != {os.getpid()}\nreturn s"
    assert make_oracle(tmp_path, body, body)(("abc",)) is Label.PASS
