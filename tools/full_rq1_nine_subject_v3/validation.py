"""Approved class-blind proposal procedure. Generation requires explicit phase entry."""
import hashlib
from tools.full_rq1_campaign_v3.common import digest,require
from tools.full_rq1_campaign_v3.domain import valid_input
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .certificates import separate

class Draw:
    def __init__(self,sid):self.prefix='RQ1-NINE-FAILURE-AWARE-v1|'+sid+'|';self.counter=0;self.data=b''
    def integer(self,n):
        require(type(n) is int and 1<=n<=256,'Uniform one-byte draw outside approved range')
        while True:
            if not self.data:
                self.data=hashlib.sha256((self.prefix+str(self.counter)).encode('utf-8')).digest();self.counter+=1
            b,self.data=self.data[0],self.data[1:]
            if b<(256//n)*n:return b%n


def proposals(s):
    """Never called by inspect/static-check/sealing. Only authorized session or synthetic fixture."""
    sid=s['canonical_identity'];d=Draw(sid);rules=s['validation_domain']['components']
    def component(r):
        n=r['min_length']+d.integer(r['max_length']-r['min_length']+1)
        return ''.join((r['first_alphabet'] if k==0 else r['alphabet'])[d.integer(len(r['first_alphabet'] if k==0 else r['alphabet']))] for k in range(n))
    for index in range(500):
        if sid.endswith('/lcs_length'):
            value=[]
            for _ in range(2):
                n=117+d.integer(139);value.append(''.join('abc'[d.integer(3)] for _ in range(n)))
        else:
            value=[component(r) for r in rules]
            if len(value)==1:value[0]='_'+value[0][1:]
            else:value[0]=' '+value[0]
        yield {'proposal_index':index,'input':value}


def freeze(proposed,s,c,forbidden):
    require(type(proposed) is list and len(proposed)==500,'Exactly500 proposals required')
    rows=[];seen=set();chosen=[]
    for index,r in enumerate(proposed):
        require(set(r)=={'proposal_index','input'} and r['proposal_index']==index,'Outcome-bearing/reordered proposal')
        key=input_identity(r['input'])
        why=('DUPLICATE' if key in seen else 'FORBIDDEN' if key in forbidden else
             'INVALID_DOMAIN' if not valid_input(r['input'],s['domain'],s['source_guards']) else
             'NOT_SEPARATE' if not separate(r['input'],c) else 'PLAN_CAP' if len(chosen)==64 else 'PLANNED')
        seen.add(key);rows.append({'proposal_index':index,'input_sha256':key,'decision':why})
        if why=='PLANNED':chosen.append(dict(r,input_sha256=key))
    return {'schema':'nine-prospective-plan-v3','subject':s['canonical_identity'],'proposals_sha256':digest(proposed),
            'certificate_sha256':digest(c),'exclusions_sha256':digest(sorted(forbidden)),
            'decisions':rows,'planned':chosen,'labels_used_for_selection':False}


def admit(plan,observations):
    require(len(observations)<=len(plan['planned'])<=64,'Extra observations/refill')
    p=f=0;undefined=[]
    for expected,actual in zip(plan['planned'],observations,strict=False):
        require(actual['input_sha256']==expected['input_sha256'] and actual['input']==expected['input'],'Observation identity/order changed')
        o=actual['outcome']
        if o=='DEFINED_PASS':p+=1
        elif o=='DEFINED_FAIL':f+=1
        else:undefined.append(actual['input_sha256'])
    all_defined=len(plan['planned'])==len(observations)==p+f==64
    return {'status':'VERIFIED_VALIDATION' if all_defined and p>=5 and f>=5 and p+f>=20 else 'FAILED_VALIDATION_ADEQUACY',
            'defined':p+f,'PASS':p,'FAIL':f,'undefined':undefined,'unattempted':len(plan['planned'])-len(observations),
            'all_selected_defined':all_defined,'accepted':False}
