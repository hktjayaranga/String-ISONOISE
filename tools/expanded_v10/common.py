from tools.expanded_v9.common import ROOT,V7,COHORT,SPLIT,read,sha,digest,create,append,env,worker_limits,environment_snapshot
OUT=ROOT/'assessments/final-compatibility-blocker-resolution-v10-20261104'
V9=ROOT/'assessments/pre-execution-compatibility-v9-20261104'


def cases():return [r for r in read(V9/'compatibility_matrix_200_FINAL.json')['subjects'] if r['status']=='FAIL']
