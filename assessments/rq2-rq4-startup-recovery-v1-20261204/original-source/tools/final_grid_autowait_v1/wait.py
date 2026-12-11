"""Deadline-bounded idle waits; never owns or starts a scientific worker."""
import time
from tools.final_grid_v2.common import SafetyError, require
from tools.final_grid_v2.resources import compare_health
from tools.final_grid_resourcewait_v1.resource_wait import POLICY, shortages


def wait_ready(*, sample, authorize, reserve, idle, event, controls, policy,
               state, unit_id, reference, reserve_sleep, publish=lambda **v: None,
               clock=time.monotonic, sleep=time.sleep):
    require(policy == POLICY, 'Inherited resource policy changed')
    started=clock(); waiting=False; observation=reference
    try:
        while True:
            cycle=clock()
            authorize(); reserve(); idle()
            observation=sample()
            compare_health(reference, observation, 0)
            failures=shortages(observation, controls)
            event('BOUNDARY_RESOURCES',unit_id=unit_id,phase='BEFORE_INTENT',sample=observation,failures=failures)
            if clock()-cycle > controls['administrative_seconds']:
                raise SafetyError('Administrative resource gate deadline exceeded')
            elapsed=clock()-started
            publish(status='WAITING_FOR_RESOURCES' if failures else 'READY',
                    sample=observation, failures=failures, elapsed_wait_seconds=elapsed,
                    cumulative_sleep_seconds=state['wait_seconds'],unit_id=unit_id)
            if not failures:
                if waiting:event('RESOURCE_RECOVERED',unit_id=unit_id,wait_seconds=elapsed,sample=observation)
                return observation
            # Idle RAM may be below the active-worker reserve: no worker exists.
            # After-audit and active-worker checks are deliberately untouched.
            reserve_sleep(60)
            duration=max(0,60-(clock()-cycle))
            event('RESOURCE_WAIT',unit_id=unit_id,seconds=duration,failures=failures,
                  policy='ABSOLUTE_DEADLINES_ONLY',boundary_elapsed_seconds=elapsed)
            waiting=True;before=clock();state['wait_seconds']+=duration
            try:
                sleep(max(0,cycle+60-clock()))
            finally:
                actual=clock()-before;delta=actual-duration
                state['wait_seconds']+=delta
                if delta:event('RESOURCE_WAIT_ELAPSED_ADJUSTMENT',unit_id=unit_id,seconds=delta)
    except BaseException:
        publish(status='WAIT_STOPPED',sample=observation,failures=[],
                elapsed_wait_seconds=clock()-started,
                cumulative_sleep_seconds=state['wait_seconds'],unit_id=unit_id)
        raise
