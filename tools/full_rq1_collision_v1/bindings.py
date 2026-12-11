"""Pure preflight for one four-arm subject/seed validation binding."""

from __future__ import annotations

from .envelope import require


RATES = (0.0, 0.05, 0.1, 0.2)


def verify_shared_validation(arms: list[dict], *, subject: str, seed: int,
                             validation_sha256: str) -> None:
    require(type(arms) is list and len(arms) == 4 and type(subject) is str and
            type(seed) is int and type(validation_sha256) is str and
            len(validation_sha256) == 64, "Incomplete four-arm binding")
    require(sorted(row.get("online_rate") for row in arms) == list(RATES),
            "CLEAN/NOISY rate schedule changed")
    for row in arms:
        require(type(row) is dict and set(row) == {
            "canonical_subject", "base_seed", "online_rate", "validation_sha256"},
            "Unexpected arm binding field")
        require(row["canonical_subject"] == subject and row["base_seed"] == seed and
                row["validation_sha256"] == validation_sha256,
                "CLEAN/NOISY validation binding differs")
