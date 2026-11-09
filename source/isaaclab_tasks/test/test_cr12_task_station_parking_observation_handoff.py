"""CPU-only analysis port tests. Every fixture is SYNTHETIC, never native proof."""
from pathlib import Path
import copy
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _cr12_pose_control as pc
import _cr12_task_station_planar_handoff as h
import _cr12_parking_observation_contract as observation
import _cr12_acceleration_diagnostic_contract as acceleration
from test_cr12_task_station_planar_handoff import fixture as legacy_fixture


def fixture(b=2):
    sample, kw, original = legacy_fixture(b)
    stamp = sample['clock']; first = [b+903,(b+903)*h.H]
    sample['root_link_velocity_w'][0] = sample['root_com_velocity_w'][0] = 2e-4
    sample['body_link_velocity_w'][:,0] = sample['body_com_velocity_w'][:,0] = 2e-4
    sample['carrier'].update(com_local_xyz_xyzw=np.array([0.,0.,0.,0.,0.,0.,1.]),
        com_velocity_w=np.zeros(6))
    kw['request'] = h.make_fixture_request(kw['model'],'CPU_ONLY',profile=observation.PROFILE)
    kw['joint_limits'] = pc.JOINT_LIMITS.copy()
    kw['context']['owner']['owner_token'] = kw['source_receipt']['owner_token'] = stamp[0]
    kw['parking'] = observation.initial_state()
    failure = dict(row=903,clock=first,failures=[dict(gate='root_parking_linear_mps',value=2e-4,limit=1e-4)])
    kw['parking'].update(status='NOT_ESTABLISHED',observation_status='PARKING_OBSERVATION_COMPLETE',
        observed_count=121,attempted_count=121,observed_complete=True,qualified_count=0,count=0,
        all_samples_pass=False,passed=False,first_clock=first,last_clock=stamp.copy(),
        last_observed_clock=stamp.copy(),first_speed_failure=failure,first_failure=copy.deepcopy(failure))
    targets=kw['drive_targets']
    targets.update(clock=stamp.copy(),context=copy.deepcopy(kw['context']))
    for name in ('position','velocity'):
        targets[name].update(before_clock=stamp.copy(),after_clock=stamp.copy(),
            context_before=copy.deepcopy(kw['context']),context_after=copy.deepcopy(kw['context']))
    interval=dict(event='task_station_planar_acceleration_interval',journal_sequence=99999,row=1023,clock=stamp.copy())
    kw['source_receipt']['acceleration'] = dict(profile=observation.PROFILE,
        policy=acceleration.RECORD_MODEL_BUDGET_EVENT,policy_version=acceleration.VERSION,interval_ref=interval,
        disposition='MEASURED_AND_DURABLY_RECORDED_NOT_ASSERTED_WITHIN_BUDGET')
    kw['acceleration_diagnostics'] = dict(schema=acceleration.SUMMARY_SCHEMA,profile=observation.PROFILE,
        policy_version=acceleration.VERSION,attempt_id='CPU_ONLY',observed_interval_count=1023,
        durable_interval_count=1023,model_consistency='DEVIATION',event_count=2,
        first_model_deviation={'row':470,'synthetic':True},last_interval_ref=copy.deepcopy(interval))
    return sample,kw,original


class ParkingObservationAnalysisTests(unittest.TestCase):
    def test_complete_observation_without_park_exports_no_authority(self):
        for b in (2,4):
            with self.subTest(b=b):
                s,k,original=fixture(b); before=h.digest(dict(sample=s,kwargs={n:v for n,v in k.items() if n!='model'}))
                with patch.object(h,'export_readonly_handoff',side_effect=AssertionError('Old PARK export forbidden')):
                    result=h.export_readonly_analysis(s,**k)
                self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
                self.assertEqual(result['preview']['status'],'CPU_PREVIEW_ACCEPTED')
                self.assertFalse(result['snapshot']['parking']['passed'])
                self.assertTrue(result['snapshot']['parking']['observed_complete'])
                self.assertEqual(result['snapshot']['acceleration_diagnostics']['model_consistency'],'DEVIATION')
                self.assertEqual(result['snapshot']['acceleration_diagnostics']['event_count'],2)
                self.assertEqual(result['use'],'READONLY_ANALYSIS')
                self.assertEqual(result['control_authority'],'NONE')
                self.assertFalse(result['actual_arm_enable'])
                self.assertEqual(result['commit_calls'],0)
                self.assertEqual(original.generation,0)
                self.assertEqual(before,h.digest(dict(sample=s,kwargs={n:v for n,v in k.items() if n!='model'})))
                preview=result['preview']; actual=preview['actual_q_reference_proposal']
                np.testing.assert_array_equal(actual['q_cmd'],k['controller']['previous'])
                self.assertNotEqual(actual['q_cmd'],s['q'].tolist())
                self.assertNotEqual(actual['q_cmd'],k['frozen_targets']['position'][0])
                self.assertEqual(preview['dls']['reference_point']['reference_point'],'com')
                self.assertEqual(preview['dls']['com_conversion_count'],1)
                self.assertEqual(preview['dls']['mapping']['arm_columns'],list(range(6,12)))
                self.assertFalse(preview['dls']['base_columns_used'])
                self.assertFalse(preview['dls']['base_twist_compensation'])
                self.assertEqual(preview['reference_time_s'],pc.DT)
                self.assertEqual(preview['native_h_s'],h.H)
                self.assertEqual(h.goal_digest(result['snapshot']['fixed_world_goal']),h.GOAL_SHA256)
                accepted=h.validate_analysis_consumption(result['snapshot'],sample=s,request=k['request'],
                    controller=k['controller'],source_receipt=k['source_receipt'],context=k['context'])
                self.assertEqual(accepted['status'],'SAME_BOUNDARY_READONLY_ANALYSIS_ACCEPTED')

    def test_source_failures_are_not_preview_omissions(self):
        changes={
            'incomplete_observation':lambda s,k:k['parking'].update(observed_count=120),
            'hard_failure':lambda s,k:k['parking'].update(first_hard_failure={'gate':'contact'}),
            'sliding_window':lambda s,k:k['parking'].update(first_clock=[906,906*h.H]),
            'stale_observation':lambda s,k:k['parking'].update(last_observed_clock=[1024,1024*h.H]),
            'clear_first_speed':lambda s,k:k['parking'].update(first_speed_failure=None),
            'false_qualification':lambda s,k:k['parking'].update(passed=True),
            'pending':lambda s,k:k.update(pending_target=902),
            'unconsumed':lambda s,k:k['last_target'].update(consumed=False),
            'wrong_last_target':lambda s,k:k['last_target'].update(target_index=901),
            'not_terminal':lambda s,k:s['clock'].__setitem__(0,1024),
            'commanded_actual':lambda s,k:s.update(source='command_cache'),
            'missing_jacobian':lambda s,k:s.pop('jacobian'),
            'missing_com':lambda s,k:s['carrier'].pop('com_velocity_w'),
            'nonfinite_actual':lambda s,k:s['q'].__setitem__(0,np.nan),
            'source_receipt':lambda s,k:k['source_receipt']['checks'].remove('contacts'),
            'owner':lambda s,k:k['context']['owner'].update(owner_token=4),
            'view':lambda s,k:k['context'].update(view_identity={}),
            'controller_reanchor':lambda s,k:k['controller'].update(initial_q=s['q'].tolist()),
            'wrong_previous':lambda s,k:k['controller']['previous'].__setitem__(0,.002),
            'stale_target':lambda s,k:k['drive_targets']['position'].update(after_clock=[1024,1024*h.H]),
            'target_changed':lambda s,k:k['drive_targets']['position']['packet']['values'][0].__setitem__(0,.001),
            'wrong_goal':lambda s,k:k['request']['task']['world_goal'][0].__setitem__(3,0.),
            'wrong_profile':lambda s,k:k['request'].update(profile=h.PROFILE),
            'source_wrong_policy':lambda s,k:k['source_receipt']['acceleration'].update(policy=acceleration.STOP_ON_MODEL_BUDGET),
            'stale_acceleration_ref':lambda s,k:k['source_receipt']['acceleration']['interval_ref'].update(row=1022),
        }
        for name,change in changes.items():
            with self.subTest(name=name):
                s,k,_=fixture();change(s,k)
                with self.assertRaises(h.AnalysisSourceError):h.export_readonly_analysis(s,**k)

    def test_preview_only_missing_inputs_preserve_snapshot_and_observation(self):
        for key in ('model','joint_limits'):
            with self.subTest(key=key):
                s,k,_=fixture();k[key]=None
                result=h.export_readonly_analysis(s,**k)
                self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
                self.assertEqual(result['preview']['status'],'CPU_PREVIEW_MISSING_INPUT')
                self.assertEqual(result['preview']['missing_inputs'],[key])
                self.assertTrue(result['snapshot']['parking']['observed_complete'])
                self.assertFalse(result['snapshot']['parking']['passed'])
                self.assertEqual(result['snapshot']['snapshot_sha256'],h.digest({n:v for n,v in result['snapshot'].items() if n!='snapshot_sha256'}))

    def test_preview_refusal_and_error_do_not_erase_snapshot(self):
        cases=[(pc.CommandIntegrator,'propose',pc.PoseCheckError('COMMAND_REJECTED','Synthetic refusal'),'CPU_PREVIEW_REJECTED'),
               (h,'numpy_dls_actual',RuntimeError('Synthetic implementation failure'),'CPU_PREVIEW_ERROR')]
        for owner,name,error,status in cases:
            with self.subTest(status=status):
                s,k,_=fixture()
                with patch.object(owner,name,side_effect=error):result=h.export_readonly_analysis(s,**k)
                self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
                self.assertEqual(result['preview']['status'],status)
                self.assertEqual(result['snapshot']['snapshot_sha256'],h.digest({n:v for n,v in result['snapshot'].items() if n!='snapshot_sha256'}))
                self.assertTrue(result['snapshot']['parking']['observed_complete'])
                self.assertFalse(result['actual_arm_enable'])

    def test_analysis_replica_cannot_commit_or_reanchor(self):
        s,k,original=fixture()
        replica=h.reconstruct_original_integrator(k['controller'],k['joint_limits'],analysis_only=True)
        self.assertNotEqual(hex(id(replica)),k['controller']['object_id'])
        np.testing.assert_array_equal(replica.previous,k['controller']['previous'])
        self.assertNotEqual(replica.previous.tolist(),s['q'].tolist())
        proposal=replica.propose(s['q'],s['dq'],s['q'])
        with self.assertRaises(h.HandoffError):replica.commit(proposal,proposal.q,proposal.dq)
        self.assertEqual(replica.generation,0)
        self.assertTrue(h.unchanged(replica,k['controller']))
        self.assertEqual(original.generation,0)

    def test_same_boundary_snapshot_cannot_become_control_or_stale_authority(self):
        s,k,_=fixture();packet=h.export_readonly_analysis(s,**k)['snapshot']
        for field in ('sample','request','controller','source_receipt','context'):
            with self.subTest(field=field):
                values=dict(sample=copy.deepcopy(s),**{n:copy.deepcopy(k[n]) for n in ('request','controller','source_receipt','context')})
                values[field]['changed']='SYNTHETIC stale input'
                with self.assertRaises(h.HandoffError):h.validate_analysis_consumption(packet,**values)
        for key,value in [('actual_arm_enable',True),('control_authority','EXECUTE'),('use','CONTROL')]:
            with self.subTest(key=key):
                altered=copy.deepcopy(packet);altered[key]=value
                altered['snapshot_sha256']=h.digest({n:v for n,v in altered.items() if n!='snapshot_sha256'})
                with self.assertRaises(h.HandoffError):h.validate_analysis_consumption(altered,sample=s,request=k['request'],
                    controller=k['controller'],source_receipt=k['source_receipt'],context=k['context'])

    def test_optional_diagnostic_unknown_does_not_clear_deviation_or_veto(self):
        for value in (None,dict(model_consistency='UNKNOWN'),dict(model_consistency='DEVIATION',event_count=2,
                summary_status='UNKNOWN',first_model_deviation={'row':470,'synthetic':True})):
            with self.subTest(value=value):
                s,k,_=fixture();k['acceleration_diagnostics']=value
                result=h.export_readonly_analysis(s,**k)
                self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
                expected='UNKNOWN' if value is None else value['model_consistency']
                self.assertEqual(result['snapshot']['acceleration_diagnostics']['model_consistency'],expected)
        s,k,_=fixture();k['acceleration_diagnostics']['profile']=acceleration.PROFILE
        with self.assertRaises(h.AnalysisSourceError):h.export_readonly_analysis(s,**k)

    def test_legacy_export_keeps_park_gate_and_cannot_adopt_new_profile(self):
        s,k,_=legacy_fixture();s['root_link_velocity_w'][0]=2e-4
        with self.assertRaises(h.HandoffError):h.export_readonly_handoff(s,**k)
        s,k,_=legacy_fixture();k['request']=h.make_fixture_request(k['model'],'CPU_ONLY',profile=observation.PROFILE)
        with self.assertRaises(h.HandoffError):h.export_readonly_handoff(s,**k)


if __name__ == '__main__':
    forbidden={'omni','carb','isaacsim','isaaclab','torch','pxr','warp','cupy','cuda','usdrt'}
    if any(name.split('.')[0] in forbidden for name in sys.modules):
        raise RuntimeError('CPU analysis test imported a forbidden runtime package')
    unittest.main(verbosity=2)
