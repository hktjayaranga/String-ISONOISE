"""Future revised Stage 5 launcher. Never usable without combined authorization.

The importable ``launch`` function enforces approval and audits the complete
package before the first unit. This module is never called by preparation.
"""
from __future__ import annotations

import argparse
import fcntl
from pathlib import Path

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.io import read_json
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import revised_timeout_900 as revised
from tools.stage5.audit_revised_preparation import audit
from tools.stage5.prepare_revised_campaign import FREEZE_NAME


def require_frozen_launch_binding(base):
    """The future combined decision must identify this exact prepared package."""
    record = read_json(noise_policy.APPROVAL)
    if record.get("preparation_freeze_sha256") != digest(base / FREEZE_NAME):
        raise ConfigurationError("Combined approval does not bind the current preparation freeze")


def launch():
    # No directories, locks or unit outputs are created before these gates.
    noise_policy.require_approved_preflight()
    require_frozen_launch_binding(revised.REVISED_OUTPUT)
    audit(allow_results=True)
    base = revised.REVISED_OUTPUT
    policy = revised.load_policy()
    units = read_json(base / "experiment-plan.json")["units"]
    with (base / ".campaign.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Recheck after taking ownership; an interrupted prior campaign must
        # have terminal receipts before resuming.
        noise_policy.require_approved_preflight()
        require_frozen_launch_binding(base)
        audit(allow_results=True)
        for settings in units:
            output = Path(settings["unit_output"])
            if (output / "receipt.json").exists():
                revised.verify_revised_unit(settings, policy)
                continue
            revised.run_revised_unit(settings, policy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-approved-campaign", action="store_true", required=True,
                        help="Requires a separately approved combined protocol and complete audit")
    parser.parse_args()
    launch()


if __name__ == "__main__":
    main()
