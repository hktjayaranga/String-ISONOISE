"""Pure fingerprint validation. An exception name alone never establishes a match."""
import ast
import json
import string
from pathlib import Path
from tools.full_rq1_campaign_v3.common import require, sha

SUBJECT = 'QuixBugs/longest_common_subsequence'
NATIVE_SHA = 'c9d1b39d4c59ca7d3875e47dcb89ae4fe7d1629161ae3ec3fd86d13b218c079e'
GE_SHA = 'eb729f6742fafb6451dc81be0d7a0a859aa25fd45753087b3745f5f7c1a54b76'
ALPHABET = string.ascii_uppercase + string.digits + string.ascii_lowercase + string.punctuation.replace('_', '')
CATEGORY = 'NATIVE_CHARACTERFUZZ_ZERO_ITERATION'
SCHEMA = 'native-charfuzz-zero-iteration-capture-v1'
STATE = {'fmin': '_', 'completed_iterations': 0, 'n_ptcase': 0,
         'n_ftcase': 0, 'char_list': {}, 'prev_assignment': [[]],
         'max_limit': 1.0, 'fuzz_iter': 20, 'f_iter': None, 'i': 0,
         'multiple_inputs': True, 'char_alphabet': ALPHABET}


def source_proof(native):
    """Parse the pinned text; never import or execute the learner."""
    require(sha(native) == NATIVE_SHA, 'Native CharacterFuzz hash changed')
    nodes = list(ast.walk(ast.parse(Path(native).read_text())))
    require(any(isinstance(n, ast.BinOp) and n.lineno == 158 and
                isinstance(n.op, ast.Div) and isinstance(n.left, ast.Name) and
                n.left.id == 'n_ptcase' and isinstance(n.right, ast.Name) and
                n.right.id == 'completed_iterations' for n in nodes),
            'Pinned native division expression missing')


def validate_core(capture, expected):
    """Necessary fingerprint checks; runtime must additionally prove raw evidence."""
    require(set(capture) == {'schema', 'job_id', 'subject', 'bindings', 'frames',
                             'state', 'caller_fmin', 'reported_stage', 'derived_stage'},
            'Missing or unknown fingerprint fields')
    require(capture['schema'] == SCHEMA and capture['subject'] == SUBJECT and
            capture['job_id'] in expected['allowed_job_ids'] and
            capture['job_id'] == expected['job_id'], 'Consumed or out-of-scope identity')
    require(capture['bindings'] == expected['bindings'], 'Sidecar binding mismatch')
    require(capture['reported_stage'] == 'grammar_extension' and
            capture['derived_stage'] == 'character_class_finding', 'Stage mismatch')
    # bool is an int subclass: reject it for native integer locals explicitly.
    require(capture['state'] == STATE and
            all(type(capture['state'][k]) is int for k in
                ('completed_iterations', 'n_ptcase', 'n_ftcase', 'fuzz_iter', 'i')) and
            type(capture['state']['max_limit']) is float and
            capture['state']['multiple_inputs'] is True and capture['caller_fmin'] == '_',
            'Missing or contradictory zero-iteration native state')
    require(capture['frames'] == expected['frames'], 'Native/wrapper frame route mismatch')
    frames = capture['frames']
    require([(x['name'], x['lineno']) for x in frames] ==
            [('run', 160), ('<module>', 233), ('wrapped', 138), ('get_character_class', 158)],
            'Unproven native caller route')
    return {'failure_category': CATEGORY, 'native_error_type': 'ZeroDivisionError',
            'metrics': None, 'source_outcome': None, 'status': 'FAILED_LEARNING'}


def process_and_terminal(terminal, process, stderr):
    require(terminal.get('status') == 'INCOMPLETE' and
            terminal.get('error_type') == 'ZeroDivisionError' and
            terminal.get('reason') == 'division by zero' and
            terminal.get('source_outcome') is None and terminal.get('backend_error_type') is None,
            'Not the approved native arithmetic failure')
    require(process.get('returncode') == 1 and not process.get('timed_out') and
            not process.get('output_cap_hit') and process.get('resource_stop') is None,
            'Signal, resource stop or unexpected worker exit')
    trace = terminal.get('traceback', '')
    require(trace.startswith('Traceback (most recent call last):') and
            trace.count('Traceback (most recent call last):') == 1 and
            trace.rstrip().endswith('ZeroDivisionError: division by zero') and
            stderr.startswith('Traceback (most recent call last):') and
            stderr.count('Traceback (most recent call last):') == 1 and
            stderr.rstrip().endswith('ZeroDivisionError: division by zero') and
            'During handling of the above exception' not in stderr and
            'direct cause' not in stderr and 'FINGERPRINT_CAPTURE_FAILED' not in stderr,
            'Unexamined exception chain or traceback')
    for frame in terminal.get('failure_frames', []):
        marker = 'File "' + frame['filename'] + '", line ' + str(frame['lineno'])
        require(marker in trace and marker in stderr, 'Raw traceback/frame mismatch')


def capture_exception(exc, settings, bindings):
    """Read only fixed native frame fields; do not serialize arbitrary frame objects."""
    if type(exc) is not ZeroDivisionError or str(exc) != 'division by zero':
        return None
    frames, native, caller = [], None, None
    tb = exc.__traceback__
    while tb:
        f = tb.tb_frame
        frames.append({'filename': f.f_code.co_filename, 'lineno': tb.tb_lineno,
                       'name': f.f_code.co_name})
        if f.f_code.co_filename == str(Path(settings['working_copy']) / 'Utils/CharacterFuzz.py'):
            native = f.f_locals
        if f.f_code.co_filename == str(Path(settings['working_copy']) / 'QuixBugs_GE.py'):
            caller = f.f_locals
        tb = tb.tb_next
    if native is None or caller is None:
        return None
    start = next((i for i, f in enumerate(frames) if f['name'] == 'run' and
                  f['filename'].endswith('/full_rq1_seven_subject_v1/replay_worker.py')), None)
    require(start is not None, 'Base worker frame absent')
    keys = ('fmin', 'completed_iterations', 'n_ptcase', 'n_ftcase',
            'prev_assignment', 'max_limit', 'fuzz_iter', 'f_iter', 'i')
    state = {k: native[k] for k in keys}
    state['char_list'] = dict(native['char_list'])
    obj = native['self']
    state['multiple_inputs'] = getattr(obj, '_CharacterFuzz__multiple_inputs')
    state['char_alphabet'] = getattr(obj, '_CharacterFuzz__random_char_class')
    return {'schema': SCHEMA, 'job_id': settings['run_id'], 'subject': SUBJECT,
            'bindings': bindings, 'frames': frames[start:], 'state': state,
            'caller_fmin': caller['fmin'],
            'reported_stage': json.loads(Path(bindings['worker_terminal']['path']).read_text())['stage'],
            'derived_stage': 'character_class_finding'}
