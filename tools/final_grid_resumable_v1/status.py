"""Read-only operator status for a resumable campaign."""
import argparse
import json
from pathlib import Path
from tools.final_grid_v2.common import read
from .ledger import summary

def main():
    p=argparse.ArgumentParser();p.add_argument("campaign");a=p.parse_args()
    c=read(a.campaign); result=summary(c["ledger_root"])
    sessions=Path(c["session_root"])
    result["sessions"] = len(list(sessions.glob("*/SESSION.json"))) if sessions.exists() else 0
    print(json.dumps(result, sort_keys=True))
if __name__ == "__main__": main()
