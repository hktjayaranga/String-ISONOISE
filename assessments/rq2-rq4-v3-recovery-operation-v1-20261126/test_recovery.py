import importlib.util
from pathlib import Path
import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('recovery_operation',HERE/'record_recovery.py')
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)

def test_saved_hashes_and_failure_preserved():
    c=r.read(r.CAMPAIGN); candidate=r.read(c['history_inventory'])['attempted_unit']
    r.validate_saved(candidate,Path(candidate['output']),Path(candidate['admin']))

def test_changed_expected_hash_rejected():
    c=r.read(r.CAMPAIGN); candidate=r.read(c['history_inventory'])['attempted_unit']
    candidate['result_sha256']='0'*64
    with pytest.raises(r.require.__globals__['IntegrityError'],match='Changed saved result'):
        r.validate_saved(candidate,Path(candidate['output']),Path(candidate['admin']))

def test_wrong_authorization_rejected(tmp_path):
    auth=tmp_path/'auth'; auth.write_text('I approve everything')
    with pytest.raises(r.require.__globals__['IntegrityError'],match='external researcher'):
        r.run(auth,tmp_path/'record')
    assert not (tmp_path/'record').exists()

def test_duplicate_publication_rejected(tmp_path):
    auth=tmp_path/'auth'; auth.write_text(r.AUTHORIZATION)
    out=tmp_path/'record'; out.write_text('preserve')
    with pytest.raises(r.require.__globals__['IntegrityError'],match='Create-only'):
        r.run(auth,out,True)
    assert out.read_text()=='preserve'
