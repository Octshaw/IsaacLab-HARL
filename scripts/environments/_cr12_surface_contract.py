"""Layout-B surface-task inputs and versioned R8 C1 selections for nearest execution."""
import hashlib
import json
from pathlib import Path
import numpy as np
from _cr12_layout_b_profile import LayoutBTrainingContract
from _cr12_layout_b_scenario import load_training_scenario,SURFACE_ID
from _cr12_m2_b_c1 import C1Representative,selection
from _cr12_m2_a_representative import ROOT
from _cr12_scan_task_input import TASK_SOURCE


CONFIG=Path(__file__).parent/'configs/cr12_m3n4_surface_v1'
INPUT=CONFIG/'natural_input.json'
UNIFIED=CONFIG/'unified_input.json'
REVIEWED=CONFIG/'reviewed_input.json'
PREPARED=CONFIG/'prepared_input.json'
ROUTED=CONFIG/'routed_input.json'
S2A=CONFIG/'s2a_nearest_input.json'
S2A_EXTERNAL=CONFIG/'s2a_external_input.json'
S2A_ASSIGNED=CONFIG/'s2a_assigned_input.json'
R5B=CONFIG/'s2a_r5b_shared_servo_input.json'
POINT_INPUT=CONFIG/'s2a_r5b_point_to_point_v1.json'
INTEGRATED_INPUT=CONFIG/'s2a_r5b_point_to_point_integrated_v1.json'
FORCE_INPUT=CONFIG/'s2a_r6g_native_force_integrated_v1.json'
STARTUP_INPUT=CONFIG/'s2a_r6h_r1_startup_boundary_v1.json'
FORCE_CONFIG=CONFIG.parent/'cr12_native_force_arm_gravity_disabled_v1.json'
RECOVERY_INPUT=CONFIG/'s3b_arm_deadline_v1.json'
FORCE_INPUTS=(FORCE_INPUT.resolve(),STARTUP_INPUT.resolve(),RECOVERY_INPUT.resolve())
POINT_INPUTS=(POINT_INPUT.resolve(),INTEGRATED_INPUT.resolve(),*FORCE_INPUTS)
R4=CONFIG/'s2a_r4_standard_servo_input.json'
REFERENCE=CONFIG.parent/'pre/representative/r4_reference.json'


class SurfaceExecution:
    def apply_c1(self,stage,team,runtime):
        if self.standard_servo:
            from _cr12_formal_servo import author_drives
            receipt=author_drives(stage,team,runtime,speed=getattr(self,'speed',None),servo_config=getattr(self,'servo_settings',None))
            if self.formal_force:
                from _cr12_arm_link_gravity import apply_gravity
                runtime.gravity_usd=apply_gravity(stage,team)
                receipt['gravity']=runtime.gravity_usd
            return receipt
        return super().apply_c1(stage,team,runtime)

    def warmup_natural_cameras(self,runtime):
        from types import SimpleNamespace
        from run_cr12_isolated_camera import CameraRuntime
        for robot,owner in runtime.camera_team.owners.items():
            folder=runtime.output_dir/'initial_warmup'/f'r{robot}'
            folder.mkdir(parents=True,exist_ok=True)
            CameraRuntime.warmup_before_binding(SimpleNamespace(clock=runtime.clock,folder=folder),owner)



class SurfaceContract(SurfaceExecution, C1Representative):
    def __init__(self,horizon,*,task_wall=None,owned_wall=None,input_path=INPUT,carrier_profile=None,
                 observation_vnext=False):
        self.input_path=Path(input_path).resolve()
        self.observation_vnext=observation_vnext
        if self.input_path not in (INPUT.resolve(),UNIFIED.resolve(),REVIEWED.resolve(),PREPARED.resolve(),ROUTED.resolve(),S2A.resolve(),S2A_EXTERNAL.resolve(),S2A_ASSIGNED.resolve(),R4.resolve(),R5B.resolve(),*POINT_INPUTS):
            raise ValueError('Unknown versioned surface input')
        settings=json.loads(self.input_path.read_bytes())
        self.c1_robots=(0,1,2) if self.input_path!=INPUT.resolve() else (1,)
        scene=load_training_scenario(CONFIG/settings['execution'],horizon,carrier_profile)
        if scene.scenario_id!=SURFACE_ID or settings['actual']!=[scene.robot_count,scene.task_count]:
            raise ValueError('Surface task dimensions or identity differ')
        if 'route_config' in settings:
            if scene.route_planner!=json.loads((CONFIG/settings['route_config']).read_bytes()) or scene.departure_file!=settings['departure_waypoints']:
                raise ValueError('Execution map and surface route/departure selections differ')
        if self.input_path in POINT_INPUTS:
            from _cr12_demo_reference import POINT_TO_POINT
            if settings['positioning_contract']!=POINT_TO_POINT:
                raise ValueError('Point-to-point contract identity differs')
            from dataclasses import replace
            departure=settings.get('departure_contract')
            expected_departure=POINT_TO_POINT if self.input_path!=POINT_INPUT.resolve() else None
            if departure!=expected_departure:
                raise ValueError('Integrated departure contract identity differs')
            scene=replace(scene,positioning_contract=POINT_TO_POINT,departure_contract=departure)
        if self.input_path == RECOVERY_INPUT.resolve():
            robot,task=settings['fixed_entry_reference_pair']
            scene.require_pair(robot,task)
            if settings['execution_recovery'] != 'arm_deadline_v1':
                raise ValueError('Unknown execution recovery contract')
            scene=replace(scene,execution_recovery=settings['execution_recovery'],fixed_entry_reference_pair=(robot,task))
        LayoutBTrainingContract.__init__(self,scene)
        self.standard_servo=self.input_path in (R4.resolve(),R5B.resolve(),*POINT_INPUTS)
        self.formal_force=self.input_path in FORCE_INPUTS
        self.startup_linear_budget=settings.get('startup_linear_budget')
        if self.input_path in (STARTUP_INPUT.resolve(),RECOVERY_INPUT.resolve()):
            from _cr12_task_station_planar_contract import STARTUP_LINEAR_BUDGET
            if self.startup_linear_budget!=STARTUP_LINEAR_BUDGET:
                raise ValueError('Startup linear budget identity differs')
        elif self.startup_linear_budget is not None:
            raise ValueError('Unexpected startup linear budget in historical input')
        if self.standard_servo:
            from _cr12_standard_joint_servo import settings as servo_settings
            if self.input_path in (R5B.resolve(),*POINT_INPUTS):
                from _cr12_speed_integration import servo_config,work_for
                self.servo_settings=json.loads(FORCE_CONFIG.read_bytes()) if self.formal_force else servo_config()
                self.speed=work_for(scene,0)
                if self.formal_force:
                    from _cr12_arm_link_gravity import CONFIG as gravity_config
                    gravity=json.loads(gravity_config.read_bytes())
                    servo=self.servo_settings
                    if (servo['gravity_selection']!=gravity['identity'] or servo['joint_names']!=gravity['joints']
                            or servo['external_effort']!='zero' or servo['drive_type']!='force'):
                        raise ValueError('Force drive and arm gravity configuration disagree')
                    self.arm_gravity={k:gravity[k] for k in ('identity','shared_robots','joints','gravity_scope')}
                self.record_software_gains=not self.formal_force
                self.LIMITS['soft_resource_wall']=True
                identity=self.servo_settings['identity']
            else:
                identity=servo_settings()['identity']
            if settings['arm_control']!=identity or settings['drive']!={f'r{r}':identity for r in range(scene.robot_count)}:
                raise ValueError('Selected arm controller and per-robot drive identities differ')
        self.post_off_d12_budget=self.input_path in (S2A_ASSIGNED.resolve(),R4.resolve(),R5B.resolve(),*POINT_INPUTS)
        self.settings=settings
        self.METHOD=settings['method']
        self.natural_terminal=self.input_path in (S2A.resolve(),S2A_EXTERNAL.resolve(),S2A_ASSIGNED.resolve(),R4.resolve(),R5B.resolve(),*POINT_INPUTS)
        if self.natural_terminal:
            self.LIMITS['playing_updates']=max(self.LIMITS['playing_updates'],horizon+8)
            if 'initial_task_ids' in settings:
                required='external_task_ids' if 'followup_task_ids' in settings else 'nearest'
                if settings['subsequent_method']!=required:
                    raise ValueError('Surface follow-up method differs from the selected proposals')
        self.frame_pose_guard=settings.get('camera_pose_guard')
        if self.input_path!=INPUT.resolve():
            self.departure_waypoints=json.loads((CONFIG/settings['departure_waypoints']).read_bytes())
            if set(self.departure_waypoints)!={f'r{r}_t{t}' for r,t in scene.endpoint_seeds}:
                raise ValueError('Departure waypoints must cover the selected execution pairs')
            for key,waypoint in self.departure_waypoints.items():
                if np.shape(waypoint)!=(6,) or not np.isfinite(waypoint).all():
                    raise ValueError('Invalid six-joint departure waypoint for '+key)
        for name in ('measurement_profile','scan_contract','off_policy','rgb_output'):
            setattr(self,name,settings[name])
        self.owned_plain_rows=True
        self.geometry_evidence='compact_pass_v1'
        if task_wall is not None:
            self.TASK_EXECUTION_SECONDS=tuple(task_wall for _ in self.TASK_EXECUTION_SECONDS)
            self.LIMITS.update({f'task{i}_execution_s':task_wall for i in range(len(self.TASK_EXECUTION_SECONDS))})
        if owned_wall is not None:
            self.LIMITS.update(owned_tree_s=owned_wall,cumulative_tree_s=owned_wall,playing_s=owned_wall-120)

    def profile_manifest(self):
        return dict(LayoutBTrainingContract.profile_manifest(self),training=False,strongest_pass='CPU prepared surface tasks',
                    method=self.METHOD,actual=self.settings['actual'],capacity=self.settings['capacity'],
                    **(dict(post_off_tail_budget='remaining_D12_W8_plus_delivery_10s_v1') if self.post_off_d12_budget else {}))

    def build_spatial_allocation(self, team_context):
        if self.observation_vnext:
            from _cr12_spatial_allocation import CR12SpatialAllocation
            return CR12SpatialAllocation(self.scenario, team_context)
        return None

    def execution_conditions(self):
        return dict(LayoutBTrainingContract.execution_conditions(self),qualification_scope='M3/N4 surface inputs')

    def park_after_delivery(self,runtime,row):
        if self.natural_terminal:
            return False  # Continue to the common terminal owner, endpoint and seal.
        return bool(row['terminal'] and runtime.bridge.finished and runtime.bridge.administrative_horizon is None
                    and runtime.bridge.counts['completion_count']==self.scenario.task_count)


class SurfaceTrainingContract(SurfaceExecution, LayoutBTrainingContract):
    """S4 execution owners with the ordinary bounded learner and no external proposals."""
    def build_spatial_allocation(self, team_context):
        from _cr12_spatial_allocation import CR12SpatialAllocation
        return CR12SpatialAllocation(self.scenario, team_context)

    def __init__(self, scene):
        from dataclasses import replace
        from _cr12_arm_link_gravity import CONFIG as gravity_config
        from _cr12_demo_reference import POINT_TO_POINT
        from _cr12_speed_integration import work_for
        from _cr12_task_station_planar_contract import STARTUP_LINEAR_BUDGET
        settings=json.loads(STARTUP_INPUT.read_bytes())
        scene=replace(scene,positioning_contract=POINT_TO_POINT,departure_contract=POINT_TO_POINT)
        super().__init__(scene)
        self.standard_servo=self.formal_force=True
        self.record_software_gains=False
        self.servo_settings=json.loads(FORCE_CONFIG.read_bytes())
        self.speed=work_for(scene,0)
        gravity=json.loads(gravity_config.read_bytes())
        if (self.servo_settings['gravity_selection']!=gravity['identity']
                or self.servo_settings['identity']!=settings['arm_control']
                or self.servo_settings['joint_names']!=gravity['joints']
                or self.servo_settings['drive_type']!='force' or self.servo_settings['external_effort']!='zero'
                or settings['positioning_contract']!=scene.positioning_contract
                or settings['departure_contract']!=scene.departure_contract
                or settings['startup_linear_budget']!=STARTUP_LINEAR_BUDGET):
            raise ValueError('Formal Force and gravity selections disagree')
        self.arm_gravity={k:gravity[k] for k in ('identity','shared_robots','joints','gravity_scope')}
        self.startup_linear_budget=STARTUP_LINEAR_BUDGET
        self.post_off_d12_budget=True
        self.owned_plain_rows=True
        self.geometry_evidence='compact_pass_v1'
        self.frame_pose_guard=settings['camera_pose_guard']
        for key in ('measurement_profile','scan_contract','off_policy','rgb_output'):
            setattr(self,key,settings[key])
        self.departure_waypoints=json.loads((Path(scene.execution_file).parent/scene.departure_file).read_bytes())
        if set(self.departure_waypoints)!={f'r{r}_t{t}' for r,t in scene.endpoint_seeds}:
            raise ValueError('Departure plans differ from episode pairs')
        if any(np.shape(q)!=(6,) or not np.isfinite(q).all() for q in self.departure_waypoints.values()):
            raise ValueError('Expected a finite six-axis departure for each prepared pair')
        self.LIMITS.update(soft_resource_wall=True,playing_updates=max(self.LIMITS['playing_updates'],scene.horizon+8))
        self.team_graphics_limit=scene.execution_contract()['camera_coupled_limit']

    def profile_manifest(self):
        manifest = super().profile_manifest()
        manifest.update(strongest_pass='CPU prepared surface training integration', method=self.METHOD,
                        spatial_allocation='current_occupancy_and_committed_station_v1',
                        route_compatibility='sampled_proposal_and_departure_mixed_aabb_v1',
                        positioning_contract=self.scenario.positioning_contract,
                        departure_contract=self.scenario.departure_contract, arm_control=self.servo_settings['identity'],
                        gravity=self.arm_gravity['identity'], measurement_profile=self.measurement_profile,
                        scan_contract=self.scan_contract, off_policy=self.off_policy)
        return manifest


def frozen(contract,folder):
    from _cr12_failure_closeout_contract import W8_POLICY
    reference=json.loads(REFERENCE.read_bytes())
    paths={ROOT/k for k in reference['direct_input_sha256']}
    paths.update(Path(__file__).parent/name for name in ('_cr12_surface_contract.py','_cr12_scanner_measurement.py',
        '_cr12_rgbd_scan.py','_cr12_drawable_scan.py','_cr12_m2_b_c1.py','_cr12_authored_collision_refinement.py',
        '_cr12_layout_b_workpiece.py','run_cr12_isolated_camera.py','run_cr12_native_bounded_training.py',
        '_cr12_native_bounded_training.py','configs/trackscan_sharp49_ideal_v1.json','configs/cr12_full_arm_drive_tuned_r8_v1.json'))
    paths.update((contract.input_path,CONFIG/contract.settings['execution'],CONFIG/'scene.json',REFERENCE,TASK_SOURCE/'assignment_cr12_execution_adapter.py',
                  TASK_SOURCE/contract.scenario._document['task_source']['path']))
    if 'route_config' in contract.settings:
        paths.update((CONFIG/contract.settings['route_config'],Path(__file__).with_name('_cr12_point_to_point.py'),
                      Path(__file__).with_name('_cr12_transport_path.py')))
    if 'departure_waypoints' in contract.settings:
        paths.add(CONFIG/contract.settings['departure_waypoints'])
    return dict(classification='M3N4_SURFACE_TASKS',representative=SURFACE_ID,candidate=contract.CANDIDATE,case_id=contract.CASE,
        attempt_index=1,scenario=contract.scenario.identity(),scene_contract=contract.scene_contract(),limits=contract.LIMITS,
        execution_conditions=contract.execution_conditions(),observation_selection='layout-b-training',
        run_group=dict(output_relative_path=folder.resolve().relative_to(ROOT).as_posix()),wait_policy=W8_POLICY,normal_watchdog_s=8.,
        closeout_contract='failed_closeout_v1',asset_sha256=reference['asset_sha256'],
        direct_input_sha256={p.resolve().relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)},
        c1_experiment=(dict(identity='R6_R1_UNIFIED_C1',robot_ids=list(contract.c1_robots),source=selection()['source'],
            parameters=selection()['parameters']) if len(contract.c1_robots)==3 else selection()),
        evidence_revision=dict(geometry_evidence='compact_pass_v1',journal_encoding='owned_plain_v1'),
        scan_contract=contract.scan_contract,measurement_profile=contract.measurement_profile,
        rgb_output=contract.rgb_output,off_policy=contract.off_policy)


def controlled_initial(task,robot=1,execution='execution.json'):
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_transport_envelope import DEFAULT_URDF
    from _cr12_pose_control import KinematicModel
    from _cr12_mobile_base import se2_pose
    from audit_cr12_physical_candidate import gravity
    scene=load_training_scenario(CONFIG/execution,120)
    base=se2_pose(*scene.station(robot,task))
    q=np.array(scene.endpoint_seeds[robot,task])
    model=KinematicModel.from_derived_urdf(DEFAULT_URDF)
    drive=selection()['parameters']
    tau=gravity(model,q,base,load_accepted_inputs(DEFAULT_URDF)['bodies'])['hold']
    target=q+tau/drive['kp']
    if np.any(abs(tau)>drive['max_force']) or np.max(abs(target-q))>.035:
        raise ValueError('Static hold exceeds selected drive or existing controlled target gap')
    return dict(classification='NEW_CPU_IK_FK_GRAVITY_HOLD',robot_id=robot,task_id=task,station=scene.station(robot,task),
        scanner=scene.world_goal(task).tolist(),q=q.tolist(),dq=[0.]*6,q_target=target.tolist(),v_target=[0.]*6,
        static_hold_torque_Nm=tau.tolist(),root=base.tolist(),carrier=base.tolist(),agv=base.tolist())


def select_recording(record, selection):
    from _cr12_lightweight_recording import mode
    record['recording_mode'] = mode(selection)
    for name in ('_cr12_lightweight_recording.py','_cr12_runtime_support.py','_cr12_multi_robot_scene.py',
                 '_cr12_multi_robot_runtime.py','_cr12_multi_robot_bridge.py','run_cr12_carrier_transfer.py',
                 '_cr12_camera_capture.py','_cr12_multi_robot_camera.py','review_cr12_formal_servo.py'):
        source = Path(__file__).with_name(name)
        record['direct_input_sha256'][source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()


def select_s4_p1_profile(record):
    """Freeze the optional measuring tool alongside the unchanged S3 surface inputs."""
    if (record.get('surface_input') != RECOVERY_INPUT.name
            or record['surface_budget']['horizon'] != 120):
        raise ValueError('S4-A-P1 requires the S3 recovery surface and 120 business intervals')
    source = Path(__file__).with_name('_cr12_s4_p1_profiler.py')
    record['direct_input_sha256'][source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    record['s4_native_profile'] = 's4_a_p1_first_transport_v1'


def natural_record(path,folder,horizon,task_wall,owned_wall,carrier_profile=None,observation_vnext=False):
    if not all(np.isfinite(v) and v>0 for v in (task_wall,owned_wall)) or owned_wall<=120:
        raise ValueError('Supply the request wall and an App wall including closeout time')
    c=SurfaceContract(horizon,task_wall=task_wall,owned_wall=owned_wall,input_path=path,carrier_profile=carrier_profile,
                      observation_vnext=observation_vnext)
    record=frozen(c,folder)
    record.update(surface_budget=dict(horizon=horizon,task_wall=task_wall,owned_wall=owned_wall),
        nearest_reward_ledger=True)
    if observation_vnext:
        record['surface_budget']['observation_vnext'] = True
        sources = [Path(__file__).with_name(name) for name in (
            '_cr12_observation_features.py', '_cr12_spatial_allocation.py', '_cr12_route_admission.py',
            '_cr12_multi_robot_control.py', '_cr12_pose_control.py', '_cr12_multi_robot_runtime.py',
            '_cr12_multi_robot_bridge.py', '_cr12_m2_a_representative.py', 'prepare_cr12_vnext_cycle.py')]
        sources.extend(TASK_SOURCE / (name + '.py') for name in (
            'assignment_observation_vnext', 'assignment_bounded_policy_representation', 'assignment_lifecycle_transaction_runtime',
            'assignment_initial_claim_runtime', 'assignment_event_policy_decision', 'assignment_event_terminal_critic_sidecar',
            'assignment_event_profile_runtime_domain', 'assignment_event_proposal_adapter'))
        for source in sources:
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    if carrier_profile is not None:
        record['surface_budget']['carrier_profile'] = json.loads(c.scenario.carrier_profile_bytes)
        for name in ('_cr12_layout_b_profile.py', '_cr12_shared_task_scenario.py',
                     '_cr12_identifiable_translation_contract.py', '_cr12_bounded_training_config.py'):
            source = Path(__file__).with_name(name)
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    if c.input_path in (S2A.resolve(),S2A_EXTERNAL.resolve(),S2A_ASSIGNED.resolve(),R4.resolve(),R5B.resolve(),*POINT_INPUTS):
        for name in ('_cr12_surface_delivery_review.py','_cr12_multi_robot_review.py','_cr12_shared_evaluation_provider.py','_cr12_nearest_reward.py'):
            source=Path(__file__).with_name(name)
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
        record['profile']=json.loads(json.dumps(c.profile_manifest(),allow_nan=False))
    if c.standard_servo:
        from _cr12_standard_joint_servo import CONFIG as servo_config,settings as servo_settings
        record.pop('c1_experiment',None)
        record['standard_servo']=getattr(c,'servo_settings',servo_settings())
        if c.input_path in (R5B.resolve(),*POINT_INPUTS):
            from _cr12_speed_integration import MOTION,SERVO
            for source in (MOTION,SERVO,Path(__file__).with_name('_cr12_speed_integration.py')):
                record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
            for name in ('_cr12_planning_speed_margin_policy','_cr12_layout_b_scenario','_cr12_failure_closeout_contract',
                         '_cr12_multi_robot_handoff_review','_cr12_multi_robot_runtime','_cr12_task_station_planar_contract',
                         '_cr12_reselected_control','_cr12_demo_reference','_cr12_pose_control','_cr12_multi_robot_control',
                         '_cr12_multi_robot_numeric_review','_cr12_mobile_native','_cr12_identifiable_translation_runtime',
                         '_cr12_identifiable_translation_contract','_cr12_m2_a_representative','run_cr12_carrier_transfer',
                         'supervise_cr12_carrier_poisson_reference','_cr12_bounded_motion'):
                source=Path(__file__).with_name(name+'.py')
                record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
            record['work_motion']=c.scenario.work_motion
        for source in (servo_config,Path(__file__).with_name('_cr12_formal_servo.py'),Path(__file__).with_name('_cr12_standard_joint_servo.py'),
                       Path(__file__).with_name('review_cr12_formal_servo.py'),Path(__file__).with_name('audit_cr12_physical_candidate.py')):
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
    if c.input_path!=INPUT.resolve():
        record['surface_input']=c.input_path.name
    if c.input_path in POINT_INPUTS:
        record['positioning_contract']=c.scenario.positioning_contract
    if c.input_path in (INTEGRATED_INPUT.resolve(),*FORCE_INPUTS):
        record['departure_contract']=c.scenario.departure_contract
    if c.startup_linear_budget is not None:
        record['startup_linear_budget']=c.startup_linear_budget
    if c.scenario.execution_recovery:
        for source in (TASK_SOURCE/'assignment_event_profile_runtime_domain.py',Path(__file__).with_name('_cr12_camera_capture.py'),
                       Path(__file__).with_name('_cr12_single_view_capture.py'),
                       Path(__file__).with_name('_cr12_multi_robot_camera.py'),Path(__file__).with_name('_cr12_multi_robot_bridge.py')):
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
        record['execution_recovery']=c.scenario.execution_recovery
        record['fixed_entry_reference_pair']=list(c.scenario.fixed_entry_reference_pair)
    if c.formal_force:
        from _cr12_arm_link_gravity import CONFIG as gravity_config
        paths=[FORCE_CONFIG,gravity_config]
        paths.extend(Path(__file__).with_name(name+'.py') for name in (
            '_cr12_arm_link_gravity','_cr12_workpiece_pairs','_cr12_native_position_servo',
            '_cr12_multi_robot_scene','_cr12_arm_positioning_adapter','_cr12_arm_positioning_session',
            '_cr12_frozen_scenario_reuse','_cr12_multi_robot_provenance_review','analyze_cr12_surface_domain',
            '_cr12_multi_robot_business_review','_cr12_compact_closeout_io','_cr12_multi_robot_native',
            '_cr12_arm_positioning_contract','_cr12_identifiable_translation_adapter','_cr12_surface_delivery_review'))
        record['arm_gravity']=c.arm_gravity
        for source in paths:
            record['direct_input_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
    return record
