"""Run only the frozen-data Step 7.6 development comparison; no baseline or noise."""
import argparse
from pathlib import Path

from string_isonoise.evaluation.bg_candidate import run_development


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() == args.source.resolve() or args.source.resolve() in args.output.resolve().parents:
        parser.error("Output must be separate from frozen source artifacts")
    run_development(args.source, args.output)


if __name__ == "__main__":
    main()
