"""Read-only saved-evidence arithmetic; writes only this analysis directory.

No learner, subject execution, tests, data generation or outcome reclassification.
Run with the repository interpreter from the repository root.
"""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean, stdev

from tools.full_rq1_campaign_v3.common import inventory
from tools.full_rq1_campaign_v3.ledger import replay
from tools.full_rq1_campaign_v3.metrics import classes
from tools.full_rq1_nine_subject_v1.analysis import analyse
from tools.full_rq1_seven_subject_v1.analysis import completion
from tools.full_rq1_stage_c3_v1.verification import verify_event_log, verify_noise

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
MF = ROOT / 'assessments/full-rq1-seven-subject-implementation-v1-20261120/LEARNING_MANIFEST_PENDING.json'
CHECKPOINT = '4366f9e7c43b988edcfcab02e92dfcd7a553f6111807935d91ef1b42f0cba4f4'
OLD_CHECKPOINT = '0a50c9cd7923c050801761dc547033093f4bc8b116a2eb783c6c419c0bdadfb8'
ARMS = ['CLEAN', 'NOISY_05', 'NOISY_10', 'NOISY_20']


def load(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(name, data):
    with (OUT / name).open('x') as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def csvfile(name, rows):
    with (OUT / 'tables' / name).open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def describe(v):
    v = [x for x in v if x is not None]
    return {'n': len(v), 'mean': mean(v) if v else None,
            'sd': stdev(v) if len(v) > 1 else None,
            'min': min(v) if v else None, 'max': max(v) if v else None}


def main():
    (OUT / 'tables').mkdir(exist_ok=True)
    m = load(MF)
    root = Path(m['output_root'])
    journal = root / 'outcomes.jsonl'
    assert sha(journal) == CHECKPOINT
    ledger = replay(journal)
    prefix = hashlib.sha256()
    old_found = False
    for line in journal.read_bytes().splitlines(keepends=True):
        prefix.update(line)
        old_found |= prefix.hexdigest() == OLD_CHECKPOINT
    assert old_found
    manifest_sha = sha(MF)
    inputs = {str(MF): manifest_sha, str(journal): CHECKPOINT}
    subjects = {s['canonical_identity']: s for s in m['subjects']}
    counts, data, aliases = {}, {}, {}
    for s in m['subjects']:
        sid = s['canonical_identity']
        assert sha(s['validation']['path']) == s['validation']['sha256']
        rows = load(s['validation']['path'])['validation']
        assert len(rows) == 64 and len({r['input_sha256'] for r in rows}) == 64
        data[sid] = {r['input_sha256']: r['label'] for r in rows}
        counts[sid] = {k: sum(r['label'] == k for r in rows) for k in ['PASS', 'FAIL']}
        inputs[s['validation']['path']] = s['validation']['sha256']
        for role in ['buggy', 'golden']:
            assert sha(s[role + '_program_path']) == s[role + '_sha256']
            inputs[s[role + '_program_path']] = s[role + '_sha256']
        if sid.startswith('Codeflaws/'):
            aliases[sid] = 'Codeflaws ' + sid.split('/')[1].split('-bug-')[0]
        elif 'Syllables' in sid:
            aliases[sid] = 'Syllables 818f8cf4/007'
        elif 'Checksum' in sid:
            aliases[sid] = 'Checksum ' + sid.split('/')[-2][:8] + '/' + sid.split('/')[-1]
        else:
            aliases[sid] = 'QuixBugs LCS'
    terms, run_rows, diagnostics = {}, [], []
    starts = {r['job_id']: r for r in ledger if r['event'] == 'START'}
    ends = {r['job_id']: r for r in ledger if r['event'] == 'TERMINAL'}
    assert starts.keys() == ends.keys()
    for index, j in enumerate(m['plan']['learning']):
        jid, sid = j['job_id'], j['subject']
        run = root / 'runs' / jid
        t = load(run / 'terminal.json')
        assert starts[jid]['job'] == t['job'] == j
        assert ends[jid]['status'] == t['status'] and t['manifest_sha256'] == manifest_sha
        assert sha(run / 'terminal.json') == ends[jid]['terminal_sha256']
        assert sha(run / 'file_inventory.json') == ends[jid]['inventory_sha256']
        inputs[str(run / 'terminal.json')] = ends[jid]['terminal_sha256']
        inputs[str(run / 'file_inventory.json')] = ends[jid]['inventory_sha256']
        terms[jid] = t
        row = dict(subject=sid, alias=aliases[sid], family=j['family'], seed=j['seed'],
                   arm=j['arm'], assigned_noise=j['rate'], noise_seed=j['noise_seed'],
                   job_id=jid, status=t['status'], failure_category=t.get('failure_category'),
                   accuracy=None, fail_precision=None, fail_recall=None, fail_f1=None,
                   fail_precision_defined=False, fail_f1_defined=False,
                   tp=None, fp=None, fn=None, tn=None, dataset_sha256=subjects[sid]['validation']['sha256'],
                   elapsed_seconds=t.get('elapsed_seconds'))
        if t['status'] == 'VERIFIED':
            assert t['dataset_sha256'] == subjects[sid]['validation']['sha256']
            predictions = load(run / 'held_out_evaluation/predictions.json')
            assert len(predictions) == len(data[sid])
            assert [p['input_sha256'] for p in predictions] == list(data[sid])
            confusion = {a: {b: 0 for b in ['PASS', 'FAIL']} for a in ['PASS', 'FAIL']}
            for p in predictions:
                confusion[data[sid][p['input_sha256']]][p['predicted_label']] += 1
            cm = classes(confusion)['FAIL']
            measured = {'accuracy': sum(confusion[k][k] for k in confusion) / 64,
                        'n': 64, 'confusion': confusion, 'fail_precision': cm['precision'],
                        'fail_recall': cm['recall'], 'fail_f1': cm['f1']}
            assert measured == t['metrics'] == load(run / 'held_out_evaluation/metrics.json')
            row.update({k: measured[k] for k in ['accuracy', 'fail_precision', 'fail_recall', 'fail_f1']})
            row.update(tp=cm['tp'], fp=cm['fp'], fn=cm['fn'], tn=confusion['PASS']['PASS'],
                       fail_precision_defined=cm['precision'] is not None, fail_f1_defined=cm['f1'] is not None)
        else:
            assert t.get('metrics') is None
        settings = load(run / 'worker_settings.json')
        log_path = run / 'worker_output/query_events.jsonl'
        log = verify_event_log(log_path, set(data[sid]))['rows']
        assert not any(r['event'] == 'BLOCKED_VALIDATION_COLLISION' for r in log)
        noise = verify_noise(log, protected_id=settings['split']['protected_input_sha256'],
                             rate=j['rate'], noise_seed=j['noise_seed'] or 0)
        saved_noise = t.get('noise') or {}
        for k in ['eligible_unique_inputs', 'injected_flips', 'logical_queries']:
            if k in saved_noise:
                assert saved_noise[k] == noise[k]
        req = [r for r in log if r['event'] == 'ROLE_REQUEST_STARTED']
        done = [r for r in log if r['event'] in ['ROLE_REQUEST_FINISHED', 'ROLE_REQUEST_ERROR']]
        physical = sum(r.get('physical_execution_count', 0) for r in done)
        cached = sum(bool(r.get('pair_cache_hit')) for r in done)
        invalid = sum(r['event'] == 'ROLE_REQUEST_ERROR' or r.get('outcome') != 'RETURNED' for r in done)
        directions = Counter('PASS_TO_FAIL' if r['true_label'] == 'Pass' else 'FAIL_TO_PASS'
                             for r in log if r['event'] == 'LOGICAL_HUMAN_QUERY' and r['injected_now'])
        for k, v in [('logical_human_queries', noise['logical_queries']), ('physical_executions', physical),
                     ('cached_pair_role_requests', cached), ('invalid_or_blocked', invalid)]:
            if k in (t.get('queries') or {}):
                assert t['queries'][k] == v
        cost = {}
        for name, receipt in [('worker', 'worker_process_receipt.json'), ('evaluation', 'evaluation_process_receipt.json'),
                              ('verification', 'verification_process_receipt.json')]:
            p = run / receipt
            cost[name + '_seconds'] = load(p).get('elapsed_seconds') if p.exists() else None
        row.update(eligible_unique_inputs=noise['eligible_unique_inputs'], injected_flips=noise['injected_flips'],
                   realized_noise=noise['injected_flips'] / noise['eligible_unique_inputs'] if noise['eligible_unique_inputs'] else None,
                   logical_queries=noise['logical_queries'], role_requests_started=len(req), role_requests_finished=len(done),
                   unfinished_role_requests=len(req) - len(done), physical_executions=physical, cached_role_requests=cached,
                   invalid_or_blocked=invalid, pass_to_fail= directions['PASS_TO_FAIL'], fail_to_pass=directions['FAIL_TO_PASS'], **cost)
        diagnostics.append(row)
        run_rows.append(row)
        if (index + 1) % 100 == 0:
            print('Independent saved-prediction/noise arithmetic:', index + 1, flush=True)
    assert Counter(t['status'] for t in terms.values()) == {'VERIFIED': 360, 'FAILED_LEARNING': 469,
          'FAILED_TIMEOUT': 1, 'FAILED_VERIFICATION': 1, 'CAMPAIGN_FATAL': 1}
    calculated = analyse(m['plan']['learning'], terms, counts, {sid: subjects[sid]['validation']['sha256'] for sid in subjects})
    comp = completion(m['plan']['learning'], terms)
    existing_path = ROOT / 'assessments/full-rq1-final-114-cli-launch-recovery-v1-20261122/session-seven-full-classifier-v3-001-verification.json'
    existing = load(existing_path)
    assert calculated['subjects'] == existing['subjects'] and comp == existing['completion']
    assert calculated['cross_subject_descriptive_only'] == existing['cross_subject_descriptive_only']
    inputs[str(existing_path)] = sha(existing_path)
    gpath = ROOT / 'assessments/full-rq1-seven-subject-admission-v1-20261120/ORIGINAL_IDENTITY_RECONCILIATION.json'
    g = load(gpath)
    historical = []
    for h in g['preserved_consumed']:
        p = Path(h['evidence']['path'])
        assert sha(p) == h['evidence']['sha256']
        t = load(p)
        assert t['job'] == h['job'] and t['status'] == h['status']
        inv = p.parent / 'file_inventory.json'
        assert inventory(p.parent) == load(inv)
        inputs[str(p)] = sha(p)
        inputs[str(inv)] = sha(inv)
        historical.append(dict(job_id=h['job']['job_id'], subject=h['job']['subject'], seed=h['job']['seed'],
                               arm=h['job']['arm'], status=h['status'], in_seven_cohort=h['in_proposed_cohort'],
                               evidence=str(p), evidence_sha256=sha(p), metrics_not_reused=True))
    assert len(historical) == 12 and sum(h['in_seven_cohort'] for h in historical) == 8
    assert not set(terms).intersection(h['job_id'] for h in historical)
    originals = {j['job_id'] for j in g['original_selected_grid']}
    assert originals == set(terms) | {h['job_id'] for h in historical if h['in_seven_cohort']}
    completion_rows, quality_rows, pair_rows, cost_rows, dataset_rows = [], [], [], [], []
    for sid, s in calculated['subjects'].items():
        dataset_rows.append(dict(subject=sid, alias=aliases[sid], family=s['family'], n=64, **counts[sid],
                                 always_pass_accuracy=counts[sid]['PASS'] / 64,
                                 majority_class=max(counts[sid], key=counts[sid].get), majority_accuracy=max(counts[sid].values()) / 64,
                                 dataset_sha256=subjects[sid]['validation']['sha256']))
        for arm in ARMS:
            c = comp[sid]['arms'][arm]
            hist = [h for h in historical if h['in_seven_cohort'] and h['subject'] == sid and h['arm'] == arm]
            completion_rows.append(dict(subject=sid, alias=aliases[sid], family=s['family'], arm=arm,
                original_cells=30, separate_historical=len(hist), planned=c['planned'], attempted=c['attempted'],
                verified=c['verified'], **{k: c['terminal_counts'].get(k, 0) for k in
                ['FAILED_LEARNING', 'FAILED_TIMEOUT', 'FAILED_VERIFICATION', 'CAMPAIGN_FATAL']}, unattempted=c['missing'],
                completion_fraction=c['completion_fraction']))
            q = dict(subject=sid, alias=aliases[sid], arm=arm, verified=c['verified'])
            for metric, desc in s['arms'][arm]['metrics'].items():
                q.update({metric + '_' + k: v for k, v in desc.items()})
            quality_rows.append(q)
            ds = [r for r in diagnostics if r['subject'] == sid and r['arm'] == arm]
            z = dict(subject=sid, alias=aliases[sid], arm=arm, attempted=len(ds))
            for key in ['realized_noise','logical_queries','eligible_unique_inputs','physical_executions','cached_role_requests',
                        'worker_seconds','evaluation_seconds','verification_seconds','elapsed_seconds']:
                values = [r[key] for r in ds]
                z.update({key + '_' + k: v for k, v in describe(values).items()})
                z[key + '_sum'] = sum(v for v in values if v is not None)
            z.update(injected_flips=sum(r['injected_flips'] for r in ds),
                     eligible_unique_inputs=sum(r['eligible_unique_inputs'] for r in ds),
                     pass_to_fail=sum(r['pass_to_fail'] for r in ds),fail_to_pass=sum(r['fail_to_pass'] for r in ds),
                     invalid_or_blocked=sum(r['invalid_or_blocked'] for r in ds),
                     unfinished_role_requests=sum(r['unfinished_role_requests'] for r in ds))
            z['pooled_opportunity_noise_rate'] = z['injected_flips'] / z['eligible_unique_inputs'] if z['eligible_unique_inputs'] else None
            cost_rows.append(z)
        for arm in ARMS[1:]:
            p = s['pairs'][arm]
            c = comp[sid]['paired_completion'][arm]
            d = p['observed_noisy_minus_clean']
            pair_rows.append(dict(subject=sid, alias=aliases[sid], arm=arm, intended_pairs=p['intended'],
                observed_terminal_pairs=c['observed_terminal_pairs'], verified_quality_pairs=d['n'], missing_quality_pairs=p['missing'],
                accuracy_delta_mean=d['mean'],accuracy_delta_sd=d['sd'],accuracy_delta_min=d['min'],accuracy_delta_max=d['max'],
                worst_case_bound_low=p['full_grid_mean_bounds'][0],worst_case_bound_high=p['full_grid_mean_bounds'][1],
                completion_delta=c['completion_delta_noisy_minus_clean'],
                **{'completion_'+k:v for k,v in c['completion_contingency'].items()}))
    for name, rows in [('runs.csv', run_rows), ('completion.csv', completion_rows), ('conditional_quality.csv', quality_rows),
                       ('paired_comparisons.csv', pair_rows), ('all_attempt_costs_and_noise.csv', cost_rows),
                       ('datasets.csv', dataset_rows), ('preserved_historical_cells.csv', historical)]:
        csvfile(name, rows)
    save('recomputed_analysis.json', dict(frozen_analysis=calculated, completion=comp, aliases=aliases,
        completion_rows=completion_rows,quality_rows=quality_rows,pair_rows=pair_rows,cost_rows=cost_rows,
        dataset_rows=dataset_rows, historical=historical,
        failure_taxonomy=dict(Counter(t.get('failure_category', t['status']) for t in terms.values() if t['status']!='VERIFIED')),
        ledger_hash_chain_pass=True,original_checkpoint_prefix_pass=True,independent_prediction_tallies=360,
        held_out_predictions=360*64,independent_noise_replays=832,
        full_official_reconciliation_status='See independent_reconciliation.json; arithmetic alone does not certify oracle replay'))
    save('EVIDENCE_INPUT_SHA256.json',inputs)
    print('Saved arithmetic and frozen descriptive summaries; no oracle status reclassified.', flush=True)


if __name__ == '__main__':
    main()
