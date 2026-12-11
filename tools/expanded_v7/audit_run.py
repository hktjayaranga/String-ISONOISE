"""Record actual verification command, exit status and complete output in V7 only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assessments/expanded-experiment-preparation-v7-20261104'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('command', nargs=argparse.REMAINDER)
    args = p.parse_args()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    log = OUT / 'command_logs' / (args.name + '.log')
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log.open('x') as stream:
        result = subprocess.run(args.command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
    record = {'name': args.name, 'argv': args.command, 'cwd': str(ROOT), 'exit_status': result.returncode,
              'elapsed_seconds': time.monotonic() - started, 'log': str(log)}
    with (OUT / 'commands_executed.jsonl').open('a') as stream:
        stream.write(json.dumps(record) + '\n')
    print(json.dumps(record))
    print(log.read_text()[-7000:])
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
