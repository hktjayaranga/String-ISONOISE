#!/usr/bin/env python3
"""Portable Mode A driver; analysis is executed only without --check/--validate-only."""
import argparse,datetime,json,os,platform,shutil,subprocess,sys
from pathlib import Path
from validate_saved_results import validate,validate_outputs,ValidationError,sha,BASE
from saved_artifacts import read_input
ROOT=Path(__file__).resolve().parents[1]
def output_path(value, root=ROOT):
    out=Path(value).expanduser().resolve() if value else root/'reproduction-output'
    require=lambda ok,msg: None if ok else (_ for _ in ()).throw(ValidationError(msg))
    require(not out.exists(),'Output already exists; choose a fresh directory. Nothing will be overwritten.')
    require(not root.is_relative_to(out),'Output cannot contain the repository.')
    require(not out.is_relative_to(root) or out.is_relative_to(root/'reproduction-output'),'Inside this repository, output must be under reproduction-output/.')
    # Compare provenance strings only; do not access original workspace/private records.
    original=root.with_name('string-isonoise')
    private=root.with_name('string-isonoise-publication-preparation')
    require(not out.is_relative_to(original) and not original.is_relative_to(out),'Output cannot overlap the original research workspace.')
    require(not out.is_relative_to(private) and not private.is_relative_to(out),'Output cannot overlap private preparation evidence.')
    return out

def environment():
    executable=os.environ.get('REPORTING_RSCRIPT','Rscript');resolved=shutil.which(executable)
    if not resolved: raise ValidationError('Rscript is unavailable. Prepare the recorded reporting environment described in environment/README.md; no dependency is installed automatically.')
    cmd=[resolved,'--vanilla',str(ROOT/'reproduction/check_environment.R'),str(ROOT/BASE/'provenance/R-package-versions.csv')]
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=120,env=dict(os.environ,LC_ALL='C.UTF-8',TZ='Asia/Colombo',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'))
    record={'command':cmd,'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr,'python':sys.version,'python_executable':sys.executable,'platform':platform.platform(),'locale':'C.UTF-8','TZ':'Asia/Colombo','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','rscript':resolved}
    if p.returncode: raise ValidationError('Reporting environment check failed:\n'+p.stdout+'\n'+p.stderr)
    return record

def dump(p,x):
    with p.open('x') as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n')
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=str);mode=ap.add_mutually_exclusive_group();mode.add_argument('--check',action='store_true',help='Validate inputs and inspect R environment; do not run analysis or create outputs.');mode.add_argument('--validate-only',action='store_true',help='CSV-only checks; no R required and no output created.');args=ap.parse_args()
    out=None;run=None
    try:
        out=output_path(args.output)
        receipt=validate(ROOT)
        if args.validate_only:print(json.dumps(receipt,indent=2));return 0
        env=environment()
        if args.check:print(json.dumps({'input_validation':receipt,'environment':env,'analysis_executed':False},indent=2));return 0
        # Full saved-result analysis only; scientific experiments are never invoked.
        out.mkdir(parents=True,exist_ok=False)
        for name in ['data','tables','figures','figure_data','validation','provenance']: (out/name).mkdir()
        run={'kind':'MODE_A_SAVED_RESULTS','status':'STARTED','started':datetime.datetime.now(datetime.timezone.utc).isoformat(),'environment':env,'commands':[],'raw_evidence_validation':'NOT_PERFORMED','visual_review':'NOT_PERFORMED'}
        dump(out/'provenance/MODE_A_RUN.json',run);dump(out/'validation/SAVED_INPUT_VALIDATION.json',receipt)
        for entry in json.loads((ROOT/'reproduction/inputs.json').read_text())['files']:
            if entry['path'].startswith(str(BASE/'data')+'/'):
                target=out/'data'/Path(entry['path']).name
                with target.open('xb') as f:f.write(read_input(ROOT,entry))
                if sha(target)!=entry['sha256']:raise ValidationError('Staged input hash mismatch: '+target.name)
        shutil.copyfile(ROOT/BASE/'provenance/historical_environment_drift.json',out/'provenance/historical_environment_drift.json')
        commands=[[env['rscript'],'--vanilla',str(ROOT/BASE/'scripts/analysis.R'),str(out)]]
        childenv=dict(os.environ,LC_ALL='C.UTF-8',TZ='Asia/Colombo',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        def execute(cmd,label):
            item={'argv':cmd,'cwd':str(out)};run['commands'].append(item)
            with (out/'provenance'/label).open('x') as f:p=subprocess.run(cmd,cwd=out,env=childenv,stdout=f,stderr=subprocess.STDOUT)
            item['returncode']=p.returncode
            if p.returncode:raise ValidationError('Command failed; inspect '+str(out/'provenance'/label))
        execute(commands[0],'R-analysis.log')
        # Report consumes fresh CSV validation, never a forged raw PASS receipt.
        execute([sys.executable,'-B',str(ROOT/'reproduction/report_saved_results.py'),str(out)],'report.log')
        result=validate_outputs(ROOT,out);dump(out/'validation/SAVED_OUTPUT_COMPARISON.json',result)
        run['status']='ANALYSIS_AND_76_COMPACT_REFERENCE_CHECKS_PASS_VISUAL_REVIEW_SEPARATE'
        run['finished']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        print('Saved-result outputs: '+str(out)+'; compact reference checks passed; independent raw-evidence validation and release review remain separate.')
        return 0
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:
        if run is not None:run['status']='FAILED';run['error']=str(e)
        print('Mode A: '+str(e),file=sys.stderr);return 1
    finally:
        if run is not None:
            # Update only this run's new receipt; never existing research evidence.
            (out/'provenance/MODE_A_RUN.json').write_text(json.dumps(run,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':sys.exit(main())
