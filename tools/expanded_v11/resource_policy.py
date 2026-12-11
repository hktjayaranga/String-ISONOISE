"""Uniform campaign resource mode; scientific parameters are unchanged."""
MODES={'GC_ONLY','EXACT_DOCUMENT_COUNT_REPLAY_GC'}


def mode(value):
    if type(value) is not str or value not in MODES:raise ValueError('Unverified resource-management mode')
    return value
