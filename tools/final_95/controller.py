"""Versioned 95-subject dispatch; delegates the scientific unit to frozen V11/V9.

No final unit can run without the existing D1-D7 external researcher approval,
an exact finite batch, and the extra accepted-dataset bindings.
"""
import argparse
import sys
from pathlib import Path

from tools.expanded_v11.common import ROOT, append, read, sha
from tools.expanded_v11.supervision import run
from .authorization import OUTPUT, authorize, static_check


def perform(settings, *, timeout, fixture=False):
    from tools.expanded_v9 import controller as legacy, schema
    from tools.expanded_v10.verification import validate_record

    old = (legacy.OUT, legacy.run, legacy.authorize, schema.validate)
    worker = ROOT / "tools/final_95/worker.py"
    controller = Path(__file__)
    auth = ROOT / "tools/final_95/authorization.py"
    binding = {str(p): sha(p) for p in (worker, controller, auth)}

    def execute(command, log, seconds):
        if not fixture:
            command = [sys.executable, "-m", "tools.final_95.worker",
                       str(Path(settings["output"]) / "request.json")]
        result = run(command, log, seconds)
        result["final_95_dispatch_implementation"] = binding
        if any(sha(path) != digest for path, digest in binding.items()):
            result["status"] = "PROCESS_FAILED"
        failure = Path(settings["output"]) / "execution_failure.json"
        if failure.exists():
            result["worker_failure"] = read(failure)
            if result["status"] == "PROCESS_FAILED" and result["worker_failure"]["status"] == "TIMEOUT":
                result["status"] = "TIMEOUT"
        return result

    legacy.OUT, legacy.run, legacy.authorize, schema.validate = OUTPUT, execute, authorize, validate_record
    try:
        return legacy.perform(settings, timeout=timeout, fixture=fixture)
    finally:
        legacy.OUT, legacy.run, legacy.authorize, schema.validate = old


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("inspect", "check", "run"))
    parser.add_argument("campaign")
    parser.add_argument("--batch")
    args = parser.parse_args()
    campaign = read(args.campaign)
    if args.command == "inspect":
        print(static_check(campaign))
        return
    record = authorize(campaign)
    if args.command == "check":
        print("FINAL 95 APPROVAL AND INPUT CHECKS PASS; no unit started")
        return
    if not args.batch:
        raise ValueError("An exactly approved finite batch is required")
    from tools.expanded_v10.controller import approved_batch
    units = approved_batch(record, args.batch, read(campaign["unit_manifest"])["units"])
    subjects = {(s["benchmark_family"], s["subject_identifier"]): s
                for s in read(campaign["cohort"])["subjects"]}
    data = {(s["family"], s["subject_id"]): s
            for s in read(campaign["production_dataset"])["subjects"]}
    for unit in units:
        key = (unit["family"], unit["subject_id"])
        item = data[key]
        settings = dict(scope="APPROVED_FINAL", campaign=campaign, subject=subjects[key],
                        receipt=item["receipt"], evidence=item["evidence"],
                        validation=item["validation"], build=item["build"],
                        seed=unit["seed"], rate=unit["rate"], unit_id=unit["unit_id"],
                        output=str(Path(campaign["output"]) / unit["unit_id"]),
                        unit_timeout=900, algorithm_sha256=campaign["algorithm_sha256"],
                        environment_sha256=campaign["environment_sha256"])
        result = perform(settings, timeout=900)
        append(Path(campaign["output"]) / "campaign_checkpoints.jsonl", result)
        if result["status"] != "COMPLETED":
            print("STOPPED WITHOUT RETRY:", result["status"])
            break


if __name__ == "__main__":
    main()
