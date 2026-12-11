"""Read-only preflight checks; all synthetic labels stay under tmp_path."""
from dataclasses import replace
from pathlib import Path

import pytest

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import save_manifest
from string_isonoise.io import evidence_digest
from string_isonoise.models import Correction, Label, NoiseManifest
from string_isonoise.randomness import derive_seed
from string_isonoise.stage4.common import digest
from tools.stage5 import preflight_noise_rates as preflight


def synthetic_training(count):
    context = Grammar2FixContext.from_input(("seed",), "min")
    T = {context.f: Label.FAIL, ("min",): Label.FAIL}
    T.update({(f"case-{i}",): Label.PASS for i in range(count)})
    return T, context


def test_four_eligible_labels_collide_at_all_three_rates():
    T, context = synthetic_training(4)
    rows, instances = preflight.analyse_run(T, context, [.05, .10, .20], [101, 202, 303])
    assert [row["ideal_fractional_flips"] for row in rows] == pytest.approx([.2, .4, .8])
    assert [row["planned_flips"] for row in rows] == [1, 1, 1]
    assert [row["projected_realized_rate"] for row in rows] == [.25, .25, .25]
    assert len(preflight.collisions(rows, instances)) == 3


def test_larger_pool_uses_python_round_and_minimum_one():
    T, context = synthetic_training(25)
    rows, _ = preflight.analyse_run(T, context, [.05, .10, .20], [101])
    assert [row["planned_flips"] for row in rows] == [1, 2, 5]
    assert rows[1]["ideal_fractional_flips"] == 2.5
    assert round(2.5) == 2  # Python's ties-to-even behavior.
    assert [row["projected_realized_rate"] for row in rows] == [.04, .08, .20]
    assert [row["projected_full_training_fraction"] for row in rows] == pytest.approx([1/27, 2/27, 5/27])


def test_zero_eligible_pool_is_infeasible_without_fabricated_flips():
    context = Grammar2FixContext.from_input(("seed",), "min")
    rows, _ = preflight.analyse_run({context.f: Label.FAIL}, context, [.05], [101])
    assert rows[0]["rule_requested_flips"] == 1
    assert rows[0]["planned_flips"] is None
    assert rows[0]["projected_realized_rate"] is None
    assert rows[0]["observed_applied_flips"] is None
    assert rows[0]["feasible"] is False


def test_initial_failing_input_and_fmin_equivalent_are_protected():
    T, context = synthetic_training(4)
    assert preflight.excluded_counts(T, context) == {
        "initial_failing_input": 1, "other_inputs_serializing_to_fmin": 1}
    assert context.f not in general_inputs(T, context)
    assert ("min",) not in general_inputs(T, context)


def test_saved_synthetic_manifest_is_verified_and_observation_is_separate(tmp_path):
    T, context = synthetic_training(4)
    eligible = general_inputs(T, context)
    experiment_seed, rate = 101, .05
    seed = derive_seed(experiment_seed, "noise", evidence_digest(T), rate)
    from random import Random
    chosen = Random(seed).sample(eligible, 1)[0]
    manifest = NoiseManifest("synthetic", "run-a", evidence_digest(T), rate, seed,
                             tuple(eligible), (Correction(chosen, T[chosen], T[chosen].flipped()),), 1, 1)
    path = tmp_path / "synthetic-manifest.json"
    save_manifest(path, manifest)
    observed = preflight.verify_saved_manifest(path, digest(path), T=T, context=context,
                                                subject="synthetic", run_id="run-a", rate=rate, seed=seed)
    assert observed["observed_applied_flips"] == 1
    rows, _ = preflight.analyse_run(T, context, [rate], [experiment_seed],
                                    manifests={(rate, experiment_seed): observed})
    assert rows[0]["planned_flips"] == rows[0]["observed_applied_flips"] == 1
    assert rows[0]["verified_manifest_count"] == 1
    with pytest.raises(ValueError, match="Changed noise manifest"):
        preflight.verify_saved_manifest(path, "0" * 64, T=T, context=context,
                                         subject="synthetic", run_id="run-a", rate=rate, seed=seed)
    invalid = replace(manifest, selected=(Correction(chosen, T[chosen], T[chosen]),))
    save_manifest(path, invalid)
    with pytest.raises(ValueError, match="invalid or protected label flip"):
        preflight.verify_saved_manifest(path, digest(path), T=T, context=context,
                                         subject="synthetic", run_id="run-a", rate=rate, seed=seed)


def test_missing_manifest_is_unavailable_not_zero(tmp_path):
    T, context = synthetic_training(4)
    assert preflight.verify_saved_manifest(tmp_path / "absent.json", "0" * 64,
                                            T=T, context=context, subject="synthetic",
                                            run_id="run-a", rate=.05, seed=1) is None
    rows, _ = preflight.analyse_run(T, context, [.05], [101], manifests={(.05, 101): None})
    assert rows[0]["planned_flips"] == 1
    assert rows[0]["observed_applied_flips"] is None
    assert rows[0]["observed_realized_rate"] is None


def test_distinct_evidence_runs_are_not_combined():
    first, c1 = synthetic_training(4)
    second, c2 = synthetic_training(25)
    a, a_instances = preflight.analyse_run(first, c1, [.05, .10, .20], [101])
    b, b_instances = preflight.analyse_run(second, c2, [.05, .10, .20], [101])
    assert evidence_digest(first) != evidence_digest(second)
    assert [row["eligible_count"] for row in a] == [4] * 3
    assert [row["eligible_count"] for row in b] == [25] * 3
    assert len(preflight.collisions(a, a_instances)) == 3
    assert preflight.collisions(b, b_instances) == []


def test_seed_counts_and_report_arithmetic_are_deterministic():
    T, context = synthetic_training(23)
    first = preflight.analyse_run(T, context, [.05, .10, .20], [101, 202, 303])
    assert first == preflight.analyse_run(T, context, [.05, .10, .20], [101, 202, 303])
    assert [row["planned_flips"] for row in first[0]] == [1, 2, 5]
    assert len(first[1]) == 9
    assert derive_seed(101, "noise", evidence_digest(T), .05) == derive_seed(
        101, "noise", evidence_digest(T), .05)
    assert derive_seed(101, "noise", evidence_digest(T), .05) != derive_seed(
        202, "noise", evidence_digest(T), .05)


@pytest.fixture(scope="module")
def frozen_report():
    return preflight.build_report(include_inventory=False)


def test_frozen_report_has_only_twelve_development_subjects(frozen_report):
    assert frozen_report["planned_grid"]["development_subjects"] == 12
    assert frozen_report["planned_grid"]["reserved_final_subjects_excluded"] == 44
    assert frozen_report["planned_grid"]["reserved_final_subjects_used"] == 0
    assert len(frozen_report["subjects"]) == 12
    assert len(frozen_report["calculations"]) == 36
    assert len(frozen_report["seed_instances"]) == 108
    assert {row["subject"] for row in frozen_report["subjects"]} == set(
        preflight.load_config(preflight.SUBJECTS)["pilot_subjects"])
    assert frozen_report["summary"]["verified_saved_manifests"] == 108


def test_preflight_reading_preserves_frozen_inputs():
    paths = [preflight.CONFIG, preflight.SUBJECTS, preflight.PLAN,
             preflight.RECEIPT, preflight.NOISE_PREFLIGHT]
    before = {path: (digest(path), path.stat().st_mtime_ns) for path in paths}
    report = preflight.build_report(include_inventory=False)
    after = {path: (digest(path), path.stat().st_mtime_ns) for path in paths}
    assert before == after
    assert report["status"] == "NOISE_RATE_POLICY_PENDING_RESEARCHER_APPROVAL"
    assert report["validation_warnings"] == []


def test_report_rendering_is_deterministic_and_pending(frozen_report):
    rendered = preflight.render_markdown(
        {**frozen_report, "protected_evidence_inventory": {
            "file_count": 1, "sorted_path_and_sha256_inventory_sha256": "synthetic"}},
        test_summary="synthetic test result")
    assert rendered == preflight.render_markdown(
        {**frozen_report, "protected_evidence_inventory": {
            "file_count": 1, "sorted_path_and_sha256_inventory_sha256": "synthetic"}},
        test_summary="synthetic test result")
    assert rendered.rstrip().endswith("NOISE_RATE_POLICY_PENDING_RESEARCHER_APPROVAL")
