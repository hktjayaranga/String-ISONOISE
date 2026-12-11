"""Explicit Stage-B interface. No manifest, approval, or resource defaults."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .collector import collect, create_json
from .contract import ContractError, authorize
from .verifier import verify_attempt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="full-rq1-validation-v1")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "collect"):
        command = commands.add_parser(name)
        command.add_argument("--manifest", type=Path, required=True)
        command.add_argument("--authorization", type=Path, required=True)
        command.add_argument("--subject", required=True)
        command.add_argument("--attempt-id", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--attempt", type=Path, required=True)
    verify.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            context = authorize(args.manifest, args.authorization, args.subject, args.attempt_id)
            report = {"result": "PASS", "campaign": context.manifest["campaign"],
                      "subject": args.subject, "attempt_id": args.attempt_id,
                      "output": str(context.attempt_path)}
        elif args.command == "collect":
            context = authorize(args.manifest, args.authorization, args.subject, args.attempt_id)
            attempt = collect(args.manifest, args.authorization, args.subject, args.attempt_id)
            summary = json.loads((attempt / "summary.json").read_text(encoding="utf-8"))
            report = {"result": "ATTEMPT_RECORDED", "status": summary["status"], "subject": args.subject,
                      "attempt": str(attempt), "authorized_output": str(context.attempt_path)}
            print(json.dumps(report, sort_keys=True))
            return 3 if summary["status"] == "INCOMPLETE" else 0
        else:
            report = verify_attempt(args.attempt)
            receipt = args.receipt
            if receipt.resolve().is_relative_to(args.attempt.resolve()):
                raise ContractError("Independent verifier receipt must be outside immutable attempt")
            if receipt.exists():
                raise ContractError("Create-only verifier receipt already exists")
            receipt.parent.mkdir(parents=True, exist_ok=True)
            create_json(receipt, report)
        print(json.dumps(report, sort_keys=True))
        return 3 if report.get("status") == "INCOMPLETE" else 0
    except (ContractError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "FAIL", "error_type": type(exc).__name__, "reason": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
