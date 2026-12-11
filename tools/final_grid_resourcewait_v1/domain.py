"""Explicit namespace boundary; disposable authorizations never reach science."""
from pathlib import Path
from tools.final_grid_v2.common import ROOT, read, sha, require

VERSION = 'v3-resource-wait-1'
VERIFIER = 'tools.final_grid_resourcewait_v1.verification'
FIXTURE = 'DISPOSABLE_ROUTING_ONLY'

def disposable(c):
    domain = c.get('authorization_domain', 'PRODUCTION')
    require(domain in {'PRODUCTION', FIXTURE}, 'Unknown authorization domain')
    if domain == 'PRODUCTION':
        require(not any(k.startswith('fixture_') for k in c), 'Fixture capability in production')
        return False
    root = Path(c['fixture_root']).resolve()
    require(root.is_relative_to(Path('/tmp')) and root != Path('/tmp'), 'Unsafe disposable root')
    for key in ('output','epoch_root','consumed_root','study_lock','runtime_bindings_root',
                'researcher_consent','consent_terms','consent_request','approval','host_qualification',
                'remaining_manifest','unit_manifest','stage_manifest','history_inventory'):
        require(Path(c[key]).resolve().is_relative_to(root), 'Disposable path escaped: '+key)
    ids = read(c['remaining_manifest'])['unit_ids']
    require(ids and all(uid.startswith('routing-fixture-') and '/' not in uid and '..' not in uid for uid in ids), 'Real identity in disposable scope')
    return True

def scope(c):
    return 'SYNTHETIC_TEST_DATA' if disposable(c) else 'APPROVED_FINAL'

def count(c):
    return len(read(c['unit_manifest'])['units']) if disposable(c) else 8425

def inherited_static(c):
    from tools.final_95.authorization import static_check
    if disposable(c):
        parent = read(c['fixture_parent_campaign'])
        require(sha(c['fixture_parent_campaign']) == c['fixture_parent_sha256'], 'Fixture parent changed')
        static_check(parent)
        for key in ('algorithm_sha256','environment_sha256','environment','runtime_policy'):
            require(c[key] == parent[key], 'Fixture scientific binding differs: '+key)
    else:
        static_check(c)

def scientific_authorize(c):
    if not disposable(c):
        from tools.final_95.authorization import authorize
        return authorize(c)
    inherited_static(c)
    r = read(c['approval'])
    require(r.get('final_execution_authorized') is True and r.get('disposable_only') is True, 'Missing disposable execution authority')
    for name,b in r['bindings'].items():
        require(b['approval_status']=='APPROVED' and (name=='campaign' or b['path'] == c[name]) and sha(b['path'])==b['sha256'], 'Disposable signed binding changed: '+name)
    require(read(r['bindings']['campaign']['path']) == c, 'Unbound disposable campaign')
    return r
