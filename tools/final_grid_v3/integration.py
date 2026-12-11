"""Disposable end-to-end verification exercise over saved production-format data."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tools.final_grid_v2.common import read, sha
from tools.final_grid_v3.scratch import materialize, mutate_json, refresh_saved_hashes


def invoke(folder, receipt):
    return subprocess.run([sys.executable, '-m', 'tools.final_grid_v3.verification', 'success',
                           str(folder), str(receipt), '--scratch'], cwd=Path.cwd(),
                          env={**os.environ, 'PYTHONPATH': 'src:.'}, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('output')
    a = ap.parse_args(); out = Path(a.output).resolve()
    if not out.is_relative_to(Path('/tmp')):
        raise SystemExit('integration output must be /tmp')
    out.mkdir(parents=True, exist_ok=False)
    root = Path('results/expanded-fixed-v9/v11/final-selection-95-v1-20261106').resolve()
    chosen = {}
    for result in root.glob('*/result.json'):
        row = read(result); chosen.setdefault(row['family'], result.parent)
    successful = []
    for index, (family, source) in enumerate(sorted(chosen.items())):
        folder = materialize(source, out/f'{index}-{family.replace(" ", "_")}')
        receipt = out/f'{index}-{family.replace(" ", "_")}.receipt.json'
        outcome = invoke(folder, receipt)
        successful.append(dict(family=family, source=str(source), scratch=str(folder),
                               returncode=outcome.returncode, receipt=str(receipt),
                               receipt_sha256=sha(receipt) if receipt.exists() else None))
    base = out/'0-Codeflaws'
    corruptions = {}
    def run_corruption(name, mutation, *, refresh=True):
        destination = out/f'corrupt-{name}'
        materialize(base, destination)
        mutation(destination)
        if refresh:
            refresh_saved_hashes(destination)
        receipt = out/f'corrupt-{name}.receipt.json'
        result = invoke(destination, receipt)
        corruptions[name] = dict(returncode=result.returncode, receipt_exists=receipt.exists(),
                                 stderr=result.stderr[-1000:])
    run_corruption('training-label', lambda d: mutate_json(read(d/'result.json')['raw_evidence']['path'], lambda r: r['clean_training'][0].update(label='Fail' if r['clean_training'][0]['label']=='Pass' else 'Pass')))
    run_corruption('training-input', lambda d: mutate_json(read(d/'result.json')['raw_evidence']['path'], lambda r: r['clean_training'][0].update(input=['__corrupt__'])))
    run_corruption('training-order', lambda d: mutate_json(read(d/'result.json')['raw_evidence']['path'], lambda r: r.__setitem__('clean_training', list(reversed(r['clean_training'])))))
    run_corruption('validation-label', lambda d: mutate_json(read(d/'result.json')['raw_evidence']['path'], lambda r: r['validation'][0].update(label='Fail' if r['validation'][0]['label']=='Pass' else 'Pass')))
    run_corruption('parameter', lambda d: mutate_json(d/'result.json', lambda r: r.__setitem__('N', 31)))
    run_corruption('artifact-fingerprint', lambda d: mutate_json(d/'completion.json', lambda r: r['artifacts'][0].update(sha256='0'*64)), refresh=False)
    result = dict(status='PASS' if all(r['returncode']==0 for r in successful) and all(r['returncode']!=0 for r in corruptions.values()) else 'FAIL',
                  scope='DISPOSABLE_REAL_FORMAT_VERIFIER_SUBPROCESS_INTEGRATION', successful=successful,
                  corruptions=corruptions, final_units_executed=0, learner_fits=0)
    (out/'integration.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, sort_keys=True)); raise SystemExit(0 if result['status']=='PASS' else 1)


if __name__ == '__main__':
    main()
