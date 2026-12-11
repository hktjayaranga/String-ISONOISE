"""Final-selection engineering 1.0.1 authorization dispatch. Frozen learners and sources are imported unchanged."""
import contextlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from tools.expanded_v13.common import sha,digest,read,create
from tools.expanded_v13.resources import POLICY

VERSION='final-selection-engineering-1.0.1'

def read_domain(x,reads):
    """Model only bytes consumed by the recorded C string conversion.

    Previous generic guard checked every whitespace token for a single %s read.
    A single %s consumes the first C-locale token. gets consumes the first line.
    This is a boundary check, not a complete proof of internal C memory safety.
    """
    if not isinstance(x,(tuple,list)) or len(x)!=1 or type(x[0]) is not str or '\0' in x[0]:return False
    raw=x[0].encode('utf-8')
    for r in reads:
        if r['function']=='scanf':
            words=re.split(rb'[ \t\n\r\v\f]+',raw.lstrip(b' \t\n\r\v\f'))
            token=words[0]
            if not token:return False
        elif r['function']=='gets':token=raw.split(b'\n',1)[0]
        else:raise ValueError('Unsupported read rule')
        if len(token)>=r['capacity_bytes']:return False
    return True

@contextlib.contextmanager
def guarded(subject,domain=None,*,split_discovery=False):
    from tools.expanded_v13 import runtime
    original=runtime.RawExecutions
    class Guarded(original):
        def __init__(self,*args,**kwargs):
            if split_discovery:kwargs['heldout']=()
            super().__init__(*args,**kwargs)
        def execute(self,role,x):
            if domain is not None:
                if 'reads' in domain:okay=read_domain(x,domain['reads'])
                else:
                    from tools.expanded_v18.common import source_domain
                    okay=source_domain(x,domain)
                if not okay:
                    self.failed=True
                    row=dict(role=role,input=list(x),status='INVALID_INPUT',label=None,program_executed=False,reason='RECORDED_SOURCE_READ_DOMAIN_REJECTION')
                    self.sink(row);raise runtime.UnlabelledExecution(row)
            return super().execute(role,x)
    runtime.RawExecutions=Guarded
    try:yield
    finally:runtime.RawExecutions=original

def build(subject,receipt,directory,compiler='gcc'):
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,build_c_subject,bounded_run
    directory=Path(directory)
    if subject['benchmark_family']=='QuixBugs':return dict(status='PYTHON_NO_COMPILATION',diagnostics={})
    family='Codeflaws' if subject['benchmark_family']=='Codeflaws' else 'IntroClass'
    spec=resolve_c_subject(family,Path(receipt['mirror_root']),subject['subject_identifier'],build_root=directory/'normal',require_binaries=False)
    normal=build_c_subject(spec,compiler=compiler,timeout_seconds=30)
    diag=directory/'ubsan_DIAGNOSTIC_ONLY';diag.mkdir(parents=True,exist_ok=False);ds={}
    for role,source in [('buggy',spec.buggy_source),('golden',spec.golden_source)]:
        binary=diag/role
        flags=['-Wall','-fno-stack-protector'] if family=='IntroClass' else ['-fno-optimize-sibling-calls','-fno-strict-aliasing','-fno-asm','-std=c99']
        argv=[compiler,*flags,'-fsanitize=undefined,bounds','-fno-sanitize-recover=all',str(source),'-o',str(binary)]
        if family=='Codeflaws':argv+=['-lm','-s','-O2']
        p=bounded_run(argv,timeout=30,cwd=diag)
        rec=dict(argv=argv,returncode=p.returncode,stdout_hex=p.stdout.hex(),stderr_hex=p.stderr.hex(),binary=str(binary),source_sha256=sha(source))
        create(diag/(role+'_compile.json'),rec)
        if p.returncode:raise ValueError('Diagnostic build failed')
        rec['binary_sha256']=sha(binary);ds[role]=rec
    return dict(status='BUILT',build_root=str(directory/'normal'),normal=normal,diagnostics=ds,compiler_configuration=compiler)

def worker(request_path,stage):
    r=read(request_path);folder=Path(r['output'])
    # Production requires the versioned authorization contract; diagnostics remain disposable.
    if r.get('scope')=='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED':
        from production_v2 import authorize,validate_request
        authorize(r['authorization']);validate_request(r)
    elif r.get('scope')!='DISPOSABLE_NONFINAL' or not folder.is_relative_to(OUT/'disposable'):raise ValueError('Disposable scope required')
    from tools.expanded_v13.resources import limits
    limits(r.get('stage_seconds',120),r['resources'])
    target=Path(r.get('audit_output',folder))
    if 'audit_output' in r and not target.resolve().is_relative_to(OUT/'independent_production_audits'):raise ValueError('Unbound external audit destination')
    try:
        if stage=='auth_preflight':
            result=dict(status='AUTHORIZED_REQUEST_ONLY_NO_SOURCE_EXECUTION')
        elif stage=='prepare_disposable':
            if 'audit_output' not in r:raise ValueError('Disposable prepare requires an independent audit destination')
            from tools.expanded_v13.mirror import prepare
            receipt=prepare(r['subject'],r['split'],target/'sources')
            create(target/'source_receipt.json',receipt)
            result=dict(status='PREPARED_DISPOSABLE_NO_SEMANTIC_EXECUTION')
        elif stage=='prepare':
            from tools.expanded_v7 import packaging
            from tools.expanded_v13.mirror import prepare
            receipt=prepare(r['subject'],r['split'],folder/'sources')
            create(folder/'source_receipt.json',receipt)
            create(folder/'validation.json',[dict(input=list(packaging.source_input(x)),label=x['label'].capitalize()) for x in r['split']['validation']]);result=dict(status='PREPARED')
        elif stage=='build':
            result=build(r['subject'],read(folder/'source_receipt.json'),folder/'build',r.get('compiler','gcc'));create(folder/'build_receipt.json',result)
        elif stage in ('learn','discover'):
            from tools.expanded_v13.worker import learn
            if stage=='discover' and r.get('scope')!='DISPOSABLE_NONFINAL':raise ValueError('Discovery never production')
            with guarded(r['subject'],r.get('domain'),split_discovery=stage=='discover'):
                try:result=learn(r)
                except Exception as exc:
                    if stage!='discover' or str(exc)!='Generated mutation/learning evidence overlaps validation':raise
                    result=dict(status='DISCOVERY_COMPLETED_NOT_VALID_EVIDENCE',reason=str(exc),validation_labels_used_for_model_selection=False)
        elif stage in ('audit','external_audit'):
            result=audit(folder,r,target)
        else:raise ValueError('Unknown stage')
        create(target/(stage+'_result.json'),dict(status='PASS',result=result))
    except BaseException as e:
        import traceback
        (target/(stage+'_traceback.txt')).write_text(traceback.format_exc())
        create(target/(stage+'_result.json'),dict(status='UNLABELLED_FAILURE',reason=str(e),label=None,execution=getattr(e,'record',None)))
        raise

def audit(folder,r,destination=None):
    from tools.expanded_v13.runtime import RawExecutions
    from tools.expanded_v7.packaging import validate_generated_evidence,source_input
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from tools.expanded_v13.noise_contract import verify_noise
    destination=folder if destination is None else Path(destination)
    receipt=read(folder/'source_receipt.json');validate_generated_evidence(folder/'evidence',receipt);e=load_evidence(folder/'evidence')
    vals={x:v.value for x,v in e.T.items()}
    for c in r['split']['training']+r['split']['validation']:
        x=source_input(c);label=c['label'].capitalize()
        if x in vals and vals[x]!=label:raise ValueError('Contradictory input labels')
        vals[x]=label
    def sink(row):
        with (destination/'audit_raw.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
    with guarded(r['subject'],r.get('domain')):
        from tools.expanded_v13 import runtime
        backend=runtime.RawExecutions(r['subject'],receipt,read(folder/'build_receipt.json'),r['resources'],sink)
        for x,label in sorted(vals.items()):
            pairs=[(backend.execute('buggy',x),backend.execute('golden',x)) for _ in range(2)]
            if pairs[0]!=pairs[1] or ('Pass' if pairs[0][0]==pairs[0][1] else 'Fail')!=label:raise ValueError('Unstable or contradictory raw label')
            if x in e.T:
                with (destination/'clean_reference_evidence.jsonl').open('a') as f:
                    f.write(json.dumps(dict(input=list(x),status='MATCH',recorded_label=e.T[x].value,observed_label=label,independent_executions=[dict(buggy=b,golden=g) for b,g in pairs]),sort_keys=True)+'\n')
    noise=verify_noise(e,subject=r['subject']['subject_identifier']);create(destination/'noise_90.json',noise)
    return dict(input_identities=len(vals),evidence_count=len(e.T),noise_assignments=90,label_repeats=2,scope=r['scope'])

if __name__=='__main__':worker(sys.argv[1],sys.argv[2])
