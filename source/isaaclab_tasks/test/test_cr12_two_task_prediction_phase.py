"""Real installed launch closure and source geometry; SYNTHETIC CPU ports only.

The initial proposal is made while runtime bookkeeping is ARM_ADMISSION, but
its already-published session owns ARM_POSITIONING. This is the path omitted
by earlier integration fixtures that replaced the prediction geometry callable.
"""
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import copy
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_lifecycle_reconnection_bridge as canonical_q
from test_cr12_arm_positioning_adapter import adapter_fixture,context
from test_cr12_two_task_control_continuation import completed_session_fixture,start_transport
import run_cr12_mounted_transfer as mounted
import _cr12_two_task_continuation_profile as n2
import _cr12_lifecycle_reconnection_profile as n1
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_transport_envelope import load_cr12_geometry
from _cr12_arm_positioning_session import controller_state
from _cr12_native_time import NATIVE_DT
from _cr12_two_task_fixture import station,world_goal
from _cr12_mobile_base import se2_pose


def geometry_context(model):
    geometry=load_cr12_geometry()
    colliders=[dict(body=p.body,path='/SYNTHETIC/'+str(i)+'/'+p.name,
        local_bbox_min=list(p.lower),local_bbox_max=list(p.upper))
        for i,p in enumerate(geometry.collision_parts)]
    return dict(model=model,geometry={'colliders':colliders},
        info={'colliders':colliders},envelope_geometry=geometry)


def actual_launch_closure(f,profile,*,runtime_phase,runtime=None):
    """Replace only the App/scene runner; use its actual prediction closure."""
    if runtime is None:
        runtime=SimpleNamespace(backend=f.adapter,arm_profile=profile,arm_phase=runtime_phase,
            _guard=f.guard,emit=f.rows.append,clock=lambda:context(f)['clock'])
    resources=dict(demo=SimpleNamespace(context=geometry_context(f.adapter.model)))
    def runtime_constructor(**kwargs):
        runtime.predicted_geometry_check=kwargs['predicted_geometry_check']
        runtime.geometry_check=kwargs['geometry_check']
        return runtime
    def cpu_runner(*args,**kwargs):
        resources['runtime']=kwargs['runtime_class']()
    with patch.object(mounted.minimal,'run_candidate',side_effect=cpu_runner):
        mounted.run_mounted(None,None,None,None,resources,candidate_contract=profile,
            runtime_type=runtime_constructor,adapter_type=object)
    return runtime


class PredictionPhaseRegressionTests(unittest.TestCase):
    def test_actual_begin_arm_prediction_uses_session_phase_during_admission(self):
        for profile in (n2,n1):
            with self.subTest(profile=profile.CANDIDATE):
                f,s,kwargs=adapter_fixture(profile=profile.CANDIDATE)
                runtime=actual_launch_closure(f,profile,runtime_phase='ARM_ADMISSION')
                observations=[]
                def prediction(sample,qcmd):
                    self.assertEqual(runtime.arm_phase,'ARM_ADMISSION')
                    self.assertEqual(f.adapter.arm_session.phase,'ARM_POSITIONING')
                    checked=ArmPositioningRuntime._prediction(runtime,sample,qcmd)
                    observations.append(checked)
                    return checked
                kwargs['predicted_guard']=prediction
                transfer=f.adapter.begin_arm(s,**kwargs)
                self.assertEqual(len(observations),1)
                self.assertEqual(observations[0]['status'],'PASS')
                self.assertEqual([r['label'] for r in observations[0]['samples']],['midpoint','endpoint'])
                self.assertEqual(observations[0]['physics_operations'],0)
                self.assertFalse(observations[0]['contact_proven'])
                self.assertEqual(f.adapter.arm_session.controller.generation,0)
                self.assertIsNone(f.adapter.arm_session.pending)
                self.assertEqual(f.adapter.arm_transactions,0)
                self.assertEqual(f.adapter.arm_counts['position']['attempted'],0)
                self.assertEqual(f.adapter.arm_counts['velocity']['attempted'],0)

    def test_transport_keeps_actual_joint_hold_geometry_and_source_guards(self):
        value=completed_session_fixture();f=value.f;s=value.sample
        start_transport(value)
        runtime=actual_launch_closure(f,n2,runtime_phase='TRANSPORT_JOINT_HOLD')
        checked=ArmPositioningRuntime._prediction(runtime,s,s['q'].copy())
        self.assertEqual(checked['status'],'PASS')
        self.assertEqual(checked['execution_phase'],'TRANSPORT_JOINT_HOLD')
        self.assertEqual(len(checked['transport_envelope_samples']),2)
        for row in checked['samples']+checked['transport_envelope_samples']:
            self.assertTrue(row['evidence']['original_envelope']['contained'])
            self.assertNotEqual(row['evidence']['original_envelope'].get('disposition'),'ACTIVE_DIAGNOSTIC')
        self.assertEqual(f.adapter.arm_session.phase,'TRANSPORT_JOINT_HOLD')

    def test_current_root_body_mismatch_is_still_rejected_before_any_target(self):
        f,s,kwargs=adapter_fixture(profile=n2.CANDIDATE)
        runtime=actual_launch_closure(f,n2,runtime_phase='ARM_ADMISSION')
        kwargs['predicted_guard']=lambda sample,qcmd:ArmPositioningRuntime._prediction(runtime,sample,qcmd)
        f.adapter.begin_arm(s,**kwargs)
        invalid=copy.deepcopy(s);invalid['root_pose']=np.asarray(invalid['root_pose']).copy()
        invalid['root_pose'][2,3]+=.01
        with self.assertRaises(ReferenceFailure) as failure:
            ArmPositioningRuntime._prediction(runtime,invalid,np.asarray(s['q']).copy())
        self.assertEqual(failure.exception.category,'ARM_PREDICTED_GEOMETRY_FAILURE')
        self.assertIn('Current root/agv identity exceeds unchanged native guard',
            failure.exception.details['samples'][0]['problems'])
        self.assertEqual(f.adapter.arm_transactions,0)
        self.assertEqual(f.adapter.arm_session.controller.generation,0)

    def test_same_entry_closure_routes_real_second_retarget_session(self):
        value=completed_session_fixture();f=value.f;s=value.sample;session=value.session
        start_transport(value)
        runtime=actual_launch_closure(f,n2,runtime_phase='TRANSPORT_JOINT_HOLD')
        closure=runtime.predicted_geometry_check;controller=session.controller
        generation=controller.generation
        # Explicit SYNTHETIC 903-feedback arrival state. This case tests the
        # actual retarget/closure route, not transport dynamics or 903 updates.
        session.commits+=903;session.feedback_count+=903
        controller.generation+=903;session.expected_controller=controller_state(controller)
        f.fx.tick=session.c0+session.feedback_count;f.fx.time=f.fx.tick*NATIVE_DT
        s=copy.deepcopy(s);s['clock']=[f.fx.tick,f.fx.time]
        s['root_pose']=se2_pose(*station(1));s['carrier']['pose']=s['root_pose'].copy()
        s['carrier']['clock']=list(s['clock'])
        s['body_poses']=session.model.forward(s['q'],s['root_pose'])
        s['jacobian']=session.model.jacobians(s['q'],s['root_pose'],s['com_local'][-1])[1]
        session.last_feedback=copy.deepcopy(session.last_feedback)
        session.last_feedback.update(clock=list(s['clock']),command_id=session.feedback_count)
        source_ref=dict(event='SYNTHETIC_903_FEEDBACK_ARRIVAL',clock=list(s['clock']))
        session.retarget_positioning(s,context=context(f),source_ref=source_ref)
        runtime.arm_phase=session.phase
        command=session.prepare(s,context=context(f),source_ref=source_ref)
        checked=ArmPositioningRuntime._prediction(runtime,s,command['proposal'].q)
        self.assertIs(runtime.predicted_geometry_check,closure)
        self.assertIs(session.controller,controller)
        self.assertEqual(controller.generation,generation+903)
        self.assertEqual(session.phase,'ARM_POSITIONING')
        np.testing.assert_array_equal(session.goal,world_goal(1))
        self.assertEqual(checked['status'],'PASS')
        self.assertTrue(all(row['evidence']['original_envelope']['disposition']=='ACTIVE_DIAGNOSTIC'
            for row in checked['samples']))
        self.assertEqual(command['evidence']['command_id'],generation+904)
        self.assertEqual(f.adapter.arm_transactions,0)

    def test_illegal_session_phase_and_missing_current_geometry_source_reject(self):
        for damage in ('illegal_phase','missing_root_source'):
            with self.subTest(damage=damage):
                f,s,kwargs=adapter_fixture(profile=n2.CANDIDATE)
                runtime=actual_launch_closure(f,n2,runtime_phase='ARM_ADMISSION')
                kwargs['predicted_guard']=lambda actual,qcmd:ArmPositioningRuntime._prediction(runtime,actual,qcmd)
                f.adapter.begin_arm(s,**kwargs)
                invalid=copy.deepcopy(s)
                if damage=='illegal_phase':f.adapter.arm_session.phase='UNAUTHORIZED_PHASE'
                else:invalid.pop('root_pose')
                with self.assertRaises(ReferenceFailure) as caught:
                    ArmPositioningRuntime._prediction(runtime,invalid,np.asarray(s['q']).copy())
                self.assertEqual(caught.exception.category,'ARM_PREDICTED_GEOMETRY_FAILURE')
                self.assertTrue(all(row['status']=='NOT_ESTABLISHED' for row in caught.exception.details['samples']))
                self.assertEqual(f.adapter.arm_transactions,0)
                self.assertEqual(f.adapter.arm_session.controller.generation,0)


if __name__=='__main__':unittest.main(verbosity=2)
