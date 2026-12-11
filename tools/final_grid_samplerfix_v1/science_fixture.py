"""Synthetic-only paired scientific equivalence test; no production identities."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.final_grid_v2.common import require, sha
from .instrumentation import without_timed_sampler


def run(root,corrected):
    root=Path(root).resolve();require(root.is_relative_to(Path('/tmp')),'Synthetic science must stay in /tmp')
    root.mkdir(parents=True,exist_ok=False)
    from string_isonoise.core.context import Grammar2FixContext
    from string_isonoise.models import Label
    context=Grammar2FixContext.from_input(('aa',),'a')
    T={('aa',):Label.FAIL,('a',):Label.FAIL,('ab',):Label.PASS,('bb',):Label.PASS,('ba',):Label.FAIL,('aba',):Label.PASS}
    evidence=SimpleNamespace(T=T,context=context,metadata={'run_id':'SYNTHETIC_SAMPLER_EQUIVALENCE','allowed_characters':None})
    code=root/'synthetic.txt';code.write_text('SYNTHETIC ONLY')
    subject=dict(subject_identifier='SYNTHETIC-SAMPLER-ONLY',benchmark_family='QuixBugs',buggy_program_path=str(code),golden_program_path=str(code),buggy_sha256=sha(code),golden_sha256=sha(code),original_suite_sha256='synthetic')
    settings=dict(scope='DISPOSABLE_NONFINAL_SMOKE',output=str(root),evidence=str(root/'synthetic-evidence'),receipt={},subject=subject,validation=[dict(input=['aaa'],label='Fail'),dict(input=['bbb'],label='Pass')],build=str(root),seed=101,rate=.2,unit_timeout=900,unit_id='synthetic-sampler-science',algorithm_sha256='synthetic',environment_sha256='synthetic')
    request=root/'request.json';request.write_text(json.dumps(settings))
    activations=[]
    def timer(*args,**kwargs):activations.append('BASELINE_WOULD_SCHEDULE_TIMER')
    import tools.expanded_v9.unit as unit
    import tools.expanded_v10.worker as worker
    from tools.expanded_v11.memory import reclaim_between_fits
    from tools.expanded_v11.fit_metadata import observe_fit_matrices
    from string_isonoise.core.detection_oracle import DecisionTreeClassifier
    import hashlib
    original_fit=DecisionTreeClassifier.fit;fit_calls=[]
    def observed_fit(self,X,y,*args,**kwargs):
        fit_calls.append(dict(params=self.get_params(),shape=list(X.shape),data=hashlib.sha256(X.data.tobytes()+X.indices.tobytes()+X.indptr.tobytes()).hexdigest(),y=list(y),args=list(args),kwargs=kwargs))
        return original_fit(self,X,y,*args,**kwargs)
    # Only synthetic input loading and synthetic trusted-label backend are replaced.
    # Noise/RNG, SISON, RND, features, every real tree fit and metrics are unchanged.
    gc_records=[];matrix_records=[]
    with patch('string_isonoise.grammar2fix.evidence_loader.load_evidence',return_value=evidence), patch('tools.expanded_v7.packaging.verify_mirror'), patch('tools.expanded_v7.packaging.validate_generated_evidence'), patch.object(unit,'oracle',side_effect=lambda *a,**k:lambda value:T[value]), patch.object(worker,'worker_limits'), patch('faulthandler.dump_traceback_later',side_effect=timer), patch.object(DecisionTreeClassifier,'fit',observed_fit), reclaim_between_fits(record=gc_records.append), observe_fit_matrices(matrix_records.append):
        if corrected:
            with without_timed_sampler(root) as suppressed:worker.main(request)
            require(suppressed==[dict(timeout=30,repeat=True)],'Actual timed request was not suppressed')
            require(not activations,'Underlying timed scheduler activated')
        else:worker.main(request)
    result=json.loads((root/'result.json').read_text());raw=json.loads((root/'raw_evidence_bundle.json').read_text());trace=json.loads((root/'trace.json').read_text());profile=json.loads((root/'profile_summary.json').read_text())
    result.pop('runtime_seconds');result.pop('raw_evidence')
    for c in result['conditions'].values():c.pop('runtime_seconds')
    (root/'comparison.json').write_text(json.dumps(dict(result=result,raw=raw,trace=trace,fit_calls=fit_calls,fit_count=profile['counts']['decision_tree_fits']),sort_keys=True,indent=2))
    require(activations==([] if corrected else ['BASELINE_WOULD_SCHEDULE_TIMER']),'Wrong timer control')
    require(matrix_records and gc_records,'GC_ONLY and matrix observation not exercised')
    print('PASS',len(fit_calls),'synthetic-only learner fits')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('--corrected',action='store_true');a=p.parse_args();run(a.root,a.corrected)
