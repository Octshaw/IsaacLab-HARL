"""Actual shared runtime on one common CPU clock; synthetic plant/render IO.

The runtime owner, bridge, solver, resolver, authority, controllers, Camera FSM,
request generations, retirement guards and independent reviewers are unchanged.
The analytical plant follows prior carrier packets and holds the declared qnom;
it does not establish native dynamics or joint tracking. Copied event receipts
are atomic in this process but are NOT durable raw evidence.
"""
from __future__ import annotations
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import numpy as np
import _cr12_shared_eval_profile as profile
import _cr12_camera_mount as mount
import _cr12_pose_control as pc
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_handoff import advance_original_outer_update
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_shared_evaluation_stream import SharedEvaluationSink
from _cr12_mobile_native import interval_twist
from _cr12_mobile_base import se2_pose
from _cr12_compact_evidence import PREFIX_SCHEMA
from _cr12_transport_envelope import DEFAULT_URDF
from test_cr12_multi_robot_source_dispatch import RuntimeFixture
from test_cr12_shared_requests_camera import SharedCameraFixture,old_camera_event

EVIDENCE={}
ARTIFACT_DIRECTORY=None


class CopiedCpuJournal:
    """One serialized detached packet per event, streamed to independent sinks."""
    def __init__(self):
        self.sequence=0;self.byte_end=0;self.hash=hashlib.sha256()
        self.sinks=[];self.early=[];self.event_counts={};self.selected=[]
        self.identity={'test':'SHARED_COMMON_CLOCK_CPU','evidence':'SYNTHETIC_NO_DURABILITY'}
    def prefix(self):
        return dict(schema=PREFIX_SCHEMA,identity=self.identity,relative_path='SYNTHETIC_IN_MEMORY',
            first_sequence=1 if self.sequence else None,last_sequence=self.sequence,byte_end=self.byte_end,
            prefix_sha256=self.hash.hexdigest(),write_count=self.sequence,
            persistence='SYNTHETIC_IN_MEMORY_NO_DURABILITY_CLAIM',failure=None)
    def write(self,row):
        packet=dict(row,journal_sequence=self.sequence+1)
        payload=(json.dumps(packet,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
        packet=json.loads(payload);self.hash.update(payload)
        self.byte_end+=len(payload);self.sequence+=1
        ref={'journal_sequence':self.sequence,'evidence':'SYNTHETIC_COPIED_CPU_PACKET'}
        event=packet['event'];self.event_counts[event]=self.event_counts.get(event,0)+1
        if event in ('m2_binding','m2_team_writes_closed','m2_route_begin','m2_arm_begin','m2_idle_begin',
                'm2_failure','m2_artifact_saved','m2_camera_request_rearmed'):
            self.selected.append(copy.deepcopy(packet))
        if self.sinks:
            for sink in self.sinks:sink.consume(packet,ref)
        else:self.early.append((packet,ref))
        return self.prefix()
    def attach(self,sinks):
        self.sinks=list(sinks)
        for packet,ref in self.early:
            for sink in self.sinks:sink.consume(packet,ref)
        self.early.clear()


class CpuProfile:
    METHOD='seeded_random';SOLVER_SEED=17
    def __init__(self,scenario):self.scenario=scenario
    def load_scenario(self):return self.scenario
    def __getattr__(self,name):return getattr(profile,name)


class SharedRuntimeFixture(RuntimeFixture):
    def __init__(self):
        camera=SharedCameraFixture(initialize_camera=False,build_bridge=False)
        self.cpu_journal=CopiedCpuJournal();self.apps=0;self.frame=100
        candidate=CpuProfile(camera.scenario)
        def factory(**kwargs):
            kwargs.update(candidate_contract=candidate,journal=self.cpu_journal.write,
                evidence_prefix=self.cpu_journal.prefix)
            if ARTIFACT_DIRECTORY is not None:kwargs['output_dir']=ARTIFACT_DIRECTORY
            return MultiRobotRuntime(**kwargs)
        super().__init__(runtime_class=factory)
        self.business=camera;self.scenario=camera.scenario
        self.runtime._now=lambda:self.apps*profile.H
        self.runtime.camera_team=camera.team
        self.runtime.camera_config=mount.resolve_virtual_mount(DEFAULT_URDF)
        camera.team.emit=self.runtime.event
        self.context['scenario']=self.scenario.identity()
        for robot,(ctx,f) in enumerate(zip(self.context['robots'],self.native.fixtures)):
            ctx['scenario']=self.scenario.identity()
            base=se2_pose(*self.scenario.initial_station(robot))
            f.fx.root=base.copy();f.fx.carrier_pose=base.copy()
            f.fx.q=np.deg2rad([0.,.5,-.5,0.,.5,0.]);f.fx.dq=np.zeros(6)
            f.fx.state(base,np.zeros(6));f.refresh_parameters()
            f.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
            f.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
            owner=camera.team.owners[robot];owner.camera.prim_path=owner.camera_prim_path
            def world_pose(*,camera_axes,robot=robot):
                assert camera_axes=='world'
                sample=self.runtime.slots[robot].sample
                return pc.pose_to_wxyz(sample['body_poses']['link_6']@self.runtime.camera_config.t_ec)
            owner.camera.get_world_pose=world_pose
        self.numeric=NumericSourceSink(self.context,preplay=self.runtime.preplay,scenario=self.scenario)
        self.business_review=BusinessCameraSink(scenario=self.scenario,method='seeded_random',solver_seed=17)
        self.metrics=SharedEvaluationSink(self.scenario)
        self.cpu_journal.attach((self.numeric,self.business_review,self.metrics))

    def update(self):
        for f in self.native.fixtures:
            drive={key:f.art.values[key].copy() for key in
                ('get_dof_position_targets','get_dof_velocity_targets')}
            before=f.fx.root.copy();target=f.carrier.command
            actual=f.fx.carrier_pose.copy() if target is None else target.copy()
            twist=interval_twist(before,actual,profile.H)
            f.fx.carrier_pose=actual.copy();f.carrier.velocity=twist.copy()
            f.fx.state(actual,twist);f.refresh_parameters();f.art.values.update(drive)
        self.native.tick=self.runtime._post+1
        self.runtime.on_pre(profile.H);self.runtime.on_post(profile.H)
        self.demo._on_physics_step(profile.H)
        self.frame+=1;source=Fraction(1000+self.apps,120)
        for device in self.business.runtimes.values():device.source_now=source
        self.business.stream.emit(old_camera_event('/Render/SYNTHETIC_VIEWPORT',self.frame,source))
        for robot,slot in enumerate(self.runtime.slots):
            if slot.camera_on and not slot.camera_off:
                self.business.stream.emit(old_camera_event(self.business.team.owners[robot].product_path,self.frame,source))

    def advance(self):
        self.apps+=1
        result=advance_original_outer_update(SimpleNamespace(update=self.update),self.runtime,self.apps)
        if self.runtime.bridge is not None:self.business.bridge=self.runtime.bridge
        return result


class SharedRuntimeIntegrationTests(unittest.TestCase):
    def test_real_common_clock_third_request_and_independent_projection(self):
        f=SharedRuntimeFixture();r=f.runtime;started=time.perf_counter()
        # Only USD read IO is synthetic. The actual_camera_pose matrix/match
        # computation, Camera ownership and all native source checks are real.
        with patch.object(mount,'_camera_transform_lineage',return_value=[dict(source='USD_LOCAL_PARENT',evidence='SYNTHETIC_USD_IO')]),\
             patch.object(mount,'read_local_mount',return_value=dict(pass_=True,**{'pass':True,'evidence':'SYNTHETIC_USD_IO'})),\
             patch.object(mount,'read_optics',return_value=dict(evidence='SYNTHETIC_USD_IO')):
            try:
                for _ in range(profile.TOTAL_PHYSICS_LIMIT):
                    okay=f.advance()
                    if not okay or r.first_failure is not None or r._complete:break
                    if f.numeric.failure or f.business_review.errors or f.metrics.errors:break
                    if f.apps%500==0:
                        print(json.dumps(dict(progress=f.apps,phases=[s.phase for s in r.slots],requests=[s.requests_started for s in r.slots],elapsed_s=time.perf_counter()-started)),flush=True)
                EVIDENCE.update(clock=r.clock(),first_failure=r.first_failure,main_failures=r.main_failures,
                    event_counts=f.cpu_journal.event_counts,prefix=f.cpu_journal.prefix(),
                    numeric=f.numeric.finish(),business=f.business_review.summary(),metrics=f.metrics.summary(),
                    slots=[dict(robot=s.robot,phase=s.phase,requests=s.requests_started,task_history=s.task_history,
                        feedback=None if s.session is None else s.session.feedback_count) for s in r.slots])
                self.assertIsNone(r.first_failure,EVIDENCE)
                self.assertIsNone(f.numeric.failure,EVIDENCE)
                self.assertFalse(f.business_review.errors,EVIDENCE)
                self.assertFalse(f.metrics.errors,EVIDENCE)
                self.assertTrue(r._complete,EVIDENCE)
                f.business_review.finish();f.metrics.finish()
                EVIDENCE.update(business=f.business_review.summary(),metrics=f.metrics.summary())
                self.assertTrue(f.numeric.complete,EVIDENCE['numeric'])
                self.assertTrue(f.business_review.verified,EVIDENCE['business'])
                self.assertTrue(f.metrics.verified,EVIDENCE['metrics'])
                self.assertEqual([s.requests_started for s in r.slots],[1,3])
                self.assertEqual(r.bridge.counts['completion_count'],4)
                self.assertEqual(r.bridge.counts['terminal_ack_count'],1)
                self.assertEqual(r.bridge.counts['business_intervals']%12,0)
                self.assertGreater(r.bridge.counts['business_intervals'],1800)
                self.assertTrue(all(s.session.phase=='STOPPED' and s.session.pending is None and s.session.command is None for s in r.slots))
                self.assertEqual(f.cpu_journal.event_counts.get('m2_team_writes_closed'),1)
                self.assertGreater(r.slots[0].phase_intervals.get('IDLE_MAINTENANCE',0),0)
                self.assertEqual(len(r.artifacts),4)
                for item in r.artifacts:self.assertTrue(Path(item['path']).is_file())
                EVIDENCE.update(selected_events=f.cpu_journal.selected,actual_runtime_complete=True,
                    label='REAL_PYTHON_COMMON_CLOCK_RUNTIME_SYNTHETIC_NATIVE_PLANT_RENDER_AND_CLOCK',
                    full_raw_authenticated_review=False,native_physics=False,physical_stop='STOP_UNCONFIRMED',
                    elapsed_s=time.perf_counter()-started)
            finally:
                # Review consumes the entire execution before explicit device
                # closeout; this check does not claim App/process cleanup.
                r.close_camera();f.close()


if __name__=='__main__':
    output=Path(sys.argv[1]);ARTIFACT_DIRECTORY=output.parent/(output.stem+'_artifacts')
    ARTIFACT_DIRECTORY.mkdir(exist_ok=False)
    def source_hashes():
        paths={Path(__file__).resolve()}
        for module in tuple(sys.modules.values()):
            value=getattr(module,'__file__',None)
            if value:
                candidate=Path(value).resolve()
                if candidate.suffix=='.py' and candidate.is_relative_to(ROOT) and candidate.is_file():
                    paths.add(candidate)
        return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    before=source_hashes()
    started=time.perf_counter();result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SharedRuntimeIntegrationTests))
    after=source_hashes()
    report=dict(status='PASS' if result.wasSuccessful() else 'FAIL',tests=result.testsRun,
        elapsed_s=time.perf_counter()-started,evidence=EVIDENCE,
        failures=[str(x) for x in result.failures+result.errors],
        source_sha256_before=before,source_sha256_after=after,
        source_hashes_unchanged=all(after.get(path)==digest for path,digest in before.items()),
        forbidden_imports=[n for n in sys.modules if n=='omni' or n.startswith('omni.') or n=='isaacsim' or n.startswith('isaacsim.')])
    with output.open('x',encoding='utf-8') as stream:json.dump(report,stream,ensure_ascii=False,indent=2,allow_nan=False)
    raise SystemExit(0 if result.wasSuccessful() else 1)
