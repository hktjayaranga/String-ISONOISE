#!/usr/bin/env python3
"""CLI wrapper: see README for configuration and methodology boundaries."""

from string_isonoise.cli import main

if __name__ == "__main__":
    main(["evaluate-grammar2fix-noise-impact", *__import__("sys").argv[1:]])
