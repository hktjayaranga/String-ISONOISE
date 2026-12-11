"""Bounded non-scientific tests of CURRENT primitives only; no new policy installed.
No final identity, benchmark source, fit, learner, controller or stage0 runner is invoked.
"""
import ast,hashlib,json,os,signal,sys,time,threading
from pathlib import Path
from tools.expanded_v11.supervision import run
from tools.expanded_v9.common import create,append
P=Path(__file__).resolve().parent;D=P/'synthetic-primitive-evidence';D.mkdir(exist_ok=False)
rows=[]
def check(name,code,timeout,status,rc=None):
    r=run([sys.executable,'-c',code],D/(name+'.log'),timeout)
    passed=r['status']==status and (rc is None or r['returncode']==rc)
    rows.append({'test':name,'passed':passed,'expected_status':status,'receipt':r,'scope':'SYNTHETIC_OS_PRIMITIVE_NOT_SCIENTIFIC_RESULT'})
check('normal_exit','raise SystemExit(0)',2,'COMPLETED',0)
check('exit_nonzero','raise SystemExit(7)',2,'PROCESS_FAILED',7)
check('deadline','import time;time.sleep(10)',.2,'TIMEOUT',-9)
check('crash_signal','import os,signal,resource;resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.kill(os.getpid(),signal.SIGSEGV)',2,'PROCESS_FAILED',-signal.SIGSEGV)
check('memory_limit','import resource,os;resource.setrlimit(resource.RLIMIT_AS,(64*1024**2,64*1024**2))\ntry: bytearray(128*1024**2)\nexcept MemoryError: os._exit(23)',2,'PROCESS_FAILED',23)
# SIGINT is sent only to this synthetic harness while its synthetic child is active.
timer=threading.Timer(.2,lambda:os.kill(os.getpid(),signal.SIGINT));timer.start()
try:check('controller_interrupt_primitive','import time;time.sleep(10)',3,'INTERRUPTED',-9)
finally:timer.cancel();timer.join()
original={'first':'preserved'};f=D/'exclusive.json';create(f,original)
try:create(f,{'second':'forbidden'});exclusive=False
except FileExistsError:exclusive=json.loads(f.read_text())==original
rows.append({'test':'exclusive_publication_no_overwrite','passed':exclusive,'scope':'SYNTHETIC_FILES_ONLY'})
j=D/'append.jsonl';append(j,{'sequence':1});prefix=j.read_bytes();append(j,{'sequence':2});rows.append({'test':'append_preserves_prefix','passed':j.read_bytes().startswith(prefix) and len(j.read_text().splitlines())==2,'scope':'SYNTHETIC_FILES_ONLY'})
# Exercise current exception classifier in isolation: it conflates causes by design.
src=Path('tools/expanded_v10/worker.py').read_text();tree=ast.parse(src);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='classify');ns={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'current-classifier-extract','exec'),ns)
classes={name:ns['classify'](exc) for name,exc in [('memory',MemoryError('synthetic')),('integrity',ValueError('Fingerprint mismatch fixture')),('crash',RuntimeError('synthetic'))]}
rows.append({'test':'current_classifier_conflation_confirmed','passed':set(classes.values())=={'PROCESS_FAILED'},'observed':classes,'scope':'EXISTING_FUNCTION_IN_MEMORY_ONLY','does_not_validate_safe_continuation':True})
result={'scope':'CURRENT_PRIMITIVES_ONLY_NOT_NEW_ARCHITECTURE_QUALIFICATION','scientific_executions':0,'fits':0,'benchmarks_executed':0,'new_policy_implemented':False,'passed':all(r['passed'] for r in rows),'tests':rows,'future_cross_family_and_new_controller_tests':'NOT_RUN_REQUIRES_APPROVED_IMPLEMENTATION'}
with (P/'EXISTING_PRIMITIVE_TEST_RECEIPT.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'passed':result['passed'],'test_count':len(rows),'scope':result['scope']}));raise SystemExit(0 if result['passed'] else 1)
