"""Check inherited wall endpoints before qualification and runtime dispatch."""
from datetime import datetime,timezone
from tools.final_grid_v2.common import SafetyError,read

def check_start(c):
    lineage=read(c['deadline_lineage']); controls=read(c['execution_controls'])
    reserve=controls['whole_unit_seconds']+controls['verifier_seconds']+2*controls['cleanup_seconds']+controls['administrative_seconds']
    now=datetime.now(timezone.utc)
    ends=[(lineage.get('campaign_end_utc'),reserve+controls['final_reconciliation_seconds'])]
    ends.extend((end,reserve) for end in lineage.get('stage_end_utc',{}).values())
    for end,required in ends:
        if end and (datetime.fromisoformat(end)-now).total_seconds()<=required:
            raise SafetyError('Inherited study/stage deadline reserve exhausted')
