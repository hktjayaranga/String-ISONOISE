from random import Random
from typing import Callable
from ..models import (
    Label,
    LabelledTest,
    Oracle,
    TrainingSet,
    Correction,
    Status,
    AlgorithmRunResult,
    IterationTrace,
    canonical_id,
)
from ..exceptions import ConfigurationError, InvalidEvidence, MutationSpaceExhausted
from .context import Grammar2FixContext
from .trusted_set import general_inputs
from .detection_oracle import build_detection_oracle
from .disagreement import calculate_string_disagreement


def validate_parameters(N: int, D: int) -> None:
    if any(type(v) is not int for v in (N, D)) or N < 1 or not 0 <= D < N:
        raise ConfigurationError("Require integers N > 0, 0 <= D < N; no scientific defaults")


def string_isonoise(
    T: TrainingSet,
    tf: LabelledTest,
    D: int,
    N: int,
    HR: Oracle,
    context: Grammar2FixContext,
    rng: Random,
    *,
    learner: Callable = build_detection_oracle,
    disagreement: Callable = calculate_string_disagreement,
) -> AlgorithmRunResult:
    """Uncapped correction loop; only labels in caller's fixed T may change.

    New queries are unique through V. Once corrected, a label cannot be changed
    again because its cached trusted value is reused. Thus each restarting pass
    corrects a previously uncorrected input; the finite pool guarantees natural
    termination without an imposed query or iteration ceiling. External execution
    timeouts remain separate engineering failure outcomes.
    """
    validate_parameters(N, D)
    if tf.label is not Label.FAIL:
        raise InvalidEvidence("Trusted initial tf must be labelled Fail")
    if tf.input != context.f:
        raise InvalidEvidence("Trusted initial tf input must equal context.f")
    general_inputs(T, context, tf=tf)
    C: list[Correction] = []
    V: TrainingSet = {}
    trace: list[IterationTrace] = []
    QR = 0
    OD = learner(T, context)

    def result(status):
        return AlgorithmRunResult(dict(T), OD, C, QR, status, dict(V), trace)

    while True:
        correction_found = False
        scores = {}
        item = IterationTrace(len(trace) + 1, {}, [], [])
        trace.append(item)
        for x in general_inputs(T, context, tf=tf):
            try:
                scores[x] = disagreement(LabelledTest(x, T[x]), OD, T, N, context, rng, learner=learner)
            except MutationSpaceExhausted as exc:
                # Audit-only partial state; failures are not natural completion.
                exc.audit = dict(T=dict(T), C=list(C), QR=QR, V=dict(V), trace=trace)
                raise
            item.scores[canonical_id(x)] = scores[x]
        TS = [x for x in scores if scores[x] > D]
        ranked = sorted(TS, key=lambda x: (-scores[x], context.serialize(x)))
        item.suspicious, item.ranked = TS, ranked
        if not TS:
            return result(Status.COMPLETED)
        ON = learner({x: y for x, y in T.items() if x not in TS}, context)
        for x in ranked:
            old, predicted = T[x], ON(x)
            candidate = predicted is Label.FAIL or predicted != old
            decision = dict(input=x, old=old, predicted=predicted, candidate=candidate, QR=QR)
            item.decisions.append(decision)
            if not candidate:
                continue
            decision["cache_hit"] = x in V
            if x in V:
                new = V[x]
            else:
                new = HR(x)
                if not isinstance(new, Label):
                    raise InvalidEvidence("HR must return an explicit Label")
                QR += 1
                V[x] = new
            decision.update(new=new, QR=QR, corrected=new != old)
            if new != old:
                T[x] = new
                C.append(Correction(x, old, new))
                OD = learner(T, context)
                correction_found = True
                break
        if not correction_found:
            return result(Status.COMPLETED)


StringISONOISE = string_isonoise
