#!/usr/bin/env python3
"""Four-subject clean diagnostic; development smoke evidence, never research results."""

from string_isonoise.cli import main

if __name__ == "__main__":
    main(["diagnose-clean-detection", *__import__("sys").argv[1:]])
