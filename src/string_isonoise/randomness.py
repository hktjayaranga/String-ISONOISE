"""Named independent streams; never use Python's process-randomized hash()."""

import hashlib
from random import Random


def derive_seed(seed: int, *parts: object) -> int:
    value = repr((seed, parts)).encode()
    return int.from_bytes(hashlib.sha256(value).digest()[:4], "big")


def rng_for(seed: int, *parts: object) -> Random:
    return Random(derive_seed(seed, *parts))
