"""Formal policy/compiler tests; historical JSON inputs are explicit CLI data.

No dated code imports, AST compiler, simulator bootstrap or native operations.
The optional preserved inputs are test fixtures, never production dependencies.
"""
from __future__ import annotations
import argparse
import copy
from dataclasses import FrozenInstanceError, replace
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import numpy as np
import _cr12_planning_speed_margin_policy as policy
import _cr12_shared_task_scenario as shared
import _cr12_shared_speed_margin_profile as profile
import _cr12_shared_eval_profile as legacy_profile
import _cr12_task_station_planar_contract as route
import _cr12_mobile_base as mobile
import _cr12_pose_control as pc
import _cr12_mobile_native as native

INPUTS=None
EVIDENCE={'original_compiler_calls':0,'v2_compiler_calls':0,'routes':[],'raw_reads':0,'native_operations':0}


def plain(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,dict):return {k:plain(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [plain(v) for v in value]
    return value


def configure_evidence(original_extract,candidate_oracle):
    global INPUTS
    paths=[Path(p).resolve() for p in (original_extract,candidate_oracle)]
    if any(p.suffix!='.json' or p.stat().st_size>16*1024*1024 for p in paths):
        raise ValueError('Only explicit small JSON fixture inputs are accepted')
    values=[json.loads(p.read_text(encoding='utf-8')) for p in paths]
    INPUTS=tuple(values)
    EVIDENCE['fixture_inputs']=[dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]


class PolicyContractTests(unittest.TestCase):
    def test_fixed_formula_precision_immutability_and_identity(self):
        p=policy.POLICY
        self.assertEqual(p.planning_v_max,0.08356571126164536)
        self.assertEqual(p.planning_v_max,(.1+5e-6)-.0017-2*(p.E_obs+p.e_q)/p.h_native)
        theta=4*math.asin((2*2**-24)/(1-2*2**-24))
        self.assertEqual(p.E_obs,61e-6+2*p.L_max*math.sin(.5e-6))
        self.assertEqual(p.e_q,math.sqrt(3)*2**-24*4+2*p.L_max*math.sin(theta/2))
        self.assertEqual(p.manifest()['quantized_agv_interval_upper_mps'],0.08366487836354186)
        encoded=p.manifest();encoded.pop('policy_sha256')
        self.assertEqual(hashlib.sha256(json.dumps(encoded,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest(),policy.POLICY_SHA256)
        self.assertEqual(policy.policy_from_identity(p.identity()),p)
        with self.assertRaises(FrozenInstanceError):p.planning_v_max=.09
        for field,value in (('planning_v_max',.0835657113),('h_native',1./120.),('first_route_cap',3631),
                            ('E_obs',float('nan')),('profile',shared.PROFILE)):
            with self.subTest(field=field),self.assertRaises(ValueError):replace(p,**{field:value})
        changed=p.identity();changed['policy_sha256']='0'*64
        with self.assertRaises(ValueError):policy.policy_from_identity(changed)
        self.assertEqual(native.THRESHOLDS['base_linear_speed_mps']+native.THRESHOLDS['native_linear_velocity_resolution_mps'],.1+5e-6)

    def test_versioned_scenario_and_budget_identity(self):
        old=shared.load_scenario();new=profile.load_scenario()
        self.assertEqual(old.raw,new.raw)
        self.assertEqual(hashlib.sha256(new.raw).hexdigest(),shared.FILE_SHA256)
        self.assertEqual(old.identity(),dict(scenario_id=shared.SCENARIO_ID,schema=shared.SCHEMA,
            file_sha256=shared.FILE_SHA256,profile=shared.PROFILE,task_goal_sha256=list(shared.GOAL_SHA256)))
        for s in (old,new):self.assertEqual(shared.scenario_from_identity(s.identity()).identity(),s.identity())
        with self.assertRaises(ValueError):shared.load_scenario(profile=policy.PROFILE)
        with self.assertRaises(ValueError):shared.load_scenario(planning_policy=policy.POLICY)
        with self.assertRaises(ValueError):shared.load_scenario(profile=policy.PROFILE+'_unknown',planning_policy=policy.POLICY)
        for field,value in (('execution_contract_sha256','0'*64),('profile',shared.PROFILE),('planning_policy',None)):
            identity=new.identity();identity[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):shared.scenario_from_identity(identity)
        b=new.execution_contract()
        self.assertEqual((b['apps'],b['owned_tree_s'],b['cumulative_tree_s']),(1,13000,13000))
        self.assertEqual((b['business_interval_limit'],b['source_limit'],b['physics_limit']),(14100,14104,14108))
        self.assertEqual((b['first_route_cap'],b['continuation_route_cap']),(3630,3413))
        self.assertEqual(b['joint_limits'],[12093,13077]);self.assertEqual(b['carrier_limits'],[7043,8563])
        self.assertEqual(b['target_getter_limits'],[26201,27185]);self.assertEqual(b['target_getter_total'],106772)
        self.assertEqual(b['evaluation_horizon_s'],117.50000612810254)
        b['joint_limits'][0]=0
        self.assertEqual(new.execution_contract()['joint_limits'],[12093,13077])
        self.assertEqual(legacy_profile.limits()['apps'],2)
        self.assertEqual(legacy_profile.EVALUATION_HORIZON_S,12696*route.H)
        manifest=profile.profile_manifest()
        self.assertEqual(manifest['scenario'],new.identity())
        self.assertEqual(manifest['planning_policy'],policy.POLICY.manifest())
        self.assertEqual(manifest['protocol']['limits']['playing_updates'],19144)
        self.assertEqual(manifest['protocol']['limits']['joint_target_getters_total'],106772)
        EVIDENCE['profile_manifest_sha256']=profile.contract_sha256()

    def test_missing_mixed_and_invalid_input_domains_reject(self):
        old=shared.load_scenario();new=profile.load_scenario()
        pose=mobile.se2_pose(*new.initial_station(0));packet=route._packet(pose).astype(np.float32).astype(float)
        base=dict(robot_id=0,task_id=1,first_route=True)
        cases=[dict(profile=policy.PROFILE,scenario=new),
               dict(profile=policy.PROFILE,scenario=old,planning_policy=policy.POLICY),
               dict(profile=shared.PROFILE,scenario=old,planning_policy=policy.POLICY),
               dict(profile=shared.PROFILE,scenario=new),
               dict(profile=policy.PROFILE,scenario=new,planning_policy=.08356571126164536)]
        for index,kwargs in enumerate(cases):
            with self.subTest(case=index),self.assertRaises(ValueError):route.compile_trajectory(packet,pose,**base,**kwargs)
        for invalid in (float('nan'),float('inf'),float('-inf')):
            changed=packet.copy();changed[0]=invalid
            with self.subTest(nonfinite=str(invalid)),self.assertRaises(ValueError):
                route.compile_trajectory(changed,pose,**base,profile=policy.PROFILE,scenario=new,planning_policy=policy.POLICY)
        changed=packet.copy();changed[0]=np.float32(changed[0]-.001)
        with self.assertRaisesRegex(ValueError,'M0 translation'):
            route.compile_trajectory(changed,pose,**base,profile=policy.PROFILE,scenario=new,planning_policy=policy.POLICY)
        for kw in (dict(lever_m=np.nextafter(.00051,math.inf),h_native=route.H,coordinate_domain_m=4.),
                   dict(lever_m=0.,h_native=1./120.,coordinate_domain_m=4.),
                   dict(lever_m=0.,h_native=route.H,coordinate_domain_m=5.)):
            with self.subTest(domain=kw),self.assertRaises(ValueError):policy.POLICY.validate_domain(**kw)
        with self.assertRaises(ValueError):
            route.compile_trajectory(packet,pose,profile=policy.PROFILE,scenario=new,planning_policy=policy.POLICY,
                robot_id=0,task_id=2,first_route=True)


class CompilerEvidenceTests(unittest.TestCase):
    def compare_candidate(self,plan,oracle,sample,scope):
        self.assertEqual(plan['route_steps'],oracle['N'])
        self.assertEqual(plan['target_count'],oracle['target_count'])
        self.assertEqual(plan['metrics']['target_sha256'],oracle['target_sha256'])
        for key in ('quantization','M0','A0_pose','B0_xyzw'):
            self.assertEqual(plain(plan[key]),oracle[key])
        for key in ('float32_metrics','witness','fixed_station'):
            self.assertEqual(plan['metrics'][key],oracle[key])
        residual=route.residual_budget(sample,plan)
        self.assertEqual(residual,oracle['fresh_residual_budget']);self.assertTrue(residual['passed'])
        self.assertEqual(route.validate_plan_execution_identity(plan).profile,policy.PROFILE)
        self.assertEqual(plan['planning_policy'],policy.POLICY.manifest())
        self.assertEqual(plan['route_cap'],3413 if plan['continuation'] else 3630)
        self.assertTrue(np.array_equal(plan['targets_xyzw'][0],plan['B0_xyzw'].astype(np.float32)))
        self.assertTrue(np.array_equal(plan['targets_xyzw'][-1],plan['targets_xyzw'][-3]))
        self.assertTrue(plan['metrics']['fixed_station']['passed'])
        self.assertGreater(min(v['linear_margin_mps'] for v in plan['metrics']['witness'].values()),0)
        self.assertGreater(min(v['angular_margin_rps'] for v in plan['metrics']['witness'].values()),0)
        EVIDENCE['routes'].append(dict(scope=scope,robot_id=plan['robot_id'],task_id=plan['task_id'],
            continuation=plan['continuation'],N=plan['route_steps'],target_count=plan['target_count'],
            route_cap=plan['route_cap'],target_sha256=plan['metrics']['target_sha256'],
            quantization=plan['quantization'],witness=plan['metrics']['witness'],fresh_residual_budget=residual,
            planning_policy=policy.POLICY.identity(),oracle_comparison_passed=True))

    def test_original_two_and_approved_twenty_eight_formal_inputs(self):
        self.assertIsNotNone(INPUTS,'Pass explicit --original-extract and --candidate-oracle JSON fixtures')
        extract,oracle=INPUTS;old=shared.load_scenario();new=profile.load_scenario()
        rows=[v for v in extract['selected_rows'] if v['row']['event']=='m2_route_begin']
        sample=next(v['row'] for v in extract['selected_rows'] if v['row']['event']=='m2_source_boundary'
            and v['row']['clock'][0]==2)['samples']
        short_plan=None
        for item in rows:
            source=item['row'];p=source['plan'];robot=source['robot_id'];task=source['task_id']
            previous=route.compile_trajectory(p['B0_xyzw'],p['A0_pose'],profile=shared.PROFILE,
                scenario=old,robot_id=robot,task_id=task,first_route=True)
            EVIDENCE['original_compiler_calls']+=1
            self.assertEqual(previous['metrics'],p['metrics']);self.assertEqual(previous['scenario'],p['scenario'])
            self.assertNotIn('planning_policy',previous)
            current=route.compile_trajectory(p['B0_xyzw'],p['A0_pose'],profile=policy.PROFILE,
                scenario=new,robot_id=robot,task_id=task,first_route=True,planning_policy=policy.POLICY)
            EVIDENCE['v2_compiler_calls']+=1
            expected=next(v for v in oracle['actual_routes'] if v['robot_id']==robot)
            self.compare_candidate(current,expected,sample[robot],'PRESERVED_ACTUAL_C2_NUMERIC_INPUT')
            if robot==1:short_plan=current
            print('formal actual',robot,'v1N',previous['route_steps'],'v2N',current['route_steps'],flush=True)
        for edge in oracle['synthetic_legal_edges']:
            r,t,before,first=edge['robot_id'],edge['task_id'],edge['start_task'],edge['first_route']
            for case in edge['cases']:
                start=new.initial_station(r) if first else new.station(r,before);end=new.station(r,t)
                xyz=np.asarray(start[:3],float).copy();yaw=start[3]
                if case['outward']:
                    direction=np.asarray(end[:2])-xyz[:2];direction/=np.linalg.norm(direction)
                    xyz[:2]-=direction*(.0005-1e-10)
                    delta=(end[3]-yaw+math.pi)%(2*math.pi)-math.pi
                    yaw-=math.copysign(.001-1e-10,delta)
                pose=mobile.se2_pose(*map(float,xyz),float(yaw))
                packet=route._packet(pose).astype(np.float32).astype(float)
                self.assertEqual(plain(pose),case['A0_pose']);self.assertEqual(plain(packet),case['B0_xyzw'])
                current=route.compile_trajectory(packet,pose,profile=policy.PROFILE,scenario=new,
                    robot_id=r,task_id=t,first_route=first,planning_policy=policy.POLICY)
                EVIDENCE['v2_compiler_calls']+=1
                zero={'carrier':{'link_velocity_w':np.zeros(6)},'body_link_velocity_w':[np.zeros(6)]}
                self.compare_candidate(current,case,zero,'SYNTHETIC_INITIAL_M0_ZERO_INITIAL_TWIST')
            print('formal synthetic edge',r,before,t,'PASS',flush=True)
        self.assertEqual((EVIDENCE['original_compiler_calls'],EVIDENCE['v2_compiler_calls']),(2,28))
        self.assertEqual(short_plan['route_steps'],900)
        for key in ('planning_policy','planning_policy_input_domain','execution_contract_sha256','route_cap'):
            changed=copy.deepcopy(short_plan);changed.pop(key)
            with self.subTest(missing=key),self.assertRaises(ValueError):route.validate_plan_execution_identity(changed)
        changed=copy.deepcopy(short_plan);changed['scenario']=old.identity()
        with self.assertRaises(ValueError):route.validate_plan_execution_identity(changed)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--original-extract',required=True)
    parser.add_argument('--candidate-oracle',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    assert Path(sys.executable).resolve()==Path('C:/isaacenvs/isaac45_harl/python.exe').resolve()
    assert sys.flags.utf8_mode==1 and sys.dont_write_bytecode
    configure_evidence(args.original_extract,args.candidate_oracle)
    source_paths=[Path(__file__),Path(policy.__file__),Path(shared.__file__),Path(route.__file__),Path(profile.__file__)]
    source_before={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}
    started=time.perf_counter()
    suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(PolicyContractTests),
                             unittest.defaultTestLoader.loadTestsFromTestCase(CompilerEvidenceTests)])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    source_after={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}
    value=dict(status='PASS' if result.wasSuccessful() and source_before==source_after else 'FAIL',
        methods=result.testsRun,elapsed_s=time.perf_counter()-started,evidence=EVIDENCE,
        failures=[str(v) for v in result.failures],errors=[str(v) for v in result.errors],
        source_sha256_before=source_before,source_sha256_after=source_after,
        source_hashes_unchanged=source_before==source_after,
        forbidden_imports=[k for k in sys.modules if k.split('.')[0] in ('omni','pxr','isaacsim','carb')],
        scope='Formal policy/compiler only; 28 candidate inputs are not native validation')
    with Path(args.output).open('x',encoding='utf-8') as stream:json.dump(plain(value),stream,indent=2,allow_nan=False)
    raise SystemExit(value['status']!='PASS')
