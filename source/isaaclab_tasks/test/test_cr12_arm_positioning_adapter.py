"""Production arm port tests using explicit SYNTHETIC NumPy native doubles."""
from __future__ import annotations
import copy
import importlib.abc
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).parent))
class NativeBarrier(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'omni','carb','isaacsim','isaaclab','torch','pxr','warp','cuda','cupy','usdrt'}:
            raise ImportError('SYNTHETIC CPU test forbids '+fullname)
sys.meta_path.insert(0,NativeBarrier())
import _cr12_pose_control as pc
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_arm_positioning_session import PROFILE, ArmPositioningError
from _cr12_task_station_planar_handoff import make_fixture_request, digest
from _cr12_identifiable_translation_contract import REQUIRED_SOURCE_CHECKS
from _cr12_asset_math import APPROVED_BODIES
from _cr12_native_time import NATIVE_DT
from test_cr12_mounted_numpy_adapter import Fixture, RawArt, PD
from test_cr12_mounted_drive_capture import source_fixture


def context(f):
    completed,time=f.fx.clock()
    clock=dict(pre_count=completed,post_count=completed,pending=0,completed_time_s=time,
        phase='OUTSIDE_STEP',play_generation=1)
    return dict(identity=dict(stage='SYNTHETIC_ARM_STAGE',stage_id=1,generation=1),
        view_identity=dict(simulation_view_id=hex(id(f.sim)),rigid_view_id=hex(id(f.carrier))),
        owner=dict(clock=copy.deepcopy(clock),owner_token=completed,accepted_sequence=completed),clock=clock)


def receipt(sample):
    return dict(clock=list(sample['clock']),identity=copy.deepcopy(sample['identity']),
        phase='OUTSIDE_STEP',pending=0,owner_token=sample['clock'][0],checks=sorted(REQUIRED_SOURCE_CHECKS))


def permute_joint_arrays(f):
    permutation=f.permutation
    if permutation is None:return
    for name,value in list(f.art.values.items()):
        if name.startswith('get_dof_') and name not in ('get_dof_position_targets','get_dof_velocity_targets'):
            f.art.values[name]=value[:,permutation].copy()
    jac=f.art.values['get_jacobians'].copy()
    f.art.values['get_jacobians'][:,:,:,6:]=jac[:,:,:,np.array(permutation)+6]


def adapter_fixture(*, b=2, permutation=None, profile=PROFILE):
    """Full initialize, then explicit CPU-only prefix counter fast-forward.

    The fixture does not claim to execute or qualify the original 1023 rows.
    Real begin/submit/source/feedback use the production implementation.
    """
    f=Fixture(); old=f.adapter;f.permutation=permutation
    if permutation is not None:
        names=list(f.art.shared_metatype.dof_names);paths=list(f.art.dof_paths[0])
        f.art.shared_metatype.dof_names=[names[i] for i in permutation]
        f.art.dof_paths=[[paths[i] for i in permutation]]
        permute_joint_arrays(f)
    f.arm_failure_event=None
    def record(row):
        if row['event']==f.arm_failure_event:
            raise OSError('SYNTHETIC persistence failure '+row['event'])
        f.rows.append(copy.deepcopy(row))
    a=f.adapter=ArmPositioningNumpyAdapter(f.sim,f.carrier,info=f.fx.info,model=f.fx.model,
        expected_bodies=APPROVED_BODIES,usd_bodies=f.usd_bodies,configuration=f.configuration,
        selected_pd=PD,ground_path=old.ground_path,clock=f.fx.clock,guard=f.guard,record=record,
        candidate_profile=profile)
    a.capture_context=lambda:context(f)
    f.art.shared_metatype.dof_types=[0]*6
    initial=a.initialize()['first_sample']; a.start_controller(initial)
    a.provider.read()  # Consume the initializer's actual queued sample once.
    source=source_fixture()
    for item in source['joints']:
        for prop in item['properties'].values():prop['value']=0.
    a.source_snapshot=source
    f.fx.tick=b+1023; f.fx.time=f.fx.tick*NATIVE_DT
    f.fx.q=np.array([.0001,.0003,-.0002,.00005,.0002,-.0001])
    root=np.eye(4);root[:3,:3]=pc.rotation_axis_angle([0,0,1],np.pi/12);root[:3,3]=[.3,0,.053]
    f.fx.carrier_pose=root.copy();f.fx.state(root,np.zeros(6));f.refresh_parameters();permute_joint_arrays(f)
    f.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
    f.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
    sample=a.provider.read()
    a.drive_target_samples.count=b+1022
    a.capture_drive_targets(sample)
    f.predicted=[]
    def predicted(actual,proposal):
        # Real original two-sample FK sanity; geometry-specific tests reside in
        # the runtime integration that owns the authored collision boxes.
        f.predicted.append(a.model.sanity_samples(actual['q'],proposal,actual['body_poses']['agv']))
    kwargs=dict(profile=profile,request=make_fixture_request(a.model,'SYNTHETIC_ONLY',profile=profile),
        context=context(f),source_receipt=receipt(sample),baseline_completed=b,
        predicted_guard=predicted,source_ref=dict(event='mounted_native_sample',journal_sequence=100))
    return f,sample,kwargs


def next_sample(f):
    targets={k:f.art.values[k].copy() for k in ('get_dof_position_targets','get_dof_velocity_targets')}
    f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT
    f.fx.state(f.fx.root,np.zeros(6));f.refresh_parameters();permute_joint_arrays(f);f.art.values.update(targets)
    return f.adapter.provider.read()


def submit(f,sample,kw):
    return f.adapter.submit_arm(sample,context=context(f),source_ref=kw['source_ref'],predicted_guard=kw['predicted_guard'])


class ArmPositioningAdapterTests(unittest.TestCase):
    def test_permuted_joint_columns_keep_articulation_instance_zero(self):
        f,s,kw=adapter_fixture(permutation=[3,0,5,2,1,4]);a=f.adapter
        a.begin_arm(s,**kw);tx=submit(f,s,kw)
        ids=a.provider.joint_ids
        self.assertNotEqual(list(ids),list(range(6)))
        np.testing.assert_array_equal(np.asarray(tx['position'])[0,ids],tx['model_q'])
        np.testing.assert_array_equal(np.asarray(tx['velocity'])[0,ids],tx['model_dq'])
        self.assertEqual(tx['indices'],[0]);self.assertEqual(tx['indices_dtype'],'uint32')
        sample=next_sample(f)
        self.assertEqual(a.capture_arm_targets(sample)['comparison']['status'],'MATCH_LAST_COMMITTED_COMMAND')

    def test_reused_target_buffer_is_copied_before_other_getter(self):
        original=RawArt.__getattr__
        buffer=np.zeros((1,6),np.float32)
        def get(raw,name):
            operation=original(raw,name)
            if name not in ('get_dof_position_targets','get_dof_velocity_targets'):return operation
            def read():
                buffer[:]=operation()
                return buffer
            return read
        with patch.object(RawArt,'__getattr__',get):
            f,s,kw=adapter_fixture();f.adapter.begin_arm(s,**kw);tx=submit(f,s,kw)
        np.testing.assert_array_equal(tx['readbacks']['position']['values'],tx['position'])
        np.testing.assert_array_equal(tx['readbacks']['velocity']['values'],tx['velocity'])
        self.assertEqual(tx['readbacks']['position']['descriptor']['data_address'],
                         tx['readbacks']['velocity']['descriptor']['data_address'])

    def test_real_initialize_one_way_transfer_persistent_commit_feedback(self):
        f,s,kw=adapter_fixture();a=f.adapter;before=digest(s);old=a.controller
        a.begin_arm(s,**kw);active=a.arm_session.controller
        self.assertIsNot(active,old);self.assertEqual(old.generation,0)
        tx=submit(f,s,kw)
        self.assertEqual(tx['setter_returns'],['position','velocity'])
        self.assertTrue(tx['committed']);self.assertEqual(active.generation,1)
        self.assertEqual(digest(s),before);self.assertEqual(a.robot.root_physx_view._setters,())
        sample=next_sample(f)
        a.check_arm(sample,context=context(f));targets=a.capture_arm_targets(sample)
        self.assertEqual(targets['comparison']['status'],'MATCH_LAST_COMMITTED_COMMAND')
        row=a.observe_arm(sample,context=context(f),source_ref=dict(event='mounted_native_sample',journal_sequence=200))
        self.assertEqual(row['status'],'OBSERVED_AFTER_ONE_PHYSICS_INTERVAL')
        tx2=submit(f,sample,kw)
        self.assertIs(a.arm_session.controller,active);self.assertEqual(active.generation,2)
        self.assertEqual(old.generation,0);self.assertEqual(tx2['command_id'],2)
        self.assertTrue(a.arm_writes_valid());self.assertEqual(a.hold_submissions,0)
        self.assertEqual(sum(v[0]=='articulation' for v in f.sim.factories),1)
        self.assertEqual(a.arm_counts['position'],dict(attempted=2,returned=2,exception=0))
        self.assertEqual(a.arm_readback_counts['position']['returned'],2)

    def test_original_bans_stay_blocked_before_and_after_transfer(self):
        for after in (False,True):
            for method in ('proxy','hold','actual_only','call'):
                with self.subTest(after=after,method=method):
                    f,s,kw=adapter_fixture();a=f.adapter
                    if after:a.begin_arm(s,**kw)
                    with self.assertRaises(Exception):
                        if method=='proxy':a.robot.root_physx_view.set_dof_position_targets(np.zeros((1,6),np.float32),np.array([0],np.uint32))
                        elif method=='hold':a.submit_hold(s)
                        elif method=='actual_only':a.controller.propose(s['q'],s['dq'],s['q'])
                        else:a._call('articulation','set_dof_position_targets',lambda:None)
                    self.assertFalse(any(v.startswith('set_') for v in f.art.calls))

    def test_partial_target_failures_and_readback_failures_never_commit(self):
        for mode in ('position','velocity','false','q_mismatch','q_getter','dq_getter','commit_ready','intent'):
            with self.subTest(mode=mode):
                f,s,kw=adapter_fixture();a=f.adapter
                # Fake bound ports are changed before full initialize by the
                # class patch, not by altering the production adapter capability.
                if mode in ('position','velocity','false'):
                    name='set_dof_position_targets' if mode in ('position','false') else 'set_dof_velocity_targets'
                    original=getattr(RawArt,name)
                    def broken(raw,values,indices):
                        original(raw,values,indices)
                        if mode=='false':return False
                        raise RuntimeError('SYNTHETIC mutation then exception')
                    with patch.object(RawArt,name,broken):f,s,kw=adapter_fixture();a=f.adapter
                a.begin_arm(s,**kw)
                if mode=='q_mismatch':f.target_mismatch=True
                if mode=='q_getter':f.fail_getter='get_dof_position_targets'
                if mode=='dq_getter':f.fail_getter='get_dof_velocity_targets'
                if mode in ('commit_ready','intent'):f.arm_failure_event='arm_positioning_'+mode
                with self.assertRaises(Exception):submit(f,s,kw)
                self.assertEqual(a.arm_session.controller.generation,0)
                self.assertIsNotNone(a.arm_session.failure)
                calls=list(f.art.calls)
                with self.assertRaises(Exception):submit(f,s,kw)
                self.assertEqual(calls,f.art.calls)
                if mode=='intent':self.assertEqual(a.arm_counts['position']['attempted'],0)
                if mode=='position':self.assertEqual(a.arm_counts['velocity']['attempted'],0)

    def test_commit_ack_failure_keeps_real_generation_and_pending(self):
        f,s,kw=adapter_fixture();a=f.adapter;a.begin_arm(s,**kw)
        f.arm_failure_event='arm_positioning_commit'
        with self.assertRaises(OSError):submit(f,s,kw)
        self.assertEqual(a.arm_session.controller.generation,1)
        self.assertEqual(a.arm_session.commits,1)
        self.assertIsNotNone(a.arm_session.pending)
        self.assertEqual(a.arm_last_transaction['status'],'COMMIT_DONE_ACK_FAILED')
        self.assertEqual(a.controller.generation,0)

    def test_stale_context_duplicate_and_source_mutation_prevent_write(self):
        for mode in ('clock','identity','goal','controller','sample','repeat'):
            with self.subTest(mode=mode):
                f,s,kw=adapter_fixture();a=f.adapter;a.begin_arm(s,**kw)
                if mode=='clock':f.fx.tick+=1
                elif mode=='identity':a.arm_session.context_identity['stage']='OTHER_APP'
                elif mode=='goal':a.arm_session.request['task']['world_goal'][0][3]+=.001
                elif mode=='controller':a.arm_session.controller.generation+=1
                elif mode=='sample':s['q'][0]+=.001
                else:submit(f,s,kw)
                counts=copy.deepcopy(a.arm_counts)
                with self.assertRaises(Exception):submit(f,s,kw)
                self.assertEqual(a.arm_counts,counts)

    def test_profile_and_predicted_guard_rejections_issue_no_targets(self):
        for mode in ('profile','source','predicted','twice'):
            with self.subTest(mode=mode):
                f,s,kw=adapter_fixture();a=f.adapter
                if mode=='profile':kw['profile']='old'
                if mode=='source':kw['source_receipt']['checks']=[]
                if mode=='predicted':
                    def reject(*args):raise ValueError('SYNTHETIC collision')
                    kw['predicted_guard']=reject
                if mode=='twice':a.begin_arm(s,**kw)
                with self.assertRaises(Exception):a.begin_arm(s,**kw)
                self.assertFalse(any(v.startswith('set_') for v in f.art.calls))

if __name__=='__main__':unittest.main()
