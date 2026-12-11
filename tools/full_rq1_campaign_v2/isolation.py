"""Reconstructable configuration-only pre-scan evidence; never an execution receipt."""
from .common import *
from tools.full_rq1_stage_c3_v1.contract import input_identity


def configuration_receipt(subject):
    training=load(bound(subject['training']));config=load(bound(subject['envelope_config']))
    values=[r[0] for r in training['cases']];ids=[input_identity(v) for v in values]
    unique=[list(v) for v in dict.fromkeys(map(tuple,values))]
    require(config['training_inputs']==unique and config['planned_prescan_inputs']==unique and
            config['protected_seed_candidates']==unique,'Planned pre-scan exclusion union incomplete')
    return {'schema':'rq1-configuration-only-isolation-v2','status':'RECONSTRUCTED_CONFIGURATION_ONLY',
            'canonical_identity':subject['canonical_identity'],'source_sha256':{r:subject[r+'_sha256'] for r in ('buggy','golden')},
            'training':subject['training'],'envelope_config':subject['envelope_config'],
            'ordered_training_and_prescan_input_sha256':ids,'protected_seed_candidates_sha256':list(dict.fromkeys(ids)),
            'actual_prescan_executed':False,'source_programs_executed':False,'validation_inputs_generated':False,
            'scope':'Frozen configuration and identity inventory only; future worker must guard before loader, pre-scan, caches and every query.'}


def verify(subject):
    saved=load(bound(subject['prescan_isolation']))
    require(saved==configuration_receipt(subject),'Configuration-only pre-scan receipt does not reconstruct')
    return saved
