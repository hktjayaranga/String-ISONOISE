"""Prospectively approved descriptive aggregation; no new per-run metric or inference."""
from tools.full_rq1_campaign_v3.common import FAMILIES,ARMS,require
from tools.full_rq1_campaign_v3.report import summarize as core_summary


def family_aggregation(subjects,aggregates):
    rows=[]
    require(len({s['canonical_identity'] for s in subjects})==len(subjects),'Duplicate subject')
    expected={(s['canonical_identity'],rate) for s in subjects for _,rate in ARMS[1:]}
    require(len(aggregates)==len(expected) and {(r['subject'],r['rate']) for r in aggregates}==expected,
            'Aggregation omitted/duplicated subject/rate')
    lookup={(r['subject'],r['rate']):r for r in aggregates}
    for _,rate in ARMS[1:]:
        families=[]
        for family in FAMILIES:
            designated=[s['canonical_identity'] for s in subjects if s['benchmark_family']==family]
            require(designated,'Missing designated family')
            available=[lookup[(sid,rate)] for sid in designated if lookup[(sid,rate)]['mean_accuracy_difference'] is not None]
            subset=sum(r['mean_accuracy_difference'] for r in available)/len(available) if available else None
            families.append({'family':family,'rate':rate,'designated_subjects':designated,
                             'available_subjects':[r['subject'] for r in available],
                             'complete_seed_pairs':sum(lookup[(sid,rate)]['complete_seeds'] for sid in designated),
                             'planned_seed_pairs':len(designated)*30,
                             'family_mean':subset if len(available)==len(designated) else None,
                             'available_subset_mean_explicitly_not_full_roster':subset})
        complete=all(r['family_mean'] is not None for r in families)
        allrows=[lookup[(s['canonical_identity'],rate)] for s in subjects]
        rows.append({'rate':rate,'families':families,
                     'primary_equal_family_mean':sum(r['family_mean'] for r in families)/len(families) if complete else None,
                     'secondary_equal_subject_mean':sum(r['mean_accuracy_difference'] for r in allrows)/len(allrows) if complete else None,
                     'full_roster_summary_defined':complete})
    return rows


def summarize(manifest,root):
    result=core_summary(manifest,root)
    result['prospectively_approved_family_aggregation']=family_aggregation(manifest['subjects'],result['subject_rate_descriptive_aggregation'])
    result['aggregation_limitation']='Available complete seed pairs within each subject; repeated seeds/shared CLEAN/family references remain dependent. Missing designated subject mean makes full-roster family/overall mean null. No inference.'
    return result
