from tools.expanded_v9.common import *

V11=ROOT/'assessments/final-five-blocker-resolution-v11-20261104'
OUT=ROOT/'assessments/v11-independent-package-audit-v12-20261105'


def strict_json(text):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate JSON key: '+key)
            result[key]=value
        return result
    def constant(value):raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(text,object_pairs_hook=pairs,parse_constant=constant)
