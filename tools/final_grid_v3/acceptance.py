"""Create a saved-evidence acceptance receipt for the V3 verifier amendment."""
import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.final_grid_v2.common import read, sha, require
from tools.final_grid_v2.evidence_store import create


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--prior-campaign', required=True); p.add_argument('--implementation', required=True); p.add_argument('--integration', required=True)
    p.add_argument('--junit', required=True); p.add_argument('--guard', required=True); p.add_argument('--output', required=True)
    a = p.parse_args(); c = read(a.prior_campaign); out = Path(a.output)
    require(not out.exists(), 'Acceptance receipt already exists')
    for row in read(c['historical_fingerprints'])['files']:
        require(sha(row['path']) == row['sha256'], 'Historical scientific evidence changed')
    integration = read(a.integration)
    require(integration['status'] == 'PASS' and len(integration['successful']) == 4, 'Real-format integration incomplete')
    require(all(row['returncode'] != 0 for row in integration['corruptions'].values()), 'Corruption unexpectedly passed')
    suites = ET.parse(a.junit).findall('.//testsuite')
    counts = {key: sum(int(s.get(key, 0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    require(counts['tests'] >= 4 and not counts['failures'] and not counts['errors'], 'Targeted unit tests incomplete')
    guard = read(a.guard)
    require(guard['attempts'] == [] and guard['executed_learner_fits'] == 0 and guard['final_campaign_calls'] == 0, 'Scientific execution during tests')
    implementation_sha256 = sha(a.implementation)
    implementation = read(a.implementation)
    require(isinstance(implementation, list) and implementation, 'Implementation inventory missing')
    for row in implementation:
        require(sha(row['path']) == row['sha256'], 'Implementation changed after V3 tests')
    source = [str(p.resolve()) for p in Path('tools/final_grid_v3').glob('*') if p.suffix in {'.py','.sh'}]
    for path in source: require(Path(path).is_file(), 'V3 source missing')
    result = dict(status='PASS', scope='V3_VERIFIER_AMENDMENT_SAVED_EVIDENCE_ACCEPTANCE',
                  source_files=[dict(path=x, sha256=sha(x)) for x in sorted(source)],
                  implementation_sha256=implementation_sha256,
                  integration_sha256=sha(a.integration), junit_sha256=sha(a.junit), guard_sha256=sha(a.guard),
                  test_counts=counts, historical_scientific_files=len(read(c['historical_fingerprints'])['files']),
                  final_units_executed=0, learner_fits=0)
    create(out, result); print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
