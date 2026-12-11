"""Cross-family controls for exact matrix-count replay."""
from .common import *


def main():
    from . import integration_controls as controls
    from .counted_controller import perform
    def run(settings,**kwargs):
        settings=dict(settings,unit_id=digest(['V11_COUNT_REPLAY_CONTROL',settings['unit_id']]))
        return perform(settings,**kwargs)
    controls.OUT=OUT/'count_replay_cross_family';controls.perform=run
    controls.main()
    # A separate actual Python two-component subject checks serialization and
    # component lengths through the same orchestration, beyond the IVP control.
    rows=read(V10/'updated_technical_compatibility_matrix_200.json')['subjects']
    subject=next(s for s in rows if s['family']=='QuixBugs' and s['subject_id']=='lcs_length')
    origin=Path(subject['evidence']);settings=read(origin/'unit_request.json')
    directory=OUT/'count_replay_two_component'
    settings.update(output=str(directory),unit_timeout=900,unit_id=digest(['V11_COUNT_TWO_COMPONENT',settings['unit_id']]))
    result=perform(settings,timeout=900)
    old=read(origin/'conditions/raw_evidence_bundle.json')
    new=read(directory/'raw_evidence_bundle.json') if result['status']=='COMPLETED' else None
    equal=new is not None and all(new[k]==v for k,v in old.items())
    trace=result['status']=='COMPLETED' and read(directory/'trace.json')==read(origin/'conditions/trace.json')
    from tools.expanded_v10.verification import audit_completed
    audit=audit_completed(directory) if result['status']=='COMPLETED' else None
    create(OUT/'two_component_equivalence.json',dict(subject_id='lcs_length',status=result['status'],
        scientific_raw_equal=equal,trace_equal=trace,audit=audit,original_context=settings['receipt']['protected_seed']))
    if not equal or not trace:raise ValueError('Two-component equivalence check failed')


if __name__=='__main__':main()
