from ..core.detection_oracle import build_detection_oracle
from ..exceptions import ConfigurationError, UnsuitableValidation
from ..models import Label
from .recovery_metrics import evaluate_oracle


def held_out(validation, training):
    remaining = {x: y for x, y in validation.items() if x not in training}
    if not remaining:
        raise UnsuitableValidation("Subject unsuitable: every validation input overlaps learning evidence")
    return remaining


def validate_acceptance_config(criteria, *, final):
    if criteria is None:
        if final:
            raise ConfigurationError("Final mode requires a pilot-frozen clean acceptance rule")
        return
    if criteria.get("policy") == "noncollapse_only":
        return
    if criteria.get("policy") != "per_class_min_f1":
        raise ConfigurationError("Acceptance policy must be noncollapse_only or per_class_min_f1")
    values = criteria.get("min_f1", {})
    if set(values) != {"Pass", "Fail"} or any(
        not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in values.values()
    ):
        raise ConfigurationError("min_f1 must explicitly specify Pass and Fail values in [0,1]")


def validate_clean(T, context, validation, criteria=None, *, final=False):
    suite = held_out(validation, T)
    if set(suite.values()) != {Label.PASS, Label.FAIL}:
        raise UnsuitableValidation(
            "Held-out validation suite must contain at least one Pass and at least "
            "one Fail example after removing overlap with Tclean."
        )
    validate_acceptance_config(criteria, final=final)
    metrics = evaluate_oracle(build_detection_oracle(T, context), suite)
    accepted = not metrics["one_class_collapse"]
    reasons = []
    if metrics["one_class_collapse"]:
        reasons.append("one_class_collapse")
    if criteria and criteria["policy"] == "per_class_min_f1":
        for label, minimum in criteria["min_f1"].items():
            if metrics[label]["f1"] < minimum:
                accepted = False
                reasons.append(f"{label}_f1_below_frozen_minimum")
    return dict(
        metrics=metrics,
        accepted=accepted,
        reasons=reasons,
        criteria=criteria,
        criterion_pending=criteria is None,
        overlap_removed=len(validation) - len(suite),
    ), suite
