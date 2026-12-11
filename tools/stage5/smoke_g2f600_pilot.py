#!/usr/bin/env python3
"""Predeclared technical units, isolated from authoritative pilot output."""
from pathlib import Path
from copy import deepcopy
from string_isonoise.io import read_json
from string_isonoise.experiment.runner import run_unit,fingerprint
from string_isonoise.stage4.common import atomic,now
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results/stage5/g2f600'

def main():
    plan=read_json(OUT/'uncapped-pilot-preparation/experiment-plan.json')['units']
    selected={}
    for u in plan:
        family=u['benchmark_type']+(':'+u['subject'].split('/')[0] if u['benchmark_type']=='IntroClass' else '')
        if family not in selected and (u['N'],u['D'],u['seed'],u['rate'])==(10,0,101,.05):selected[family]=u
    assert len(selected)==4
    units=[]
    for family,original in selected.items():
        for replay in [0,1]:
            u=deepcopy(original);u['noise_manifests']=str(OUT/'uncapped-pilot-smoke/noise')
            u['unit_output']=str(OUT/'uncapped-pilot-smoke/raw'/f'{family.replace(":","-")}-{replay}')
            units.append(u)
    p=OUT/'uncapped-pilot-smoke/plan.json'
    if p.exists():assert read_json(p)['units']==units
    else:atomic(p,dict(created=now(),selection='First identity per benchmark family/subfamily, N10 D0 seed101 rate0.05; same-seed fresh replay',units=units))
    for i,u in enumerate(units):
        print('SMOKE',i+1,len(units),u['subject_key'],flush=True)
        result=run_unit(u,600)
        print(result['outcome'],flush=True)
        if result['outcome']!='completed':raise RuntimeError('Smoke failure: preserve and investigate before full pilot')
    atomic(OUT/'uncapped-pilot-smoke/execution-completion.json',dict(completed=now(),units=len(units)))
if __name__=='__main__':main()
