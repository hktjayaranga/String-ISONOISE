import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assessments/scientific-scope-closure-v8-20261104'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('command', nargs=argparse.REMAINDER)
    args = p.parse_args()
    path = OUT / 'command_logs' / (args.name + '.log')
    path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    env['PYTHONPATH'] = str(ROOT/'src') + os.pathsep + str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    started = time.monotonic()
    with path.open('x') as stream:
        result = subprocess.run(args.command, env=env, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    record = dict(argv=args.command, exit_status=result.returncode, elapsed_seconds=time.monotonic()-started,
                  cwd=str(ROOT), log=str(path))
    with (OUT/'commands_executed.jsonl').open('a') as stream:
        stream.write(json.dumps(record)+'\n')
    print(json.dumps(record))
    print(path.read_text()[-6500:])
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
