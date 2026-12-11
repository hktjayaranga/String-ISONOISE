"""Distinguish a pinned native bookkeeping failure from wrapper/integrity bugs.

No exception is promoted to a label or VERIFIED result. Unknown provenance keeps
the inherited global fail-closed classification. Only the exact native two-input
delimiter deletion is recognized, independently of a worker's claimed category.
"""
import ast
from pathlib import Path
from tools.full_rq1_campaign_v3.common import sha, require


def native_delimiter_failure(failure, settings, upstream_root):
    if (failure.get('error_type') != 'KeyError' or failure.get('native_key') != '_' or
        failure.get('source_outcome') is not None or failure.get('backend_error_type') is not None or
        settings['source']['benchmark_family'] != 'QuixBugs' or
        len(settings['source']['domain']['components']) != 2): return False
    frames = failure.get('failure_frames', [])
    if not frames: return False
    last = frames[-1]; original = Path(upstream_root) / 'QuixBugs_GE.py'
    working = Path(settings['working_copy']) / 'QuixBugs_GE.py'
    if last.get('filename') != str(working) or last.get('name') != '<module>': return False
    require(sha(original) == settings['upstream_sha256']['QuixBugs_GE.py'], 'Native error proof source changed')
    from string_isonoise.grammar2fix.baseline_worker import instrument_source
    patched = instrument_source(original.read_text())
    require(working.read_text() == patched and failure.get('failed_working_source_sha256') == sha(working),
            'Native failure traceback does not bind the executed instrumented source')
    for node in ast.walk(ast.parse(patched)):
        if isinstance(node, ast.Delete) and node.lineno == last.get('lineno') and len(node.targets) == 1:
            target = node.targets[0]
            if (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and
                target.value.id in {'fmin_freq_list', 'sec_fmin_freq_list'} and
                isinstance(target.slice, ast.Constant) and target.slice.value == '_'): return True
    return False
