"""Isolated typed-output transport for a future approved QuixBugs call."""

from __future__ import annotations

import json
import runpy
import sys
import traceback
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 5:
        return 2
    source, function, args_path, result_path = map(Path, sys.argv[1:])
    args = json.loads(args_path.read_text(encoding="utf-8"))
    if type(args) is not list or not all(type(x) is str for x in args):
        return 2
    try:
        namespace = runpy.run_path(str(source))
        target = namespace[str(function)]
        value = target(*args)
        if type(value) not in (bool, int, str):
            result = {"status": "UNSUPPORTED_RETURN_TYPE", "type": type(value).__name__}
        else:
            result = {"status": "RETURNED", "type": type(value).__name__, "value": value}
    except BaseException as exc:  # Exception evidence must never become semantic FAIL.
        result = {"status": "EXCEPTION", "type": type(exc).__name__, "traceback": traceback.format_exc()}
    with result_path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, ensure_ascii=True)
        stream.write("\n")
        stream.flush()
    return 0 if result["status"] == "RETURNED" else 3


if __name__ == "__main__":
    raise SystemExit(main())
