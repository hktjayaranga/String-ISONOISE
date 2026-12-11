"""Prespecified first passing V10 identity per family, exact old evidence/seed.

Selection is manifest order and recorded engineering completion, never accuracy.
"""
from .common import *
from .controller import perform


def main():
    subjects = read(V10/'updated_technical_compatibility_matrix_200.json')['subjects']
    selected = [next(s for s in subjects if s['family']==family and s['compatibility_result']=='PASS')
                for family in ['Codeflaws','IntroClass Checksum','IntroClass Syllables','QuixBugs']]
    create(OUT/'cross_family_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL',
        subjects=[(s['family'],s['subject_id']) for s in selected], selection='FIRST_PASSING_MANIFEST_IDENTITY_PER_FAMILY',
        comparison='Exact raw scientific bundle and trace equality, excluding no scientific fields',timeout=900))
    reports=[]
    for index, subject in enumerate(selected):
        origin=Path(subject['evidence']); settings=read(origin/'unit_request.json')
        directory=OUT/'cross_family_controls'/str(index)
        settings.update(output=str(directory),unit_timeout=900,unit_id=digest(['V11_DISPOSABLE_EQUIVALENCE',settings['unit_id']]))
        result=perform(settings,timeout=900)
        old_bundle=read(origin/'conditions/raw_evidence_bundle.json')
        new_bundle=read(directory/'raw_evidence_bundle.json') if result['status']=='COMPLETED' else None
        # V9's earlier bundle predates the additional raw context metadata. Verify
        # that metadata independently; compare every shared scientific field.
        equivalence = new_bundle is not None and all(new_bundle[k]==v for k,v in old_bundle.items())
        old_trace=read(origin/'conditions/trace.json')
        trace_equal = result['status']=='COMPLETED' and read(directory/'trace.json')==old_trace
        if result['status']=='COMPLETED':
            from tools.expanded_v10.verification import audit_completed
            audit=audit_completed(directory)
        else: audit=None
        row=dict(subject_id=subject['subject_id'],family=subject['family'],status=result['status'],
                 raw_scientific_fields_equal=equivalence,trace_equal=trace_equal,
                 original_raw_sha256=sha(origin/'conditions/raw_evidence_bundle.json'),
                 new_raw_sha256=sha(directory/'raw_evidence_bundle.json') if new_bundle else None,
                 evidence_sha256=sha(Path(settings['evidence'])/'metadata.json') if (Path(settings['evidence'])/'metadata.json').exists() else None,
                 raw_audit=audit,output=str(directory))
        create(directory/'equivalence.json',row);reports.append(row)
        print(subject['family'],result['status'],'raw_equal',equivalence,'trace_equal',trace_equal,flush=True)
    create(OUT/'cross_family_equivalence_results.json',dict(subjects=reports,
        status='PASS' if all(r['status']=='COMPLETED' and r['raw_scientific_fields_equal'] and r['trace_equal'] for r in reports) else 'FAIL'))


if __name__=='__main__':main()
