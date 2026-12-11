import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'assessments/pre-execution-compatibility-v9-20261104'
V7=ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
SPLIT=ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/validated_training_heldout_split_plan_200.json'
COHORT=V7/'exact_cohort_manifest_PROPOSED.json'
SYNTHETIC='SYNTHETIC_TEST_DATA — NOT SCIENTIFIC RESULTS'


def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def create(p,x):
    """Atomic durable publication, exclusive even with concurrent writers."""
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.partial-',dir=p.parent)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.link(tmp,p)
        directory=os.open(p.parent,os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:os.unlink(tmp)


def append(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('a') as f:
        f.write(json.dumps(x,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())


def env():
    return dict(os.environ,PYTHONPATH=str(ROOT/'src')+os.pathsep+str(ROOT),PYTHONDONTWRITEBYTECODE='1',
        PYTHONHASHSEED='17',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',MPLBACKEND='Agg')


def run(command,log,timeout):
    started=time.monotonic();child=None
    with Path(log).open('xb') as f:
        try:
            launch_env=env();launch_env['STRING_ISONOISE_V9_PARENT_PID']=str(os.getpid())
            child=subprocess.Popen(command,stdout=f,stderr=f,start_new_session=True,env=launch_env,cwd=ROOT)
            child.wait(timeout=timeout)
            status='COMPLETED' if child.returncode==0 else 'PROCESS_FAILED'
        except subprocess.TimeoutExpired:status='TIMEOUT'
        except KeyboardInterrupt:
            status='INTERRUPTED'
        except OSError as exc:
            status='PROCESS_FAILED';f.write(str(exc).encode())
        finally:
            if child:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                child.wait()
    return dict(status=status,returncode=child.returncode if child else None,runtime_seconds=time.monotonic()-started,
        timeout_seconds=timeout,argv=command,log=str(log))


def worker_limits(cpu_seconds=180):
    import resource
    if os.environ.get('STRING_ISONOISE_V9_PARENT_PID'):
        from string_isonoise.oracle.trusted_oracle import _guard_parent
        _guard_parent(int(os.environ['STRING_ISONOISE_V9_PARENT_PID']))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(1536*1024**2,1536*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(cpu_seconds,cpu_seconds+1))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,64*1024**2))
    resource.setrlimit(resource.RLIMIT_NPROC,(4096,4096))


def family_type(subject):return 'Codeflaws' if subject['benchmark_family']=='Codeflaws' else 'IntroClass'


def configuration(s):return digest([s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']])


def environment_snapshot():
    import platform
    import importlib.metadata
    import shutil
    return dict(python=sys.version,executable=sys.executable,platform=platform.platform(),
        packages={p:importlib.metadata.version(p) for p in ['numpy','scipy','scikit-learn','PyYAML']},
        gcc_path=shutil.which('gcc'),gcc_sha256=sha(Path(shutil.which('gcc')).resolve()),
        gnu_timeout_sha256=sha('/usr/bin/gnutimeout'),threads=dict(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))


def oracle(subject,receipt,build,deadline,*,timeout=None):
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    if subject['benchmark_family']=='QuixBugs':
        from tools.expanded_v7.bounded_quix import StrictQuixOracle
        limit=2 if subject['subject_identifier']=='levenshtein' else timeout
        return StrictQuixOracle(receipt['mirror_root'],subject['subject_identifier'],timeout_seconds=limit,
            unit_deadline=deadline)
    from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle,resolve_c_subject
    spec=resolve_c_subject(family_type(subject),receipt['mirror_root'],subject['subject_identifier'],build_root=build,kill_grace_seconds=2)
    return CProgramTrustedOracle(spec,timeout_seconds=min(2,deadline.remaining()))
