"""Reviewed attempted-query overapproximation; no fabricated definedness certificate."""
from tools.full_rq1_campaign_v3.common import load,bound,digest,require,sha
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .scope import inputs,original,B


def construct():
    """Static metadata only: no validation proposals or source/learner calls."""
    b=inputs();e=load(bound(b['evidence']));_,roster=original();out={}
    route=load(bound(e['prior_route_evidence']))
    for row in route['rows']:
        sid=row['canonical_identity'];s=roster[sid];train=load(bound(s['training']))
        require(row['no_generated_underscore'] and set(row['source_sha256'])=={'buggy','golden'},'Unreviewed marker basis')
        out[sid]={'canonical_identity':sid,'source_sha256':row['source_sha256'],'native_files':route['native_files'],
                  'routes':row['routes'],'arity':row['arity'],'alphabet':row['generated_alphabet'],
                  'serialized_maximum':row['conservative_serialized_query_bound'],
                  'short_component_bound':row['two_input_at_least_one_component_bound'],
                  'finite_original_queries':[r[0] for r in train['cases']],
                  'training':s['training'],'truth':row['training_truth'],
                  'separator':'UNDERSCORE' if row['arity']==1 else 'BOTH_LENGTHS_117_255' if sid.endswith('/lcs_length') else 'SPACE',
                  'all_queries_source_defined':False,'claim':'ATTEMPTED_QUERY_SUPPORT_AND_IDENTITY_SEPARATION_ONLY'}
    return {'schema':'nine-attempted-support-v3','subjects':out,'basis':b['evidence'],
            'proof':{'path':str(B/'SEPARATION_PROOF.md'),'sha256':sha(B/'SEPARATION_PROOF.md')},
            'proof_obligations':['all_direct_and_human_query_routes','original_suite_exceptions','no_generated_underscore',
                                 'no_new_space_for_LCS','correlated_short_component_induction_including_delimiter_loss']}


def verify(certificate,review=None):
    require(certificate==construct(),'Attempted-support proof/source/route bindings changed')
    if review is not None:
        require(review.get('status')=='APPROVED_ATTEMPTED_QUERY_SEPARATORS_ONLY' and review.get('researcher_name') and
                review.get('review_date') and review.get('certificate_sha256')==digest(certificate) and
                review.get('confirmation')==confirmation(digest(certificate)) and review.get('execution_authorized') is False,
                'Independent exact separator review pending')
    return certificate


def confirmation(h):
    return f'I accept only the original-nine attempted-query support and prospective identity-separation certificates bound to canonical SHA-256 {h}, including the correlated lcs_length proof; this does not assert all native queries are defined or authorize source execution, data acceptance or learning.'


def contains(value,c):
    if not isinstance(value,(list,tuple)) or len(value)!=c['arity'] or not all(type(v) is str for v in value):return False
    if list(value) in c['finite_original_queries']:return True
    if not all(set(v)<=set(c['alphabet']) for v in value):return False
    if any('_' in v for v in value):return False
    if sum(map(len,value))+len(value)-1>c['serialized_maximum']:return False
    return len(value)==1 or min(map(len,value))<=c['short_component_bound']


def separate(value,c):
    if contains(value,c):return False
    if c['separator']=='UNDERSCORE':return len(value)==1 and '_' in value[0]
    if c['separator']=='SPACE':return len(value)==2 and ' ' in value[0]
    return len(value)==2 and all(117<=len(v)<=255 for v in value)


def exclusion_ids(s):
    train=load(bound(s['training']));data=load(bound(s['validation']))
    # All original/pre-scan/protected identities are in the complete original suite.
    return sorted({input_identity(r[0]) for r in train['cases']}|
                  {r['input_sha256'] for r in data['validation']})
