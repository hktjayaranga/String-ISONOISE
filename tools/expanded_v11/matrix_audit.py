"""Small, isolated allocation/cycle diagnostic using unchanged frozen fits."""
import gc
import sys
import weakref
from collections import Counter
from .common import *
from .memory import proc_memory


def main():
    worker_limits(120)
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.detection_oracle import build_detection_oracle
    from sklearn.tree import DecisionTreeClassifier
    gc.collect(2)
    original=DecisionTreeClassifier.fit; matrices=[]; refs=[]
    def fit(self,X,y,*args,**kwargs):
        matrices.append(dict(shape=list(X.shape),dtype=str(X.dtype),format=X.format,nnz=X.nnz,
             data_bytes=X.data.nbytes,index_bytes=X.indices.nbytes,indptr_bytes=X.indptr.nbytes,
             classifier_parameters=self.get_params()))
        return original(self,X,y,*args,**kwargs)
    DecisionTreeClassifier.fit=fit
    reports=[]
    for source in ['02_instrumentation_control','03_error_capture_control','04_error_capture_control']:
        request=read(V10/'diagnostic_recheck'/source/'request.json')
        e=load_evidence(Path(request['evidence']))
        model=build_detection_oracle(e.T,e.context)
        reports.append(dict(subject_id=request['subject']['subject_identifier'],matrix=matrices[-1],
            n_classes=int(model.classifier.n_classes_),training_count=len(e.T)))
    # Inspect garbage types in a separate diagnostic process only. SAVEALL is
    # never used by the execution worker or algorithm-equivalence controls.
    gc.collect(2);gc.disable();gc.set_debug(gc.DEBUG_SAVEALL)
    for _ in range(100):
        model=build_detection_oracle(e.T,e.context)
        refs.extend([weakref.ref(model),weakref.ref(model.classifier),weakref.ref(model.vectorizer)])
    del model
    unreachable=gc.collect(2)
    types=dict(Counter(type(x).__module__+'.'+type(x).__name__ for x in gc.garbage))
    result=dict(scope='DISPOSABLE_ALLOCATION_DIAGNOSTIC',matrices=reports,
        unreachable_after_100_fits=unreachable,unreachable_types=types,
        model_classifier_vectorizer_references_still_alive=sum(r() is not None for r in refs),
        memory=proc_memory(),interpreter=sys.version,
        note='Garbage type counts diagnose unreachable cycles; they do not change the production learner or allocator.')
    gc.set_debug(0);gc.garbage.clear();gc.enable()
    create(OUT/'feature_matrix_and_cycle_audit.json',result)


if __name__=='__main__':main()
