"""Real process termination checks; synthetic programs, never benchmark edits."""
import json
import signal
import subprocess
import time
from pathlib import Path

import pytest

from string_isonoise.oracle.c_trusted_oracle import bounded_run
from string_isonoise.stage4.campaign import load_config


def test_campaign_protocol():
    cfg = load_config('config/stage4_campaign.yaml')
    assert {k: cfg[k] for k in ('learning_timeout', 'oracle_timeout', 'c_kill_grace_seconds',
                               'compile_timeout', 'execution_timeout', 'verification_timeout',
                               'seed', 'execution_repeats', 'repeat_learning')} == dict(
        learning_timeout=600, oracle_timeout=2, c_kill_grace_seconds=2, compile_timeout=120,
        execution_timeout=180, verification_timeout=180, seed=17, execution_repeats=2, repeat_learning=True)


@pytest.mark.parametrize('ignore_term', [False, True])
def test_original_c_term_deadline_and_kill_grace(tmp_path, ignore_term):
    marker = tmp_path / 'term'
    source = tmp_path / 'wait.c'
    binary = tmp_path / 'wait'
    source.write_text('''#include <signal.h>
#include <unistd.h>
#include <fcntl.h>
void term(int sig){int fd=open(MARKER,O_WRONLY|O_CREAT,0600);write(fd,"T",1);close(fd);EXIT}
int main(void){signal(SIGTERM,term);for(;;)pause();}
'''.replace('MARKER', json.dumps(str(marker))).replace('EXIT', '' if ignore_term else '_exit(0);'))
    subprocess.run(['gcc', str(source), '-o', str(binary)], check=True)
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        bounded_run([str(binary)], timeout=2, program=True, kill_grace_seconds=2)
    elapsed = time.monotonic() - start
    assert caught.value.timeout == 2
    assert marker.read_text() == 'T'  # SIGTERM arrived even if program ignores it.
    term_elapsed = marker.stat().st_mtime - (time.time() - elapsed)
    assert 1.8 <= term_elapsed < 3.0
    assert (3.8 <= elapsed < 5.5) if ignore_term else (1.8 <= elapsed < 3.5)


def test_default_non_stage4_grace_unchanged(tmp_path):
    source = tmp_path / 'ignore.c'
    binary = tmp_path / 'ignore'
    source.write_text('#include <signal.h>\nint main(void){signal(SIGTERM,SIG_IGN);for(;;){}}')
    subprocess.run(['gcc', str(source), '-o', str(binary)], check=True)
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        bounded_run([str(binary)], timeout=0.2, program=True)
    assert time.monotonic() - start < 1.5
