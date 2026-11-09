"""Original session math/counts with explicit SYNTHETIC responses; no PhysX."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).parent))
from test_cr12_arm_positioning_adapter import adapter_fixture, context, receipt
from _cr12_arm_positioning_session import ArmPositioningSession, PROFILE, ArmPositioningError, numeric_state
from _cr12_identifiable_translation_adapter import ActualOnlyController
from _cr12_task_station_planar_handoff import make_fixture_request
from _cr12_native_time import NATIVE_DT
import _cr12_pose_control as pc
import _cr12_mobile_base as mobile
import _cr12_mobile_base_profile as mobile_profile


def session_fixture(*, b=2, goal_state=False, profile=PROFILE):
    f,s,kw=adapter_fixture(b=b,profile=profile)
    if goal_state:
        q=np.radians(mobile_profile.GOAL_Q_DEG)
        base=mobile.se2_pose(*mobile_profile.END_POSE)
        s['q']=q;s['dq']=np.zeros(6);s['root_pose']=base
        s['body_poses']=f.fx.model.forward(q,base)
        s['jacobian']=f.fx.model.jacobians(q,base,s['com_local'][-1])[1]
        kw['source_receipt']=receipt(s)
    kw.pop('predicted_guard')
    sess=ArmPositioningSession(s,model=f.fx.model,old_controller=f.adapter.controller,
        record=lambda row:None,**kw)
    return f,s,sess,kw


class ArmPositioningSessionTests(unittest.TestCase):
    def test_exact_historical_first_proposal_oracle_is_not_runtime_authority(self):
        # The historical cache is optional test data, never a production import.
        path=ROOT/'logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_cache.json'
        if not path.exists():self.skipTest('Historical numerical oracle not present in this checkout')
        cache=json.loads(path.read_text('utf-8'));snap=cache['snapshot']
        model=pc.KinematicModel.from_derived_urdf(mobile.DEFAULT_URDF)
        sample=copy.deepcopy(snap['sample'])
        for key in ('q','dq','jacobian','root_pose','com_local'):sample[key]=np.asarray(sample[key],dtype=float)
        sample['body_poses']={k:np.asarray(v,dtype=float) for k,v in sample['body_poses'].items()}
        old=ActualOnlyController(snap['controller']['initial_q'],limits=snap['joint_limits'])
        ctx=copy.deepcopy(snap['owner_context'])
        # Fresh SYNTHETIC identity only. Values preserve the historical oracle;
        # historical request/controller identity never gains a write capability.
        ctx['identity']['stage']='SYNTHETIC_ORACLE_STAGE';ctx['identity']['stage_id']=123
        request=make_fixture_request(model,'SYNTHETIC_ORACLE_ONLY',profile=PROFILE)
        sess=ArmPositioningSession(sample,profile=PROFILE,model=model,request=request,old_controller=old,
            context=ctx,source_receipt=receipt(sample),baseline_completed=2,
            source_ref=dict(event='SYNTHETIC_CACHE_SOURCE',journal_sequence=1),record=lambda row:None)
        command=sess.prepare(sample,context=ctx,source_ref={'event':'SYNTHETIC_CACHE_SOURCE','journal_sequence':1})
        evidence=command['evidence'];saved=cache['preview']['first_reference_proposal']
        for key in ('q_ik','q_cmd','dq_cmd','raw_delta'):
            self.assertEqual(evidence[key],saved[key])
        self.assertEqual(evidence['reference'],cache['preview']['first_reference'])
        self.assertEqual(evidence['dls'],cache['preview']['dls'])
        self.assertEqual(sess.commits,0);self.assertEqual(old.generation,0)

    def test_original_monitor_earliest_positioned_is_600_and_no_camera_authority(self):
        f,s,sess,kw=session_fixture(goal_state=True)
        source=dict(event='SYNTHETIC_IDEAL_SOURCE',journal_sequence=1)
        old=sess.old_controller
        for n in range(1,601):
            cmd=sess.prepare(s,context=context(f),source_ref=source)
            p=cmd['proposal']
            sess.committed(cmd,s,context(f),p.q,p.dq)  # SYNTHETIC CPU commit, no port or native object.
            f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
            result=sess.observe(s,context=context(f),source_ref=source)
            self.assertEqual(sess.positioned,n==600)
        self.assertEqual(result['monitor']['stable_count'],121)
        self.assertGreaterEqual(result['monitor']['stable_span_s'],1.)
        self.assertEqual(sess.phase,'POSITIONED');self.assertEqual(old.generation,0)
        self.assertEqual(sess.summary()['camera_requests'],0);self.assertEqual(sess.summary()['host_transactions'],0)
        with self.assertRaises(ArmPositioningError):sess.prepare(s,context=context(f),source_ref=source)

    def test_960_feedback_timeout_never_allows_961_or_extra_window(self):
        f,s,sess,kw=session_fixture(b=4,goal_state=True)
        source=dict(event='SYNTHETIC_MONITOR_SOURCE',journal_sequence=1)
        for n in range(1,961):
            cmd=sess.prepare(s,context=context(f),source_ref=source);p=cmd['proposal']
            sess.committed(cmd,s,context(f),p.q,p.dq)
            f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
            # Explicit pure-monitor stimulus: only 120 stable final samples.
            s['dq']=np.full(6,.011 if n<=840 else 0.)
            if n==960:
                with self.assertRaises(pc.PoseCheckError) as failure:sess.observe(s,context=context(f),source_ref=source)
                self.assertEqual(failure.exception.category,'TIMEOUT')
            else:sess.observe(s,context=context(f),source_ref=source)
        self.assertEqual(sess.commits,960);self.assertEqual(sess.feedback_count,960)
        self.assertEqual(s['clock'][0],1987);self.assertIsNone(sess.pending)
        with self.assertRaises(ArmPositioningError):sess.prepare(s,context=context(f),source_ref=source)

    def test_foreign_or_changed_command_and_retired_state_are_rejected(self):
        for mode in ('foreign','buffer','old','generation','pending'):
            with self.subTest(mode=mode):
                f,s,sess,kw=session_fixture();cmd=sess.prepare(s,context=context(f),source_ref=kw['source_ref'])
                if mode=='foreign':cmd=dict(cmd)
                elif mode=='buffer':cmd['evidence']['q_cmd'][0]+=.001
                elif mode=='old':sess.old_controller.generation+=1
                elif mode=='generation':sess.controller.generation+=1
                else:sess.pending={'command_id':1}
                with self.assertRaises(ArmPositioningError):sess.validate_command(cmd,s,context(f))
                self.assertEqual(sess.commits,0)

    def test_feedback_requires_adjacent_clock_and_failure_keeps_pending(self):
        for mode in ('same','skip','time','crossapp'):
            with self.subTest(mode=mode):
                f,s,sess,kw=session_fixture();cmd=sess.prepare(s,context=context(f),source_ref=kw['source_ref'])
                p=cmd['proposal'];sess.committed(cmd,s,context(f),p.q,p.dq)
                if mode!='same':f.fx.tick+=2 if mode=='skip' else 1
                f.fx.time=f.fx.tick*NATIVE_DT
                if mode=='time':f.fx.time+=.001
                s['clock']=[f.fx.tick,f.fx.time];ctx=context(f)
                if mode=='crossapp':ctx['identity']['stage']='OTHER'
                with self.assertRaises(ArmPositioningError):sess.observe(s,context=ctx,source_ref=kw['source_ref'])
                self.assertIsNotNone(sess.pending);self.assertEqual(sess.feedback_count,0)
                sess.stop(ValueError('SYNTHETIC required source failure'))
                self.assertEqual(sess.phase,'STOPPED');self.assertEqual(sess.controller.generation,1)

if __name__=='__main__':unittest.main()
