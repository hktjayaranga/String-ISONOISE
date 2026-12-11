"""Unchanged V9 figures with V10 policy/raw-count gates before publication."""
import argparse
import subprocess
from pathlib import Path
from .common import ROOT,read,env


def incomplete_costs(rows):
    result=[]
    for row in rows:
        if row['status']=='COMPLETED':continue
        conditions=row.get('conditions') or {}
        if not isinstance(conditions,dict):raise ValueError('Malformed incomplete conditions')
        for c in ('NC','RND','SISON','FULL'):
            value=conditions.get(c,{})
            if not isinstance(value,dict):raise ValueError('Malformed incomplete condition')
            completed=value.get('partial_completed_trusted_queries');attempted=value.get('attempted_calls')
            for n in (completed,attempted):
                if n is not None and (type(n) is not int or n<0):raise ValueError('Invalid partial cost')
            if completed is not None and attempted is not None and completed>attempted:raise ValueError('Partial cost exceeds attempts')
            result.append(dict(unit_id=row['unit_id'],subject_id=row['subject_id'],family=row['family'],
                condition=c,unit_status=row['status'],completed_trusted_calls_observed=completed,
                attempted_calls_observed=attempted,query_yield=None,reason='UNIT_INCOMPLETE_NO_PAIRED_YIELD',
                cost_evidence='RECORDED_PARTIAL_CALLS' if completed is not None else 'NOT_RECORDED'))
    return result


def approved_campaign_check(path):
    result=subprocess.run([str(ROOT/'.venv/bin/python'),'-m','tools.expanded_v10.controller','check',str(path)],
        env=env(),capture_output=True,text=True,timeout=90)
    if result.returncode:raise ValueError('V10 scientific input approval check failed: '+result.stderr[-2000:])


def produce(index,output,*,synthetic=False):
    from tools.expanded_v9 import schema,analysis
    from .verification import validate_record
    if not synthetic:
        value=read(index)
        if value.get('scope')!='APPROVED_FINAL':raise ValueError('Disposable evidence is not final scientific data')
        approved_campaign_check(value['campaign_path'])
    old=schema.validate;schema.validate=validate_record
    try:
        # Validate the supplementary cost data before any charts are published.
        value,rows=analysis.ingest(index,synthetic)
        costs=incomplete_costs(rows)
        result=analysis.produce(index,output,synthetic=synthetic)
        prefix='SYNTHETIC_NOT_RESULTS_' if synthetic else ''
        path=Path(output)/(prefix+'incomplete_query_costs.csv')
        analysis.table(path,costs)
        from .common import create,sha
        create(Path(output)/'v10_reporting_addendum_manifest.json',dict(scope=value['scope'],
            warning='SYNTHETIC_TEST_DATA — NOT SCIENTIFIC RESULTS' if synthetic else None,
            base_analysis_manifest_sha256=sha(Path(output)/'analysis_manifest.json'),
            supplementary_table=dict(path=str(path),sha256=sha(path)),
            policy='Partial observed costs are not completed paired query counts; query yield remains unavailable'))
        return result
    finally:schema.validate=old


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--index',required=True);p.add_argument('--output',required=True);p.add_argument('--synthetic',action='store_true')
    a=p.parse_args();print(produce(a.index,a.output,synthetic=a.synthetic))
