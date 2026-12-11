"""Only disposable programs exercise the approved GNU C watchdog."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.oracle import c_trusted_oracle as c_oracle


def test_bounded_c_path_uses_verified_gnu_for_success_failure_and_timeout():
    assert hashlib.sha256(c_oracle.GNU_WATCHDOG.read_bytes()).hexdigest() == c_oracle.GNU_WATCHDOG_SHA256
    success = c_oracle.bounded_run(["/bin/true"], timeout=.2, program=True)
    failure = c_oracle.bounded_run(["/bin/false"], timeout=.2, program=True)
    assert success.returncode == 0 and failure.returncode == 1
    assert success.args[0] == failure.args[0] == str(c_oracle.GNU_WATCHDOG)
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        c_oracle.bounded_run(["/bin/sleep", "2"], timeout=.2, program=True)
    assert caught.value.cmd[0] == str(c_oracle.GNU_WATCHDOG)


@pytest.mark.parametrize("change,reason", [
    ("missing", "unavailable"), ("uutils_path", "identity changed"),
    ("bad_hash", "identity changed"),
])
def test_missing_or_unapproved_live_watchdog_fails_closed(tmp_path, monkeypatch, change, reason):
    if change == "missing": monkeypatch.setattr(c_oracle, "GNU_WATCHDOG", tmp_path / "missing")
    if change == "uutils_path":
        copied_uutils = tmp_path / "uutils-timeout"
        shutil.copyfile("/usr/bin/timeout", copied_uutils)
        monkeypatch.setattr(c_oracle, "GNU_WATCHDOG", copied_uutils)
    if change == "bad_hash": monkeypatch.setattr(c_oracle, "GNU_WATCHDOG_SHA256", "0" * 64)
    with pytest.raises(ConfigurationError, match=reason):
        c_oracle.bounded_run(["/bin/true"], timeout=.2, program=True)


def test_verified_open_file_is_the_executed_file(tmp_path, monkeypatch):
    approved = tmp_path / "approved-timeout"
    replacement = tmp_path / "replacement-timeout"
    shutil.copyfile(c_oracle.GNU_WATCHDOG, approved)
    approved.chmod(0o755)
    replacement.write_text("not an executable\n")
    monkeypatch.setattr(c_oracle, "GNU_WATCHDOG", approved)
    original_popen = c_oracle.subprocess.Popen

    def replace_path_after_verification(*args, **kwargs):
        os.replace(replacement, approved)
        return original_popen(*args, **kwargs)

    monkeypatch.setattr(c_oracle.subprocess, "Popen", replace_path_after_verification)
    result = c_oracle.bounded_run(["/bin/true"], timeout=.2, program=True)
    assert result.returncode == 0
    assert approved.read_text() == "not an executable\n"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required for synthetic C fixture")
def test_two_second_term_and_kill_grace_contain_managed_c_child(tmp_path):
    source = tmp_path / "fork.c"
    binary = tmp_path / "fork"
    child_pid = tmp_path / "child.pid"
    source.write_text('''#include <signal.h>
#include <stdio.h>
#include <unistd.h>
int main(int argc, char **argv) {
    signal(SIGTERM, SIG_IGN);
    pid_t child = fork();
    if (child < 0) return 3;
    if (child == 0) { for (;;) pause(); }
    FILE *file = fopen(argv[1], "w");
    if (!file) return 4;
    fprintf(file, "%ld\\n", (long)child);
    fclose(file);
    for (;;) pause();
}
''')
    subprocess.run(["gcc", str(source), "-o", str(binary)], check=True)
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        c_oracle.bounded_run([str(binary), str(child_pid)], timeout=2, program=True,
                             kill_grace_seconds=2)
    elapsed = time.monotonic() - started
    assert caught.value.timeout == 2
    assert 3.8 <= elapsed < 5.8
    pid = int(child_pid.read_text())
    try:
        state = Path(f"/proc/{pid}/stat").read_text().split()[2]
    except FileNotFoundError:
        state = "gone"
    assert state in {"Z", "X", "gone"}
