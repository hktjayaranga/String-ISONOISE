"""Retained frozen-noise regressions; original V13.1 signature tests are archived.

The obsolete signature requirement was removed by explicit researcher request.
"""
import json
from random import Random
import shutil
from types import SimpleNamespace
import pytest
from tools.expanded_v13.common import *


def test_all_90_frozen_noise_assignments_counts_directions_and_protection(context):
    from string_isonoise.models import Label
    from string_isonoise.core.trusted_set import general_inputs,trusted_inputs
    from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
    from string_isonoise.randomness import derive_seed
    from string_isonoise.io import evidence_digest
    from tools.expanded_v13.noise_contract import SEEDS,RATES,verify_noise
    T={context.f:Label.FAIL,('a',):Label.FAIL,**{('x'+str(i),):Label.PASS if i%2 else Label.FAIL for i in range(27)}}
    e=SimpleNamespace(T=T,context=context,metadata={'run_id':'SYNTHETIC_NOISE_ONLY'})
    report=verify_noise(e,subject='SYNTHETIC_NOISE_ONLY');eligible=general_inputs(T,context);protected=trusted_inputs(T,context)
    assert len(SEEDS)==30 and SEEDS==tuple(101*i for i in range(1,31)) and RATES==(.05,.1,.2)
    assert len(report['units'])==90
    for base in SEEDS:
        for rate in RATES:
            seed=derive_seed(base,'noise',evidence_digest(T),rate)
            manifest=plan_noise(T,context,subject='SYNTHETIC_NOISE_ONLY',run_id=e.metadata['run_id'],rate=rate,seed=seed)
            actual=apply_manifest(T,context,manifest);count=max(1,round(rate*len(eligible)))
            chosen=sorted(Random(seed).sample(eligible,count))
            assert [c.input for c in manifest.selected]==chosen
            assert {x for x in T if actual[x]!=T[x]}==set(chosen) and not set(chosen)&protected
            assert all(c.old==T[c.input] and c.new==T[c.input].flipped() for c in manifest.selected)
            row=next(r for r in report['units'] if r['base_seed']==base and r['requested_rate']==rate)
            assert row['actual_flips']==count and row['realized_mutable_fraction']==count/len(eligible)
            assert row['realized_all_training_fraction']==count/len(T)
    assert verify_noise(e,subject='SYNTHETIC_NOISE_ONLY',saved=report)==report


@pytest.mark.parametrize('kind',['incomplete','duplicate','wrong_seed','wrong_rate','wrong_count','wrong_fraction'])
def test_incomplete_or_false_saved_noise_report_rejected(context,evidence,kind):
    from tools.expanded_v13.noise_contract import verify_noise
    e=SimpleNamespace(T=evidence,context=context,metadata={'run_id':'SYNTHETIC_NOISE_ONLY'})
    report=verify_noise(e,subject='SYNTHETIC_NOISE_ONLY')
    if kind=='incomplete':report['units'].pop()
    if kind=='duplicate':report['units'][1]=report['units'][0]
    if kind=='wrong_seed':report['units'][0]['base_seed']=999
    if kind=='wrong_rate':report['units'][0]['requested_rate']=.15
    if kind=='wrong_count':report['units'][0]['actual_flips']+=1
    if kind=='wrong_fraction':report['units'][0]['realized_mutable_fraction']=0
    with pytest.raises(ValueError,match='incomplete or contradicts'):verify_noise(e,subject='SYNTHETIC_NOISE_ONLY',saved=report)


@pytest.mark.parametrize('kind',['empty_mutable','unsupported_empty_fail','missing_seed'])
def test_infeasible_noise_remains_failure_without_fallback(context,kind):
    from tools.expanded_v13.noise_contract import verify_noise
    from string_isonoise.models import Label
    from string_isonoise.exceptions import StringISONOISEError
    T={context.f:Label.FAIL,('a',):Label.FAIL}
    if kind=='unsupported_empty_fail':T[('',)]=Label.PASS
    if kind=='missing_seed':T={('x',):Label.FAIL}
    with pytest.raises(StringISONOISEError):verify_noise(SimpleNamespace(T=T,context=context,metadata={'run_id':'SYNTHETIC_ONLY'}),subject='SYNTHETIC_ONLY')


def test_complete_package_rejects_rehashed_but_incomplete_noise_report(tmp_path):
    from tools.expanded_v13.verifier import inspect
    p=tmp_path/'SYNTHETIC_TAMPERED_DISPOSABLE';shutil.copytree(OUT/'disposable/parenthesization-b',p)
    noise=read(p/'verification/all_90_noise_replay.json');noise['units'].pop()
    (p/'verification/all_90_noise_replay.json').write_text(json.dumps(noise))
    manifest=read(p/'package_manifest.json');mapping=files(p);mapping.pop('package_manifest.json');mapping.pop('package_completion.json');manifest['artifacts']=mapping
    (p/'package_manifest.json').write_text(json.dumps(manifest));completion=read(p/'package_completion.json');completion['manifest_sha256']=sha(p/'package_manifest.json');(p/'package_completion.json').write_text(json.dumps(completion))
    with pytest.raises(ValueError,match='incomplete or contradicts'):inspect(p,expected_scope=DISPOSABLE)
