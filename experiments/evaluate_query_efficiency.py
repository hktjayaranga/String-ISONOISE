#!/usr/bin/env python3
"""CLI wrapper: see README for configuration and methodology boundaries."""

from string_isonoise.cli import main

if __name__ == "__main__":
    main(["evaluate-query-efficiency", *__import__("sys").argv[1:]])
