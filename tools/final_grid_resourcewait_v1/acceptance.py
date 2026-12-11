"""Independent saved-receipt reconstruction for the resource-wait amendment."""
import argparse
import json
import hashlib
import tarfile
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require,check_artifacts
from tools.final_grid_v2.evidence_store import create
from .inventory import OUT
from .resource_wait import POLICY
from .route_check import routes

def main():
    p=argparse.ArgumentParser();p.add_argument('receipt');a=p.parse_args()
    impl=OUT/'release-authorizable/IMPLEMENTATION_FINGERPRINTS.json'
    check_artifacts(read(impl));check_artifacts(read(OUT/'PRESERVATION_BASELINE.json')['files'])
    history=read(OUT/'CURRENT_8550_INVENTORY.json');remaining=read(OUT/'REMAINING_8425.json')
    require(history['counts']==dict(VERIFIED=123,UNATTEMPTED=8425,INTERRUPTED_UNRESOLVED=1,TERMINAL_TIMEOUT=1),'Inventory changed')
    require(remaining['unit_ids']==[u['unit_id'] for u in history['units'] if u['status']=='UNATTEMPTED'],'Wrong remaining inventory')
    require(len(read(OUT/'SAVED_EVIDENCE_AUDITS_123.json')['audits'])==123,'Saved verification missing')
    routing=read(OUT/'ROUTING_INTEGRATION_ACCEPTED.json');launcher=read(OUT/'LAUNCHER_WAIT_TESTS_ACCEPTED.json');gate=read(OUT/'WAIT_GATE_TESTS_ACCEPTED.json')
    require(all(r['status']=='PASS' for r in (routing,launcher,gate)),'Acceptance test failure')
    require(routing['authorization_functions_mocked'] is False,'Authorization mocked')
    require(launcher['transient_wait_count']==1,'No tested transient recovery')
    require(launcher['wait_results']['persistent']['counts']==dict(VERIFIED_SUCCESS=1,UNATTEMPTED=3),'Persistent shortage consumed identities')
    require(launcher['wait_results']['persistent']['waits']==30,'Wrong wait allowance')
    require(all(launcher['wait_results'][mode]['waits']==0 for mode in ('oom','critical')),'Unsafe resource condition eligible to wait')
    require(len(gate['cases'])==13,'Wait policy negative tests incomplete')
    for report in (routing,launcher):
        archive=report['archive'];require(sha(archive['path'])==archive['sha256'],'Changed test archive')
        require(report['production_identities_consumed']==0 and report['learner_fits']==0,'Production execution in tests')
    with tarfile.open(launcher['archive']['path'],'r:gz') as archive:
        def obj(name):return json.load(archive.extractfile('resource-wait-disposable/'+name))
        fixture_impl=obj('fixture/implementation.json')
        bypath={r['path']:r['sha256'] for r in fixture_impl}
        for code in Path(__file__).parent.iterdir():
            if code.suffix not in {'.py','.sh'}:continue
            if code.name in {'prepare.py','acceptance.py'}:continue
            if code.name=='standalone.sh':
                # Only the candidate package directory changed after execution
                # tests; all shell operations and runtime entry points are exact.
                old=code.read_text().replace('release-authorizable','release-ready').encode()
                require(hashlib.sha256(old).hexdigest()==bypath.get(str(code.resolve())),
                        'Standalone operations changed beyond the candidate-directory binding')
                continue
            require(bypath.get(str(code.resolve()))==sha(code),'Untested current implementation: '+code.name)
        events=[]
        for name in archive.getnames():
            if name.startswith('resource-wait-disposable/fixture/epoch/events/') and name.endswith('.json'):
                events.append(json.load(archive.extractfile(name)))
        claimed=next(e for e in events if e['kind']=='CLAIMED' and e['payload']['unit_id']=='routing-fixture-1')
        recovered=next(e for e in events if e['kind']=='RESOURCE_RECOVERED')
        require(recovered['sequence']<claimed['sequence'],'Claim preceded recovery')
        require(obj('fixture/epoch/final_reconciliation.json')['counts']==dict(VERIFIED_SUCCESS=4),'Launch not fully verified')
        families=set()
        for i in range(4):
            uid='routing-fixture-'+str(i)
            families.add(obj('fixture/scientific/'+uid+'/result.json')['family'])
            require(obj('fixture/epoch/units/'+uid+'/audit.json')['status']=='PASS','Real verifier missing')
            require(obj('fixture/epoch/units/'+uid+'/audit_process.json')['returncode']==0,'Verifier subprocess failed')
        require(len(families)==4,'Benchmark-family fixture coverage missing')
    # Mechanical namespace changes do not change these scientific/transport paths.
    reused=['verification.py','worker_guard.py','dispatch.py','failure_audit.py','transport.py','qualification.py','qualify_host.sh','inert_worker.py']
    for name in reused:
        old=(ROOT/'tools/final_grid_v3_routes_v1'/name).read_text()
        new=(Path(__file__).parent/name).read_text().replace('final_grid_resourcewait_v1','final_grid_v3_routes_v1')
        require(old==new,'Unrelated implementation change: '+name)
    create(a.receipt,dict(status='PASS',implementation_sha256=sha(impl),route_compatibility='PASS',
        multi_unit_disposable_status='FINITE_CAMPAIGN_ACCOUNTED',routes=routes(),
        wait_policy=POLICY,verified_inventory=history['counts'],families=sorted(families),
        unchanged_components=reused,thresholds_lowered=False,scientific_changes=False,
        tests={name:sha(OUT/name) for name in ('ROUTING_INTEGRATION_ACCEPTED.json','LAUNCHER_WAIT_TESTS_ACCEPTED.json','WAIT_GATE_TESTS_ACCEPTED.json')},
        historical_preservation='PASS',final_units_executed=0,learner_fits=0,
        limitations=['Systemd/cgroup ownership and real-host qualification must be checked on Ubuntu; inert transport is not real-host qualification.',
                    '60-second waiting is virtualized only in the explicitly disposable test domain; production uses monotonic clock and sleep.',
                    'The stopped controller did not save the exact failed host sample; the resource diagnosis remains qualified.',
                    'Preparation/acceptance packaging was finalized after runtime integration; executable controller/launcher/worker/verifier hashes match the integration archive. The standalone script differs only in its candidate-directory literal.']))
    print(a.receipt)

if __name__=='__main__':main()
