"""Shared scenario through real scene/native/source review ports; synthetic devices."""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import sys
import time
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import numpy as np
import _cr12_shared_task_scenario as shared
import _cr12_multi_robot_fixture as fixture
import _cr12_multi_robot_scene as scene
from _cr12_multi_robot_native import TeamNative
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_mobile_base import se2_pose
from _cr12_task_station_planar_handoff import plain
from test_cr12_multi_robot_native import TeamFixture

EVIDENCE={}


def shared_native():
    s=shared.load_scenario();f=TeamFixture()
    f.context['scenario']=s.identity()
    for r,c in enumerate(f.context['robots']):
        c['scenario']=s.identity();p=f.fixtures[r];base=se2_pose(*s.initial_station(r))
        p.fx.root=base.copy();p.fx.carrier_pose=base.copy();p.fx.state(base,np.zeros(6));p.refresh_parameters()
    f.team=TeamNative(f.context,f.sim,[x.carrier for x in f.fixtures],clock=f.clock,
        guard=lambda:None,record=lambda row:f.rows.append(plain(copy.deepcopy(row))),
        stage_identity=lambda:f.stage,play_identity=lambda:f.play,scenario=s)
    return s,f


class SharedScenarioConsumerTests(unittest.TestCase):
    def test_scene_native_copied_actual_cost_and_same_scenario(self):
        s,f=shared_native();packet=f.initialize();samples=packet['samples']
        p=fixture.assignment_problem(samples,scenario=s)
        self.assertEqual(p['scenario'],s.identity());self.assertEqual(f.team.profile,s.profile)
        self.assertEqual(p['feasible_mask'].tolist(),[[list(row) for row in shared.FEASIBLE]])
        nominal=np.asarray(json.loads(s.raw)['initial_cost_matrix_m'])
        np.testing.assert_allclose(p['cost_matrix'][0],nominal,atol=1e-6,rtol=0)
        shifted=copy.deepcopy(samples);shifted[0]['body_poses']['link_6'][0,3]+=.01
        new=fixture.assignment_problem(shifted,scenario=s)
        self.assertFalse(np.array_equal(p['cost_matrix'][0,0],new['cost_matrix'][0,0]))
        np.testing.assert_array_equal(p['cost_matrix'][0,1],new['cost_matrix'][0,1])
        checked=scene.validate_team_candidates(f.context,samples)
        self.assertEqual(checked['status'],'PASS')
        self.assertEqual(scene.scene_contract(scenario=s),scene.scene_contract())
        self.assertEqual(scene.geometry_contract(scenario=s)['scenario'],s.identity())
        self.assertEqual(f.team.source_limit,12700)
        f.consume();f.next();self.assertEqual(f.sim.sync_calls,2)
        EVIDENCE['native_actual_source']=dict(label='REAL_PYTHON_PORTS_SYNTHETIC_DEVICE',
            initial_cost_matrix_m=p['cost_matrix'].tolist(),same_scenario=p['scenario'],
            mixed_geometry_configurations=checked['configurations_checked'],scene_updates=f.sim.sync_calls)

    def test_shared_native_requires_matching_explicit_scenario_and_old_scope_stays(self):
        s,f=shared_native()
        kwargs=dict(clock=f.clock,guard=lambda:None,record=lambda row:None,stage_identity=lambda:f.stage,play_identity=lambda:f.play)
        with self.assertRaises(ValueError):TeamNative(f.context,f.sim,[x.carrier for x in f.fixtures],**kwargs)
        bad=copy.copy(f.context);bad['scenario']=dict(s.identity(),scenario_id='wrong')
        with self.assertRaises(ValueError):TeamNative(bad,f.sim,[x.carrier for x in f.fixtures],scenario=s,**kwargs)
        old=TeamFixture();self.assertEqual(old.team.source_limit,5680)
        with self.assertRaises(ValueError):fixture.make_request(object(),'SYNTHETIC',1,0)

    def test_independent_numeric_source_projection_and_mismatched_identity_rejection(self):
        s,f=shared_native();packet=f.initialize()
        f.rows.append(plain(dict(event='m2_source_boundary',**packet)))
        sink=NumericSourceSink(f.context,scenario=s)
        for i,row in enumerate(f.rows,1):self.assertTrue(sink.consume(row,{'journal_sequence':i}),sink.failure)
        result=sink.finish();self.assertTrue(result['prefix_verified']);self.assertFalse(result['complete'])
        self.assertEqual(result['scenario'],s.identity());self.assertEqual(result['source_boundaries'],1)
        bad=copy.copy(f.context);bad['scenario']=dict(s.identity(),file_sha256='wrong')
        with self.assertRaises(ValueError):NumericSourceSink(bad,scenario=s)
        EVIDENCE['numeric_prefix']=result


if __name__=='__main__':
    output=Path(sys.argv[1]);started=time.perf_counter()
    names=['__main__.SharedScenarioConsumerTests',
        'test_cr12_multi_robot_native.MultiRobotNativeTests.test_fixed_four_goals_and_physical_cost_from_each_actual',
        'test_cr12_multi_robot_native.MultiRobotNativeTests.test_one_common_update_two_exact_row_zero_and_original_writer_consumption',
        'test_cr12_multi_robot_numeric_review.MultiRobotNumericReviewTests.test_real_two_slot_proposals_targets_commit_feedback_recomputed']
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    paths=[Path(__file__),Path(shared.__file__),Path(fixture.__file__),Path(scene.__file__),
        ROOT/'scripts/environments/_cr12_multi_robot_native.py',ROOT/'scripts/environments/_cr12_multi_robot_numeric_review.py',
        ROOT/'scripts/environments/_cr12_mounted_numpy_adapter.py',ROOT/'scripts/environments/_cr12_mounted_transfer_scene.py',
        ROOT/'scripts/environments/_cr12_sleep_off_override.py',ROOT/'scripts/environments/_cr12_acceleration_diagnostic_contract.py']
    value=dict(status='PASS' if result.wasSuccessful() else 'FAIL',methods=result.testsRun,elapsed_s=time.perf_counter()-started,
        selected_tests=names,scope='Actual production Python ports and source review; synthetic CPU devices; no App/native API',
        evidence=EVIDENCE,failures=[str(x) for x in result.failures],errors=[str(x) for x in result.errors],
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        forbidden_imports=[k for k in sys.modules if k.split('.')[0] in ('omni','pxr','isaacsim','carb')])
    with output.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2)
    raise SystemExit(not result.wasSuccessful())
