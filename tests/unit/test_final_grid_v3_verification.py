"""Representation-boundary and subprocess tests; no learner or final worker."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.final_grid_v2.common import IntegrityError
from tools.final_grid_v3.verification import _check_raw_truth, serialized_evidence_rows


def test_serialized_truth_is_value_order_duplicate_sensitive(tmp_path):
    request = {'validation': [{'input': ['v'], 'label': 'Pass'}]}
    raw = {'clean_training': [{'input': ['a'], 'label': 'Pass', 'id': 'x'}], 'validation': request['validation']}
    # Test only the strict comparison helper by replacing its frozen loader.
    import tools.final_grid_v3.verification as verifier
    previous = verifier._frozen_truth
    verifier._frozen_truth = lambda ignored: list(raw['clean_training'])
    try:
        _check_raw_truth(raw, request)
        for altered in (
            [{'input': ['a'], 'label': 'Fail', 'id': 'x'}],
            [{'input': ['a'], 'label': 'Pass', 'id': 'other'}],
            [],
            list(reversed(raw['clean_training'])) + list(raw['clean_training']),
        ):
            changed = dict(raw, clean_training=altered)
            with pytest.raises(IntegrityError):
                _check_raw_truth(changed, request)
    finally:
        verifier._frozen_truth = previous


def test_json_boundary_converts_tuple_and_enum():
    from string_isonoise.models import Label
    rows = serialized_evidence_rows({('x',): Label.PASS})
    assert rows == [{'input': ['x'], 'label': 'Pass', 'id': rows[0]['id']}]


def test_verifier_subprocess_receipt(tmp_path, monkeypatch):
    # The CLI does not silently certify verifier exceptions.
    folder = tmp_path/'unit'; folder.mkdir(); receipt = tmp_path/'receipt.json'
    command = [sys.executable, '-m', 'tools.final_grid_v3.verification', 'success', str(folder), str(receipt), '--scratch']
    result = subprocess.run(command, cwd=Path.cwd(), env={**__import__('os').environ, 'PYTHONPATH': 'src:.'}, capture_output=True, text=True)
    assert result.returncode != 0
    assert not receipt.exists()
