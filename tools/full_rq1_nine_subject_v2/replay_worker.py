"""Full pinned GE harness across C/Python families; no changed fuzzer/grammar semantics."""
from __future__ import annotations
import argparse
import functools
import json
import os
import random
import sys
import time
from pathlib import Path

from tools.full_rq1_campaign_v3.common import load, new_json, require, sha
from tools.full_rq1_campaign_v3.adapters import SourcePair, CampaignBackend
from tools.full_rq1_stage_c3_v1.audit import AuditedRecorder, EventLog, StrictExecutionOracle, UnlabelledExecution
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit,input_identity
from string_isonoise.models import Label
from string_isonoise.grammar2fix.complete_oracle import dump_parsers
from string_isonoise.grammar2fix.baseline_worker import instrument_source
from string_isonoise.grammar2fix.c_baseline_worker import instrument_c_source


def run(settings_path):
    import numpy as np
    settings = load(settings_path)
    from tools.full_rq1_campaign_v3.worker_gate import verify_worker_gate
    verify_worker_gate(settings,settings_path)
    from .admission import verify_replay_worker
    verify_replay_worker(settings)
    require(set(settings) == {'source', 'training_cases', 'working_copy', 'benchmark', 'source_attempt', 'output',
                             'call_resources', 'build', 'split', 'seed', 'f', 'rate', 'noise_seed', 'run_id',
                             'deadline', 'upstream_sha256', 'allowed_characters', 'manifest_sha256','authorization_context'},
            'Worker settings contain unexpected/missing data')
    subject = settings['source']; family = subject['benchmark_family']
    upstream_family = 'QuixBugs' if family == 'QuixBugs' else 'Codeflaws' if family == 'Codeflaws' else 'IntroClass'
    work, out = Path(settings['working_copy']), Path(settings['output'])
    for name, fingerprint in settings['upstream_sha256'].items():
        require(sha(work/name) == fingerprint, 'Pinned upstream implementation changed')
    split = FrozenSplit.from_worker_binding(settings['split'])
    cases = load(settings['training_cases'])['cases']
    require(tuple(split.guard(case[0], 'before_upstream_loader') for case in cases) == split.training_order,
            'Training-only suite identity/order changed before loader')
    pair = SourcePair(subject, Path(settings['source_attempt']), settings['call_resources'], settings['deadline'], settings['build'])
    source_bindings = {role: {'path': str(Path(settings['source_attempt']) / (role + ('.py' if family == 'QuixBugs' else '.c'))),
                              'sha256': subject[role + '_sha256']} for role in ('buggy', 'golden')}
    source_bindings['training_suite'] = {'path': settings['training_cases'], 'sha256': sha(settings['training_cases'])}
    backend = CampaignBackend(domain=subject['domain'], split=split, source_bindings=source_bindings,
                              evaluate_pair=pair, guards=subject.get('source_guards'))
    log = EventLog(out/'query_events.jsonl')
    recorder = AuditedRecorder(subject['subject_identifier'], settings['seed'], online_rate=settings['rate'],
                                noise_seed=settings['noise_seed'], allowed_characters=settings['allowed_characters'],
                                split=split, log=log)
    phase = lambda: recorder.stage if recorder.active else 'pre_scan' if recorder.f is None else 'post_learning'
    class ObservedOracle(StrictExecutionOracle):
        def run(self, role, value):
            key=input_identity(value)
            if key not in split.validation_ids:
                log.append({'event':'QUERY_INPUT','input':list(value),'input_sha256':key,'role':role,
                            'phase':phase(),'observed_monotonic':time.monotonic()})
            try:return super().run(role,value)
            except BaseException:
                path=out/'first_failed_query.json'
                if not path.exists():new_json(path,{'input':list(value),'input_sha256':key,'role':role,'phase':phase()})
                raise
    oracle = ObservedOracle(backend, split, log, phase)
    oldcwd = Path.cwd(); os.chdir(work)
    sys.path[:0] = [str(work), str(work/'DFA_Grammar'), str(work/'Drivers'), str(work/'Utils')]
    try:
        if family == 'QuixBugs':
            from Drivers.QuixbugsDriver import QuixbugsDriver as Driver
            driver_args = [subject['subject_identifier']]
            identifier = subject['subject_identifier']
            def run_test(self, algo, *args, correct=False):
                require(algo == identifier, 'Python subject route changed')
                return oracle.run('golden' if correct else 'buggy', tuple(args))[1]
            Driver.run_test = run_test
        elif family == 'Codeflaws':
            from Drivers.CodeflawsDriver import CodeflawsDriver as Driver
            identifier = subject['subject_identifier']
            def run_test(self, algo, text, correct=False):
                require(algo == identifier, 'Codeflaws route changed')
                return oracle.run('golden' if correct else 'buggy', (text,))[1]
            Driver.run_test = run_test
        else:
            from Drivers.IntroClassDriver import IntroClassDriver as Driver
            identifier = str(Path(settings['benchmark'])/subject['subject_identifier'].split('/')[0]/'buggy'/subject['subject_identifier'].split('/')[0])
            golden_id = str(Path(settings['benchmark'])/subject['subject_identifier'].split('/')[0]/'tests'/subject['subject_identifier'].split('/')[0])
            def run_test(self, program, text):
                require(program in {identifier, golden_id}, 'IntroClass source route changed')
                return oracle.run('golden' if program == golden_id else 'buggy', (text,))[1]
            Driver.run_test = run_test
        # Freeze suite before any pre-scan; expected outputs do not supply semantic labels.
        original_loader = Driver.get_test_cases
        def suite_loader(self, *args, **kwargs):
            require(not kwargs, 'Alternate suite path forbidden')
            split.guard_loaded_suite(cases)
            if family == 'QuixBugs':
                require(args == (subject['subject_identifier'],), 'Alternate Python suite route')
                suite_path = Path(settings['benchmark'])/'json_testcases'/(subject['subject_identifier']+'.json')
                disk_cases = [json.loads(line) for line in suite_path.read_text().splitlines() if line.strip()]
                require(disk_cases == cases, 'Prepared Python training suite changed')
                return split.guard_loaded_suite(original_loader(self, *args))
            return cases
        Driver.get_test_cases = suite_loader
        original_ask = Driver.ask_human
        truth_cache = {}
        private = '_' + Driver.__name__ + '__'
        def ask(driver, value, selected):
            raw = original_ask(driver, value, selected)
            key = tuple(value)
            truth = truth_cache.setdefault(key, Label.PASS if raw else Label.FAIL)
            if not recorder.active:
                return raw
            answer = recorder.record(key, truth, key in {tuple(e['input']) for e in recorder.events})
            passing, failing = getattr(driver, private+'human_labelled_passing'), getattr(driver, private+'human_labelled_failing')
            desired, other = (passing, failing) if answer is Label.PASS else (failing, passing)
            if list(value) in other: other.remove(list(value))
            if list(value) not in desired: desired.append(list(value))
            return answer is Label.PASS
        Driver.ask_human = ask
        from Utils.DeltaMinimize import DeltaMinimize
        from Utils.HSCFuzzer import HSCFuzzer
        from Utils.CharacterFuzz import CharacterFuzz
        original_minimize = DeltaMinimize.find_minimize_input
        def minimize(instance, failing):
            recorder.branch_count += 1
            recorder.branch_id = 'initial' if recorder.branch_count == 0 else f'secondary-{recorder.branch_count}'
            recorder.branch_fmin = None
            previous = recorder.stage; recorder.stage = 'delta_debugging'; start = len(recorder.provenance)
            try: result = original_minimize(instance, failing)
            finally: recorder.stage = previous
            recorder.minimized(result[0], start)
            return result
        DeltaMinimize.find_minimize_input = minimize
        def stage_wrapper(original, stage):
            @functools.wraps(original)
            def wrapped(*args, **kwargs):
                previous = recorder.stage; recorder.stage = stage
                try: return original(*args, **kwargs)
                finally: recorder.stage = previous
            return wrapped
        for cls, method, stage in ((HSCFuzzer,'prefix_fuzz','handling_special_cases'),
                                  (HSCFuzzer,'suffix_fuzz','handling_special_cases'),
                                  (CharacterFuzz,'get_character_class','character_class_finding')):
            setattr(cls,method,stage_wrapper(getattr(cls,method),stage))
        random.seed(settings['seed']); np.random.seed(settings['seed'])
        def choose_seed(test_cases, failing_indexes, *unused_driver):
            # Consume the same initial RNG draw as pinned upstream. Earlier fixed-f harnesses skipped this draw.
            selected = test_cases[np.random.choice(failing_indexes)]
            require(selected[0] == settings['f'], 'Frozen per-seed protected failure differs from original seed choice')
            return selected
        filename = {'QuixBugs':'QuixBugs_GE.py','Codeflaws':'Codeflaws_GE.py','IntroClass':'Introclass_GE.py'}[upstream_family]
        source_path = work/filename; original = source_path.read_text()
        patched = instrument_source(original) if family == 'QuixBugs' else instrument_c_source(original,upstream_family)
        source_path.write_text(patched)
        if upstream_family == 'IntroClass':
            sys.argv = [str(source_path),'-s',str(Path(identifier).parent),'-g',str(Path(golden_id).parent),'-i',str(settings['seed'])]
        else:
            sys.argv = [str(source_path),'-s',subject['subject_identifier'],'-p',settings['benchmark'],'-i',str(settings['seed'])]
        namespace = {'__name__':'__main__','__file__':str(source_path),'sison_choose_seed':choose_seed,'sison_recorder':recorder}
        exec(compile(patched,str(source_path),'exec'),namespace)
        require(recorder.codec is not None, 'Complete learning did not start')
        recorder.export(out,benchmark=settings['benchmark'],benchmark_identity={'source_sha256':source_bindings},
                        run_id=settings['run_id'],settings={k:settings[k] for k in ('seed','rate','noise_seed','run_id')})
        from tools.full_rq1_oracle_replay_v2.model import finish_export
        finish_export(namespace,cases,recorder.codec,out)
        new_json(out/'instrumentation.json',{'original_sha256':settings['upstream_sha256'][filename], 'patched_sha256':sha(source_path),'initial_seed_draw':'PINNED_NUMPY_CHOICE_CONSUMED'})
        new_json(out/'worker_terminal.json',{'status':'COMPLETE_UPSTREAM_GE','source_pairs':pair.index,'queries':log.count})
    except BaseException as exc:
        import traceback
        outcome = exc.record.get('outcome') if isinstance(exc,UnlabelledExecution) else None
        new_json(out/'worker_terminal.json',{'status':'INCOMPLETE','error_type':type(exc).__name__,'reason':str(exc),
                                           'source_outcome':outcome,'stage':phase(),'traceback':traceback.format_exc(),
                                           'native_key':exc.args[0] if isinstance(exc,KeyError) and len(exc.args)==1 and type(exc.args[0]) is str else None,
                                           'failure_frames':[{'filename':f.filename,'lineno':f.lineno,'name':f.name} for f in traceback.extract_tb(exc.__traceback__)],
                                           'failed_working_source_sha256':sha(source_path) if 'source_path' in locals() and source_path.is_file() else None,
                                           'backend_error_type':exc.record.get('error_type') if isinstance(exc,UnlabelledExecution) else None})
        raise
    finally:
        log.close(); os.chdir(oldcwd)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('settings',type=Path)
    run(parser.parse_args().settings)

if __name__=='__main__': main()
