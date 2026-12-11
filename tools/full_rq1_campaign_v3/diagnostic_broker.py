"""Controller-side C diagnostic dispatch without raising the learner's hard RLIMIT_AS.

The worker can request only its bound diagnostic binary and its own exact stdin.
No arbitrary argv, path, resource, source role or validation label is accepted.
"""
import time
import os
from pathlib import Path
from .common import *
from .domain import c_payload
from tools.full_rq1_stage_c3_v1.contract import input_identity


def publish(path,value):
    path=Path(path);temp=path.with_name('.'+path.name+'.pending')
    new_json(temp,value)
    try:os.link(temp,path)  # Atomic publication, refusing an existing destination.
    finally:temp.unlink()


def submit(resources,index,role,binary,stdin):
    require(role in {'buggy','golden'} and type(index) is int and index>=0,'Invalid diagnostic request')
    root=Path(resources['diagnostic_broker_root']);key=f'{index:03d}-{role}'
    value={'schema':'rq1-private-diagnostic-rpc-v2','case_index':index,'role':role,
           'stdin_sha256':sha(stdin),'binary_sha256':binary['sha256']}
    path=root/'requests'/(key+'.json');publish(path,value);return key,sha(path)


def receive(resources,key,request_sha,deadline):
    response=Path(resources['diagnostic_broker_root'])/'responses'/(key+'.json')
    while not response.exists():
        require(time.monotonic()<deadline,'Private diagnostic response deadline exhausted')
        time.sleep(.01)
    value=load(response);require(value['request_sha256']==request_sha,'Diagnostic response binding changed')
    return value['record']


def request(resources,index,role,binary,stdin,deadline):
    key,fingerprint=submit(resources,index,role,binary,stdin)
    return receive(resources,key,fingerprint,deadline)


class ControllerBroker:
    def __init__(self,run_dir,subject,build,resources,forbidden,deadline):
        self.run=Path(run_dir);self.source=self.run/'source';self.s=subject;self.build=build
        self.r=resources;self.forbidden=frozenset(forbidden);self.deadline=deadline;self.handled=set()
        self.root=self.run/'diagnostic_broker'
        require(str(self.root)==resources['diagnostic_broker_root'],'Diagnostic RPC namespace changed')
        self.root.mkdir(exist_ok=False);(self.root/'requests').mkdir();(self.root/'responses').mkdir()

    def poll(self,remaining):
        from tools.full_rq1_validation_v4.execution import run_process
        pending=sorted((self.root/'requests').iterdir())
        for path in pending:
            if path.name.startswith('.') and path.name.endswith('.pending'):continue
            require(path.is_file() and not path.is_symlink() and path.suffix=='.json','Invalid diagnostic request file')
            if path.name in self.handled:continue
            r=load(path);index=r.get('case_index');role=r.get('role')
            require(set(r)=={'schema','case_index','role','stdin_sha256','binary_sha256'} and
                    r['schema']=='rq1-private-diagnostic-rpc-v2' and type(index) is int and index>=0 and role in {'buggy','golden'} and
                    path.name==f'{index:03d}-{role}.json','Malformed diagnostic RPC')
            case=self.source/'calls'/f'{index:03d}';stdin=case/'stdin.bin';binary=self.build['binaries'][role+'_diagnostic']
            require(case.resolve()==case and stdin.resolve()==stdin and stdin.is_file() and sha(stdin)==r['stdin_sha256'] and
                    Path(binary['path'])==self.source/'build'/(role+'-diagnostic') and sha(binary['path'])==binary['sha256']==r['binary_sha256'], 'Diagnostic source/binary binding mismatch')
            data=stdin.read_bytes();require(data.endswith(b'\n'),'Diagnostic input missing serialization terminator')
            value=[data[:-1].decode('utf-8')]
            require(input_identity(value) not in self.forbidden and c_payload(value,self.s['domain'],self.s.get('source_guards',{}))==data,
                    'Diagnostic held-out/source-domain isolation failed')
            # The parent controller retains its original hard limit; only this contained
            # diagnostic child receives the separately approved virtual-space allowance.
            effective=dict(self.r,address_space_bytes=self.r['diagnostic_address_space_bytes'])
            wall=min(self.r['per_call_wall_seconds'],remaining,self.deadline-time.monotonic())
            require(wall>0,'Diagnostic request beyond learning deadline')
            rec=run_process([binary['path']],case,case/(role+'-diagnostic'),effective,wall,
                            self.r['call_cpu_soft_seconds'],self.r['call_cpu_hard_seconds'],stdin_path=stdin)
            rec['effective_address_space_bytes']=effective['address_space_bytes']
            publish(self.root/'responses'/path.name,{'request_sha256':sha(path),'record':rec})
            self.handled.add(path.name)
            break  # Recheck worker wall/disk limits between requests.

    def complete(self):
        require({p.name for p in (self.root/'requests').iterdir()}==self.handled=={p.name for p in (self.root/'responses').iterdir()},'Incomplete private diagnostic RPC')


def verify(source_dir,resources,pairs):
    root=Path(resources['diagnostic_broker_root']);require(root==Path(source_dir).parent/'diagnostic_broker','Raw diagnostic RPC path differs')
    expected=set()
    for index,pair in enumerate(pairs):
        for role in ('buggy','golden'):
            key=f'{index:03d}-{role}.json';expected.add(key);request=load(root/'requests'/key);response=load(root/'responses'/key)
            rec=pair['records'][role+'_diagnostic']
            require(request=={'schema':'rq1-private-diagnostic-rpc-v2','case_index':index,'role':role,
                             'stdin_sha256':pair['stdin_sha256'],'binary_sha256':sha(rec['argv'][0])} and
                    response=={'request_sha256':sha(root/'requests'/key),'record':rec},'Raw diagnostic broker evidence differs')
    require({p.name for p in (root/'requests').iterdir()}==expected=={p.name for p in (root/'responses').iterdir()},'Extra/missing diagnostic RPC evidence')
