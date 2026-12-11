"""Explicit learning/validation domains; no query repair or invented semantic label."""
import re
from .common import *

POLICY='PINNED_NATIVE_QUERIES_STRICT_DEFINED_REFERENCE_AGREEMENT_V2'


def subject_approval(subject,key):
    top=load(bound(subject[key]));row=top.get('subjects',{}).get(subject['canonical_identity'],top)
    if row is not top:
        require(top.get('researcher_name') and top.get('review_date') and top.get('confirmation') and
                top.get('status')=='APPROVED_RQ1_SOURCE_CONTRACTS','Collective source decision not approved')
        row=dict(row,researcher_name=top['researcher_name'],review_date=top['review_date'],confirmation=top['confirmation'])
    return row


def verify_domain_decision(subject,approval):
    policy=load(bound(subject['query_policy_approval']))
    require(policy.get('status')=='APPROVED_NATIVE_QUERY_POLICY' and policy.get('policy')==POLICY and
            policy.get('researcher_name') and policy.get('review_date') and policy.get('confirmation') and
            policy.get('upstream_semantics_unchanged') is True and
            policy.get('unlabelled_invalid_execution') is True,'Native-query policy not personally approved')
    require(approval.get('native_query_policy')==POLICY and
            approval.get('domain')==subject['domain'] and
            approval.get('validation_domain')==subject.get('validation_domain',subject['domain']) and
            approval.get('defined_reference_agreement_acknowledged') is True,
            'Learning-domain / validation-domain / estimand decision missing')
    return True


def valid_input(value,domain,guards):
    rules=domain.get('components',[])
    if not isinstance(value,(tuple,list)) or len(value)!=len(rules) or not rules:return False
    if domain.get('transport') not in {'PYTHON_TYPED_JSON','GNU_ECHO_ONE_ARGUMENT','GNU_ECHO_LITERAL_EQUIVALENT'}:return False
    for part,rule in zip(value,rules):
        if type(rule) is not dict or set(rule)!={'min_length','max_length','alphabet','first_alphabet'}:return False
        if type(rule['min_length']) is not int or type(rule['max_length']) is not int or not 0<=rule['min_length']<=rule['max_length']:return False
        if type(rule['alphabet']) is not str or type(rule['first_alphabet']) is not str or not rule['alphabet'] or not set(rule['first_alphabet'])<=set(rule['alphabet']):return False
        if type(part) is not str or not rule['min_length']<=len(part)<=rule['max_length']:return False
        if any(ord(c)>=128 or c not in rule['alphabet'] for c in part):return False
        if part and part[0] not in rule['first_alphabet']:return False
        if len(rules)>1 and '_' in part:return False
        if domain['transport'].startswith('GNU_ECHO'):
            if any(c in '\n\r\0' for c in part):return False
            # Preserve the old conservative collection contract on historical datasets.
            if domain['transport']=='GNU_ECHO_ONE_ARGUMENT' and '-' in part:return False
            # A single GNU echo option-only operand is not equivalent to literal text+LF.
            if domain['transport']=='GNU_ECHO_LITERAL_EQUIVALENT' and re.fullmatch('-[eEn]+',part):return False
    if guards.get('scanf_s_requires_token'):
        tokens=value[0].split()
        if not tokens or len(tokens[0].encode())+1>guards['scanf_s_buffer_bytes']:return False
    return True


def c_payload(value,domain,guards):
    require(len(value)==1 and valid_input(value,domain,guards),'Invalid C input/transport; no semantic label')
    return (value[0]+'\n').encode('utf-8')


def native_seed_support(value):
    """Replay the pinned minimizer's first-query decoding without calling the learner.
    This is a compatibility check, never a semantic PASS/FAIL test or seed substitution.
    """
    if not isinstance(value,(tuple,list)) or not value or not all(type(x) is str for x in value):
        return {'compatible':False,'reason':'INVALID_INPUT_REPRESENTATION'}
    raw='_'.join(value) if len(value)>1 else value[0]
    decoded=raw.split('_')
    if len(value)>1 and len(decoded)==1:decoded.append('')
    return {'compatible':bool(raw) and decoded==list(value),
            'reason':'EMPTY_PROTECTED_SERIALIZATION' if not raw else 'PINNED_MINIMIZER_UNDERSCORE_ARITY_CONFLICT' if decoded!=list(value) else None,
            'native_first_query':decoded,'protected_input':list(value)}
