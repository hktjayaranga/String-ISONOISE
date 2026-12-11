"""Append-only ledger for resumable final-grid execution.

There is no mutable "next unit" pointer.  The immutable bootstrap inventory
and create-only transition receipts are replayed on every invocation.  Thus a
power loss can at worst leave an identity in a conservative consumed state;
it can never make a claimed identity eligible for a second scientific run.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from tools.final_grid_v2.common import IntegrityError, read, require, sha, utc
from tools.final_grid_v2.evidence_store import create

BOOTSTRAP = "LEDGER_BOOTSTRAP.json"
EVENTS = "events"
LOCK = ".ledger.lock"

TERMINAL = {"VERIFIED", "INTERRUPTED_UNRESOLVED", "TERMINAL_TIMEOUT",
            "FAILED", "COMPLETED_UNVERIFIED"}
CONSUMED = TERMINAL | {"ACTIVE", "CLAIMED"}


@contextmanager
def locked(root: Path):
    """Exclusive advisory lock.  A stale file is harmless; a live lock is not."""
    import fcntl
    root.mkdir(parents=True, exist_ok=True)
    handle = (root / LOCK).open("a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        raise IntegrityError("Another resumable controller is active") from exc
    try:
        yield
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def initialise(root, bootstrap):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    payload = dict(schema="resumable-ledger-v1", created_utc=utc(), **bootstrap)
    require(len(payload["units"]) == payload["total"], "Bootstrap total mismatch")
    require(len({r["unit_id"] for r in payload["units"]}) == payload["total"], "Duplicate bootstrap identity")
    create(root / BOOTSTRAP, payload)
    (root / EVENTS).mkdir(exist_ok=True)
    return root / BOOTSTRAP


def event_digest(event):
    """Digest exactly the persisted event except its self-referential digest."""
    import hashlib
    value = dict(event)
    value.pop("event_sha256", None)
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _bootstrap(root):
    p = Path(root) / BOOTSTRAP
    require(p.is_file(), "Missing ledger bootstrap")
    b = read(p)
    require(b.get("schema") == "resumable-ledger-v1", "Wrong ledger schema")
    return b


def _events(root):
    directory = Path(root) / EVENTS
    return [read(p) for p in sorted(directory.glob("*.json"))]


def replay(root):
    """Validate the chain and return current statuses plus provenance."""
    b = _bootstrap(root)
    state = {r["unit_id"]: r["status"] for r in b["units"]}
    previous = sha(Path(root) / BOOTSTRAP)
    sequence = 0
    events = _events(root)
    for event in events:
        require(event.get("event_sha256") == event_digest(event), "Ledger event content hash mismatch")
        require(event["sequence"] == sequence + 1, "Ledger event sequence gap")
        require(event["previous_sha256"] == previous, "Ledger event chain break")
        uid = event.get("unit_id")
        if uid is not None:
            require(uid in state, "Ledger event outside original grid")
            require(event["from"] == state[uid], "Illegal ledger transition source")
            require(event["to"] in {"CLAIMED", "ACTIVE", "COMPLETED_UNVERIFIED", "VERIFIED", "INTERRUPTED_UNRESOLVED", "FAILED"}, "Unknown ledger state")
            # Only an independently verifiable completed output can move from
            # completed-but-unverified to verified.  Nothing moves to UNATTEMPTED.
            permitted = {
                "UNATTEMPTED": {"CLAIMED"},
                "CLAIMED": {"ACTIVE", "INTERRUPTED_UNRESOLVED", "COMPLETED_UNVERIFIED"},
                "ACTIVE": {"COMPLETED_UNVERIFIED", "INTERRUPTED_UNRESOLVED", "FAILED"},
                "COMPLETED_UNVERIFIED": {"VERIFIED", "INTERRUPTED_UNRESOLVED"},
            }
            require(event["to"] in permitted.get(state[uid], set()), "Illegal irreversible ledger transition")
            state[uid] = event["to"]
        previous = event["event_sha256"]
        sequence += 1
    return dict(bootstrap=b, statuses=state, sequence=sequence, chain_sha256=previous, events=events)


def transition(root, *, unit_id=None, to=None, session_id, kind, evidence=None):
    """Append one fs-backed transition while the caller owns ``locked(root)``."""
    current = replay(root)
    before = None if unit_id is None else current["statuses"][unit_id]
    if unit_id is not None:
        permitted = {
            "UNATTEMPTED": {"CLAIMED"},
            "CLAIMED": {"ACTIVE", "INTERRUPTED_UNRESOLVED", "COMPLETED_UNVERIFIED"},
            "ACTIVE": {"COMPLETED_UNVERIFIED", "INTERRUPTED_UNRESOLVED", "FAILED"},
            "COMPLETED_UNVERIFIED": {"VERIFIED", "INTERRUPTED_UNRESOLVED"},
        }
        require(to in permitted.get(before, set()), "Illegal irreversible ledger transition")
    event = dict(schema="resumable-ledger-event-v1", sequence=current["sequence"] + 1,
                 previous_sha256=current["chain_sha256"], event_id=uuid.uuid4().hex,
                 utc=utc(), session_id=session_id, kind=kind, unit_id=unit_id,
                 **({"from": before, "to": to} if unit_id is not None else {}),
                 evidence=evidence or {})
    event["event_sha256"] = event_digest(event)
    path = Path(root) / EVENTS / f"{event['sequence']:08d}-{event['event_id']}.json"
    create(path, event)
    return event


def next_unattempted(root):
    state = replay(root)
    for row in state["bootstrap"]["units"]:
        if state["statuses"][row["unit_id"]] == "UNATTEMPTED":
            return row
    return None


def summary(root):
    state = replay(root)
    counts = dict(Counter(state["statuses"].values()))
    return dict(schema="resumable-ledger-summary-v1", total=state["bootstrap"]["total"],
                counts=counts, next_unit=(next_unattempted(root) or {}).get("unit_id"),
                event_count=state["sequence"], chain_sha256=state["chain_sha256"])
