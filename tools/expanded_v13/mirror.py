"""Fresh copies of exact training files; no learning evidence is copied."""
from .common import *


def prepare(subject,split,destination):
    from tools.expanded_v7 import packaging
    previous=packaging.disposable_destination;target=Path(destination).resolve()
    def only(path):
        p=Path(path).resolve()
        if p!=target:raise ValueError('Unexpected source-copy destination')
        return p
    packaging.disposable_destination=only
    try:receipt=packaging.prepare_subject(subject,split,target)
    finally:packaging.disposable_destination=previous
    packaging.verify_mirror(receipt)
    return receipt
