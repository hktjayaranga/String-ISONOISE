from ..exceptions import InvalidEvidence


def full_relabelling(Tclean, Tnoisy):
    """Clean-label reference, not newly issued HR calls or a different input set."""
    if set(Tclean) != set(Tnoisy):
        raise InvalidEvidence("FULL and noisy conditions must have identical inputs")
    return dict(Tclean)
