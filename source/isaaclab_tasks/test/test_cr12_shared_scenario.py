"""Formal shared scenario/compiler checks; pure NumPy, no native or dated imports."""
from __future__ import annotations
import copy
from dataclasses import FrozenInstanceError
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import numpy as np
import _cr12_shared_task_scenario as shared
import _cr12_multi_robot_fixture as fixture
import _cr12_task_station_planar_contract as route
import _cr12_mobile_base as mobile
import _cr12_pose_control as pc
import _cr12_acceleration_diagnostic_contract as acceleration

EVIDENCE={}


def legal_routes(scenario):
    for r in (0,1):
        tasks=scenario.legal_tasks(r)
        for t in tasks: yield r,None,t,True
        for before,after in itertools.permutations(tasks,2): yield r,before,after,False


def compile_pose(scenario,r,before,t,first,*,outward=False):
    start=scenario.initial_station(r) if first else scenario.station(r,before)
    end=scenario.station(r,t)
    xyz=np.asarray(start[:3],float).copy();yaw=start[3]
    if outward:
        direction=(np.asarray(end[:2])-xyz[:2]);direction/=np.linalg.norm(direction)
        xyz[:2]-=direction*(.0005-1e-10)
        delta=(end[3]-yaw+math.pi)%(2*math.pi)-math.pi
        yaw-=math.copysign(.001-1e-10,delta)
    pose=mobile.se2_pose(*map(float,xyz),float(yaw))
    packet=route._packet(pose).astype(np.float32).astype(float)
    # Original actual carrier float32 and independently observed AGV; M0 is
    # calculated by the formal compiler, never overwritten with nominal I.
    return route.compile_trajectory(packet,pose,profile=shared.PROFILE,robot_id=r,task_id=t,
        first_route=first,scenario=scenario)


class SharedScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.scenario=shared.load_scenario()

    def test_immutable_bytes_goals_pairs_quota_and_old_defaults(self):
        s=self.scenario
        self.assertEqual(hashlib.sha256(s.raw).hexdigest(),shared.FILE_SHA256)
        self.assertEqual([s.request_limit(r) for r in (0,1)],[2,3])
        self.assertEqual(sum(s.legal_pair(r,t) for r in (0,1) for t in range(4)),5)
        self.assertEqual(fixture.FEASIBLE,((True,True,False,False),(False,False,True,True)))
        for t in range(4):
            self.assertEqual(hashlib.sha256(s.world_goal(t).astype('<f8').tobytes()).hexdigest(),shared.GOAL_SHA256[t])
            altered=s.world_goal(t);altered[0,3]=123.
            self.assertNotEqual(s.world_goal(t)[0,3],123.)
        a=s.make_request(object(),'SYNTHETIC_SCOPE',0,0);b=s.make_request(object(),'SYNTHETIC_SCOPE',1,0)
        self.assertEqual(a['task']['world_goal_bytes_hex'],b['task']['world_goal_bytes_hex'])
        for r,t in ((0,0),(0,1),(1,0),(1,2),(1,3)):
            req=fixture.make_request(object(),'SYNTHETIC_SCOPE',r,t,scenario=s)
            self.assertTrue(np.array_equal(fixture.validate_request(req,object(),scenario=s),s.world_goal(t)))
            with self.assertRaises(ValueError):fixture.validate_request(req,object())
        with self.assertRaises(ValueError):fixture.require_pair(1,0)
        self.assertEqual(fixture.initial_station(1),(0.,2.,.053,0.))
        with self.assertRaises(FrozenInstanceError):s.raw=b'changed'
        for r,t in ((0,2),(0,3),(1,1)):
            with self.assertRaises(ValueError):s.station(r,t)
        EVIDENCE['scenario']=s.identity()

    def test_reject_changed_frame_units_pair_goal_file_and_request(self):
        value=json.loads(self.scenario.raw)
        for path,new in ((('units','position'),'mm'),(('world_up',),'Y'),(('schema',),'wrong'),
                         (('feasible_mask',0,2),True),(('tasks',0,'world_goal',0,3),123.)):
            changed=copy.deepcopy(value);node=changed
            for key in path[:-1]:node=node[key]
            node[path[-1]]=new
            with self.subTest(path=path),self.assertRaises(ValueError):
                shared.SharedTaskScenario(json.dumps(changed).encode())
        req=self.scenario.make_request(object(),'SYNTHETIC_SCOPE',1,0)
        req['task']['world_goal'][0][3]+=1e-6
        with self.assertRaises(ValueError):self.scenario.validate_request(req,object())
        pose=mobile.se2_pose(*self.scenario.initial_station(0));packet=route._packet(pose).astype(np.float32).astype(float)
        for kwargs in (dict(profile=shared.PROFILE,robot_id=0,task_id=0,first_route=True),
                       dict(profile=fixture.PROFILE,scenario=self.scenario,robot_id=0,task_id=0,first_route=True),
                       dict(profile=shared.PROFILE,scenario=self.scenario,robot_id=0,task_id=2,first_route=True)):
            with self.subTest(kwargs=str(kwargs)),self.assertRaises(ValueError):route.compile_trajectory(packet,pose,**kwargs)
        bad=pose.copy();bad[0,3]+=.000501
        with self.assertRaises(ValueError):route.compile_trajectory(packet,bad,profile=shared.PROFILE,
            scenario=self.scenario,robot_id=0,task_id=0,first_route=True)

    def test_formal_thirteen_routes_and_actual_tolerance_boundaries(self):
        rows=[];s=self.scenario
        for r,before,t,first in legal_routes(s):
            start=s.initial_station(r) if first else s.station(r,before);end=s.station(r,t)
            d=float(np.linalg.norm(np.asarray(end[:2])-np.asarray(start[:2])))
            yaw=abs((end[3]-start[3]+math.pi)%(2*math.pi)-math.pi)
            upper=max(900,math.ceil(max(900*route.H,1.875*(d+.0005)/.1,1.875*(yaw+.001)/.15)/route.H))+3
            pair=[]
            for outward in (False,True):
                with self.subTest(robot=r,start=before,task=t,outward=outward):
                    p=compile_pose(s,r,before,t,first,outward=outward)
                    self.assertLessEqual(p['target_count'],upper)
                    self.assertLessEqual(p['target_count'],3034 if first else 2853)
                    self.assertEqual(p['scenario'],s.identity())
                    self.assertEqual(p['station'],list(end))
                    self.assertEqual(p['metrics']['no_submission'],120 if first else 0)
                    self.assertTrue(np.array_equal(p['targets_xyzw'][0],p['B0_xyzw'].astype(np.float32)))
                    self.assertTrue(np.array_equal(p['targets_xyzw'][-1],p['targets_xyzw'][-3]))
                    self.assertTrue(p['metrics']['fixed_station']['passed'])
                    self.assertGreater(min(v['angular_margin_rps'] for v in p['metrics']['witness'].values()),0.)
                    pe,ae=pc.pose_error(p['A0_pose'],mobile.se2_pose(*start))
                    pair.append(dict(outward=outward,target_count=p['target_count'],source_position_error_m=pe,
                        source_orientation_error_rad=ae,target_sha256=p['metrics']['target_sha256'],
                        witness=p['metrics']['witness'],quantization=p['quantization']))
            rows.append(dict(robot_id=r,start_task=before,task_id=t,first_route=first,tight_upper=upper,cases=pair))
        self.assertEqual(len(rows),13)
        self.assertEqual(max(x['tight_upper'] for x in rows if x['first_route']),3034)
        self.assertEqual(max(x['tight_upper'] for x in rows if not x['first_route']),2853)
        EVIDENCE['formal_routes']=rows

    def test_extended_acceleration_scope_preserves_original_disposition(self):
        for phase in acceleration.MULTI_ROBOT_PHASES:
            self.assertEqual(acceleration.phase_for_row(12696,shared.PROFILE,
                phase_context=dict(robot_id=1,execution_phase=phase)),phase)
        with self.assertRaises(ValueError):acceleration.phase_for_row(12697,shared.PROFILE,
            phase_context=dict(robot_id=1,execution_phase='IDLE_MAINTENANCE'))
        with self.assertRaises(ValueError):acceleration.phase_for_row(5677,fixture.PROFILE,
            phase_context=dict(robot_id=1,execution_phase='IDLE_MAINTENANCE'))
        self.assertEqual(acceleration.policy_manifest(shared.PROFILE)['admitted_policy'],acceleration.RECORD_MODEL_BUDGET_EVENT)


if __name__=='__main__':
    # Optional exclusive evidence path; ordinary unittest imports remain standard.
    output=Path(sys.argv.pop(1)) if len(sys.argv)>1 and sys.argv[1].endswith('.json') else None
    started=time.perf_counter();suite=unittest.defaultTestLoader.loadTestsFromTestCase(SharedScenarioTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if output is not None:
        value=dict(status='PASS' if result.wasSuccessful() else 'FAIL',methods=result.testsRun,
            elapsed_s=time.perf_counter()-started,scope='Formal pure CPU scenario and compiler; NOMINAL poses, no native',
            evidence=EVIDENCE,failures=[str(x) for x in result.failures],errors=[str(x) for x in result.errors],
            source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (
                Path(__file__),Path(shared.__file__),Path(fixture.__file__),Path(route.__file__),Path(acceleration.__file__))},
            forbidden_imports=[k for k in sys.modules if k.split('.')[0] in ('omni','pxr','isaacsim','carb')])
        with output.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2)
    raise SystemExit(not result.wasSuccessful())
