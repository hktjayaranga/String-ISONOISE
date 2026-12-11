"""Prepare a derived P3 sidecar only; never approve or execute an experiment."""
import argparse
from pathlib import Path

from string_isonoise.io import write_json
from string_isonoise.stage5.noise_policy import build_revised_preflight, proposal_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--historical-proposal', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Refusing to overwrite an existing report')
    report = proposal_report() if args.historical_proposal else build_revised_preflight()
    write_json(args.output, report)


if __name__ == '__main__':
    main()
