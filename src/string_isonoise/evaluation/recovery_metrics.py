from ..models import Label, validate_training
from ..exceptions import UnsuitableValidation
from .detection_metrics import precision_recall_f1


def evaluate_oracle(oracle, validation, *, include_accuracy=True):
    validate_training(validation)
    if not validation:
        raise UnsuitableValidation("No non-overlapping validation cases remain")
    predictions = {x: oracle(x) for x in sorted(validation)}
    result = {
        label.value: precision_recall_f1(
            {x for x, y in predictions.items() if y is label},
            {x for x, y in validation.items() if y is label},
        )
        for label in Label
    }
    result["one_class_collapse"] = len(set(predictions.values())) < 2
    result["validation_classes"] = sorted({y.value for y in validation.values()})
    result["validation_size"] = len(validation)
    if include_accuracy:
        result["accuracy"] = sum(predictions[x] == y for x, y in validation.items()) / len(validation)
    return result
