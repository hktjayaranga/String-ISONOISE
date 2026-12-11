#!/usr/bin/env python3
from string_isonoise.cli import main

if __name__ == "__main__":
    main(["export-evidence", *__import__("sys").argv[1:]])
