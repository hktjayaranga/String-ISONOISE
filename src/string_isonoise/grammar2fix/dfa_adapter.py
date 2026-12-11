"""Load actual pinned upstream files; isolate legacy `from State import State`."""

from __future__ import annotations
import builtins
import hashlib
import json
import os
from pathlib import Path
from types import ModuleType
from functools import lru_cache
from ..exceptions import UpstreamError


def upstream_root() -> Path:
    value = os.environ.get("STRING_ISONOISE_G2F")
    root = Path(value) if value else Path(__file__).resolve().parents[3] / "external/grammar2fix"
    if not (root / "DFA_Grammar/DFA.py").is_file():
        raise UpstreamError(
            "Pinned Grammar2Fix not found. Use editable installation or set STRING_ISONOISE_G2F"
        )
    return root.resolve()


def verify_upstream(root: Path | None = None) -> None:
    root = root or upstream_root()
    manifest = root.parent / "grammar2fix.sha256.json"
    if not manifest.is_file():
        raise UpstreamError("Missing pinned source hash manifest beside external/grammar2fix")
    for name, digest in json.loads(manifest.read_text()).items():
        p = root / name
        # The supplied commit tracked Python 3.7 generated caches. They are not
        # runtime dependencies and need not be distributed in the new Git repo.
        # When present locally, still verify them against the original manifest.
        if not p.exists() and p.suffix == ".pyc" and "__pycache__" in p.parts:
            continue
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise UpstreamError(f"Pinned source changed: {name}")


@lru_cache(maxsize=4)
def load_dfa(root: Path | None = None):
    root = root or upstream_root()
    verify_upstream(root)
    state = ModuleType("_string_isonoise_upstream_state")
    exec(
        compile((root / "DFA_Grammar/State.py").read_bytes(), str(root / "DFA_Grammar/State.py"), "exec"),
        state.__dict__,
    )
    original_import = builtins.__import__

    def compat_import(name, *args, **kwargs):
        return state if name == "State" else original_import(name, *args, **kwargs)

    module = ModuleType("_string_isonoise_upstream_dfa")
    module.__dict__["__builtins__"] = dict(vars(builtins), __import__=compat_import)
    exec(
        compile((root / "DFA_Grammar/DFA.py").read_bytes(), str(root / "DFA_Grammar/DFA.py"), "exec"),
        module.__dict__,
    )
    return module.DFA
