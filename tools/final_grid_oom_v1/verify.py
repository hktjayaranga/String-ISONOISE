"""Read-only strict validation of amended qualification and its saved probe."""
import argparse
from tools.final_grid_v2.common import read,sha,require
from tools.final_grid_v2.resources import validate_qualification
from .probe import prove_oom

def verify(c,qualification):
    c=dict(c,host_qualification=qualification)
    validate_qualification(c,read(c['execution_controls']))
    q=read(qualification)
    require(q.get('qualifier_version')=='qualification-only-noswap-1.0.0','Wrong qualification version')
    rows=[r for r in q['tests'] if r['test']=='local_oom']
    require(len(rows)==1,'Duplicate/missing OOM probe')
    r=read(rows[0]['receipt_path']);proof=prove_oom(r)
    require(proof['passed'] and r.get('oom_proof')==proof,'OOM proof failed or changed')
    return proof

def main():
    p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--qualification',required=True)
    a=p.parse_args();print(verify(read(a.campaign),a.qualification))
if __name__=='__main__':main()
