"""Class metrics from the already approved confusion counts; no new inferential procedure."""

def classes(confusion):
    result={}
    for label,other in (('PASS','FAIL'),('FAIL','PASS')):
        tp=confusion[label][label];fp=confusion[other][label];fn=confusion[label][other]
        p=tp/(tp+fp) if tp+fp else None;r=tp/(tp+fn) if tp+fn else None
        f=2*p*r/(p+r) if p is not None and r is not None and p+r else None
        result[label]={'support':tp+fn,'tp':tp,'fp':fp,'fn':fn,'precision':p,'recall':r,'f1':f,
                       'undefined_precision':tp+fp==0,'undefined_recall':tp+fn==0,
                       'undefined_f1':f is None}
    return result
