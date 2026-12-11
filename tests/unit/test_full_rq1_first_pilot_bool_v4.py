"""Synthetic-only checks for the first-pilot Boolean contract.

No benchmark source is imported or executed; run_process is replaced by an
in-memory raw-record writer in a disposable temporary directory.
"""

import hashlib
import json
import time
from pathlib import Path

import pytest

from tools.full_rq1_validation_v4 import contract, execution, verifier


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    ("buggy_type", "buggy_value", "expected"),
    [("bool", True, "DEFINED_FAIL"), ("int", 1, "INCONCLUSIVE"),
     ("str", "True", "INCONCLUSIVE")],
)
def test_only_boolean_returns_can_be_labelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    buggy_type: str, buggy_value: object, expected: str,
) -> None:
    attempt = tmp_path / "synthetic-attempt"
    attempt.mkdir()
    subject = {"canonical_identity": contract.STRICT_BOOLEAN_SUBJECT,
               "benchmark_family": "QuixBugs",
               "python_function": "is_valid_parenthesization",
               "python_return_type": "bool",
               "python_execution": {"interpreter_path": "/synthetic/python"}}

    def fake_process(argv, cwd, evidence_dir, resources, wall, soft, hard, stdin_path=None):
        evidence_dir.mkdir(parents=True, exist_ok=False)
        role = evidence_dir.name
        result_path = Path(argv[6])
        result_type, result_value = ((buggy_type, buggy_value) if role == "buggy"
                                     else ("bool", False))
        result_path.write_text(json.dumps({"status": "RETURNED", "type": result_type,
                                           "value": result_value}), encoding="utf-8")
        stdout, stderr = evidence_dir / "stdout.bin", evidence_dir / "stderr.bin"
        stdout.write_bytes(b"")
        stderr.write_bytes(b"")
        return {"argv": argv, "returncode": 0, "timed_out": False,
                "output_cap_hit": False, "stdout_path": str(stdout),
                "stdout_sha256": _hash(stdout), "stdout_bytes": 0,
                "stderr_path": str(stderr), "stderr_sha256": _hash(stderr),
                "stderr_bytes": 0, "cgroup_path": "/synthetic/private-leaf",
                "wall_limit_seconds": wall}

    monkeypatch.setattr(execution, "run_process", fake_process)
    result = execution.evaluate_python(subject, ("((",), attempt, 0,
                                       {"per_call_wall_seconds": 2,
                                        "call_cpu_soft_seconds": 3,
                                        "call_cpu_hard_seconds": 4},
                                       time.monotonic() + 30)
    assert result["outcome"] == expected
    raw = result["records"]["buggy"]
    assert _hash(Path(raw["result_path"])) == raw["result_sha256"]
    if expected == "INCONCLUSIVE":
        assert result["reason"] == "buggy non-Boolean RETURNED"
        event = {"input": ["(("], "execution": result}
        with pytest.raises(contract.ContractError, match="Non-Boolean result"):
            verifier._semantic_from_raw(event, subject, attempt)
    else:
        event = {"input": ["(("], "execution": result}
        assert verifier._semantic_from_raw(event, subject, attempt) == expected


def test_resource_shape_remains_strict_for_pending_binding() -> None:
    policy = {"per_call_wall_seconds": 2, "compiler_wall_seconds": 120,
              "whole_attempt_seconds": 3600, "kill_grace_seconds": 2,
              "address_space_bytes": 1610612736, "output_cap_bytes": 4194304,
              "file_cap_bytes": 67108864, "aggregate_memory_bytes": 2147483648,
              "max_pids": 32, "call_cpu_soft_seconds": 3,
              "call_cpu_hard_seconds": 4, "compiler_cpu_soft_seconds": 3,
              "compiler_cpu_hard_seconds": 4,
              "cgroup_path": "/sys/fs/cgroup/private/fixture"}
    contract.validate_resources(policy)
    with pytest.raises(contract.ContractError, match="Resource policy fields changed"):
        contract.validate_resources(dict(policy, concurrency=1))
    with pytest.raises(contract.ContractError, match="Invalid compiler_cpu_soft_seconds"):
        contract.validate_resources(dict(policy, compiler_cpu_soft_seconds=None))
