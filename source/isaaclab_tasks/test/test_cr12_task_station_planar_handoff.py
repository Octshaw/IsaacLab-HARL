"""New read-only project port; explicit synthetic inputs, never native evidence."""
from pathlib import Path
import copy
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_pose_control as pc
import _cr12_mobile_base as mobile
import _cr12_task_station_planar_handoff as h
import _cr12_identifiable_translation_contract as old


def fixture(b=2):
    model = pc.KinematicModel.from_derived_urdf(mobile.DEFAULT_URDF)
    base = mobile.se2_pose(.3, 0., .053, np.pi/12)
    q = np.array([.001, .0001, -.0002, .0003, .001, -.0001])
    com = np.tile([.01, .02, .03], (7, 1))
    identity = dict(body_paths=['/World/CR12/'+n for n in pc.BODY_NAMES],
        joint_paths=['/World/CR12/'+n for n in pc.JOINT_NAMES], fixed_base=False,
        body_indices=list(range(7)), joint_indices=list(range(6)),
        robot_object_id=123, view_object_id=456)
    clock = [b+1023, (b+1023)*h.H]
    sample = dict(clock=clock, source='independent_native_getters', layout='carrier_floating',
        identity=identity, q=q, dq=np.zeros(6), root_pose=base,
        root_link_velocity_w=np.zeros(6), root_com_velocity_w=np.zeros(6),
        body_poses=model.forward(q, base), body_link_velocity_w=np.zeros((7,6)),
        body_com_velocity_w=np.zeros((7,6)), com_local=com,
        jacobian=model.jacobians(q, base, com[-1])[1],
        carrier=dict(pose=base.copy(), link_velocity_w=np.zeros(6), clock=clock))
    original = pc.CommandIntegrator(np.full(6, .00005))
    state = dict(object_id=hex(id(original)), initial_q=original.initial_q.tolist(),
        previous=original.previous.tolist(), trust_radians=original.trust_radians.tolist(), generation=0)
    evidence = dict(status='COMPLETE', comparison=dict(status='SAMPLED_NATIVE_TARGETS_MATCH_SOURCE'),
                    mapping={'fixture':'synthetic'}, native_mapping_metadata={'fixture':'synthetic'}, identity=identity)
    for kind, api, unit in [('position','get_dof_position_targets','radian'),('velocity','get_dof_velocity_targets','radian/second')]:
        evidence[kind] = dict(valid=True, api=api, unit=unit,
            packet=dict(values=[[0.]*6], descriptor=dict(shape=[1,6],dtype='float32',device='cpu',type='numpy.ndarray')))
    first = [b+903, (b+903)*h.H]
    receipt = dict(clock=clock, identity=identity, phase='OUTSIDE_STEP', pending=0,
        owner_token=1025, checks=sorted(old.REQUIRED_SOURCE_CHECKS))
    runtime_clock = dict(pre_count=clock[0],post_count=clock[0],completed_time_s=clock[1],
                         phase='OUTSIDE_STEP',pending=0)
    context = dict(clock=runtime_clock, identity={'stage':'synthetic'}, view_identity={'view':456},
        owner=dict(owner_token=1025, clock=copy.deepcopy(runtime_clock)))
    return sample, dict(model=model, request=h.make_fixture_request(model, 'CPU_ONLY'),
        controller=state, initial_controller=copy.deepcopy(state), drive_targets=evidence,
        frozen_targets=old.freeze_targets(evidence), baseline_completed=b,
        last_target=dict(target_index=902, returned=True, exception=None, consumed=True,
            expected_consumption_clock=first,consumed_clock=first), pending_target=None,
        parking=dict(passed=True,count=121,first_clock=first,last_clock=clock,first_failure=None),
        source_receipt=receipt, context=context), original


class ReadonlyHandoffTests(unittest.TestCase):
    def test_same_boundary_preserves_controller_and_world_goal(self):
        for b in (2,3,4):
            with self.subTest(b=b):
                sample, kw, original = fixture(b)
                before = h.digest(dict(sample=sample,controller=kw['controller']))
                with patch.object(pc.CommandIntegrator, 'commit', side_effect=AssertionError('commit forbidden')):
                    result=h.export_readonly_handoff(sample, **kw)
                self.assertEqual(result['status'],'READONLY_HANDOFF_EXPORTED')
                self.assertEqual(result['preview']['status'],'ARM_CPU_PREVIEW_ACCEPTED')
                self.assertFalse(result['actual_arm_enable'])
                self.assertEqual(original.generation,0)
                self.assertEqual(before,h.digest(dict(sample=sample,controller=kw['controller'])))
                p=result['preview']['actual_q_reference_proposal']
                np.testing.assert_array_equal(p['q_cmd'],kw['controller']['previous'])
                np.testing.assert_array_equal(p['dq_cmd'],np.zeros(6))
                self.assertNotEqual(p['q_cmd'],sample['q'].tolist())
                self.assertEqual(h.goal_digest(result['snapshot']['fixed_world_goal']),h.GOAL_SHA256)
                self.assertEqual(h.validate_handoff_consumption(result['snapshot'],sample=sample,
                    request=kw['request'],controller=kw['controller'],source_receipt=kw['source_receipt'],
                    context=kw['context'])['status'],'SAME_BOUNDARY_READONLY_INPUT_ACCEPTED')

    def test_fresh_data_and_complete_window_required(self):
        changes = {
            'one_sample': lambda s,k:k['parking'].update(count=1),
            'sliding_window': lambda s,k:k['parking'].update(first_clock=[906,906*h.H]),
            'failed_prefix': lambda s,k:k['parking'].update(first_failure={'row':904}),
            'pending': lambda s,k:k.update(pending_target=902),
            'unconsumed': lambda s,k:k['last_target'].update(consumed=False),
            'wrong_last_index': lambda s,k:k['last_target'].update(target_index=901),
            'clock_1ns': lambda s,k:s['clock'].__setitem__(1,s['clock'][1]+1e-9),
            'command_cache': lambda s,k:s.update(source='command_cache'),
            'view_generation': lambda s,k:k['context'].update(view_identity={}),
            'owner_token': lambda s,k:k['context']['owner'].update(owner_token=5),
            'runtime_clock_list': lambda s,k:k['context'].update(clock=s['clock']),
            'runtime_clock_stale': lambda s,k:k['context']['clock'].update(post_count=1024),
            'runtime_clock_pending': lambda s,k:k['context']['clock'].update(pending=1),
            'root_restarts': lambda s,k:s['root_link_velocity_w'].__setitem__(0,1.01e-4),
            'carrier_restarts': lambda s,k:s['carrier']['link_velocity_w'].__setitem__(4,1.01e-4),
            'actual_station_530um': lambda s,k:s['body_poses']['agv'].__setitem__((0,3),.30053),
            'request_change': lambda s,k:k['request'].update(attempt_id='changed'),
            'world_goal_shift': lambda s,k:k['request']['task']['world_goal'][0].__setitem__(3,0.),
            'controller_generation': lambda s,k:k['controller'].update(generation=1),
            'controller_reanchor': lambda s,k:k['controller'].update(initial_q=s['q'].tolist()),
            'controller_previous': lambda s,k:k['controller']['previous'].__setitem__(0,.001),
            'native_target_changed': lambda s,k:k['drive_targets']['position']['packet']['values'][0].__setitem__(0,.001),
            'source_check_missing': lambda s,k:k['source_receipt']['checks'].remove('jacobian'),
        }
        for name, change in changes.items():
            with self.subTest(name=name):
                s,k,_=fixture(); change(s,k)
                with self.assertRaises(h.HandoffError):h.export_readonly_handoff(s,**k)

    def test_preview_rejection_does_not_erase_export_or_park(self):
        sample,kw,_=fixture()
        with patch.object(pc.CommandIntegrator,'propose',side_effect=pc.PoseCheckError('COMMAND_REJECTED','CPU injected refusal')):
            result=h.export_readonly_handoff(sample,**kw)
        self.assertEqual(result['status'],'READONLY_HANDOFF_EXPORTED')
        self.assertEqual(result['preview']['status'],'ARM_PREVIEW_REJECTED')
        self.assertTrue(result['snapshot']['parking']['passed'])
        self.assertFalse(result['actual_arm_enable'])

    def test_token_rejects_new_actual_request_or_generation(self):
        sample,kw,_=fixture(); packet=h.export_readonly_handoff(sample,**kw)['snapshot']
        for field in ('sample','request','controller','source_receipt','context'):
            with self.subTest(field=field):
                values=dict(sample=copy.deepcopy(sample),**{n:copy.deepcopy(kw[n]) for n in ('request','controller','source_receipt','context')})
                values[field]['changed']='CPU counterexample'
                with self.assertRaises(h.HandoffError):h.validate_handoff_consumption(packet,**values)
        packet['fixed_world_goal'][0][3] += .001
        with self.assertRaises(h.HandoffError):h.validate_handoff_consumption(packet,sample=sample,
            request=kw['request'],controller=kw['controller'],source_receipt=kw['source_receipt'],context=kw['context'])

    def test_original_target_definition_cannot_change(self):
        model=pc.KinematicModel.from_derived_urdf(mobile.DEFAULT_URDF)
        with patch.object(mobile.MobileBasePlan,'world_goal_sha256',property(lambda self:'wrong'),create=True):
            with self.assertRaises((h.HandoffError,AttributeError)):
                h.make_fixture_request(model,'CPU_ONLY')


if __name__=='__main__':unittest.main(verbosity=2)
