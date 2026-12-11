"""Deterministic identities and create-only, durable evidence primitives."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FAMILIES = ("Codeflaws", "IntroClass Syllables", "IntroClass Checksum", "QuixBugs")
SEEDS = tuple(101 * i for i in range(1, 31))
ARMS = (("CLEAN", 0.0), ("NOISY_05", 0.05), ("NOISY_10", 0.10), ("NOISY_20", 0.20))
RANKED = ROOT / "assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RANKED_348_METADATA.json"
RANKED_SHA = "57c15250dc4de0dc5f43a010648c93d9a017450e45bf7ab8f21f834ad15822ff"
UNIVERSE = ROOT / "assessments/grammar2fix-expanded-readiness-v3-20261103/subject_readiness_inventory_348.json"
UNIVERSE_SHA = "dbfafd32e40255a7f6e76d949d0106ade1369ec41809e206f903eed6a8b24a04"

class CampaignFatal(RuntimeError):
    pass

class IncompleteRun(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise CampaignFatal(reason)


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def load(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"Missing/linked JSON: {path}")
    def pairs(values):
        result={}
        for k,v in values:
            require(k not in result,'Duplicate JSON key: '+k);result[k]=v
        return result
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=pairs,
                      parse_constant=lambda value:require(False,'Nonfinite JSON: '+value))


def new_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def bound(ref):
    path = Path(ref['path'])
    require(path.is_absolute() and path.is_file() and not path.is_symlink() and sha(path) == ref['sha256'],
            f"Bound file changed: {path}")
    return path


def implementation():
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(PACKAGE.glob('*.py'))}


def inventory(folder):
    folder = Path(folder)
    require(not folder.is_symlink() and not any(p.is_symlink() for p in folder.rglob('*')), 'Linked evidence inventory')
    return {str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob('*'))
            if p.is_file() and p != folder / 'file_inventory.json'}
