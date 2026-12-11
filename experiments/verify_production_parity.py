"""Verify the selected production learner against saved B3 char-1-2 evidence."""

import argparse
from pathlib import Path

from string_isonoise.evaluation.production_parity import verify_production_parity
from string_isonoise.io import write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--b3-results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a fresh parity report path")
    for root in (args.source.resolve(), args.b3_results.resolve()):
        if args.output.resolve() == root or root in args.output.resolve().parents:
            parser.error("Parity output must be separate from frozen evidence")
    report = verify_production_parity(args.source, args.b3_results)
    write_json(args.output, report)
    for subject, row in report["subjects"].items():
        print(f"{subject}: parity={row['parity']}, shape={row['sparse_shape']}, nnz={row['sparse_nnz']}")


if __name__ == "__main__":
    main()
