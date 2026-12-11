#!/usr/bin/env python3
"""Read-only Stage 5 handoff audit. Does not allocate, screen or inject noise."""
import argparse
from pathlib import Path
from string_isonoise.stage4.common import atomic
from string_isonoise.stage5.handoff import audit_handoff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; preserve it and choose a fresh audit path")
    result = audit_handoff(args.handoff, args.campaign)
    atomic(args.output, result)
    print(result["counts"], "single-class training:", result["one_class_training"])
    return int(bool(result["counts"].get("HANDOFF_INVALID")))


if __name__ == "__main__":
    raise SystemExit(main())
