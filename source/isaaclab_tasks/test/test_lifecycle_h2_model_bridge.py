"""Two missing recovery-boundary cases over the real model and authority."""
from dataclasses import replace
import sys
import unittest

# Reuse the existing canonical pure-component package bootstrap; no Kit import.
from test_cr12_lifecycle_execution_adapter import ROOT
sys.path.insert(0,str(ROOT/'scripts/environments'))
from _lifecycle_h2_model import load_config,PositionExecutionModel
from _lifecycle_model_bridge import ModelLifecycleBridge,ModelFeedback
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import Cr12ExecutionAdapterError


def fixture():
    config=load_config();events=[]
    def emit(event,**fields):events.append(dict(event=event,**fields))
    model=PositionExecutionModel(config,'persistent_stall',emit)
    bridge=ModelLifecycleBridge(run_instance_id='h2_boundary_cpu',model_dt_s=config['model_dt_s'],
        horizon_steps=config['horizon_steps'],problem_provider=model.problem,
        on_new_binding=model.start,emit=emit)
    return config,model,bridge,events


def outcomes(model):
    return {r:a.stop_reason for r,a in enumerate(model.attempts) if a is not None and a.handoff_ready}


def finish(model,bridge,feedback,step):
    result=bridge.finish_step(feedback,outcomes(model))
    for receipt in result['receipts']:
        model.retire(receipt.binding.robot_id,step,receipt.pending.outcome)
    return result


class ModelRecoveryBoundaryTests(unittest.TestCase):
    def test_release_waits_for_actual_model_stop_and_drain(self):
        config,model,bridge,events=fixture()
        for step in range(1,config['horizon_steps']+1):
            bridge.open_step(model.eligible_pairs(step-1));model.advance(step)
            feedback=model.feedback(step,ModelFeedback)
            failing=[r for r,a in enumerate(model.attempts)
                if a is not None and a.stall_confirmed and a.phase=='STOPPING']
            if failing:
                robot=failing[0];binding=model.attempts[robot].binding
                self.assertFalse(feedback[robot].handoff_ready)
                before=bridge.current_state()
                with self.assertRaises(Cr12ExecutionAdapterError) as caught:
                    bridge.adapter.record_model_result(feedback[robot],outcome='cancelled')
                self.assertEqual(caught.exception.failure_code,'model_teardown')
                self.assertIsNone(bridge.adapter.pending_result(robot))
                self.assertEqual(bridge.current_state(),before)
                finish(model,bridge,feedback,step)
                self.assertEqual(bridge.current_state()['ownership'][0][binding.task_id],robot)
                assigned=bridge.open_step(model.eligible_pairs(step))
                self.assertIs(assigned[robot],binding)
                self.assertFalse(any(b is not None and b.robot_id!=robot
                    and b.task_id==binding.task_id for b in assigned))
                model.advance(step+1);feedback=model.feedback(step+1,ModelFeedback)
                self.assertFalse(feedback[robot].handoff_ready)
                finish(model,bridge,feedback,step+1)
                self.assertEqual(bridge.current_state()['ownership'][0][binding.task_id],robot)
                self.assertTrue(any(e['event']=='FailureConfirmed' for e in events))
                return
            finish(model,bridge,feedback,step)
        self.fail('Fixed model did not produce the expected reachable teardown boundary')

    def test_old_attempt_cannot_complete_after_real_release_and_new_claim(self):
        config,model,bridge,events=fixture();old=None
        for step in range(1,config['horizon_steps']+1):
            bindings=bridge.open_step(model.eligible_pairs(step-1))
            successors=[] if old is None else [b for b in bindings if b is not None
                and b.task_id==old.binding.task_id and b is not old.binding]
            model.advance(step);feedback=model.feedback(step,ModelFeedback)
            if successors:
                current=successors[0]
                self.assertNotEqual(current.attempt_id,old.binding.attempt_id)
                self.assertNotEqual(current.claim_token,old.binding.claim_token)
                # A delayed payload can claim completion, but its old binding
                # must be rejected before any new-attempt pending/result exists.
                late=replace(old,step=step,time_s=step*config['model_dt_s'],remaining_work=0.)
                before=bridge.current_state()
                with self.assertRaises(Cr12ExecutionAdapterError) as caught:
                    bridge.adapter.record_model_result(late,outcome='completed')
                self.assertEqual(caught.exception.failure_code,'model_attempt')
                self.assertEqual(bridge.current_state(),before)
                self.assertIsNone(bridge.adapter.pending_result(old.binding.robot_id))
                finish(model,bridge,feedback,step)
                self.assertFalse(any(any(row) for row in bridge.current_state()['cumulative_failed_pairs'][0]))
                return
            result=bridge.finish_step(feedback,outcomes(model))
            for receipt in result['receipts']:
                if receipt.pending.outcome=='cancelled':old=feedback[receipt.binding.robot_id]
                model.retire(receipt.binding.robot_id,step,receipt.pending.outcome)
        self.fail('Fixed model did not produce a real Release/new Claim boundary')


if __name__=='__main__':unittest.main()
