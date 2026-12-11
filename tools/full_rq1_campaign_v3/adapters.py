"""Strict configurable source execution; transport/output rules never repair queries."""
from __future__ import annotations
import json
import re
from pathlib import Path
from .common import require, new_json, sha
from tools.full_rq1_validation_v4.execution import evaluate_python
from .c_adapter import evaluate as evaluate_c
from tools.full_rq1_stage_c3_v1.backend import StrictPairBackend
from .domain import valid_input
from .common import digest
from tools.full_rq1_stage_c3_v1.contract import input_identity


class SourcePair:
    def __init__(self, subject, attempt, resources, deadline, build=None):
        self.subject, self.attempt, self.resources = subject, Path(attempt), resources
        self.deadline, self.build, self.index = deadline, build, 0
        (self.attempt / 'calls').mkdir(exist_ok=False)

    def __call__(self, value):
        index = self.index; self.index += 1
        if self.subject['benchmark_family'] == 'QuixBugs':
            raw = evaluate_python(self.subject, value, self.attempt, index, self.resources, self.deadline)
        else:
            raw = evaluate_c(self.subject, value, self.attempt, index, self.build, self.resources, self.deadline)
        values = {}
        if raw['outcome'] in {'DEFINED_PASS', 'DEFINED_FAIL'}:
            if self.subject['benchmark_family'] == 'QuixBugs':
                expected = self.subject['python_return_type']
                for role in ('buggy', 'golden'):
                    rec = raw['records'][role]
                    require(sha(rec['result_path']) == rec['result_sha256'], 'Raw typed source result changed')
                    item = json.loads(Path(rec['result_path']).read_text())
                    if item.get('type') != expected or type(item.get('value')).__name__ != expected:
                        raw['outcome'] = 'INCONCLUSIVE'; raw['reason'] = 'Subject-specific output type mismatch'; break
                    values[role] = {'type': item['type'], 'value': item['value']}
            else:
                for role in ('buggy', 'golden'):
                    rec = raw['records'][role + '_normal']
                    values[role] = Path(rec['stdout_path']).read_text().replace('\r\n', '\n').replace('\r', '\n')
        count = len(raw['records'])
        evidence = dict(raw, canonical_identity=self.subject['canonical_identity'], input=list(value),
                        input_sha256=__import__('tools.full_rq1_stage_c3_v1.contract', fromlist=['input_identity']).input_identity(value),
                        values=values if raw['outcome'] in {'DEFINED_PASS', 'DEFINED_FAIL'} else None,
                        physical_execution_count=count)
        path = self.attempt / 'calls' / f'{index:03d}' / 'pair_result.json'
        new_json(path, evidence)
        return dict(evidence, evidence_sha256=sha(path))


class CampaignBackend(StrictPairBackend):
    def __init__(self, *, guards=None, **kwargs):
        super().__init__(**kwargs)
        self.guards = guards or {}

    def execute(self, role, value):
        require(role in {'buggy','golden'},'Unknown role')
        self.split.guard(value, 'campaign_source_guard')
        self.role_requests += 1
        if not valid_input(value, self.domain, self.guards):
            return {'outcome': 'INVALID_INPUT', 'reason': 'Exact source domain/conversion/serialization rejected query',
                    'physical_execution_count': 0}
        key=input_identity(value);cached=key in self.cache
        if not cached:
            result=self.evaluate_pair(value)
            require(result.get('outcome') in {'DEFINED_PASS','DEFINED_FAIL','INVALID_INPUT','UNDEFINED_EXECUTION','CRASH','TIMEOUT','INCONCLUSIVE'},'Invalid pair status')
            require(type(result.get('evidence_sha256')) is str and re.fullmatch('[0-9a-f]{64}',result['evidence_sha256']) and
                    type(result.get('physical_execution_count')) is int and result['physical_execution_count']>=0,'Missing pair provenance')
            if result['outcome'] in {'DEFINED_PASS','DEFINED_FAIL'}:
                require(result['physical_execution_count']>0 and set(result['values'])=={'buggy','golden'} and
                        ((result['values']['buggy']==result['values']['golden'])==(result['outcome']=='DEFINED_PASS')),'Pair output/label mismatch')
            self.cache[key]=result;self.pair_evaluations+=1
        result=self.cache[key]
        base={'evidence_sha256':result['evidence_sha256'],'physical_execution_count':0 if cached else result['physical_execution_count'],'pair_cache_hit':cached}
        if result['outcome'] not in {'DEFINED_PASS','DEFINED_FAIL'}:return dict(base,outcome=result['outcome'],reason=result.get('reason'))
        return dict(base,outcome='RETURNED',value=result['values'][role])


def compile_sources(subject, attempt, resources, deadline):
    """Same four mandatory V4 builds, with a durable record even when compilation fails."""
    import time
    from tools.full_rq1_validation_v4.execution import run_process, _process_state
    config=subject['c_execution'];compiler=Path(config['compiler_path'])
    require(sha(compiler)==config['compiler_sha256'], 'Compiler changed')
    require('-fsanitize=address,undefined' in config['diagnostic_flags'] and
            '-fno-sanitize-recover=all' in config['diagnostic_flags'], 'C diagnostics cannot be removed')
    build=Path(attempt)/'build';build.mkdir(exist_ok=False);binaries={};records=[]
    for role in ('buggy','golden'):
        for mode in ('normal','diagnostic'):
            target=build/(role+'-'+mode);remaining=deadline-time.monotonic()
            if remaining<=0:return {'status':'FAILED_TIMEOUT','binaries':binaries,'compilations':records}
            argv=[str(compiler),*config[mode+'_flags'],str(Path(attempt)/(role+'.c')),'-o',str(target)]
            rec=run_process(argv,build,build/(role+'-'+mode+'-compile'),resources,
                            min(resources['compiler_wall_seconds'],remaining),
                            resources['compiler_cpu_soft_seconds'],resources['compiler_cpu_hard_seconds'])
            records.append(rec);new_json(build/(role+'-'+mode+'-record.json'),rec)
            if _process_state(rec) is not None or not target.is_file():
                return {'status':'FAILED_COMPILATION','binaries':binaries,'compilations':records}
            binaries[role+'_'+mode]={'path':str(target),'sha256':sha(target)}
    return {'status':'BUILT','binaries':binaries,'compilations':records}
