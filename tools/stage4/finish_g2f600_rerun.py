#!/usr/bin/env python3
"""Finish this declared rerun after its sequential campaign exits.

No Stage 5 screening or noisy experiment. Stops on every failed check. Existing
successful command receipts may only be reused when their recorded output hashes
and the current campaign/source identities still match.
"""
import argparse
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tarfile
import time
import traceback

from string_isonoise.stage4.common import atomic, digest, now
from string_isonoise.stage4.campaign import source_identity, check_completion
from string_isonoise.stage4.verification import REPLAY

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / 'results/stage4/campaigns/full-gi-seed17-g2f600'
OUT = ROOT / 'results/stage4/final-audit-g2f600'
HISTORY = ROOT / 'results/historical/stage4-before-g2f600-20261014T070624Z'
PYTHON = str(ROOT / '.venv/bin/python')


def read(path):
    return json.loads(Path(path).read_text())


def execute(name, argv, *, resume=False, artifacts=()):
    receipt = OUT / (name + '-receipt.json')
    log = OUT / (name + '.log')
    if receipt.exists():
        saved = read(receipt)
        assert resume and saved['argv'] == argv and saved['exit_code'] == 0, f'Invalid prior step: {name}'
        assert saved['log_sha256'] == digest(log), f'Changed log: {name}'
        assert saved['artifact_sha256'] == {str(p): digest(p) for p in artifacts}, f'Changed artifact: {name}'
        return
    assert not log.exists(), f'Partial step preserved at {log}; inspect before a new attempt'
    started = now()
    tick = time.monotonic()
    env = dict(os.environ, QUIXBUGS_PATH='/home/thilina-jayaranga/Documents/QuixBugs', PYTHONDONTWRITEBYTECODE='1')
    with log.open('w') as stream:
        result = subprocess.run(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
    atomic(receipt, dict(argv=argv, started=started, completed=now(), elapsed_seconds=time.monotonic()-tick,
                        exit_code=result.returncode, log_sha256=digest(log),
                        artifact_sha256={str(p): digest(p) for p in artifacts if p.exists()}))
    assert result.returncode == 0, f'{name} failed; see {log}'


def compare():
    summary = read(CAMPAIGN / 'campaign-summary.json')
    def key(r): return (r['benchmark'], r['subject_id'])
    def family(r): return r['subject_id'].split('/')[0] if r['benchmark'] == 'introclass' else r['benchmark']
    with tarfile.open(HISTORY / 'historical-evidence.tar.gz', 'r:gz') as tar:
        old = json.load(tar.extractfile('results/stage4/campaigns/full-gi-seed17/campaign-summary.json'))
        before, after = {key(r):r for r in old['subjects']}, {key(r):r for r in summary['subjects']}
        assert before.keys() == after.keys() and len(after) == 348
        changes, evidence = [], []
        for k, new in after.items():
            previous = before[k]
            if previous['status'] != new['status']:
                changes.append(dict(benchmark=k[0], subject_id=k[1], old=previous['status'], new=new['status'],
                                    old_reason=previous.get('reason'), new_reason=new.get('reason')))
            if previous['status'] == new['status'] == 'EVIDENCE_VERIFIED':
                base = str(Path(previous['evidence']).relative_to(ROOT))
                same = {name: tar.extractfile(base+'/'+name).read() == (Path(new['evidence'])/name).read_bytes()
                        for name in REPLAY}
                evidence.append(dict(benchmark=k[0], subject_id=k[1], byte_equal=same))
    by_family = {}
    for f in ('quixbugs', 'checksum', 'syllables', 'codeflaws'):
        rows = [r for r in after.values() if family(r) == f]
        counts = dict(Counter(r['status'] for r in rows))
        by_family[f] = dict(candidates=len(rows), verified=counts.get('EVIDENCE_VERIFIED',0), counts=counts)
    result = dict(historical_counts=old['counts'], new_counts=summary['counts'], by_family=by_family,
                  transitions=changes, common_verified_evidence=evidence,
                  newly_verified=[r for r in changes if r['new']=='EVIDENCE_VERIFIED'],
                  no_longer_verified=[r for r in changes if r['old']=='EVIDENCE_VERIFIED'],
                  attribution='Both learning bound and C kill grace changed. Transitions alone do not establish causation; undefined behavior and timing remain possible factors.')
    atomic(OUT/'historical-comparison.json',result)
    return result


def verify_handoff():
    """Read-only Stage 4 handoff check with the declared C grace, no screening."""
    inspector = runpy.run_path(str(ROOT/'tools/stage4/audit_campaign.py'))
    frozen, rows = inspector['validate_campaign'](CAMPAIGN)
    path = OUT/'corpus/stage5-handoff.json'
    entries = read(path)
    expected = {(r['benchmark'],r['subject_id']) for r in rows if r['status']=='EVIDENCE_VERIFIED'}
    assert len(entries)==len(expected) and {(e['benchmark'],e['subject_id']) for e in entries}==expected
    for entry in entries:
        attempt = Path(entry['completion_manifest']).parent
        check_completion(attempt,frozen['identity'])
        regenerated = inspector['explicit_handoff'](attempt)
        assert regenerated == {k:v for k,v in entry.items() if k!='independent_audit'}
        result = Path(entry['independent_audit']); receipt=read(result.parent/'receipt.json')
        assert receipt['result_sha256']==digest(result) and receipt['log_sha256']==digest(result.parent/'execution.log')
        assert read(result)['outcome']=='PASS' and read(result)['details']['handoff']==regenerated
    report=dict(handoff=str(path),sha256=digest(path),valid=len(entries),invalid=0,
                c_builds=sum(e['build'] is not None for e in entries),validation_queries=0,model_fits=0,
                note='Stage 4 integrity verified. Stage 5 consumers must propagate explicit c_kill_grace_seconds before new screening; existing global defaults remain 0.1s.')
    atomic(OUT/'handoff-validation.json',report)
    return report


def final_report(comparison, handoff):
    summary = read(CAMPAIGN/'campaign-summary.json'); audit=read(OUT/'corpus/audit-summary.json')
    assert summary['attempted']==348 and summary['unattempted']==0
    assert audit['audited_fail']==0 and audit['audited_pass']==summary['verified']
    counts=summary['counts'];verified=summary['verified'];unsuccessful=348-verified
    tests=(OUT/'full-regression.log').read_text(); test_summary=[line for line in tests.splitlines() if re.search(r'\d+ passed',line)][-1]
    parity=read(OUT/'production-parity.json');assert parity['parity'] and len(parity['subjects'])==3 and all(r['parity'] for r in parity['subjects'].values())
    reports=[read(r['result'])['details']['verification'] for r in audit['audit_results']]
    trusted=sum(r['trusted_labels'] for r in reports);predictions=sum(r['complete_oracle_predictions'] for r in reports)
    phase_times=[]
    for p in CAMPAIGN.glob('subjects/*/attempts/*/*-supervisor.json'):
        row=read(p);phase_times.append(dict(path=str(p),**row))
    atomic(OUT/'phase-runtimes.json',phase_times)
    new_good=len(comparison['newly_verified']);lost=len(comparison['no_longer_verified'])
    table='\n'.join(f"| {f} | {r['candidates']} | {r['verified']} | {r['candidates']-r['verified']} |" for f,r in comparison['by_family'].items())
    statuses='\n'.join(f'| {k} | {v} |' for k,v in sorted(counts.items()))
    commands=[]
    for p in sorted(OUT.glob('*-receipt.json')):
        commands.append(' '.join(read(p)['argv']))
    text=f'''# Stage 4 rerun final audit

**STAGE 4 RERUN COMPLETE.** `{CAMPAIGN.name}` has 348 terminal subject outcomes:
{verified} independently verified, {unsuccessful} unsuccessful, zero pending/unattempted.
Completion time: {now()}. No Stage 5 screening/pilot or final noisy-label experiment ran.

## Protocol and preservation

The objective is a fresh clean-evidence rerun with a 600-second learning bound.
See [the protocol](STAGE4_RERUN_PROTOCOL.md) for the verified local paper passage,
pinned script locations, exact execution boundary, original compiler recipes,
archive coverage, removal allowlist, environment and limitations. The paper gives
10 minutes per grammar oracle; released experiment scripts use a distinct 900-second
outer invocation. This campaign uses 600 seconds for each complete instrumented
worker and 610 seconds for each learning/repeat phase supervisor. It does not
implement the released 900-second invocation boundary. Preflight/verification
180-second limits and compile 120-second limits are engineering safeguards.

C programs receive SIGTERM at 2 seconds and SIGKILL after a 2-second termination
grace, tested using real synthetic processes including a killed Python parent.
This reproduces the original C-driver deadline/grace, with retained resource
containment and stricter execution-error rejection. A timeout is never a label.
Non-Stage-4 defaults stay at 0.1-second grace. This is not full historical runtime parity.

The verified historical archive is `{HISTORY.relative_to(ROOT)}`.
Archive SHA256: `{digest(HISTORY/'historical-evidence.tar.gz')}`.
All 13,959 members were verified against original file hashes before the old
campaigns and audit outputs were removed. Old Stage 5 files and decisions remain
historical and are not repointed. Original audit documents are preserved.

The unchanged archived GI inventory contains 4 QuixBugs, 52 Checksum, 136 Syllables,
and 156 Codeflaws identities. All sources/references/tests were checked and the
independently regenerated inventory exactly matched the frozen inventory. These
348 candidates are not the paper's 329 selected subjects.

## Measured results

| Property | Historical Stage 4 | New Stage 4 |
|---|---|---|
| Candidates | 348 | 348 |
| Learning bound | 180 s | 600 s |
| Individual C execution | 2 s + 0.1 s termination grace | 2 s + 2 s termination grace |
| Compile / preflight / verification bounds | 120 / 180 / 180 s | 120 / 180 / 180 s |
| Seed / trusted repeats / complete learning runs | 17 / 2 / 2 | 17 / 2 / 2 |
| Verified | 245 | {verified} |
| Unsuccessful | 103 | {unsuccessful} |
| Learning timeouts | 18 | {counts.get('GRAMMAR2FIX_TIMEOUT',0)} |
| Complete clean evidence | Historically verified | {audit['audited_pass']} independently audited |
| Handoff | Archived historical handoff | `{handoff['handoff']}` |

| Family | Candidates | Verified | Unsuccessful |
|---|---:|---:|---:|
{table}

| Terminal status | Count |
|---|---:|
{statuses}

Previously unsuccessful now verified: **{new_good}**. Previously verified no longer
verified: **{lost}**. Net verified change: **{verified-245:+d}**. Learning-timeout
change: **{counts.get('GRAMMAR2FIX_TIMEOUT',0)-18:+d}**. Exact identity transitions,
old/new reasons and byte comparisons of shared verified evidence are in
`results/stage4/final-audit-g2f600/historical-comparison.json`. Both the learning
bound and kill grace changed; observational differences alone do not prove that
a specific change caused an outcome. Environment/undefined behavior/timing remain
possible influences. No count was targeted and no selective success-seeking retry occurred.

Each unsuccessful subject's phase, diagnostics, logs and SHA256 hashes appear in
`corpus/failure-classification.json` and CSV. All attempts and source/build records
remain in the campaign. Per-phase wall times, exit codes and supervisor commands
are in `phase-runtimes.json` and original attempt receipts.

## Verification and handoff

Fresh independent verification passed for {verified} subjects, covering {trusted}
training inputs summed over subjects and {predictions} saved complete-oracle
predictions. Trusted initial/minimized failing inputs, clean labels, source/build
identity, structure, duplicate/contradictory labels, query order/accounting, hashes
and execution policy passed. Complete Grammar2Fix oracle replay is separate from
the detection Decision Tree. The two recorded seeded learning runs match under
the existing evidence-replay criterion; no third learning run is claimed.

Full regression: **{test_summary.strip()}**. Pinned Grammar2Fix SHA256: PASS.
All three production Decision Tree parity checks: PASS. Completed-campaign resume
and independent-auditor receipt resume: PASS, with no added attempts. Exact command
logs and hashed receipts are in `results/stage4/final-audit-g2f600/`.

Handoff: `{handoff['handoff']}`; SHA256 `{handoff['sha256']}`.
{handoff['valid']} valid entries; {handoff['c_builds']} verified C build roots;
zero invalid entries. Includes subject/family, clean evidence/context/provenance,
trusted source/reference, binaries, hashes, 2-second execution and explicit
2-second C grace, campaign request, completion and independent audit records.

Stage 5 must first propagate the handoff's explicit C grace in its consumers; its
current global default remains unchanged. Then re-establish allocation/exposure
handling, independent two-class held-out clean screening, reproducibility and
accepted-subject manifests for this cohort. The approved Pass F1 >= 0.50 and Fail
F1 >= 0.50 thresholds and collapse rejection remain unchanged. Old 12-development /
44-final acceptance is historical. Pilot decisions require their own later work;
none was performed here.

## Reproduction and limits

Environment and source hashes are frozen in `campaign-manifest.json`: Python
3.14.4, GCC 15.2.0, scikit-learn 1.7.2, NumPy 2.5.3 and SciPy 1.18.1. No compiler
migration, dependency upgrade, benchmark edit or scientific algorithm change.
The campaign records its exact current environment rather than asserting the
original paper's hardware/software setup. Two clean seeded runs are not the
paper's 30 repetitions, and clean-evidence admission is not detection screening
or final noisy-label evaluation. No full original-paper metric reproduction claim.

Run from `{ROOT}`. Fresh campaigns require a new empty campaign ID. For identical
interrupted work use `run --campaign full-gi-seed17-g2f600 --resume`; changed source,
configuration or environment requires investigation/new identity, never bypassing
integrity checks. No `--retry-failed` was used. Preserve partial audit failures
before selecting a justified new audit attempt.

```bash
.venv/bin/python tools/run_grammar2fix_campaign.py dry-run
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign smoke-gi-seed17-g2f600 --subjects-file config/stage4_pilot.json
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17-g2f600
'''+ '\n'.join(commands)+'''\n```

The smoke campaign is separate and none of its attempts was promoted. All
required completion checks are supported by the saved receipts; the explicit
limitations above remain. Source changes are limited to configurable timeout
plumbing, accurate execution metadata, phase runtime receipts and related checks.
Algorithms 1/2, original Grammar2Fix, frozen detection features/Decision Tree and
noise injection remain unchanged.
'''
    (ROOT/'docs/STAGE4_RERUN_FINAL_AUDIT.md').write_text(text)
    atomic(OUT/'completion.json',dict(status='STAGE 4 RERUN COMPLETE',verified=verified,unsuccessful=unsuccessful,
        learning_timeouts=counts.get('GRAMMAR2FIX_TIMEOUT',0),pending=0,completed=now(),
        report_sha256=digest(ROOT/'docs/STAGE4_RERUN_FINAL_AUDIT.md'),finalizer_sha256=digest(__file__),handoff=handoff))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--wait',action='store_true');parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'.finisher.lock').open('a') as own:
        fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.wait:
            while True:
                with (CAMPAIGN/'.lock').open() as lock:
                    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    except BlockingIOError: pass
                    else: break
                time.sleep(30)
        summary=read(CAMPAIGN/'campaign-summary.json')
        assert summary['attempted']==348 and summary['unattempted']==0 and 'DISCOVERED' not in summary['counts'], 'Campaign is unfinished'
        frozen=read(CAMPAIGN/'campaign-manifest.json');assert frozen['source']==source_identity(),'Source/environment drift'
        identity=OUT/'finisher-identity.json'
        actual=dict(campaign_identity=frozen['identity'],finalizer_sha256=digest(__file__))
        if identity.exists():assert args.resume and read(identity)==actual,'Finisher identity changed'
        else:atomic(identity,actual)
        # Phase 6: fresh independent verification, including classification needed by the auditor.
        audit=[PYTHON,'tools/stage4/audit_campaign.py','--campaign',str(CAMPAIGN),'--output',str(OUT/'corpus')]
        execute('corpus',audit,resume=args.resume,artifacts=[OUT/'corpus/audit-summary.json',OUT/'corpus/stage5-handoff.json'])
        # Phase 7: measured comparison; no attribution inferred merely from transitions.
        comparison=compare()
        # Phase 8: full tests, upstream hash, production parity and immutable resume checks.
        execute('full-regression',[PYTHON,'-m','pytest','-q','-rs'],resume=args.resume)
        execute('upstream-integrity',[PYTHON,'-c','from string_isonoise.grammar2fix.dfa_adapter import verify_upstream; verify_upstream(); print("PASS: pinned Grammar2Fix SHA256")'],resume=args.resume)
        execute('production-parity',[PYTHON,'experiments/verify_production_parity.py','--source','results/raw/clean-detection-smoke/seed-17-verified','--b3-results','results/raw/ngram_decision_tree-development','--output',str(OUT/'production-parity.json')],resume=args.resume,artifacts=[OUT/'production-parity.json'])
        before=digest(CAMPAIGN/'campaign-summary.json')
        attempts={str(p):digest(p) for p in CAMPAIGN.glob('subjects/*/attempts/*/status.json')}
        execute('completed-resume',[PYTHON,'tools/run_grammar2fix_campaign.py','run','--campaign',CAMPAIGN.name,'--resume'],resume=args.resume)
        assert before==digest(CAMPAIGN/'campaign-summary.json') and attempts=={str(p):digest(p) for p in CAMPAIGN.glob('subjects/*/attempts/*/status.json')},'Resume changed outcomes'
        execute('campaign-integrity',[PYTHON,'tools/run_grammar2fix_campaign.py','check','--campaign',CAMPAIGN.name],resume=args.resume)
        execute('audit-resume',audit+['--resume'],resume=args.resume)
        # Phase 9: read-only identity/build handoff validation under the new Stage 4 policy.
        handoff=verify_handoff()
        # Phase 10: final measured report, only after every preceding check passes.
        final_report(comparison,handoff)
        print('STAGE 4 RERUN COMPLETE',flush=True)


if __name__=='__main__':
    try:main()
    except Exception as exc:
        OUT.mkdir(parents=True,exist_ok=True)
        atomic(OUT/'finisher-failure.json',dict(status='STAGE 4 RERUN PARTIALLY COMPLETE',error=str(exc),time=now()))
        traceback.print_exc();sys.exit(1)
