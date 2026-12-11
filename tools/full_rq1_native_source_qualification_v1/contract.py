"""Frozen source-only command matrix and independently approved finite authority."""
import os
import re
import sys
from pathlib import Path
from tools.full_rq1_campaign_v3_native_qualification_v1.core import (
    checked_ref, read_ref, require, sha, load, unlinked, digest, inventory,
)


def configuration(manifest_path):
    m = load(manifest_path)
    require(m['schema'] == 'native-source-qualification-96-v1' and
            m['phase'] == 'SOURCE_QUALIFICATION' and m['no_learning'] is True and
            m['no_validation_collection'] is True and m['no_automatic_retry'] is True,
            'Wrong finite source-only phase')
    for ref in m['files']:
        # The pinned venv interpreter is deliberately a symlink, as in the verified V3 runtime.
        if ref['path']==m['python']['path']:
            require(sha(ref['path'])==ref['sha256'] and
                    str(Path(ref['path']).resolve())==m['python_resolved_path'], 'Interpreter link changed')
        else:
            checked_ref(ref)
    policy = read_ref(m['resource_policy'])
    plan = read_ref(m['plan'])
    require(plan['physical_calls_planned'] == len(plan['call_plan']) == 96 and
            plan['maximum_compilations'] == 8 and all(r['label'] is None for r in plan['call_plan']),
            'Original finite plan changed')
    subjects = [r for r in plan['candidates'] if r['proposal_role'] == 'CONDITIONAL_NEW_SOURCE_CHECK']
    require(len(subjects) == 2 and [r['rank_in_family'] for r in subjects] == [16,17], 'Source scope changed')
    lookup = {r['canonical_identity']: r for r in subjects}
    for row in subjects:
        for role in ('buggy','golden'):
            require(sha(row[role+'_program_path']) == row[role+'_sha256'], 'Pinned source changed')
    for binding in m['suite_files']:
        checked_ref(binding)
    require(m['source_contracts']=={r['canonical_identity']:r['source_contract_proposal'] for r in subjects},
            'Exact source/output/serialization contracts changed')
    seen = set()
    for i, row in enumerate(plan['call_plan']):
        require(row['candidate'] in lookup and row['program_role'] in ('buggy','golden') and
                row['mode'] in ('NORMAL','CALIBRATED_C_DIAGNOSTIC'), 'Unknown source role or mode')
        serialize(row['input'])
        key = (row['candidate'],row['input_index'],row['program_role'],row['mode'])
        require(key not in seen, 'Duplicate physical call')
        seen.add(key)
        if 'origin_path' in row:
            require(sha(row['origin_path']) == row['origin_sha256'], 'Original input changed')
    # Plan order is buggy normal/diagnostic, then reference normal/diagnostic for each input.
    for offset in range(0,96,4):
        rows=plan['call_plan'][offset:offset+4]
        require([(r['program_role'],r['mode']) for r in rows] ==
                [('buggy','NORMAL'),('buggy','CALIBRATED_C_DIAGNOSTIC'),
                 ('golden','NORMAL'),('golden','CALIBRATED_C_DIAGNOSTIC')] and
                all((r['candidate'],r['input_index'],r['input']) ==
                    (rows[0]['candidate'],rows[0]['input_index'],rows[0]['input']) for r in rows),
                'Frozen paired call order changed')
    require(Path(m['output_root']) == Path(m['repository_root'])/'data/native-source-qualification-evidence/attempt-001',
            'Create-only namespace changed')
    unlinked(m['output_root'])
    require(m['service_unit'] == 'string-isonoise-native-source-qualification-001.service' and
            m['host_binding']['service_unit'] == m['service_unit'] and
            m['host_binding']['control_group'] == '/system.slice/'+m['service_unit'], 'Wrong service binding')
    require(m['python']['path'] == sys.executable and sha(sys.executable) == m['python']['sha256'] and
            str(Path(sys.executable).resolve()) == m['python_resolved_path'], 'Interpreter changed')
    require(policy['resources'] == plan['resources_proposed'], 'Numerical resource plan changed')
    require(policy['c_calibration_receipt']['sha256'] == '18c3ddc879eb82936538606835ff416d9943de7e5ce7c15a66c70cb0aefb1ca2',
            'Wrong calibration receipt')
    calibration=read_ref(m['calibration_manifest'])
    require(m['c_execution']=={'compiler_path':calibration['calibration']['compiler']['path'],
            'compiler_sha256':calibration['calibration']['compiler']['sha256'],
            'normal_flags':calibration['calibration']['flags']['normal'],
            'diagnostic_flags':calibration['calibration']['flags']['diagnostic']}, 'Calibrated compiler/flags changed')
    receipt=read_ref(policy['c_calibration_receipt'])
    require(receipt['verification']['result']=='C_SANITIZER_RAW_RECONCILED' and
            receipt['verification']['cases']==3, 'C calibration evidence invalid')
    require(m['prerequisites']['regression']['status']=='FOUR_REGRESSION_CASES_AND_RAW_EVIDENCE_RECONCILED' and
            m['prerequisites']['static']['status']=='READ_ONLY_STATIC_REVIEW_RECONCILED', 'Phase prerequisite absent')
    for name,expected in [('regression','FOUR_REGRESSION_CASES_AND_RAW_EVIDENCE_RECONCILED'),
                          ('static','READ_ONLY_STATIC_REVIEW_RECONCILED')]:
        frozen_inventory=read_ref(m['prerequisites'][name]['inventory'])
        require(frozen_inventory==inventory(Path(m['prerequisites'][name]['inventory']['path']).parent),
                'Prerequisite raw evidence changed')
        recorded=read_ref(m['prerequisites'][name]['receipt'])
        require(recorded['exit_code']==0 and __import__('json').loads(recorded['stdout'])['status']==expected,
                'Bound phase receipt changed')
    return m,policy,plan,subjects


def authorize(manifest_path,authorization_path):
    m,p,plan,subjects=configuration(manifest_path)
    a=load(authorization_path)
    require(a['status']=='APPROVED_SOURCE_QUALIFICATION_ONLY' and
            a['manifest']=={'path':str(Path(manifest_path).resolve()),'sha256':sha(manifest_path)} and
            a.get('researcher_name') and re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a['host_setup_authorized'] is True and
            a['confirmation']==m['required_confirmation'] and
            a['permitted_subjects']==[r['canonical_identity'] for r in subjects],
            'Separate source/contract/resource/execution approval absent')
    return m,p,plan,subjects,a


def serialize(value):
    require(type(value) is list and len(value)==1 and type(value[0]) is str and
            all(ord(c)<128 for c in value[0]) and not any(c in value[0] for c in '\0\r\n') and
            re.fullmatch(r'-[eEn]+',value[0]) is None, 'INVALID_INPUT: exact literal-LF ASCII transport')
    return (value[0]+'\n').encode('ascii')


def resources(policy,host):
    r=policy['resources']
    return {'cgroup_path':host['leaf_cgroups']['call'],
            'address_space_bytes':r['normal_address_space_bytes'],
            'aggregate_memory_bytes':r['aggregate_private_memory_bytes'],'max_pids':r['pids'],
            'kill_grace_seconds':r['cleanup_grace_seconds'],'output_cap_bytes':r['stream_cap_bytes'],
            'file_cap_bytes':r['file_cap_bytes'],'compiler_wall_seconds':r['compiler_wall_seconds'],
            'compiler_cpu_soft_seconds':r['compiler_cpu_soft_hard_seconds'][0],
            'compiler_cpu_hard_seconds':r['compiler_cpu_soft_hard_seconds'][1]}


def host_policy(policy):
    r=policy['resources']
    return {'aggregate_fixture_memory_bytes':r['aggregate_private_memory_bytes'],
            'aggregate_fixture_swap_bytes':r['private_swap_bytes'],'aggregate_fixture_max_pids':r['pids']}
