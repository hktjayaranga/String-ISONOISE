"""Memory reclamation equivalence and fail-closed disposable orchestration."""
from contextlib import nullcontext
from random import Random
import gc
import random
import numpy as np
import pytest
from tools.expanded_v11.memory import reclaim_between_fits


def test_fit_arguments_estimator_and_restoration(monkeypatch):
    from sklearn.tree import DecisionTreeClassifier
    calls=[]; collections=[]
    def fit(self,*args,**kwargs):calls.append((self,args,kwargs));return self
    monkeypatch.setattr(DecisionTreeClassifier,'fit',fit)
    monkeypatch.setattr(gc,'collect',lambda generation:collections.append(generation) or 5)
    estimator=DecisionTreeClassifier(); X=object(); y=object(); weight=object()
    with reclaim_between_fits(interval=2) as stats:
        for _ in range(3):assert estimator.fit(X,y,sample_weight=weight) is estimator
    assert DecisionTreeClassifier.fit is fit
    assert collections==[2] and stats['collected']==5 and stats['fits']==3
    assert all(row==(estimator,(X,y),{'sample_weight':weight}) for row in calls)


def test_exception_not_retried_and_wrapper_restored(monkeypatch):
    from sklearn.tree import DecisionTreeClassifier
    calls=[]
    def fit(*a,**kw):calls.append(1);raise MemoryError('sentinel')
    monkeypatch.setattr(DecisionTreeClassifier,'fit',fit)
    with pytest.raises(MemoryError,match='sentinel'):
        with reclaim_between_fits(interval=1):DecisionTreeClassifier().fit([],[])
    assert calls==[1] and DecisionTreeClassifier.fit is fit


@pytest.mark.parametrize('seed',[17,101,7601])
def test_full_frozen_algorithm_trace_predictions_queries_rng_equal(context,evidence,seed):
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.models import Label,LabelledTest
    from string_isonoise.io import json_value
    original=dict(evidence);original[('b',)]=Label.FAIL
    outcomes=[]
    for managed in [False,True]:
        rng=Random(seed); queries=[]
        global_random=random.getstate(); numpy_random=np.random.get_state()
        def trusted(x):queries.append(x);return evidence[x]
        with (reclaim_between_fits(interval=1) if managed else nullcontext()):
            result=string_isonoise(dict(original),LabelledTest(context.f,Label.FAIL),22,30,trusted,context,rng)
            outcomes.append(dict(T=result.T,corrections=result.C,QR=result.QR,V=result.V,trace=json_value(result.trace),
                                 predictions=result.OD.predict_many([('a',),('b',),('c',),('aa',),('ab',),('z',)]),
                                 queries=queries,rng=rng.getstate()))
        assert random.getstate()==global_random
        now=np.random.get_state()
        assert now[0]==numpy_random[0] and np.array_equal(now[1],numpy_random[1]) and now[2:]==numpy_random[2:]
    assert outcomes[0]==outcomes[1]


@pytest.mark.parametrize('interval',[0,-1,True,1.5])
def test_invalid_collection_settings_fail(interval):
    with pytest.raises(ValueError):
        with reclaim_between_fits(interval=interval):pass


def test_final_scope_rejected_before_output(tmp_path):
    from tools.expanded_v11.controller import perform
    output=tmp_path/'forbidden'
    with pytest.raises(ValueError,match='disposable'):
        perform(dict(scope='APPROVED_FINAL',output=str(output)),timeout=1)
    assert not output.exists()


def test_token_replay_preserves_features_vocab_tree_and_predictions(context,evidence):
    from tools.expanded_v11.token_cache import replay_character_tokens
    from string_isonoise.core.detection_oracle import build_detection_oracle
    probes=[('a',),('a a',),('\t\n',),('ééλ',),('',),('xx',)]
    reference=build_detection_oracle(evidence,context)
    with replay_character_tokens(max_entries=2,max_tokens=8) as stats:
        for _ in range(3):
            model=build_detection_oracle(evidence,context)
            assert model.vectorizer.vocabulary_==reference.vectorizer.vocabulary_
            assert (model.matrix(probes)!=reference.matrix(probes)).nnz==0
            assert model.matrix(probes).dtype==reference.matrix(probes).dtype
            for name in ['feature','threshold','children_left','children_right','value','n_node_samples']:
                assert np.array_equal(getattr(model.classifier.tree_,name),getattr(reference.classifier.tree_,name))
            assert model.predict_many(probes)==reference.predict_many(probes)
        assert stats['evictions']>0 and stats['cached_tokens']<=8


def test_token_replay_exact_unicode_whitespace_and_fallback():
    from tools.expanded_v11.token_cache import replay_character_tokens
    from string_isonoise.core.detection_features import ExactCharacterCounts
    from sklearn.feature_extraction.text import CountVectorizer
    docs=['','a','a a','a\t\nb','λéλ','é'*4,'abc','a']
    frozen=ExactCharacterCounts(analyzer='char',ngram_range=(1,2),lowercase=False,dtype=np.float64)
    expected=[tuple(frozen.build_analyzer()(d)) for d in docs]
    original=ExactCharacterCounts.build_analyzer
    with replay_character_tokens() as stats:
        actual=[tuple(frozen.build_analyzer()(d)) for d in docs]
        assert actual==expected and stats['hits']>0
        changed=ExactCharacterCounts(analyzer='char',ngram_range=(1,1),lowercase=True)
        assert tuple(changed.build_analyzer()('ABC'))==('a','b','c')
        assert stats['fallbacks']==1
    assert ExactCharacterCounts.build_analyzer is original


@pytest.mark.parametrize('seed',[17,7601])
def test_token_replay_full_frozen_algorithm_equivalence(context,evidence,seed):
    from tools.expanded_v11.token_cache import replay_character_tokens
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.models import Label,LabelledTest
    from string_isonoise.io import json_value
    outcomes=[]
    for cached in [False,True]:
        rng=Random(seed);queries=[]
        def trusted(x):queries.append(x);return evidence[x]
        with (replay_character_tokens() if cached else nullcontext()):
            result=string_isonoise(dict(evidence),LabelledTest(context.f,Label.FAIL),22,30,trusted,context,rng)
            outcomes.append(dict(T=result.T,C=result.C,QR=result.QR,V=result.V,trace=json_value(result.trace),
                predicted=result.OD.predict_many(sorted(evidence)),queries=queries,rng=rng.getstate()))
    assert outcomes[0]==outcomes[1]


@pytest.mark.parametrize('x',[('',),(' ',),('-n',),('a'*1000,),('\0',)])
def test_source_boundary_rejects_without_invoking_backend(x):
    from tools.expanded_v11.source_boundary import guarded_class,SourceUndefinedInput
    from tools.expanded_v10.policy import CHECKSUM
    from types import SimpleNamespace
    calls=[];records=[]
    class Original:
        spec=SimpleNamespace(subject=CHECKSUM)
        def run(self,role,x):calls.append((role,x));return 'sentinel'
    with pytest.raises(SourceUndefinedInput):guarded_class(Original,records.append)().run('buggy',x)
    assert calls==[] and len(records)==1 and records[0]['label'] is None and not records[0]['program_executed']


def test_source_boundary_preserves_real_internal_space_bug_inputs():
    from tools.expanded_v11.source_boundary import require_source_defined
    from tools.expanded_v10.policy import CHECKSUM,CODE
    require_source_defined(('?? water the plants !!',),CHECKSUM)
    require_source_defined(('abc',),CODE)
    require_source_defined(('abcd',),CODE)


def test_document_count_replay_exact_sparse_arrays_and_vocabulary():
    from tools.expanded_v11.count_cache import replay_document_counts
    from string_isonoise.core.detection_features import ExactCharacterCounts
    rng=Random(4181)
    def vectorizer():return ExactCharacterCounts(analyzer='char',ngram_range=(1,2),lowercase=False,dtype=np.float64)
    corpora=[['','a','aaa','a a','a\t\nb','éλé','000','!'],['z','a','zz','aa','a','z']]
    for _ in range(100):corpora.append([''.join(rng.choice('aaabc \n\téλ0!') for _ in range(rng.randrange(1,30))) for _ in range(12)])
    references=[]
    for docs in corpora:
        v=vectorizer();X=v.fit_transform(docs);references.append((v.vocabulary_,X,v.transform(['a a','éλ','missing',''])))
    with replay_document_counts(max_entries=32,max_features=256) as stats:
        for docs,(vocabulary,expected,transformed) in zip(corpora,references):
            v=vectorizer();X=v.fit_transform(docs)
            assert v.vocabulary_==vocabulary
            for actual,reference in [(X,expected),(v.transform(['a a','éλ','missing','']),transformed)]:
                assert actual.dtype==reference.dtype and actual.shape==reference.shape
                assert np.array_equal(actual.data,reference.data)
                assert np.array_equal(actual.indices,reference.indices)
                assert np.array_equal(actual.indptr,reference.indptr)
        assert stats['hits']>0 and stats['evictions']>0 and stats['cached_features']<=256


def test_document_count_replay_fallback_and_empty_vocabulary():
    from tools.expanded_v11.count_cache import replay_document_counts
    from string_isonoise.core.detection_features import ExactCharacterCounts
    with replay_document_counts() as stats:
        changed=ExactCharacterCounts(analyzer='char',ngram_range=(1,1),lowercase=True)
        assert changed.fit_transform(['ABC']).sum()==3 and stats['fallbacks']==1
        normal=ExactCharacterCounts(analyzer='char',ngram_range=(1,2),lowercase=False,dtype=np.float64)
        with pytest.raises(ValueError,match='empty vocabulary'):normal.fit_transform(['',''])


@pytest.mark.parametrize('seed',[17,101,7601])
def test_document_count_replay_full_frozen_algorithm_equivalence(context,evidence,seed):
    from tools.expanded_v11.count_cache import replay_document_counts
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.models import Label,LabelledTest
    from string_isonoise.io import json_value
    outcomes=[]
    initial=dict(evidence);initial[('b',)]=Label.FAIL
    for cached in [False,True]:
        rng=Random(seed);queries=[]
        def trusted(x):queries.append(x);return evidence[x]
        with (replay_document_counts() if cached else nullcontext()):
            result=string_isonoise(dict(initial),LabelledTest(context.f,Label.FAIL),22,30,trusted,context,rng)
            outcomes.append(dict(T=result.T,C=result.C,QR=result.QR,V=result.V,trace=json_value(result.trace),
                predicted=result.OD.predict_many(sorted(evidence)),queries=queries,rng=rng.getstate()))
    assert outcomes[0]==outcomes[1]


@pytest.mark.parametrize('code,status',[
    ('pass','COMPLETED'),('raise SystemExit(9)','PROCESS_FAILED'),
    ('import time;time.sleep(10)','TIMEOUT')])
def test_supervisor_resource_receipts_and_cleanup(tmp_path,code,status):
    import sys
    from tools.expanded_v11.supervision import run
    result=run([sys.executable,'-c',code],tmp_path/'log',.2 if status=='TIMEOUT' else 3)
    assert result['status']==status
    assert result['resources']['peak_rss_kib']>0
    assert result['resources']['user_cpu_seconds']>=0
    assert result['returncode'] is not None


def test_source_generation_worker_route_names_a_real_module():
    import importlib.util
    assert importlib.util.find_spec('tools.expanded_v11.domain_generation_control') is not None
    assert importlib.util.find_spec('tools.expanded_v11.c_boundary_worker') is not None


def test_count_replay_rejects_unverified_upstream_before_patch(monkeypatch):
    from tools.expanded_v11 import count_cache
    from string_isonoise.core.detection_features import ExactCharacterCounts
    original=ExactCharacterCounts._count_vocab
    monkeypatch.setattr(count_cache,'EXPECTED_UPSTREAM_MODULE_SHA256','unverified')
    with pytest.raises(RuntimeError,match='Unverified upstream'):
        with count_cache.replay_document_counts():pass
    assert ExactCharacterCounts._count_vocab is original


def test_source_preparation_pending_rejected_before_writes(tmp_path):
    from tools.expanded_v11.preparation import prepare
    from tools.expanded_v11.common import V10,COHORT,SPLIT
    plan=dict(approval=str(V10/'researcher_approval_record_PENDING.json'),cohort=str(COHORT),split=str(SPLIT),
        protocol=str(V10/'expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md'),output=str(tmp_path/'forbidden'))
    with pytest.raises(ValueError,match='pending'):prepare(plan)
    assert not (tmp_path/'forbidden').exists()


def test_fresh_source_preparation_namespace_and_train_only_copy(tmp_path,monkeypatch):
    # Pure SYNTHETIC copying fixture; the approval function is deliberately mocked.
    # No fake researcher signature or approved scientific record is constructed.
    from tools.expanded_v11 import preparation
    from tools.expanded_v11.common import create,sha
    bench=tmp_path/'SYNTHETIC_BENCHMARK';sid='113-A-bug-1-2';root=bench/sid;root.mkdir(parents=True)
    bug=root/'113-A-1.c';gold=root/'113-A-2.c'
    bug.write_text('int main(void){return 0;}\n');gold.write_text('int main(void){return 1;}\n')
    rows=[]
    for index,(text,label) in enumerate([('seed','FAIL'),('train','PASS'),('held_p','PASS'),('held_f','FAIL')]):
        ip=root/('input-'+str(index));ip.write_text(text+'\n');(root/('output-'+str(index))).write_text('SYNTHETIC\n')
        rows.append(dict(input_path=str(ip),input_sha256=sha(ip),label=label))
    subject=dict(benchmark_family='Codeflaws',subject_identifier=sid,buggy_program_path=str(bug),golden_program_path=str(gold),buggy_sha256=sha(bug),golden_sha256=sha(gold))
    split=dict(benchmark_family='Codeflaws',subject_identifier=sid,training=rows[:2],validation=rows[2:],protected_failing_input=rows[0])
    cp=tmp_path/'cohort.json';sp=tmp_path/'split.json';ap=tmp_path/'fixture_marker.json';pp=tmp_path/'plan.json'
    create(cp,dict(scope='SYNTHETIC_TEST_DATA',subjects=[subject]));create(sp,dict(subjects=[split]));create(ap,dict(scope='SYNTHETIC_TEST_DATA_NO_APPROVAL'))
    plan=dict(cohort=str(cp),split=str(sp),approval=str(ap),plan_path=str(pp),output=str(tmp_path/'fresh_sources'))
    create(pp,plan)
    monkeypatch.setattr(preparation,'check',lambda p:dict(status='SYNTHETIC_CHECK_MOCK',subjects=1,production_dataset_approved=False,final_execution_authorized=False))
    result=preparation.prepare(plan)
    assert result['subject_count']==1 and result['production_dataset_approved'] is False
    mirror=__import__('pathlib').Path(result['subjects'][0]['mirror_root'])
    assert sorted(p.read_text().strip() for p in mirror.rglob('input-*'))==['seed','train']
    with pytest.raises(FileExistsError):preparation.prepare(plan)


def test_optional_fit_metadata_preserves_arguments_and_kernel_error(monkeypatch):
    from sklearn.tree import DecisionTreeClassifier
    from scipy.sparse import csr_matrix
    from tools.expanded_v11.fit_metadata import observe_fit_matrices
    X=csr_matrix([[1.,0.],[0.,2.]]);y=[0,1];calls=[]
    def original(self,Xarg,yarg,**kwargs):
        calls.append((Xarg is X,yarg is y));raise MemoryError('kernel sentinel')
    monkeypatch.setattr(DecisionTreeClassifier,'fit',original)
    def diagnostic(row):raise MemoryError('diagnostic sentinel')
    with pytest.raises(MemoryError,match='kernel sentinel'):
        with observe_fit_matrices(diagnostic):DecisionTreeClassifier().fit(X,y)
    assert calls==[(True,True)] and DecisionTreeClassifier.fit is original


def test_supervisor_terminates_same_group_descendants(tmp_path):
    import sys,time
    from pathlib import Path
    from tools.expanded_v11.supervision import run
    pidfile=tmp_path/'grandchild.pid'
    code=('import subprocess,sys,time;from pathlib import Path;'
          'p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"]);'
          f'Path({str(pidfile)!r}).write_text(str(p.pid));time.sleep(30)')
    result=run([sys.executable,'-c',code],tmp_path/'timeout.log',.6)
    assert result['status']=='TIMEOUT' and pidfile.exists()
    stat=Path('/proc')/pidfile.read_text()/'stat'
    for _ in range(50):
        if not stat.exists() or stat.read_text().split()[2] in ('Z','X'):break
        time.sleep(.02)
    assert not stat.exists() or stat.read_text().split()[2] in ('Z','X')
