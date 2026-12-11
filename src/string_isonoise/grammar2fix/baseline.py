"""One sequential, time-bounded full Grammar2Fix run; never the parallel shell script."""

from pathlib import Path
import os
import math
import hashlib
import platform
import shutil
import subprocess
import sys
import tempfile
from ..exceptions import ConfigurationError, UpstreamError
from ..io import write_json
from .dfa_adapter import upstream_root, verify_upstream
from .serialization import Serialization
from ..oracle.trusted_oracle import CANDIDATES, validate_execution_timeout
from ..oracle.c_trusted_oracle import resolve_c_subject, build_root_path


def export_evidence(
    *,
    subject: str,
    benchmark: Path,
    output: Path,
    seed: int,
    run_id: str,
    timeout: float,
    f: tuple[str, ...] | None = None,
    online_rate: float = 0.0,
    noise_seed: int | None = None,
    allowed_characters: str | None = None,
    oracle_timeout: float | None = None,
    benchmark_type: str = "QuixBugs",
    c_build_root: Path | str | None = None,
    c_kill_grace_seconds: float = 0.1,
) -> Path:
    c_kill_grace_seconds = validate_execution_timeout(c_kill_grace_seconds)
    if oracle_timeout is not None:
        oracle_timeout = validate_execution_timeout(oracle_timeout)
    if (
        type(seed) is not int
        or not 0 <= seed < 2**32
        or isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ConfigurationError("Require uint32 seed and positive timeout seconds")
    if benchmark_type == "QuixBugs":
        if subject not in CANDIDATES:
            raise ConfigurationError(f"Unsupported QuixBugs subject: {subject}")
        arity = 1 if subject == "is_valid_parenthesization" else 2
    elif benchmark_type in {"Codeflaws", "IntroClass"}:
        resolve_c_subject(benchmark_type, benchmark, subject, build_root=c_build_root)
        if oracle_timeout is None:
            raise ConfigurationError("C evidence export requires explicit oracle_timeout")
        arity = 1
    else:
        raise ConfigurationError(f"Unsupported benchmark_type {benchmark_type!r}")
    if f is not None:
        Serialization(arity, allowed_characters).serialize(f)
    if not 0 <= online_rate <= 1 or (online_rate and noise_seed is None):
        raise ConfigurationError("Online noise needs rate in [0,1] and an explicit noise seed")
    if output.exists() and any(output.iterdir()):
        raise ConfigurationError(f"Output already contains artifacts: {output}; choose a fresh run directory")
    root = upstream_root()
    verify_upstream(root)
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sison-g2f-") as tmp:
        work = Path(tmp) / "grammar2fix"
        shutil.copytree(root, work, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        settings = dict(
            subject=subject,
            benchmark_type=benchmark_type,
            c_build_root=str(build_root_path(c_build_root)) if benchmark_type != "QuixBugs" else None,
            benchmark=str(benchmark.resolve()),
            output=str(output),
            seed=seed,
            run_id=run_id,
            timeout=timeout,
            oracle_timeout=oracle_timeout,
            c_kill_grace_seconds=c_kill_grace_seconds,
            f=f,
            online_rate=online_rate,
            noise_seed=noise_seed,
            allowed_characters=allowed_characters,
            working_copy=str(work),
        )
        settings["python_version"] = platform.python_version()
        settings["instrumentation_sha256"] = {
            name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in (
                ["baseline.py", "baseline_worker.py", "query_recorder.py", "complete_oracle.py"]
                if benchmark_type == "QuixBugs"
                else ["baseline.py", "c_baseline_worker.py", "query_recorder.py", "complete_oracle.py"]
            )
        }
        if benchmark_type != "QuixBugs":
            oracle_source = Path(__file__).parent.parent / "oracle/c_trusted_oracle.py"
            settings["instrumentation_sha256"]["../oracle/c_trusted_oracle.py"] = hashlib.sha256(
                oracle_source.read_bytes()
            ).hexdigest()
        write_json(output / "request.json", {k: v for k, v in settings.items() if k != "working_copy"})
        settings_path = Path(tmp) / "settings.json"
        write_json(settings_path, settings)
        environment = dict(os.environ, PYTHONHASHSEED=str(seed), PYTHONDONTWRITEBYTECODE="1")
        package_root = str(Path(__file__).resolve().parents[2])
        environment["PYTHONPATH"] = package_root + os.pathsep + environment.get("PYTHONPATH", "")
        worker = "baseline_worker" if benchmark_type == "QuixBugs" else "c_baseline_worker"
        try:
            with (output / "upstream.log").open("w") as log:
                result = subprocess.run(
                    [sys.executable, "-m", f"string_isonoise.grammar2fix.{worker}", str(settings_path)],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    env=environment,
                    timeout=timeout,
                )
        except subprocess.TimeoutExpired as exc:
            write_json(output / "failure.json", dict(outcome="timeout", seed=seed, timeout=timeout))
            raise UpstreamError(f"Grammar2Fix timed out; see {output / 'upstream.log'}") from exc
        if result.returncode:
            write_json(
                output / ("worker_failure.json" if (output / "failure.json").exists() else "failure.json"),
                dict(outcome="upstream_error", seed=seed, returncode=result.returncode),
            )
            raise UpstreamError(f"Grammar2Fix failed; see {output / 'upstream.log'}")
    return output
