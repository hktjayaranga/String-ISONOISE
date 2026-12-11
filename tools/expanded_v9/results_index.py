"""Read-only index of an explicitly approved campaign; never starts/resumes units."""
import argparse
from pathlib import Path
from .common import *


def build(campaign_path,output):
    from .controller import authorize,enumerate_units
    from .schema import validate
    campaign=read(campaign_path)
    from .governance import check
    check(campaign_path)
    cohort=read(campaign['cohort']);units=read(campaign['unit_manifest'])['units'];results=[];unexecuted=[]
    root=Path(campaign['output'])
    for u in units:
        path=root/u['unit_id'];completion=path/'completion.json'
        if not completion.exists():unexecuted.append(u);continue
        record=read(completion)
        for a in record['artifacts']:
            if sha(a['path'])!=a['sha256']:raise ValueError('Completed raw artifact missing or changed')
        result=path/('result.json' if record['status']=='COMPLETED' else 'failed_result.json')
        row=validate(read(result))
        if (row['unit_id'],row['subject_id'],row['family'],row['seed'],row['requested_rate'])!=(u['unit_id'],u['subject_id'],u['family'],u['seed'],u['rate']):
            raise ValueError('Result identity does not match approved design')
        results.append(dict(path=str(result),sha256=sha(result)))
    index=dict(scope='APPROVED_FINAL',campaign=campaign,campaign_path=str(Path(campaign_path).resolve()),campaign_manifest_sha256=sha(campaign_path),
        expected_subjects=[dict(family=s['benchmark_family'],subject_id=s['subject_identifier'],configuration=configuration(s)) for s in cohort['subjects']],
        results=results,unexecuted_units=unexecuted,planned_units=len(units),complete_campaign=not unexecuted)
    create(output,index);return index


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--output',required=True);a=p.parse_args();build(a.campaign,a.output)
