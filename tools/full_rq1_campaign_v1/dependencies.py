"""Read-only pinning of actual reused code, upstream learner and NumPy runtime."""
from pathlib import Path
from importlib import metadata
from .common import *

UPSTREAM=Path('/home/thilina-jayaranga/Documents/grammar2fix')
LEGACY=ROOT/'assessments/full-rq1-envelope-freeze-clean-003-v1-20261110/DISPOSABLE_CLEAN_MANIFEST_PENDING_v3.json'
LEGACY_SHA='ef1bf71b901f81327fbe80a31994fd4d8d20028a617dbc761549f2aa3f1c12ba'


def pinned_dependencies():
    require(sha(LEGACY)==LEGACY_SHA,'Prior pinned learner manifest changed')
    prior=load(LEGACY);paths=set()
    for base,key in ((UPSTREAM,'upstream_sha256'),(ROOT,'core_sha256')):
        for name,expected in prior[key].items():
            p=base/name;require(sha(p)==expected,'Previously pinned implementation changed');paths.add(p)
    required=['QuixBugs_GE.py','Codeflaws_GE.py','Introclass_GE.py','Drivers/QuixbugsDriver.py',
              'Drivers/CodeflawsDriver.py','Drivers/IntroClassDriver.py','Utils/DeltaMinimize.py',
              'Utils/HSCFuzzer.py','Utils/CharacterFuzz.py','DFA_Grammar/DFA.py',
              'DFA_Grammar/DFAparser.py','DFA_Grammar/State.py']
    extra={'Codeflaws_GE.py':'36d3117b21ddcd2eb8ea44dcdd4b5c0291ec1f9f5f24a95cf625c3272eb49bfb',
           'Introclass_GE.py':'4aaf5bec8d9fa1c5db366cc7f508e5ff4b18e0ef7a2646b9009e22a7eec555bc'}
    for name in required:
        expected=prior['upstream_sha256'].get(name,extra.get(name))
        require(expected and sha(UPSTREAM/name)==expected,'Complete pinned upstream source changed')
        paths.add(UPSTREAM/name)
    for folder in ('src/string_isonoise','tools/full_rq1_stage_c3_v1','tools/full_rq1_validation_v4',
                   'tools/full_rq1_ivp_pilot_v3','tools/full_rq1_collision_v2','tools/full_rq1_validation_envelope_v1',
                   'tools/full_rq1_validation_envelope_host_v1','tools/full_rq1_validation_v1'):
        paths.update((ROOT/folder).rglob('*.py'))
    for item in metadata.distribution('numpy').files or []:
        p=Path(metadata.distribution('numpy').locate_file(item))
        if p.is_file() and p.suffix not in {'.pyc'}:paths.add(p.absolute())
    paths.update([ROOT/'.venv/bin/python',ROOT/'pyproject.toml',ROOT/'requirements.txt',
                  ROOT/'assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json'])
    return {str(p):sha(p) for p in sorted(paths) if '__pycache__' not in str(p)}
