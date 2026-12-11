from random import Random
import pytest
from string_isonoise.models import Label
from string_isonoise.experiment.noise_injection import (
    inject_noise,
    apply_manifest,
    save_manifest,
    load_manifest,
)
from string_isonoise.experiment.random_relabelling import random_relabelling
from string_isonoise.experiment.full_relabelling import full_relabelling
from string_isonoise.exceptions import InfeasibleNoise


def test_noise_reproducible_reusable_and_protected(context, evidence, tmp_path):
    kw = dict(subject="fixture", run_id="unit", rate=0.5, seed=1)
    noisy, manifest = inject_noise(evidence, context, **kw)
    assert inject_noise(evidence, context, **kw) == (noisy, manifest)
    assert set(noisy) == set(evidence)
    assert noisy[("aa",)] == evidence[("aa",)] and noisy[("a",)] == evidence[("a",)]
    assert len(manifest.selected) == 1
    c = manifest.selected[0]
    assert noisy[c.input] == evidence[c.input].flipped()
    save_manifest(tmp_path / "noise.json", manifest)
    assert apply_manifest(evidence, context, load_manifest(tmp_path / "noise.json")) == noisy
    assert full_relabelling(evidence, noisy) == evidence


def test_empty_fail_infeasible(context):
    with pytest.raises(InfeasibleNoise, match="empty failing"):
        inject_noise(
            {context.f: Label.FAIL, ("",): Label.PASS},
            context,
            subject="fixture",
            run_id="unit",
            rate=1,
            seed=0,
        )


def test_empty_eligible(context):
    with pytest.raises(InfeasibleNoise):
        inject_noise({context.f: Label.FAIL}, context, subject="fixture", run_id="unit", rate=0.1, seed=0)


def test_random_budget_and_without_replacement(context, evidence):
    calls = []

    def HR(x):
        calls.append(x)
        return evidence[x]

    result = random_relabelling(evidence, context, HR, 20, Random(0))
    assert set(calls) == {("b",), ("c",)} and len(calls) == len(set(calls)) == result.QR == 2
    assert result.selected == Random(0).sample([("b",), ("c",)], 2)
