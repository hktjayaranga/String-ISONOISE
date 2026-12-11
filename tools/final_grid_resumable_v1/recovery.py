"""Read-only recovery classification for a ledger claim left by interruption."""
from pathlib import Path

from tools.final_grid_v2.common import read, require, sha


def classify(c, row):
    """Return evidence classification without running a learner or worker."""
    uid = row["unit_id"]
    folder = Path(c["output"]) / uid
    if not folder.exists():
        return dict(status="INTERRUPTED_UNRESOLVED", reason="No output folder after claim")
    completion = folder / "completion.json"
    if not completion.exists():
        return dict(status="INTERRUPTED_UNRESOLVED", reason="No completion receipt", folder=str(folder))
    value = read(completion)
    if value.get("status") != "COMPLETED":
        return dict(status="INTERRUPTED_UNRESOLVED", reason="Non-completed terminal receipt", completion_sha256=sha(completion))
    return dict(status="COMPLETED_UNVERIFIED", completion_sha256=sha(completion), folder=str(folder))
