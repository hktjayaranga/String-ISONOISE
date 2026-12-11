from random import Random
from string_isonoise.core.algorithm import string_isonoise
from string_isonoise.models import Label, LabelledTest
from string_isonoise.experiment.noise_injection import inject_noise
from string_isonoise.experiment.random_relabelling import random_relabelling
from string_isonoise.core.detection_oracle import build_detection_oracle


def test_end_to_end_fixture(context, evidence):
    noisy, manifest = inject_noise(
        evidence, context, subject="synthetic_fixture", run_id="test", rate=0.5, seed=7
    )
    result = string_isonoise(
        dict(noisy), LabelledTest(context.f, Label.FAIL), 0, 2, evidence.__getitem__, context, Random(8)
    )
    random = random_relabelling(noisy, context, evidence.__getitem__, result.QR, Random(9))
    assert set(result.T) == set(random.T) == set(noisy) == set(evidence)
    assert result.QR == random.QR <= 2
    assert result.T[context.f] is Label.FAIL
    for T in [noisy, random.T, result.T, evidence]:
        assert isinstance(build_detection_oracle(T, context)(("novel",)), Label)
