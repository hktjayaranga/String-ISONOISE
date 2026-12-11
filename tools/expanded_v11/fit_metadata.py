"""Observe sparse fitting arguments without retaining matrices or changing calls."""
from contextlib import contextmanager


@contextmanager
def observe_fit_matrices(record):
    from sklearn.tree import DecisionTreeClassifier
    original=DecisionTreeClassifier.fit;count=0
    def fit(self,X,y,*args,**kwargs):
        nonlocal count
        count+=1
        if count==1 or count%1000==0:
            try:
                value=dict(fit=count,shape=list(X.shape),dtype=str(X.dtype),format=getattr(X,'format',None),
                    nnz=int(X.nnz),storage_bytes=int(X.data.nbytes+X.indices.nbytes+X.indptr.nbytes))
                record(value)
            except (OSError,MemoryError,AttributeError):pass  # optional diagnostics never replace a kernel exception
        return original(self,X,y,*args,**kwargs)
    DecisionTreeClassifier.fit=fit
    try:yield
    finally:DecisionTreeClassifier.fit=original
