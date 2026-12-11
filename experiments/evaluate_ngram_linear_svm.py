"""Run the isolated ngram_linear_svm pilot from frozen clean diagnostic artifacts."""
import argparse
from pathlib import Path
from string_isonoise.evaluation.ngram_linear_svm_development import run_development


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_development(args.source, args.output)


if __name__ == "__main__":
    main()
