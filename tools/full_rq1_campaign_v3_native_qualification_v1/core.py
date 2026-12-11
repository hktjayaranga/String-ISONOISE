"""Strict bound-file IO; reuse the historical V3 canonical encoding unchanged."""
from pathlib import Path
import re
from tools.full_rq1_campaign_v3.common import (
    CampaignFatal, bound, digest, encoded, inventory, load, new_json, require, sha,
)
from tools.full_rq1_stage_c3_v1.contract import input_identity

FAMILIES = ('Codeflaws', 'IntroClass Syllables', 'IntroClass Checksum', 'QuixBugs')
SEEDS = list(range(101, 3031, 101))
ARMS = ['CLEAN', 'NOISY_05', 'NOISY_10', 'NOISY_20']


def exact_keys(value, keys, reason):
    require(type(value) is dict and set(value) == set(keys), reason)


def check_hash(value):
    require(type(value) is str and re.fullmatch('[a-f0-9]{64}', value) is not None,
            'Invalid SHA-256')
    return value


def unlinked(path):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'Absolute normalized path required')
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'Linked path forbidden')
    return path


def checked_ref(ref):
    exact_keys(ref, ('path', 'sha256'), 'Malformed file binding')
    check_hash(ref['sha256'])
    path = unlinked(ref['path'])
    return bound({'path': str(path), 'sha256': ref['sha256']})


def read_ref(ref):
    return load(checked_ref(ref))


def require_personal_review(review, status, binding):
    require(type(review) is dict and review.get('status') == status and
            review.get('binding_sha256') == binding and
            type(review.get('researcher_name')) is str and bool(review['researcher_name'].strip()) and
            type(review.get('review_date')) is str and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}', review['review_date']) is not None and
            type(review.get('confirmation')) is str and bool(review['confirmation'].strip()),
            'Exact personal evidence review pending or changed')
