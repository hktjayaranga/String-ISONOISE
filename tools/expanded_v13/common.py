from tools.expanded_v9.common import ROOT,read,sha,digest,create,append,env,configuration,family_type
from pathlib import Path
import json
import sys

OUT=ROOT/'assessments/production-evidence-generator-v13-20261105'
LOCAL_REVIEW=ROOT/'assessments/simplified-local-approval-v15-20261105'
V12=ROOT/'assessments/v11-independent-package-audit-v12-20261105'
CANONICAL=V12/'researcher_approval_record_CONSOLIDATED_PENDING.json'
CANONICAL_SHA='b42f8cdb920ed5fc0b366c517d291347b27e017ccc07ac6e624dc5c331694124'
COHORT=Path(read(CANONICAL)['bindings']['cohort']['path'])
SPLIT=Path(read(CANONICAL)['bindings']['split']['path'])
CANDIDATE='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED'
DISPOSABLE='DISPOSABLE_GENERATOR_ENGINEERING_TEST'


def strict_read(path):
    from tools.expanded_v12.common import strict_json
    return strict_json(Path(path).read_text())


def rows(path):return [__import__('tools.expanded_v12.common',fromlist=['strict_json']).strict_json(s) for s in Path(path).read_text().splitlines()]


def safe_disposable(path):
    p=Path(path).resolve()
    if not any(p.is_relative_to(base) for base in (OUT/'disposable',LOCAL_REVIEW/'disposable',Path('/tmp'))):
        raise ValueError('Disposable generator output must be in a designated disposable namespace or /tmp')
    return p


def safe_audit(path):
    p=Path(path).resolve()
    if p.is_relative_to(OUT/'independent_candidate_audits'):return p
    return safe_disposable(p)


def key(s):return s['benchmark_family'],s['subject_identifier']


def inventory():
    subjects=read(COHORT)['subjects'];split={key(s):s for s in read(SPLIT)['subjects']}
    if len(subjects)!=196 or len(split)!=196 or len({key(s) for s in subjects})!=196 or {key(s) for s in subjects}!=set(split):
        raise ValueError('Exact 196-subject population required')
    return subjects,split


def files(root):return {str(p.relative_to(root)):sha(p) for p in sorted(Path(root).rglob('*')) if p.is_file()}
