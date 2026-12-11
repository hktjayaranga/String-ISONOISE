"""Verified C subjects, isolated builds, and bounded stdout-equality labels.

GNU echo and stdout comparison follow the pinned drivers. Execution failures
are explicit errors, never labels. Builds and program cwd never touch datasets.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
import platform
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import tempfile

from ..exceptions import ConfigurationError, OracleExecutionTimeout, UpstreamError
from ..io import read_json, write_json
from ..models import Label, ProgramInput
from .trusted_oracle import validate_execution_timeout

_INTRO = re.compile(r"^(checksum|syllables)/([0-9a-f]{128})/([0-9]{3})$")
_CODE = re.compile(r"^([0-9]+)-([A-Za-z0-9]+)-bug-([0-9]+)-([0-9]+)$")
GNU_WATCHDOG = Path("/usr/bin/gnutimeout")
GNU_WATCHDOG_SHA256 = "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_root_path(value: Path | str | None = None) -> Path:
    chosen = (
        value
        or os.environ.get("STRING_ISONOISE_C_BUILD_ROOT")
        or Path(__file__).resolve().parents[3] / "build/c-subjects"
    )
    expanded = os.path.expandvars(str(chosen))
    if "$" in expanded:
        raise ConfigurationError(f"Unset environment variable in C build root: {chosen}")
    return Path(expanded).expanduser().resolve()


def _limits():
    # Bound output/files and disable crash dumps in the disposable execution cwd.
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _verified_gnu_watchdog_fd() -> int:
    """Open and hash the executable that the next C call will actually use."""
    try:
        fd = os.open(GNU_WATCHDOG, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    except OSError as exc:
        raise ConfigurationError(f"Approved GNU timeout is unavailable: {GNU_WATCHDOG}") from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ConfigurationError("Approved GNU timeout is not a regular executable")
        sha = hashlib.sha256()
        while chunk := os.read(fd, 1024 * 1024):
            sha.update(chunk)
        if sha.hexdigest() != GNU_WATCHDOG_SHA256:
            raise ConfigurationError("Approved GNU timeout executable identity changed")
        return fd
    except BaseException:
        os.close(fd)
        raise


def bounded_run(command, *, timeout, input=None, cwd=None, program=False, kill_grace_seconds=0.1):
    """Kill the process group, including descendants, on completion or timeout.

    File-backed output avoids unbounded memory capture. Program files are capped
    at 4 MiB. This is resource containment, not a security sandbox.
    """
    kill_grace_seconds = validate_execution_timeout(kill_grace_seconds)
    execution_timeout = timeout
    watchdog_fd = None
    if program:
        watchdog_fd = _verified_gnu_watchdog_fd()
        # This supervisor survives a killed Python worker. Its own process group
        # includes the C process/descendants. SIGTERM still arrives at timeout;
        # grace only bounds termination before SIGKILL, never successful execution.
        command = [str(GNU_WATCHDOG), f"--kill-after={kill_grace_seconds}s", str(timeout) + "s", *command]
        timeout += kill_grace_seconds + 0.15
    try:
        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
            with subprocess.Popen(
                command,
                executable=f"/proc/self/fd/{watchdog_fd}" if program else None,
                pass_fds=(watchdog_fd,) if program else (),
                stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                cwd=cwd,
                start_new_session=True,
                preexec_fn=_limits if program else None,
            ) as process:
                try:
                    process.communicate(input, timeout=timeout)
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                stdout.seek(0)
                stderr.seek(0)
                if program and process.returncode in (124, 137, -signal.SIGKILL):
                    raise subprocess.TimeoutExpired(command, execution_timeout)
                return subprocess.CompletedProcess(command, process.returncode, stdout.read(), stderr.read())
    finally:
        if watchdog_fd is not None:
            os.close(watchdog_fd)


@dataclass(frozen=True)
class CSubject:
    family: str
    subject: str
    root: Path
    buggy_source: Path
    golden_source: Path
    buggy_binary: Path
    golden_binary: Path
    test_dir: Path
    kill_grace_seconds: float = 0.1

    @property
    def build_dir(self) -> Path:
        return self.buggy_binary.parent

    def source_identity(self) -> dict:
        return {str(p.relative_to(self.root)): digest(p) for p in (self.buggy_source, self.golden_source)}

    def verify(self, *, require_binaries: bool = True) -> None:
        for name, path, directory in [
            ("buggy source", self.buggy_source, False),
            ("golden source", self.golden_source, False),
            ("test directory", self.test_dir, True),
        ]:
            if not path.resolve().is_relative_to(self.root) or not (
                path.is_dir() if directory else path.is_file()
            ):
                raise ConfigurationError(f"Missing or unsafe {name}: {path}")
        if self.build_dir.resolve().is_relative_to(self.root):
            raise ConfigurationError("C build directory must be outside the source dataset")
        if require_binaries:
            manifest = self.build_dir / "build.json"
            if not manifest.is_file():
                raise ConfigurationError(f"Missing verified compiled build: {manifest}; use build-c-subject")
            record = read_json(manifest)
            if (
                record.get("source_sha256") != self.source_identity()
                or record.get("subject") != self.subject
                or record.get("family") != self.family
            ):
                raise ConfigurationError(
                    "C build is stale or belongs to a different subject; use a fresh build root"
                )
            for path in (self.buggy_binary, self.golden_binary):
                if (
                    not path.is_file()
                    or path.is_symlink()
                    or not os.access(path, os.X_OK)
                    or record.get("binary_sha256", {}).get(path.name) != digest(path)
                ):
                    raise ConfigurationError(f"Missing or changed compiled binary: {path}")

    def identity(self) -> dict:
        self.verify()
        watchdog_fd = _verified_gnu_watchdog_fd()
        os.close(watchdog_fd)
        paths = [self.buggy_source, self.golden_source]
        for inp, out in c_test_files(self):
            paths.extend((inp, out))
        return dict(
            family=self.family,
            subject=self.subject,
            sha256={str(p.relative_to(self.root)): digest(p) for p in paths},
            build=read_json(self.build_dir / "build.json"),
            execution=dict(
                stdin="GNU echo single argument",
                stdout="UTF-8 universal newlines",
                echo_path=shutil.which("echo"),
                echo_sha256=digest(Path(shutil.which("echo"))) if shutil.which("echo") else None,
                platform=platform.platform(),
                libc=list(platform.libc_ver()),
                watchdog_path=str(GNU_WATCHDOG),
                watchdog_sha256=GNU_WATCHDOG_SHA256,
                watchdog_kill_grace_seconds=self.kill_grace_seconds,
                cwd="disposable temporary directory",
                output_limit_bytes=4 * 1024 * 1024,
            ),
        )


def resolve_c_subject(
    family: str,
    root: Path,
    subject: str,
    *,
    require_binaries: bool = True,
    build_root: Path | str | None = None,
    kill_grace_seconds: float = 0.1,
) -> CSubject:
    root = Path(root).expanduser().resolve()
    if family == "IntroClass":
        match = _INTRO.fullmatch(subject)
        if not match:
            raise ConfigurationError("IntroClass subject must be assignment/128-hex-student/NNN")
        assignment, student, version = match.groups()
        stem = root / assignment / student / version / assignment
        golden = root / assignment / "tests" / assignment
        tests = root / assignment / "tests" / "whitebox"
    elif family == "Codeflaws":
        match = _CODE.fullmatch(subject)
        if not match:
            raise ConfigurationError("Codeflaws subject must be N-A-bug-BUGGY-GOLDEN")
        problem, contest, buggy, golden_id = match.groups()
        if buggy == golden_id:
            raise ConfigurationError("Buggy and reference versions must differ")
        stem = root / subject / f"{problem}-{contest}-{buggy}"
        golden = root / subject / f"{problem}-{contest}-{golden_id}"
        tests = root / subject
    else:
        raise ConfigurationError(f"Not a supported C benchmark: {family}")
    root_key = hashlib.sha256(str(root).encode()).hexdigest()[:16]
    build_dir = build_root_path(build_root) / family / root_key / subject
    spec = CSubject(
        family,
        subject,
        root,
        stem.with_suffix(".c"),
        golden.with_suffix(".c"),
        build_dir / "buggy",
        build_dir / "golden",
        tests,
        validate_execution_timeout(kill_grace_seconds),
    )
    spec.verify(require_binaries=require_binaries)
    c_test_files(spec)
    return spec


def c_test_files(spec: CSubject) -> list[tuple[Path, Path]]:
    """The exact upstream filename convention, in deterministic name order."""
    pairs = []
    for path in sorted(spec.test_dir.iterdir()):
        selected = (
            path.name.endswith("in") and "_" not in path.name
            if spec.family == "IntroClass"
            else "input-" in path.name
        )
        if path.is_file() and selected:
            out = path.with_name(
                path.name.replace("in", "out")
                if spec.family == "IntroClass"
                else path.name.replace("input", "output")
            )
            if any(not p.resolve().is_relative_to(spec.root) or not p.is_file() for p in (path, out)):
                raise ConfigurationError(f"Missing or unsafe benchmark input/output pair: {path}, {out}")
            pairs.append((path, out))
    if not pairs:
        raise ConfigurationError(f"No upstream-compatible benchmark tests for {spec.subject}")
    return pairs


def c_test_cases(spec: CSubject) -> list:
    cases = []
    for inp, out in c_test_files(spec):
        expected = out.read_text(encoding="utf-8")
        if spec.family == "Codeflaws":
            expected = expected.rstrip("\n")
        cases.append([[inp.read_text(encoding="utf-8").rstrip("\n")], expected])
    return cases


def build_c_subject(spec: CSubject, *, compiler: str = "gcc", timeout_seconds: float = 120) -> dict:
    """Explicit build with original compiler flags and auditable commands/hashes."""
    spec.verify(require_binaries=False)
    timeout_seconds = validate_execution_timeout(timeout_seconds)
    cc = shutil.which(compiler)
    if cc is None:
        raise ConfigurationError(f"Compiler missing: {compiler}")
    if spec.build_dir.exists():
        spec.verify()
        record = read_json(spec.build_dir / "build.json")
        if record["compiler_sha256"] != digest(Path(cc)):
            raise ConfigurationError("Compiler differs from saved build; choose a fresh build root")
        return spec.identity()
    spec.build_dir.mkdir(parents=True)
    commands = []
    record = dict(
        family=spec.family,
        subject=spec.subject,
        source_sha256=spec.source_identity(),
        compiler=str(Path(cc).resolve()),
        compiler_sha256=digest(Path(cc)),
        timeout_seconds=timeout_seconds,
        commands=commands,
    )
    try:
        version = bounded_run([cc, "--version"], timeout=timeout_seconds)
        if version.returncode:
            raise UpstreamError(f"Cannot identify compiler: {cc}")
        record["compiler_version"] = version.stdout.decode(errors="replace").splitlines()[0]
        for src, exe in [(spec.buggy_source, spec.buggy_binary), (spec.golden_source, spec.golden_binary)]:
            if spec.family == "IntroClass":
                cmds = [[cc, "-Wall", "-fno-stack-protector", str(src), "-o", str(exe)]]
            else:
                obj = exe.with_suffix(".o")
                cmds = [
                    [
                        cc,
                        "-fno-optimize-sibling-calls",
                        "-fno-strict-aliasing",
                        "-fno-asm",
                        "-std=c99",
                        "-c",
                        str(src),
                        "-o",
                        str(obj),
                    ],
                    [cc, str(obj), "-o", str(exe), "-lm", "-s", "-O2"],
                ]
            for cmd in cmds:
                result = bounded_run(cmd, timeout=timeout_seconds, cwd=spec.build_dir)
                commands.append(
                    dict(
                        argv=cmd, returncode=result.returncode, stderr=result.stderr.decode(errors="replace")
                    )
                )
                if result.returncode:
                    raise UpstreamError(f"C compilation failed: {src}: {result.stderr[-800:]!r}")
        record["binary_sha256"] = {p.name: digest(p) for p in (spec.buggy_binary, spec.golden_binary)}
        write_json(spec.build_dir / "build.json", record)
    except (OSError, subprocess.TimeoutExpired, UpstreamError) as exc:
        write_json(spec.build_dir / "failure.json", dict(record, outcome=type(exc).__name__, reason=str(exc)))
        raise UpstreamError(f"C build failed; see {spec.build_dir / 'failure.json'}: {exc}") from exc
    return spec.identity()


class CProgramTrustedOracle:
    def __init__(self, spec: CSubject, *, timeout_seconds: float):
        spec.verify()
        self.spec = spec
        self.timeout_seconds = validate_execution_timeout(timeout_seconds)

    def run(self, role: str, x: ProgramInput) -> str:
        if not isinstance(x, tuple) or len(x) != 1 or not isinstance(x[0], str) or "\0" in x[0]:
            raise ConfigurationError("C Grammar2Fix subject expects one string without NUL (echo argv)")
        if role not in {"buggy", "golden"}:
            raise ConfigurationError("Role must be buggy or golden")
        path = self.spec.buggy_binary if role == "buggy" else self.spec.golden_binary
        try:
            echo = bounded_run(["echo", x[0]], timeout=self.timeout_seconds)
            if echo.returncode:
                raise UpstreamError(f"echo failed for {x!r}")
            with tempfile.TemporaryDirectory(prefix="sison-c-exec-") as cwd:
                completed = bounded_run(
                    [str(path)], input=echo.stdout, timeout=self.timeout_seconds, cwd=cwd, program=True,
                    kill_grace_seconds=self.spec.kill_grace_seconds
                )
        except subprocess.TimeoutExpired as exc:
            raise OracleExecutionTimeout(self.spec.subject, role, x, self.timeout_seconds) from exc
        except OSError as exc:
            raise UpstreamError(f"Cannot execute {self.spec.subject} ({role}): {exc}") from exc
        if completed.returncode:
            raise UpstreamError(
                f"{self.spec.subject} ({role}) exited {completed.returncode} for {x!r}: "
                f"{completed.stderr[-400:]!r}"
            )
        try:
            # check_output(encoding="utf-8") in both pinned drivers uses
            # universal newlines. Preserve that comparison, including CRLF/CR.
            return completed.stdout.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError as exc:
            raise UpstreamError(f"Non-UTF-8 output from {self.spec.subject} ({role}) for {x!r}") from exc

    def __call__(self, x: ProgramInput) -> Label:
        return Label.PASS if self.run("buggy", x) == self.run("golden", x) else Label.FAIL


def c_validation_inputs(spec: CSubject) -> list[ProgramInput]:
    return list(dict.fromkeys(tuple(case[0]) for case in c_test_cases(spec)))


def discover_c_subjects(family: str, root: Path) -> list[str]:
    """Discover local IDs, without asserting paper eligibility or compilability."""
    root = Path(root).resolve()
    if family == "IntroClass":
        return sorted(
            str(p.parent.relative_to(root))
            for assignment in ("checksum", "syllables")
            for p in (root / assignment).glob(f"*/*/{assignment}.c")
            if _INTRO.fullmatch(str(p.parent.relative_to(root)))
        )
    if family == "Codeflaws":
        return sorted(p.name for p in root.iterdir() if p.is_dir() and _CODE.fullmatch(p.name))
    raise ConfigurationError(f"Not a supported C benchmark: {family}")


def codeflaws_metadata(root: Path) -> Path:
    """Accept the upstream all-script layout; conflicting duplicates are an error."""
    candidates = [root / "all-script/codeflaws-defect-detail-info.txt",
                  root / "codeflaws-defect-detail-info.txt"]
    present = [p for p in candidates if p.is_file()]
    if not present:
        raise ConfigurationError(f"Missing Codeflaws defect metadata: {candidates}")
    if len({p.read_bytes() for p in present}) != 1:
        raise ConfigurationError(f"Conflicting Codeflaws metadata copies: {present}")
    return present[0]
