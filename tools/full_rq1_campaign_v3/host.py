"""Reuse verified service containment; remove only verified empty private run groups."""
from tools.full_rq1_ivp_pilot_v3 import host as checked
from .common import require

def readback(manifest, policy, *, require_empty):
    result=checked.readback(manifest,policy,require_empty=require_empty)
    _,_,fixture,leaves=checked._paths(manifest)
    import os
    service,_,_,_=checked._paths(manifest)
    result.update(uid=os.getuid(),service_owner_uid=service.stat().st_uid,
                  fixture_owner_uid=fixture.stat().st_uid,fixture_mode=fixture.stat().st_mode & 0o777,
                  writable_cgroup_mount=checked._mount_rw(),
                  delegated_controllers=(service/'cgroup.controllers').read_text().split(),
                  enabled_controllers=(service/'cgroup.subtree_control').read_text().split())
    # Peaks/counters are measurements, never a claim that this run exercised an OOM limit.
    result['resource_counters']={}
    for name,path in dict(fixture=fixture,**leaves).items():
        require(not any(p.is_dir() for p in path.iterdir()) if name!='fixture' else True,
                'Unexpected nested private process group; cleanup cannot be certified')
        result['resource_counters'][name]={field:(path/field).read_text().strip()
            for field in ('cpu.stat','cpu.max','memory.peak','memory.events','pids.events','memory.swap.peak') if (path/field).is_file()}
    return result


def prepare(manifest,policy):
    checked.prepare(manifest,policy)
    return readback(manifest,policy,require_empty=True)


def finish(manifest, policy):
    snapshot = checked.readback(manifest, policy, require_empty=True)
    service,controller,fixture,leaves = checked._paths(manifest)
    for leaf in leaves.values():
        require(leaf.parent == fixture and not (leaf/'cgroup.procs').read_text().strip(), 'Unsafe leaf cleanup')
        leaf.rmdir()
    require(not (fixture/'cgroup.procs').read_text().strip(), 'Fixture remains populated')
    fixture.rmdir()
    return snapshot


def abort_private(manifest, policy):
    # Identity/readback verifies the dedicated service and known private paths before any kill.
    before = checked.readback(manifest, policy, require_empty=False)
    service,controller,fixture,leaves = checked._paths(manifest)
    for leaf in leaves.values():
        require(leaf.parent == fixture and controller not in leaf.parents, 'Unsafe cleanup target')
        (leaf/'cgroup.kill').write_text('1')
    return checked.readback(manifest, policy, require_empty=True)


def verify_snapshot(snapshot, binding, policy):
    require(snapshot['uid']==binding['service_uid']==snapshot['service_owner_uid']==snapshot['fixture_owner_uid'] and
            snapshot['fixture_mode']==0o700 and snapshot['writable_cgroup_mount'] is True and
            {'cpu','memory','pids'}.issubset(snapshot['delegated_controllers']) and
            {'cpu','memory','pids'}.issubset(snapshot['enabled_controllers']) and
            snapshot['systemd_identity']['User']=='thilina-jayaranga' and
            snapshot['service_unit']==binding['service_unit'] and
            snapshot['systemd_identity']['ControlGroup']==binding['control_group'] and
            snapshot['systemd_identity']['Delegate']=='yes' and
            snapshot['systemd_identity']['DelegateSubgroup']=='controller' and
            snapshot['systemd_identity']['MainPID']==str(snapshot['controller_pid']) and
            snapshot['fixture_memory_max']==policy['aggregate_fixture_memory_bytes'] and
            snapshot['fixture_memory_swap_max']==policy['aggregate_fixture_swap_bytes'] and
            snapshot['fixture_pids_max']==policy['aggregate_fixture_max_pids'] and
            set(snapshot['leaves'])=={'worker','call','evaluation'}, 'Host snapshot binding mismatch')
    for leaf in snapshot['leaves'].values():
        require(leaf['procs']==[] and leaf['memory_max']==policy['aggregate_fixture_memory_bytes'] and
                leaf['memory_swap_max']==policy['aggregate_fixture_swap_bytes'] and
                leaf['pids_max']==policy['aggregate_fixture_max_pids'], 'Host snapshot cleanup/limits failed')


def host_check(manifest_path, auth_path, phase, resume_path=None):
    """HOST ONLY in a new authorized dedicated service. Never launches workloads."""
    import time
    from pathlib import Path
    from .manifest import authorize
    from .common import sha, new_json
    m,a,p=authorize(manifest_path,auth_path,phase)
    if resume_path is not None:
        from .runner import validate_resume
        from .common import load
        validate_resume(dict(m,_manifest_sha256=sha(manifest_path)),a,load(resume_path))
    require(a.get('host_setup_authorized') is True, 'Phase approval lacks private host setup permission')
    receipt=Path(m['host_readiness_root'])/(a['session_id']+'.json')
    require(not receipt.exists(), 'Create-only readiness receipt already exists')
    snapshot=prepare(m['host_binding'],p)
    verify_snapshot(snapshot,m['host_binding'],p)
    finish(m['host_binding'],p)
    result={'status':'HOST_READY_ONLY','manifest_sha256':sha(manifest_path),
            'authorization_sha256':sha(auth_path),'session_id':a['session_id'],
            'unix_time':time.time(),'snapshot':snapshot,'workloads_executed':0}
    new_json(receipt,result)
    return {'status':'HOST_READY_ONLY','path':str(receipt),'sha256':sha(receipt)}


def verify_readiness(path, manifest_path, auth_path, manifest, policy):
    import time
    from pathlib import Path
    from .common import load, sha
    a=load(auth_path);r=load(path)
    require(Path(path)==Path(manifest['host_readiness_root'])/(a['session_id']+'.json') and
            r['status']=='HOST_READY_ONLY' and r['manifest_sha256']==sha(manifest_path) and
            r['authorization_sha256']==sha(auth_path) and r['workloads_executed']==0 and
            0 <= time.time()-r['unix_time'] <= policy['readiness_max_age_seconds'],
            'Missing/expired/mismatched host-only receipt')
    verify_snapshot(r['snapshot'],manifest['host_binding'],policy)
