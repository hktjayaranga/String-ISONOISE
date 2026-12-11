from __future__ import annotations

import hashlib
import json
from pathlib import Path


class InvalidEvidence(ValueError):
    pass


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def create_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def components(value):
    if not isinstance(value, (tuple, list)) or not value or any(type(x) is not str for x in value):
        raise InvalidEvidence('Expected a nonempty tuple/list of string components')
    return tuple(value)


def identity(value):
    if type(value) is str:
        return json.dumps(['id', value], ensure_ascii=False)
    return json.dumps(['components', *components(value)], ensure_ascii=False)


def unique(values):
    ids = [identity(x) for x in values]
    if len(ids) != len(set(ids)):
        raise InvalidEvidence('Duplicate observation identities')
    return set(ids)


def label(value):
    if value in ('PASS', 'Pass'):
        return 'PASS'
    if value in ('FAIL', 'Fail'):
        return 'FAIL'
    raise InvalidEvidence('Missing or invalid binary label')


def labelled(rows):
    values = {}
    for row in rows:
        ident = identity(row['input'])
        if ident in values:
            raise InvalidEvidence('Duplicate labelled observation')
        values[ident] = label(row.get('label'))
    return values


def finite_positive(value):
    import math
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise InvalidEvidence('Finite positive execution limit required')
    return float(value)


def disposable_destination(path):
    path = Path(path).resolve()
    root = Path(__file__).resolve().parents[2]
    allowed = root / 'assessments/expanded-experiment-preparation-v7-20261104'
    if not path.is_relative_to(allowed) and not path.is_relative_to(Path('/tmp')):
        raise InvalidEvidence('Output must use the V7 disposable namespace or a temporary fixture directory')
    return path
