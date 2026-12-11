"""Strict process and source adapters; no experiment or approval defaults."""

from __future__ import annotations

import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

from .contract import ContractError, STRICT_BOOLEAN_SUBJECT, input_bytes, require, sha256, verify_cgroup


def _enter_limits(resources: dict, cpu_soft: int, cpu_hard: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (int(resources["address_space_bytes"]), int(resources["address_space_bytes"])))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_soft, cpu_hard))
    limit = min(int(resources["file_cap_bytes"]), int(resources["output_cap_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    cgroup = Path(resources["cgroup_path"])
    # Failure here aborts Popen. There is no non-contained fallback.
    (cgroup / "cgroup.procs").write_text(str(os.getpid()), encoding="ascii")


def _stop_tree(proc: subprocess.Popen, resources: dict) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=float(resources["kill_grace_seconds"]))
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    ckill = Path(resources["cgroup_path"]) / "cgroup.kill"
    if ckill.is_file():
        ckill.write_text("1", encoding="ascii")
    proc.wait()


def run_process(argv: list[str], cwd: Path, evidence_dir: Path, resources: dict,
                wall_seconds: float, cpu_soft: int, cpu_hard: int,
                stdin_path: Path | None = None) -> dict:
    """Run one child in a dedicated process group/cgroup and retain raw streams.

    A pre-existing evidence directory is an error. Output caps are enforced by
    RLIMIT_FSIZE on child file descriptors, not by an unbounded communicate().
    """
    require(wall_seconds > 0 and cpu_soft > 0 and cpu_hard > cpu_soft, "Invalid process limits")
    verify_cgroup(resources)
    evidence_dir.mkdir(parents=True, exist_ok=False)
    stdout_path, stderr_path = evidence_dir / "stdout.bin", evidence_dir / "stderr.bin"
    started = time.monotonic()
    proc = None
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        stdin = stdin_path.open("rb") if stdin_path is not None else subprocess.DEVNULL
        try:
            proc = subprocess.Popen(
                argv, cwd=cwd, stdin=stdin, stdout=stdout, stderr=stderr,
                start_new_session=True,
                preexec_fn=lambda: _enter_limits(resources, cpu_soft, cpu_hard),
                close_fds=True,
                env={"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C"},
            )
            try:
                returncode = proc.wait(timeout=wall_seconds)
                timed_out = False
            except subprocess.TimeoutExpired:
                timed_out = True
                returncode = None
        except (OSError, subprocess.SubprocessError) as exc:
            raise ContractError(f"Cannot start contained child: {exc}") from exc
        finally:
            if proc is not None:
                _stop_tree(proc, resources)
            if stdin_path is not None:
                stdin.close()
    verify_cgroup(resources)
    elapsed = time.monotonic() - started
    cap = int(resources["output_cap_bytes"])
    sizes = {"stdout": stdout_path.stat().st_size, "stderr": stderr_path.stat().st_size}
    return {
        "argv": argv, "returncode": returncode, "timed_out": timed_out,
        "elapsed_seconds": elapsed, "wall_limit_seconds": wall_seconds,
        "stdin_path": str(stdin_path) if stdin_path is not None else None,
        "stdin_sha256": sha256(stdin_path) if stdin_path is not None else None,
        "stdout_path": str(stdout_path), "stdout_sha256": sha256(stdout_path),
        "stderr_path": str(stderr_path), "stderr_sha256": sha256(stderr_path),
        "stdout_bytes": sizes["stdout"], "stderr_bytes": sizes["stderr"],
        "output_cap_hit": any(size >= cap for size in sizes.values()),
        "cgroup_path": resources["cgroup_path"],
    }


def _process_state(record: dict) -> str | None:
    if record["timed_out"]:
        return "TIMEOUT"
    if record["output_cap_hit"]:
        return "INCONCLUSIVE"
    if record["returncode"] is None:
        return "INCONCLUSIVE"
    if record["returncode"] != 0:
        return "CRASH"
    return None


def _decode_stdout(record: dict) -> str:
    data = Path(record["stdout_path"]).read_bytes()
    try:
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as exc:
        raise ContractError("Non-UTF-8 C stdout cannot form semantic evidence") from exc


def build_c(subject: dict, attempt: Path, resources: dict, deadline: float) -> dict:
    config = subject.get("c_execution")
    require(type(config) is dict, "C compiler binding missing")
    compiler = Path(config["compiler_path"])
    require(compiler.is_absolute() and compiler.is_file() and sha256(compiler) == config["compiler_sha256"], "Compiler changed")
    normal_flags = config.get("normal_flags")
    diagnostic_flags = config.get("diagnostic_flags")
    require(type(normal_flags) is list and all(type(x) is str for x in normal_flags), "Normal compiler flags missing")
    require(type(diagnostic_flags) is list and all(type(x) is str for x in diagnostic_flags) and
            "-fsanitize=address,undefined" in diagnostic_flags and "-fno-sanitize-recover=all" in diagnostic_flags,
            "Mandatory C diagnostics missing")
    build_dir = attempt / "build"
    build_dir.mkdir(exist_ok=False)
    binaries = {}
    records = []
    for role in ("buggy", "golden"):
        for mode, flags in (("normal", normal_flags), ("diagnostic", diagnostic_flags)):
            target = build_dir / f"{role}-{mode}"
            argv = [str(compiler), *flags, str(attempt / f"{role}.c"), "-o", str(target)]
            remaining = deadline - time.monotonic()
            require(remaining > 0, "Whole-attempt deadline exhausted during compilation")
            record = run_process(argv, build_dir, build_dir / f"{role}-{mode}-compile",
                                 resources, min(float(resources["compiler_wall_seconds"]), remaining),
                                 int(resources["compiler_cpu_soft_seconds"]), int(resources["compiler_cpu_hard_seconds"]))
            records.append(record)
            require(_process_state(record) is None and target.is_file(), f"Compilation failed: {role}/{mode}")
            binaries[f"{role}_{mode}"] = {"path": str(target), "sha256": sha256(target)}
    return {"binaries": binaries, "compilations": records}


def evaluate_c(subject: dict, value: tuple[str, ...], attempt: Path, index: int,
               build: dict, resources: dict, deadline: float) -> dict:
    require(len(value) == 1 and "\n" not in value[0] and "\0" not in value[0] and
            not value[0].startswith("-"), "Unsafe GNU echo input")
    # The source-domain contract excludes echo option/escape syntax. A single
    # argument with ASCII letters/digits/spaces/parentheses therefore serializes
    # exactly to UTF-8 bytes plus LF, matching the pinned GNU echo path.
    payload = (value[0] + "\n").encode("utf-8")
    case_dir = attempt / "calls" / f"{index:03d}"
    case_dir.mkdir(parents=True, exist_ok=False)
    input_path = case_dir / "stdin.bin"
    with input_path.open("xb") as stream:
        stream.write(payload)
    records = {}
    for role in ("buggy", "golden"):
        normal = build["binaries"][f"{role}_normal"]
        diagnostic = build["binaries"][f"{role}_diagnostic"]
        for mode, binary in (("normal", normal), ("diagnostic", diagnostic)):
            require(sha256(binary["path"]) == binary["sha256"], "Compiled binary changed")
            remaining = deadline - time.monotonic()
            require(remaining > 0, "Whole-attempt deadline exhausted")
            records[f"{role}_{mode}"] = run_process(
                [binary["path"]], case_dir, case_dir / f"{role}-{mode}", resources,
                min(float(resources["per_call_wall_seconds"]), remaining),
                int(resources["call_cpu_soft_seconds"]), int(resources["call_cpu_hard_seconds"]),
                stdin_path=input_path)
            state = _process_state(records[f"{role}_{mode}"])
            if state is not None:
                return {"outcome": "UNDEFINED_EXECUTION" if mode == "diagnostic" and state == "CRASH" else state,
                        "reason": f"{role}/{mode} {state}", "records": records,
                        "stdin_path": str(input_path), "stdin_sha256": sha256(input_path)}
            if mode == "diagnostic" and Path(records[f"{role}_{mode}"]["stderr_path"]).stat().st_size:
                return {"outcome": "UNDEFINED_EXECUTION", "reason": f"{role} diagnostic stderr", "records": records,
                        "stdin_path": str(input_path), "stdin_sha256": sha256(input_path)}
        if _decode_stdout(records[f"{role}_normal"]) != _decode_stdout(records[f"{role}_diagnostic"]):
            return {"outcome": "INCONCLUSIVE", "reason": f"{role} normal/diagnostic output differs", "records": records,
                    "stdin_path": str(input_path), "stdin_sha256": sha256(input_path)}
    outcome = "DEFINED_PASS" if _decode_stdout(records["buggy_normal"]) == _decode_stdout(records["golden_normal"]) else "DEFINED_FAIL"
    return {"outcome": outcome, "records": records, "stdin_path": str(input_path), "stdin_sha256": sha256(input_path)}


def evaluate_python(subject: dict, value: tuple[str, ...], attempt: Path, index: int,
                    resources: dict, deadline: float) -> dict:
    function = subject.get("python_function")
    require(type(function) is str and function == subject["canonical_identity"].split("/", 1)[1], "Python function binding mismatch")
    strict_boolean = subject["canonical_identity"] == STRICT_BOOLEAN_SUBJECT
    if strict_boolean:
        require(subject.get("python_return_type") == "bool", "Strict Boolean return contract missing")
    case_dir = attempt / "calls" / f"{index:03d}"
    case_dir.mkdir(parents=True, exist_ok=False)
    args_path = case_dir / "args.json"
    with args_path.open("xb") as stream:
        stream.write(input_bytes(value) + b"\n")
    records = {}
    values = {}
    for role in ("buggy", "golden"):
        result_path = case_dir / f"{role}-result.json"
        remaining = deadline - time.monotonic()
        require(remaining > 0, "Whole-attempt deadline exhausted")
        records[role] = run_process(
            [subject["python_execution"]["interpreter_path"], "-I", str(Path(__file__).with_name("python_worker.py")),
             str(attempt / f"{role}.py"), function, str(args_path), str(result_path)],
            case_dir, case_dir / role, resources,
            min(float(resources["per_call_wall_seconds"]), remaining),
            int(resources["call_cpu_soft_seconds"]), int(resources["call_cpu_hard_seconds"]))
        state = _process_state(records[role])
        if result_path.is_file():
            records[role]["result_path"] = str(result_path)
            records[role]["result_sha256"] = sha256(result_path)
        if state is not None:
            return {"outcome": state, "reason": f"{role} {state}", "records": records,
                    "args_path": str(args_path), "args_sha256": sha256(args_path)}
        require(result_path.is_file(), "Python result missing")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if result.get("status") != "RETURNED" or result.get("type") not in ("bool", "int", "str"):
            return {"outcome": "CRASH" if result.get("status") == "EXCEPTION" else "INCONCLUSIVE",
                    "reason": f"{role} {result.get('status')}", "records": records,
                    "args_path": str(args_path), "args_sha256": sha256(args_path)}
        if strict_boolean and (result["type"] != "bool" or type(result.get("value")) is not bool):
            return {"outcome": "INCONCLUSIVE", "reason": f"{role} non-Boolean RETURNED",
                    "records": records, "args_path": str(args_path), "args_sha256": sha256(args_path)}
        values[role] = (result["type"], result["value"])
    outcome = "DEFINED_PASS" if values["buggy"] == values["golden"] else "DEFINED_FAIL"
    return {"outcome": outcome, "records": records, "args_path": str(args_path), "args_sha256": sha256(args_path)}
