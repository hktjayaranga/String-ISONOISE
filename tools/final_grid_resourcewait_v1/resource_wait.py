"""Bounded waiting exclusively before a new unit intent, never around a worker.

No exceptions from authorization, journaling, deadlines, or unknown host values
are caught. Only explicit threshold comparisons admit a resource wait.
"""
import time
from tools.final_grid_v2.common import SafetyError, require
from tools.final_grid_v2.resources import compare_health, check_health

POLICY = dict(version='boundary-resource-wait-1', interval_seconds=60,
              per_boundary_seconds=1800, total_campaign_seconds=86400,
              permitted_boundary='BEFORE_UNIT_INTENT_ONLY', thresholds='UNCHANGED',
              deadlines='CONTINUE_ELAPSING', retries=False)

def shortages(sample, controls, initial=True):
    limits={'available_memory_bytes':controls['start_available_memory_bytes'] if initial else controls['run_available_memory_bytes'],
            'free_disk_bytes':controls['min_free_disk_bytes'], 'free_inodes':controls['min_free_inodes']}
    return [dict(resource=k,measured=sample[k],required=v) for k,v in limits.items() if sample[k]<v]

def wait_ready(*, sample, authorize, reserve, idle, event, controls, policy,
               state, unit_id, reference, clock=time.monotonic, sleep=time.sleep):
    require(policy==POLICY,'Unapproved resource wait policy')
    started=clock(); waiting=False
    while True:
        administrative_started=clock()
        authorize(); reserve(); idle()
        observation=sample()
        # No new OOM event or boot change is eligible for waiting.  The baseline
        # is taken after prior worker/auditor cleanup; their local attribution is
        # handled by the unchanged supervisor and independent failure auditor.
        compare_health(reference,observation,0)
        failures=shortages(observation,controls)
        event('BOUNDARY_RESOURCES',unit_id=unit_id,phase='BEFORE_INTENT',sample=observation,failures=failures)
        if clock()-administrative_started>controls['administrative_seconds']:
            raise SafetyError('Administrative resource gate deadline exceeded')
        if waiting and (clock()-started>policy['per_boundary_seconds'] or state['wait_seconds']>policy['total_campaign_seconds']):
            event('RESOURCE_WAIT_EXPIRED',unit_id=unit_id,wait_seconds=clock()-started,total_wait_seconds=state['wait_seconds'],failures=failures)
            raise SafetyError('Approved resource waiting allowance exhausted')
        if not failures:
            if waiting:event('RESOURCE_RECOVERED',unit_id=unit_id,wait_seconds=clock()-started,sample=observation)
            return observation
        if observation['available_memory_bytes']<controls['run_available_memory_bytes']:
            raise SafetyError('Runtime reserve violated at idle boundary: '+str(failures))
        elapsed=clock()-started
        remaining=min(policy['per_boundary_seconds']-elapsed,
                      policy['total_campaign_seconds']-state['wait_seconds'])
        if remaining<policy['interval_seconds']:
            event('RESOURCE_WAIT_EXPIRED',unit_id=unit_id,wait_seconds=elapsed,total_wait_seconds=state['wait_seconds'],failures=failures)
            raise SafetyError('Approved resource waiting allowance exhausted')
        reserve(policy['interval_seconds'])
        event('RESOURCE_WAIT',unit_id=unit_id,seconds=policy['interval_seconds'],failures=failures)
        waiting=True; before=clock();sleep(policy['interval_seconds'])
        state['wait_seconds']+=clock()-before

def check_running_boundary(sample, controls, event, unit_id):
    failures=shortages(sample,controls,initial=False)
    event('BOUNDARY_RESOURCES',unit_id=unit_id,phase='AFTER_AUDIT',sample=sample,failures=failures)
    check_health(sample,controls,initial=False)

class VirtualBoundary:
    """Explicit /tmp fixture only; never constructed for production campaigns."""
    def __init__(self,samples):self.samples=samples;self.index=0;self.time=0
    def sample(self):
        value=self.samples[min(self.index,len(self.samples)-1)];self.index+=1;return value
    def clock(self):return self.time
    def sleep(self,seconds):self.time+=seconds
