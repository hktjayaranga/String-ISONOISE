"""Additive entry points; reuse the existing launcher, controller and verifier."""
import argparse
from pathlib import Path
import subprocess
import sys
from tools.final_grid_v2.common import ROOT, read, require
from .install import install
from . import policy


def main():
    action=sys.argv[1];args=sys.argv[2:]
    if action=='launch':
        # Adapt only Python module routing in the sealed reusable shell launcher.
        # All locks, qualification, systemd flags and failure behaviour are inherited.
        source=(ROOT/'tools/final_grid_resumable_v1/launch.sh').read_text()
        require(source.count('-m tools.final_grid_resumable_v1.cli')==3,'Launcher CLI structure changed')
        require(source.count('-m tools.final_grid_resumable_v1.runtime_binding')==1,'Launcher binding structure changed')
        source=source.replace('-m tools.final_grid_resumable_v1.cli','-m tools.final_grid_samplerfix_v1.entry cli')
        source=source.replace('-m tools.final_grid_resumable_v1.runtime_binding','-m tools.final_grid_samplerfix_v1.entry bind')
        raise SystemExit(subprocess.call(['bash','-c',source,'samplerfix-launch',*args],cwd=ROOT))
    install()
    if action=='cli':
        from tools.final_grid_resumable_v1.cli import main as original
        sys.argv=[sys.argv[0],*args];return original()
    if action=='bind':
        from tools.final_grid_resumable_v1.runtime_binding import main as original
        sys.argv=[sys.argv[0],*args];return original()
    if action=='worker':
        from tools.final_grid_resumable_v1.worker_guard import main as original
        from .instrumentation import without_timed_sampler
        settings=read(args[0]);policy.authority(settings['campaign'])
        with without_timed_sampler(settings['output']):return original(*args)
    if action=='verify':
        from tools.final_grid_resumable_v1.verification import main as original
        sys.argv=[sys.argv[0],*args];return original()
    if action=='wording':
        p=argparse.ArgumentParser();p.add_argument('campaign');p.add_argument('--researcher',required=True);a=p.parse_args(args)
        print(policy.wording(read(a.campaign),a.researcher),end='');return
    if action=='record':
        p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--evidence',required=True);p.add_argument('--researcher',required=True);a=p.parse_args(args)
        policy.record(a.campaign,a.evidence,a.researcher);print('Recovery decision recorded; no runtime authority or execution');return
    raise ValueError('Unknown amendment command')

if __name__=='__main__':main()
