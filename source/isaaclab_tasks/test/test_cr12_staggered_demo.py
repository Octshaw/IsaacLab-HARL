"""New scene wiring only; real CPU consumers and fake launch ports, never an App."""
import copy, hashlib, json, tempfile, unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import numpy as np
import _cr12_pose_control as pc
import _cr12_staggered_demo as layout
from _cr12_demo_spec import selected_contract
from _cr12_shared_task_scenario import scenario_from_identity, SharedTaskScenario
from _cr12_transport_envelope import DEFAULT_URDF


class StaggeredDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract=selected_contract(layout.SELECTION);cls.scene=cls.contract.load_scenario()
        cls.value=json.loads(cls.scene.raw)

    def test_fixed_target_bytes_camera_and_board_geometry(self):
        from _cr12_camera_mount import resolve_scenario_mount, RTX_OPTICS
        from _cr12_central_camera_check import T_SC, MOUNT
        camera=resolve_scenario_mount(DEFAULT_URDF,self.scene)
        self.assertEqual(camera.name,MOUNT);self.assertEqual(camera.optics_representation,RTX_OPTICS)
        np.testing.assert_array_equal(camera.t_sc,T_SC)
        self.assertEqual(self.scene.file_sha256,hashlib.sha256(self.scene.raw).hexdigest())
        for t in range(4):
            goal=self.scene.world_goal(t);task=self.value['tasks'][t];board=self.value['surfaces'][t]
            self.assertEqual(hashlib.sha256(np.asarray(goal,dtype='<f8').tobytes()).hexdigest(),layout.GOAL_SHA256[t])
            np.testing.assert_allclose(goal@camera.t_sc,task['camera_world_goal'],atol=1e-15,rtol=0)
            panel=np.array(task['camera_world_goal']);panel[:3,3]+=1.2*panel[:3,0]
            np.testing.assert_array_equal(panel,board['world_transform'])
            np.testing.assert_array_equal(-panel[:3,0],board['front_normal_world'])
            self.assertEqual([board[k] for k in ('width_m','height_m','thickness_m','collision','emissive','stationary')],[.6,.42,.008,False,False,True])
        self.assertEqual(camera.record()['usd_authored_optics']['horizontalAperture'],36.)
        self.assertAlmostEqual(camera.record()['expected_intrinsics_px'][0][0],554.2562584220408)

    def test_existing_stations_controls_budget_and_twist_revision(self):
        from _cr12_demo_fd_diagnostic import TWIST_REVISION
        from _cr12_demo_spec import motion_for, PROFILE
        old=selected_contract('central-camera-check').load_scenario();value=json.loads(old.raw)
        for k in ('robots','feasible_mask','reference','request_limits_each_robot'):
            self.assertEqual(value[k],self.value[k])
        self.assertIsNone(self.value['task_sequence'])
        self.assertEqual(old.execution_contract(),self.scene.execution_contract())
        self.assertEqual(self.scene.root_linear_fd_revision,TWIST_REVISION)
        self.assertEqual(self.contract.limits(),selected_contract('central-camera-check').limits())
        self.assertEqual(motion_for(PROFILE).trust_degrees,(5.,25.,5.,5.,5.,5.))
        for r in (0,1):
            self.assertEqual(old.initial_station(r),self.scene.initial_station(r))
            for t in range(4):
                self.assertEqual(old.legal_pair(r,t),self.scene.legal_pair(r,t))
                if old.legal_pair(r,t):self.assertEqual(old.station(r,t),self.scene.station(r,t))

    def test_current_and_missing_optional_historical_identity_roundtrip(self):
        for selection in ('baseline','integrated-demo','central-camera-check',layout.SELECTION):
            scene=selected_contract(selection).load_scenario()
            self.assertEqual(scenario_from_identity(scene.identity()).raw,scene.raw)
            if selection!=layout.SELECTION:
                self.assertNotIn('layout_selection',scene.identity())
                old=scene.identity();old.pop('camera_optics_representation',None)
                self.assertEqual(scenario_from_identity(old).identity(),old)
        bad=self.scene.identity();bad.pop('layout_selection')
        with self.assertRaises(ValueError):scenario_from_identity(bad)
        bad=self.scene.identity();bad['task_goal_sha256'][0]='0'*64
        with self.assertRaises(ValueError):scenario_from_identity(bad)

    def test_changed_task_or_layout_cannot_reuse_frozen_identity(self):
        from dataclasses import replace
        changed=copy.deepcopy(self.value);changed['tasks'][0]['world_goal'][0][3]+=.01
        with self.assertRaises(ValueError):replace(self.scene,raw=json.dumps(changed).encode())
        with self.assertRaises(ValueError):replace(self.scene,layout_selection='unknown')
        with self.assertRaises(ValueError):replace(self.scene,camera_mount_selection=None)

    def test_request_and_assignment_consume_new_goals(self):
        from _cr12_multi_robot_fixture import paths
        from _cr12_mobile_base import se2_pose
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);samples=[]
        for r in (0,1):
            p=paths(r);poses=model.forward(np.zeros(6),se2_pose(*self.scene.initial_station(r)))
            samples.append(dict(clock=(0,0.),source='independent_native_getters',body_poses=poses,
                identity=dict(root_paths=[p['articulation']]),carrier=dict(identity=dict(prim_paths=[p['carrier']]))))
            for t in self.scene.legal_tasks(r):
                req=self.scene.make_request(model,'synthetic_cpu_attempt',r,t)
                np.testing.assert_array_equal(self.scene.validate_request(req,model),self.scene.world_goal(t))
        problem=self.scene.assignment_problem(samples)
        np.testing.assert_array_equal(problem['viewpoint_pos'][0],np.array([self.scene.world_goal(t)[:3,3] for t in range(4)]))
        expected=np.linalg.norm(problem['scanner_pos'][0,:,None,:]-problem['viewpoint_pos'][0,None,:,:],axis=-1)
        np.testing.assert_array_equal(problem['cost_matrix'][0],expected)
        self.assertEqual(problem['scenario'],self.scene.identity())
        self.assertIsNone(self.scene.fixture_manifest()['task_sequence'])

    def test_profiles_and_review_restore_same_scene(self):
        from _cr12_central_camera_check import selected_from_frozen
        frozen=dict(observation_selection=layout.SELECTION,candidate=self.scene.profile)
        restored=selected_contract(selected_from_frozen(frozen))
        self.assertEqual(restored.profile_manifest()['scenario'],self.scene.identity())
        self.assertEqual(restored.lifecycle_contract()['scenario'],self.scene.identity())
        from _cr12_multi_robot_scene import geometry_contract
        self.assertEqual(geometry_contract(scenario=restored.load_scenario())['scenario'],self.scene.identity())
        self.assertEqual(scenario_from_identity(restored.profile_manifest()['scenario']).identity(),self.scene.identity())

    def test_new_sources_registered_without_changing_legacy_requirements(self):
        import _cr12_integrated_demo_supervision as review
        base=dict(candidate=self.scene.profile)
        current=review.required_cpu_inputs(dict(base,observation_selection=layout.SELECTION))
        old=review.required_cpu_inputs(base)
        self.assertEqual(current-old,{p for p in review.STAGGERED_INPUTS if p.endswith('.py')})
        frozen=dict(observation_selection=layout.SELECTION,direct_input_sha256=dict.fromkeys(review.REQUIRED,'synthetic'))
        with self.assertRaisesRegex(ValueError,'Staggered'):review.validate_frozen(frozen)
        frozen['direct_input_sha256'].update(dict.fromkeys(review.STAGGERED_INPUTS,'synthetic'))
        with patch.object(review.prior,'validate_frozen',return_value=True) as validator:
            review.validate_frozen(frozen)
            self.assertEqual(validator.call_args.kwargs['contract'].load_scenario().identity(),self.scene.identity())

    def test_real_route_compiler_keeps_original_targets(self):
        from _cr12_task_station_planar_contract import compile_trajectory
        from _cr12_mobile_base import se2_pose
        old=selected_contract('central-camera-check').load_scenario()
        for r,start,end in ((0,None,1),(0,1,0),(1,None,2),(1,2,3),(1,3,0)):
            base=se2_pose(*(self.scene.initial_station(r) if start is None else self.scene.station(r,start)))
            p,q=pc.pose_to_wxyz(base);packet=np.r_[p,q[1:],q[0]].astype(np.float32).astype(float)
            a,b=[compile_trajectory(packet,base,robot_id=r,task_id=end,first_route=start is None,
                scenario=s,profile=s.profile,planning_policy=s.planning_policy) for s in (old,self.scene)]
            np.testing.assert_array_equal(a['A'],b['A'])
            self.assertEqual(a['target_count'],b['target_count']);self.assertEqual(a['route_cap'],b['route_cap'])

    def test_manual_launcher_one_run_no_first_capture_stop(self):
        import observe_cr12_shared_gui as observer
        with tempfile.TemporaryDirectory() as tmp:
            group=observer.fresh_group(tmp)
            with patch.object(observer,'fresh_group',return_value=group),patch.object(observer,'one_manual_observation',return_value=nullcontext()),patch.object(observer,'existing_formal_processes',return_value=[]),patch.object(observer,'snapshot_config',return_value={}),patch.object(observer,'summarize'),patch.object(observer,'run_command',return_value=0) as run:
                self.assertEqual(observer.main(['--scenario',layout.SELECTION]),0)
            self.assertEqual(run.call_count,3)
            self.assertEqual([c.kwargs['phase'] for c in run.call_args_list],['input','prepare','run'])
            self.assertFalse(run.call_args.kwargs['stop_after_capture'])
            for call in run.call_args_list:
                command=call.args[0];self.assertEqual(command[command.index('--scenario')+1],layout.SELECTION)
            self.assertFalse((group/'planned_capture_stop.json').exists())
