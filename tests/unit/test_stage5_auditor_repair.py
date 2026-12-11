"""Reproduce the count/NoiseManifest name collision through the auditor main path."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


def test_manifest_cannot_replace_planned_count(monkeypatch,tmp_path):
    spec=importlib.util.spec_from_file_location('pilot_auditor',Path('tools/stage5/audit_g2f600_pilot.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    units=[dict(subject_key=f'b:s{s}',seed=seed,rate=rate,N=n,D=0,unit_output=f'/unit/{n}-{s}-{seed}-{rate}') for n in range(25) for s in range(12) for seed in (101,202,303) for rate in (.05,.1,.2)]
    manifest=object()  # Deliberately not JSON serializable, like NoiseManifest.
    noise=[dict(subject=u['subject_key'],seed=u['seed'],rate=u['rate'],path='noise',sha256='hash') for u in units[:108]]
    def read(path):
        if path.name=='experiment-plan.json':return dict(units=units)
        if path.name=='clean-accepted-subjects.json':return dict(subjects=[dict(benchmark='b',subject_id=f's{s}',allocation='development') for s in range(12)])
        if path.name=='noise-preflight.json':return dict(rows=noise)
        raise AssertionError(path)
    monkeypatch.setattr(m,'read_json',read)
    monkeypatch.setattr(m,'load_training',lambda u:(SimpleNamespace(T={},metadata={'run_id':'test'}),None))
    monkeypatch.setattr(m,'load_manifest',lambda p:manifest)
    monkeypatch.setattr(m,'plan_noise',lambda *a,**k:manifest)
    monkeypatch.setattr(m,'apply_manifest',lambda *a:{})
    monkeypatch.setattr(m,'digest',lambda p:'hash')
    monkeypatch.setattr(m,'source_identity',lambda:'source')
    monkeypatch.setattr(m,'audit_unit',lambda u,*a:dict(N=u['N'],D=0,outcome='completed'))
    output=tmp_path/'audit.json'
    monkeypatch.setattr('sys.argv',['audit','--output',str(output)])
    m.main()
    result=json.loads(output.read_text())
    assert type(result['planned']) is int and result['planned']==2700
    assert result['checked']==2700 and result['verdict']=='PASS'
