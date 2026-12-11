"""Locally generated C fixtures; these are implementation tests, not research results."""

import shutil
import pytest

from string_isonoise.exceptions import ConfigurationError, UpstreamError
from string_isonoise.models import Label
from string_isonoise.oracle.c_trusted_oracle import (
    GNU_WATCHDOG,
    GNU_WATCHDOG_SHA256,
    resolve_c_subject,
    build_c_subject,
    CProgramTrustedOracle,
    c_validation_inputs,
)
from string_isonoise.grammar2fix.c_baseline_worker import instrument_c_source
from string_isonoise.grammar2fix.dfa_adapter import upstream_root


@pytest.fixture(autouse=True)
def isolated_builds(tmp_path, monkeypatch):
    monkeypatch.setenv("STRING_ISONOISE_C_BUILD_ROOT", str(tmp_path.parent / (tmp_path.name + "-builds")))


@pytest.fixture
def intro(tmp_path):
    subject = "checksum/" + "a" * 128 + "/001"
    assignment, student, version = subject.split("/")
    folder = tmp_path / assignment / student / version
    folder.mkdir(parents=True)
    golden = tmp_path / assignment / "tests"
    (golden / "whitebox").mkdir(parents=True)
    (folder / (assignment + ".c")).write_text("""#include <stdio.h>
int main(void) { int c = getchar(); puts(c == 'a' ? "bad" : "ok"); return 0; }
""")
    (golden / (assignment + ".c")).write_text("""#include <stdio.h>
int main(void) { puts("ok"); return 0; }
""")
    for name, data in [("0.in", "a\n"), ("1.in", "b\n"), ("2.in", "aa\n")]:
        (golden / "whitebox" / name).write_text(data)
        (golden / "whitebox" / name.replace("in", "out")).write_text("ok\n")
    return tmp_path, subject


@pytest.fixture
def codeflaws(tmp_path):
    subject = "113-A-bug-683826-683913"
    folder = tmp_path / subject
    folder.mkdir(parents=True)
    (tmp_path / "codeflaws-defect-detail-info.txt").write_text(subject + " WRONG_ANSWER\n")
    (folder / "113-A-683826.c").write_text("""#include <stdio.h>
int main(void) { int c = getchar(); puts(c == 'a' ? "bad" : "ok"); return 0; }
""")
    (folder / "113-A-683913.c").write_text("""#include <stdio.h>
int main(void) { puts("ok"); return 0; }
""")
    for i, value in enumerate(["a\n", "b\n", "aa\n"]):
        (folder / f"{i}-input-1.txt").write_text(value)
        (folder / f"{i}-output-1.txt").write_text("ok\n")
    return tmp_path, subject


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
@pytest.mark.parametrize("which", ["intro", "codeflaws"])
def test_build_resolve_and_oracle(which, request):
    root, subject = request.getfixturevalue(which)
    family = "IntroClass" if which == "intro" else "Codeflaws"
    spec = resolve_c_subject(family, root, subject, require_binaries=False)
    with pytest.raises(ConfigurationError):
        CProgramTrustedOracle(spec, timeout_seconds=3)
    build_c_subject(spec)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=3)
    assert oracle(("a",)) is Label.FAIL
    assert oracle(("b",)) is Label.PASS
    assert len(c_validation_inputs(spec)) == 3
    assert all(len(s) == 64 for s in spec.identity()["sha256"].values())
    assert (spec.identity()["execution"]["watchdog_path"],
            spec.identity()["execution"]["watchdog_sha256"]) == (
                str(GNU_WATCHDOG), GNU_WATCHDOG_SHA256)
    with pytest.raises(ConfigurationError):
        oracle(("a", "b"))


@pytest.mark.parametrize(
    "family,filename", [("IntroClass", "Introclass_GE.py"), ("Codeflaws", "Codeflaws_GE.py")]
)
def test_c_instrumentation_pinned(family, filename):
    original = (upstream_root() / filename).read_text()
    modified = instrument_c_source(original, family)
    assert modified.count("sison_recorder.begin(") == 1
    assert modified.count("sison_recorder.active=False") == 1
    assert modified.index("test_case_labels=np.array") < modified.index("sison_recorder.begin(")
    assert modified.index("sison_recorder.active=False") < modified.index("predicted_labels=[]")
    with pytest.raises(UpstreamError):
        instrument_c_source("broken upstream", family)


def test_reject_invalid_codeflaws_identity(tmp_path):
    with pytest.raises(ConfigurationError, match="Codeflaws subject"):
        resolve_c_subject("Codeflaws", tmp_path, "../../etc/passwd", require_binaries=False)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
@pytest.mark.parametrize("which", ["intro", "codeflaws"])
def test_synthetic_upstream_evidence_export(which, request, tmp_path):
    """Unmodified real GE learning logic on synthetic C fixtures (not benchmark results)."""
    from string_isonoise.grammar2fix.baseline import export_evidence
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.io import read_json

    root, subject = request.getfixturevalue(which)
    family = "IntroClass" if which == "intro" else "Codeflaws"
    build_c_subject(resolve_c_subject(family, root, subject, require_binaries=False))
    output = tmp_path / "evidence"
    export_evidence(
        subject=subject,
        benchmark=root,
        output=output,
        benchmark_type=family,
        oracle_timeout=3,
        timeout=45,
        run_id="synthetic-fixture",
        seed=17,
    )
    evidence = load_evidence(output)
    assert evidence.context.f in evidence.T
    assert evidence.T[evidence.context.f] is Label.FAIL
    assert evidence.context.fmin
    assert evidence.metadata["benchmark_type"] == family
    assert (output / "complete_oracle.json").is_file()
    assert (output / "upstream_predictions.jsonl").is_file()
    assert read_json(output / "manifest.json")["condition"] == "clean"
    assert read_json(output / "instrumentation.json")["source_file"] == (
        "Introclass_GE.py" if which == "intro" else "Codeflaws_GE.py"
    )


def test_discovery_and_missing_reference(intro, codeflaws):
    from string_isonoise.oracle.c_trusted_oracle import discover_c_subjects

    for family, (root, subject) in [("IntroClass", intro), ("Codeflaws", codeflaws)]:
        assert discover_c_subjects(family, root) == [subject]
        spec = resolve_c_subject(family, root, subject, require_binaries=False)
        spec.golden_source.unlink()
        with pytest.raises(ConfigurationError, match="golden source"):
            resolve_c_subject(family, root, subject, require_binaries=False)


def test_missing_tests_and_unsafe_source(intro, tmp_path):
    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    output = spec.test_dir / "0.out"
    output.unlink()
    with pytest.raises(ConfigurationError, match="input/output pair"):
        resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    output.write_text("ok\n")
    external = tmp_path.parent / (tmp_path.name + "-outside.c")
    external.write_text("int main(void){return 0;}")
    spec.buggy_source.unlink()
    spec.buggy_source.symlink_to(external)
    with pytest.raises(ConfigurationError, match="unsafe buggy source"):
        resolve_c_subject("IntroClass", root, subject, require_binaries=False)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_isolated_build_identity_and_tampering(intro):
    from string_isonoise.oracle.c_trusted_oracle import digest

    root, subject = intro
    before = {p: digest(p) for p in root.rglob("*") if p.is_file()}
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    identity = build_c_subject(spec)
    assert not spec.build_dir.is_relative_to(root)
    assert identity == build_c_subject(spec)  # verified reuse, no overwritten build
    assert before == {p: digest(p) for p in root.rglob("*") if p.is_file()}
    with pytest.raises(ConfigurationError, match="outside"):
        resolve_c_subject("IntroClass", root, subject, require_binaries=False, build_root=root / "build")
    spec.buggy_binary.write_bytes(spec.buggy_binary.read_bytes() + b"tamper")
    with pytest.raises(ConfigurationError, match="changed compiled"):
        CProgramTrustedOracle(spec, timeout_seconds=2)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_stale_source_rejected(intro):
    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    build_c_subject(spec)
    spec.buggy_source.write_text(spec.buggy_source.read_text() + "\n/* new */\n")
    with pytest.raises(ConfigurationError, match="stale"):
        spec.verify()


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan"), True])
def test_invalid_compile_timeout(intro, timeout):
    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    with pytest.raises(ConfigurationError):
        build_c_subject(spec, timeout_seconds=timeout)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_compilation_failure_is_recorded(intro):
    from string_isonoise.io import read_json

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text("This is not C!")
    with pytest.raises(UpstreamError, match="compilation failed"):
        build_c_subject(spec)
    assert (spec.build_dir / "failure.json").is_file()
    assert read_json(spec.build_dir / "failure.json")["commands"][-1]["returncode"] != 0
    assert not (spec.build_dir / "build.json").exists()


def test_compilation_timeout_is_recorded(intro, tmp_path):
    from string_isonoise.io import read_json

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    compiler = tmp_path / "slow-cc"
    compiler.write_text("#!/bin/sh\nsleep 30\n")
    compiler.chmod(0o755)
    with pytest.raises(UpstreamError, match="C build failed"):
        build_c_subject(spec, compiler=str(compiler), timeout_seconds=0.1)
    assert read_json(spec.build_dir / "failure.json")["outcome"] == "TimeoutExpired"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
@pytest.mark.parametrize(
    "body,error",
    [
        ("for(;;){}", "timeout"),
        ("return 7;", "exited 7"),
        ("putchar(255); return 0;", "Non-UTF-8"),
    ],
)
def test_execution_errors_never_become_labels(intro, body, error):
    from string_isonoise.exceptions import OracleExecutionTimeout

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text("#include <stdio.h>\nint main(void){" + body + "}")
    build_c_subject(spec)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=0.2)
    if error == "timeout":
        with pytest.raises(OracleExecutionTimeout) as caught:
            oracle(("x",))
        assert caught.value.as_record()["implementation_role"] == "buggy"
    else:
        with pytest.raises(UpstreamError, match=error):
            oracle(("x",))


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_echo_and_disposable_working_directory(intro):
    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text("""#include <stdio.h>
int main(void){FILE *f=fopen("program-artifact", "w");fputs("data",f);fclose(f);
int c;while((c=getchar())!=EOF)putchar(c);return 0;}
""")
    build_c_subject(spec)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    assert oracle.run("buggy", ("-n",)) == ""
    assert oracle.run("buggy", ("a\\nb",)) == "a\\nb\n"
    assert not list(root.rglob("program-artifact"))
    assert not (spec.build_dir / "program-artifact").exists()


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
@pytest.mark.parametrize("which", ["intro", "codeflaws"])
def test_evidence_truth_replay_and_online_separation(which, request, tmp_path):
    from string_isonoise.grammar2fix.baseline import export_evidence
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    from string_isonoise.io import read_json, read_jsonl, read_labels
    from string_isonoise.exceptions import InvalidEvidence

    root, subject = request.getfixturevalue(which)
    family = "IntroClass" if which == "intro" else "Codeflaws"
    spec = resolve_c_subject(family, root, subject, require_binaries=False)
    build_c_subject(spec)
    paths = []
    for name, rate in [("first", 0), ("repeat", 0), ("online", 0.1), ("online-repeat", 0.1)]:
        out = tmp_path / name
        export_evidence(
            subject=subject,
            benchmark=root,
            benchmark_type=family,
            output=out,
            seed=17,
            f=("aa",),
            run_id="fixture",
            timeout=45,
            oracle_timeout=2,
            online_rate=rate,
            noise_seed=13,
        )
        paths.append(out)
    for a, b in [(paths[0], paths[1]), (paths[2], paths[3])]:
        for filename in ["evidence.jsonl", "provenance.jsonl", "online_noise.jsonl", "complete_oracle.json"]:
            assert (a / filename).read_bytes() == (b / filename).read_bytes()
    evidence = load_evidence(paths[0])
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    assert all(oracle(x) == y for x, y in evidence.T.items())
    assert {p.input for p in evidence.provenance} == set(evidence.T)
    assert {"trusted_seed", "delta_debugging", "handling_special_cases", "character_class_finding"} <= {
        p.stage for p in evidence.provenance
    }
    assert all(p.branch_fmin is not None for p in evidence.provenance if p.stage == "delta_debugging")
    complete = CompleteOracle(read_json(paths[0] / "complete_oracle.json"), Serialization(1))
    assert all(complete(x) == y for x, y in read_labels(paths[0] / "upstream_predictions.jsonl").items())
    with pytest.raises(InvalidEvidence, match="Tclean"):
        load_evidence(paths[2])
    events = read_jsonl(paths[2] / "online_noise.jsonl")
    assert any(e["injected_now"] for e in events)
    assert all(not e["injected_now"] for e in events if e["input"] == ["aa"])


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_secondary_branch_evidence(intro, tmp_path):
    from string_isonoise.grammar2fix.baseline import export_evidence
    from string_isonoise.grammar2fix.evidence_loader import load_evidence

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text("""#include <stdio.h>
#include <string.h>
int main(void){char s[4096]={0};fgets(s,4096,stdin);s[strcspn(s,"\\n")]=0;
puts(strstr(s,"aa") || strlen(s)>4 ? "bad" : "ok");return 0;}
""")
    build_c_subject(spec)
    out = tmp_path / "branches"
    export_evidence(
        subject=subject,
        benchmark=root,
        benchmark_type="IntroClass",
        output=out,
        seed=17,
        f=("aa",),
        run_id="branches",
        timeout=45,
        oracle_timeout=2,
    )
    evidence = load_evidence(out)
    secondary = [p for p in evidence.provenance if p.branch_id.startswith("secondary-")]
    assert secondary
    assert all(p.branch_fmin is not None for p in secondary)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    assert all(oracle(x) == label for x, label in evidence.T.items())


def test_family_configuration_and_identity(intro):
    from string_isonoise.configuration import validate_subjects

    root, subject = intro
    config = dict(
        benchmark_type="IntroClass",
        candidate_subjects={subject: {"arity": 1}},
        pilot_subjects=[subject],
        final_subjects=[],
    )
    assert validate_subjects(config, "pilot") == config
    config["candidate_subjects"][subject]["arity"] = 2
    with pytest.raises(ConfigurationError, match="arity=1"):
        validate_subjects(config)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_failed_prescan_is_auditable(intro, tmp_path):
    from string_isonoise.grammar2fix.baseline import export_evidence
    from string_isonoise.io import read_json

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text("int main(void){return 9;}")
    build_c_subject(spec)
    out = tmp_path / "failed"
    with pytest.raises(UpstreamError, match="Grammar2Fix failed"):
        export_evidence(
            subject=subject,
            benchmark=root,
            benchmark_type="IntroClass",
            output=out,
            seed=17,
            run_id="failure",
            timeout=45,
            oracle_timeout=2,
        )
    failure = read_json(out / "execution_failure.json")
    assert failure["learning_stage"] == "pre_scan"
    assert failure["implementation_role"] == "buggy"
    assert (out / "failure.json").is_file()
    assert not (out / "evidence.jsonl").exists()


def test_c_rq1_routes_failures_and_settings(intro, tmp_path, monkeypatch):
    from string_isonoise.experiment import rq1
    from string_isonoise.io import read_json

    root, subject = intro
    subjects = dict(
        benchmark_type="IntroClass",
        candidate_subjects={subject: {"arity": 1}},
        pilot_subjects=[subject],
        final_subjects=[],
        c_build_root=str(tmp_path / "elsewhere"),
    )
    monkeypatch.setattr(rq1, "benchmark_path", lambda _: root)
    seen = []

    def validation(*args, **kwargs):
        seen.append(kwargs)
        raise UpstreamError("explicit failed C execution")

    monkeypatch.setattr(rq1, "validation_suite", validation)
    config = dict(
        rq1=dict(
            online_sampling=rq1.SAMPLING,
            seeds=[17],
            rates=[0.1],
            timeout_seconds=30,
            oracle_execution_timeout_seconds=2,
            output=str(tmp_path / "rq1"),
        )
    )
    (result,) = rq1.run_rq1(subjects, config, "pilot")
    assert result["outcome"] == "UpstreamError"
    assert seen == [
        dict(execution_timeout=2, benchmark_type="IntroClass", c_build_root=subjects["c_build_root"])
    ]
    assert (
        read_json(tmp_path / "rq1" / subject / "17" / "0.1" / "failure.json")["reason"]
        == "explicit failed C execution"
    )


def test_validate_clean_uses_evidence_family_not_quixbugs_env(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from string_isonoise import cli
    from string_isonoise.grammar2fix import evidence_loader
    from string_isonoise.experiment import runner

    monkeypatch.setenv("QUIXBUGS_PATH", "/wrong-family")
    monkeypatch.delenv("INTROCLASS_PATH", raising=False)
    e = SimpleNamespace(
        metadata=dict(
            subject="checksum/" + "a" * 128 + "/001",
            benchmark_type="IntroClass",
            benchmark_path=str(tmp_path),
        ),
        manifest={"settings": {"c_build_root": "/saved/builds"}},
    )
    monkeypatch.setattr(evidence_loader, "load_evidence", lambda path: e)
    monkeypatch.setattr(cli, "load_config", lambda path: {"oracle_execution_timeout_seconds": 2})
    calls = []

    def validation(*args, **kwargs):
        calls.append((args, kwargs))
        raise UpstreamError("stop after routing")

    monkeypatch.setattr(runner, "validation_suite", validation)
    args = cli.parser().parse_args(
        ["validate-clean", "--evidence", str(tmp_path), "--output", str(tmp_path / "report")]
    )
    with pytest.raises(UpstreamError, match="stop after routing"):
        cli.dispatch(args)
    assert calls[0][0][0] == tmp_path
    assert calls[0][1]["benchmark_type"] == "IntroClass"
    assert calls[0][1]["c_build_root"] == "/saved/builds"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
def test_original_driver_universal_newline_comparison(intro):
    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    spec.buggy_source.write_text('#include <stdio.h>\nint main(void){printf("ok\\r\\n");return 0;}')
    build_c_subject(spec)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    assert oracle(("x",)) is Label.PASS
    assert oracle.run("buggy", ("x",)) == "ok\n"


def test_manifest_records_missing_reference_and_shell_exclusions(intro, codeflaws):
    import runpy
    from pathlib import Path

    inventory = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "tools/grammar2fix_candidate_inventory.py")
    )
    check = inventory["check_paths"]
    root, sid = intro
    assignment = sid.split("/")[0]
    (root / assignment / "tests" / (assignment + ".c")).unlink()
    result = check(
        dict(benchmark="introclass", subject_id=sid, assignment=assignment),
        quixbugs=None,
        introclass=root,
        codeflaws=None,
    )
    assert result["eligibility"] == "unavailable"
    assert "golden source" in result["exclusion_reason"]
    root, sid = codeflaws
    (root / sid / "0-input-1.txt").write_text("a\nb\n")
    result = check(
        dict(benchmark="codeflaws", subject_id=sid), quixbugs=None, introclass=None, codeflaws=root
    )
    assert result["eligibility"] == "excluded_by_upstream_shell_filters"
    assert "no_multiline_inputs" in result["exclusion_reason"]
    assert result["published_membership"] == "unresolved"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc required")
@pytest.mark.parametrize("kill_grace", [0.1, 2])
def test_c_watchdog_survives_killed_python_worker(intro, tmp_path, kill_grace):
    import json
    import os
    import subprocess
    import sys
    import time
    from pathlib import Path

    root, subject = intro
    spec = resolve_c_subject("IntroClass", root, subject, require_binaries=False)
    marker = tmp_path / "child-pid"
    spec.buggy_source.write_text(
        """#include <stdio.h>
#include <unistd.h>
#include <signal.h>
int main(void){signal(SIGTERM,SIG_IGN);FILE *f=fopen("""
        + json.dumps(str(marker))
        + ""","w");
fprintf(f,"%d",getpid());fclose(f);for(;;){} }
"""
    )
    build_c_subject(spec)
    code = (
        """from pathlib import Path
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,CProgramTrustedOracle
spec=resolve_c_subject('IntroClass',Path("""
        + repr(str(root))
        + "),"
        + repr(subject)
        + ",kill_grace_seconds=" + repr(kill_grace) + """)
CProgramTrustedOracle(spec,timeout_seconds=0.5)(('x',))
"""
    )
    worker = subprocess.Popen(
        [sys.executable, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert marker.exists()
        pid = int(marker.read_text())
        worker.kill()
        worker.wait(timeout=2)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            stat = Path(f"/proc/{pid}/stat")
            if not stat.exists() or stat.read_text().split()[2] == "Z":
                break
            time.sleep(0.02)
        else:
            os.kill(pid, 9)
            pytest.fail("C child survived the worker and watchdog deadline")
    finally:
        if worker.poll() is None:
            worker.kill()
        worker.wait(timeout=2)
