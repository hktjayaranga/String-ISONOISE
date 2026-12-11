"""Evaluate fixed Logistic Regression against unchanged frozen Linear SVM results."""

import argparse
from pathlib import Path
from string_isonoise.evaluation.ngram_logistic_regression_development import run_development


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--svm-results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_development(args.source, args.svm_results, args.output)


if __name__ == "__main__":
    main()
