"""Isolated QuixBugs comparison preserving the pinned driver's exception behaviour."""

import copy
import ctypes
import importlib.util
import math
import multiprocessing
import os
import pickle
import signal
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from ..models import Label, ProgramInput
from ..exceptions import ConfigurationError, OracleExecutionTimeout, UpstreamError

CANDIDATES = ("lcs_length", "longest_common_subsequence", "levenshtein", "is_valid_parenthesization")


class UnitDeadlineExceeded(Exception):
    """The shared whole-unit wall-clock budget expired without producing a label."""


@dataclass(frozen=True)
class UnitDeadline:
    """Absolute monotonic deadline shared by every untimed oracle call in one unit."""

    end_monotonic: float

    def __post_init__(self) -> None:
        remaining = self.end_monotonic - time.monotonic()
        if not math.isfinite(self.end_monotonic) or remaining <= 0 or remaining > 900:
            raise ConfigurationError("Untimed QuixBugs execution requires a finite unit deadline within 900 seconds")

    def remaining(self) -> float:
        remaining = self.end_monotonic - time.monotonic()
        if remaining <= 0:
            raise UnitDeadlineExceeded("Whole-unit deadline expired during QuixBugs execution")
        return remaining


def validate_execution_timeout(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ConfigurationError(
            "oracle_execution_timeout_seconds must be explicitly configured and finite/positive"
        )
    return float(value)


def _load_function(path: Path, subject: str) -> Callable[..., Any]:
    spec = importlib.util.spec_from_file_location(f"_sison_{path.parent.name}_{subject}", path)
    if spec is None or spec.loader is None:
        raise ConfigurationError(f"Cannot load benchmark {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, subject)


def _guard_parent(parent_pid: int) -> None:
    # The whole-unit subprocess can itself be killed on timeout. Linux must then
    # also kill its active oracle child, even though the parent's finally cannot run.
    if sys.platform == "linux":
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:  # PR_SET_PDEATHSIG
            raise OSError(ctypes.get_errno(), "Cannot install oracle parent-death guard")
    if os.getppid() != parent_pid:
        raise RuntimeError("Oracle parent exited before worker startup")


def _execute(
    path: Path,
    subject: str,
    x: ProgramInput,
    result_path: Path,
    parent_pid: int,
) -> None:
    """Only this child executes subject code; result transport is outside its catch."""
    _guard_parent(parent_pid)
    function = _load_function(path, subject)
    try:
        value = function(*copy.deepcopy(x))
    except BaseException:
        # Distinct sys.exc_info() tuples from the upstream driver compare unequal.
        # Never compare normalized exception descriptors as successful values.
        outcome = ("program_exception", None)
    else:
        outcome = ("returned", value)
    # Pickling/loading errors and worker crashes are infrastructure failures.
    # A file avoids a full IPC pipe preventing the child from exiting before join.
    with result_path.open("wb") as stream:
        pickle.dump(outcome, stream)


class QuixBugsOracle:
    def __init__(self, benchmark: Path, subject: str, *, timeout_seconds: float | None,
                 unit_deadline: UnitDeadline | None = None) -> None:
        if timeout_seconds is None and not isinstance(unit_deadline, UnitDeadline):
            raise ConfigurationError("Untimed QuixBugs execution requires a bounded unit deadline")
        self.timeout_seconds = (
            None if timeout_seconds is None else validate_execution_timeout(timeout_seconds)
        )
        self.unit_deadline = unit_deadline if timeout_seconds is None else None
        if subject not in CANDIDATES:
            raise ConfigurationError(f"Unsupported QuixBugs subject {subject}")
        self.benchmark = Path(benchmark)
        self.subject = subject

    def run(self, implementation_role: str, x: ProgramInput) -> tuple[str, Any]:
        directory = {"buggy": "python_programs", "golden": "correct_python_programs"}[implementation_role]
        path = self.benchmark / directory / f"{self.subject}.py"
        with tempfile.TemporaryDirectory(prefix="string-isonoise-oracle-") as tmp:
            result_path = Path(tmp) / "result.pickle"
            process = multiprocessing.get_context("spawn").Process(
                target=_execute,
                args=(path, self.subject, x, result_path, os.getpid()),
            )
            try:
                if self.unit_deadline is not None:
                    self.unit_deadline.remaining()
                process.start()
                process.join(self.timeout_seconds if self.unit_deadline is None
                             else self.unit_deadline.remaining())
                if process.is_alive():
                    if self.unit_deadline is not None:
                        raise UnitDeadlineExceeded("Whole-unit deadline expired during QuixBugs execution")
                    raise OracleExecutionTimeout(
                        self.subject,
                        implementation_role,
                        x,
                        self.timeout_seconds,
                    )
                if self.unit_deadline is not None:
                    self.unit_deadline.remaining()
                if process.exitcode != 0:
                    raise UpstreamError(
                        f"Oracle worker failed: {self.subject} {implementation_role}, "
                        f"input {x!r}, exit code {process.exitcode}"
                    )
                with result_path.open("rb") as stream:
                    outcome = pickle.load(stream)
                if (
                    not isinstance(outcome, tuple)
                    or len(outcome) != 2
                    or outcome[0]
                    not in {
                        "returned",
                        "program_exception",
                    }
                ):
                    raise UpstreamError("Invalid oracle worker outcome")
                if self.unit_deadline is not None:
                    self.unit_deadline.remaining()
                return outcome
            except (OracleExecutionTimeout, UnitDeadlineExceeded, UpstreamError):
                raise
            except Exception as exc:
                raise UpstreamError(
                    f"Oracle worker/transport failed: {self.subject} {implementation_role}, input {x!r}: {exc}"
                ) from exc
            finally:
                if process.pid is not None:
                    if process.is_alive():
                        process.terminate()
                        process.join(0.2)  # Cleanup grace, not an execution budget.
                        if process.is_alive():
                            process.kill()
                    process.join()
                process.close()

    def __call__(self, x: ProgramInput) -> Label:
        buggy = self.run("buggy", x)
        golden = self.run("golden", x)
        if buggy[0] == "program_exception" or golden[0] == "program_exception":
            return Label.FAIL
        return Label.PASS if buggy[1] == golden[1] else Label.FAIL
