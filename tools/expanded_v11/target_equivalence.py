"""Exact feature/tree/prediction checks on the three actual failing evidence sets.

Only frozen detection learners are fitted; no program relabelling or conditions
are run. Variants follow the existing mutation/temporary-label construction.
"""
import hashlib
from .common import *


def fingerprint(model,T,probes):
    X=model.matrix(sorted(T))
    h=hashlib.sha256()
    for part in [X.data,X.indices,X.indptr]:h.update(part.tobytes())
    tree=model.classifier.tree_
    return dict(vocabulary=digest(model.vectorizer.vocabulary_),matrix=h.hexdigest(),
        shape=list(X.shape),dtype=str(X.dtype),
        tree={name:hashlib.sha256(getattr(tree,name).tobytes()).hexdigest() for name in
              ['feature','threshold','children_left','children_right','value','n_node_samples']},
        predictions=[x.value for x in model.predict_many(probes)])


def main():
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.detection_oracle import build_detection_oracle
    from string_isonoise.core.mutation import mutate_string
    from string_isonoise.core.trusted_set import general_inputs
    from string_isonoise.models import Label
    from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
    from string_isonoise.io import evidence_digest
    from string_isonoise.randomness import derive_seed,rng_for
    from .count_cache import replay_document_counts
    reports=[]
    for root in ['02_instrumentation_control','03_error_capture_control','04_error_capture_control']:
        settings=read(V10/'diagnostic_recheck'/root/'request.json');e=load_evidence(Path(settings['evidence']))
        seed=settings['seed'];rate=settings['rate'];sid=settings['subject']['subject_identifier']
        m=plan_noise(e.T,e.context,subject=sid,run_id=e.metadata['run_id'],rate=rate,
                     seed=derive_seed(seed,'noise',evidence_digest(e.T),rate))
        T=apply_manifest(e.T,e.context,m);OD=build_detection_oracle(T,e.context)
        rng=rng_for(seed,'sison');cases=[]
        for target in list(general_inputs(T,e.context))[:3]:
            reduced={x:y for x,y in T.items() if x!=target}
            for _ in range(30):
                neighbor=mutate_string(target,reduced,e.context,rng)
                temporary=dict(reduced);temporary[neighbor]=OD(neighbor)
                probes=[target,neighbor]+[tuple(r['input']) for r in settings['validation']]
                model=build_detection_oracle(temporary,e.context)
                cases.append((temporary,probes,fingerprint(model,temporary,probes)))
        comparisons=[]
        with replay_document_counts() as stats:
            for temporary,probes,expected in cases:
                actual=fingerprint(build_detection_oracle(temporary,e.context),temporary,probes)
                comparisons.append(dict(expected_sha256=digest(expected),actual_sha256=digest(actual),equal=actual==expected))
        result=dict(subject_id=sid,variants=len(cases),all_exactly_equal=all(r['equal'] for r in comparisons),
                    comparisons=comparisons,cache=dict(stats),frozen_N=30,frozen_D=22,
                    scope='DISPOSABLE_FEATURE_EQUIVALENCE_NOT_SCIENTIFIC_RESULTS')
        reports.append(result)
    create(OUT/'three_target_feature_tree_prediction_equivalence.json',dict(subjects=reports,
        status='PASS' if all(r['all_exactly_equal'] for r in reports) else 'FAIL'))


if __name__=='__main__':main()
