"""Approved private 2 mm mounted translation contract and pure numeric checks.

No simulation objects, getter, setter, or dated repro imports exist here. Native
authenticity and original guard calls belong to the controlled runtime and the
independent raw reviewer; source receipts bind their completed calls to samples.
"""
from __future__ import annotations

import copy
import math
import numpy as np

from _cr12_compact_closeout_contract import *
import _cr12_compact_closeout_contract as previous
import _cr12_mobile_native as native
import _cr12_pose_control as pc
import _cr12_acceleration_diagnostic_contract as acceleration_contract

CANDIDATE = 'cr12_mounted_identifiable_translation_v1'
CASE = 'MOUNTED_IDENTIFIABLE_TRANSLATION'
CASES = ACTIVE_CASES = frozenset((CASE,))
OUTPUT = ROOT / 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation'
PASS = 'LIMITED_TRANSLATION_PROTOCOL_PASS'
PARTIAL = 'LIMITED_TRANSLATION_PREFIX_ONLY'
NOT_ESTABLISHED = 'LIMITED_TRANSLATION_PROTOCOL_NOT_ESTABLISHED'
H = 0.008333333767950535
TIME_TOLERANCE_S = 1e-12
D = 0.002
N = 80
TAIL = 2
OBSERVE = 8
TARGET_COUNT = 83
MEASUREMENT_COUNT = 91
INITIALIZATION_LIMIT = 4
SAMPLE_LIMIT = MAX_ACQUISITION = 95
TOTAL_PHYSICS_LIMIT = 99
CENTRAL_TARGETS = (39, 40, 41, 42)
CENTRAL_ROWS = (40, 41, 42, 43)
ENDPOINT_ROWS = (81, 83, 91)
NO_SUBMISSION_ROWS = tuple(range(84, 92))
AQ = 0.02941398658447769
ARM_POLICY = 'UNCHANGED_AUTHORED_TARGETS'
COMPACT_SAMPLE_EVIDENCE = COMPACT_RUNTIME_EVIDENCE = True
PERSISTENCE_STATISTICS = False
LIMITS = dict(previous.LIMITS, apps=3, cumulative_tree_s=2700,
    constructor_s=180, owned_tree_s=900, closing_s=60,
    stage_updates=120, stage_s=120, playing_updates=240, playing_s=120,
    init_physics=4, measurement_intervals=91, drain_physics=4, total_physics=99,
    target_calls=83, protocol_callbacks=95, legacy_callbacks=95)
REQUIRED_SOURCE_CHECKS = frozenset(('identity_clock', 'native_layout', 'parameters',
    'root_body', 'fk', 'jacobian', 'instantaneous_twist', 'joints_trust', 'contacts',
    'geometry_envelope', 'authored_mount', 'native_targets', 'controller_unchanged'))
RESPONSE_LIMITS = dict(carrier_position_m=1e-6, carrier_rotation_rad=1e-6,
    propagation_position_m=50e-6, propagation_rotation_rad=1e-3,
    lateral_m=50e-6, gain_min=.9, gain_max=1.1,
    stop_position_m=50e-6, stop_rotation_rad=1e-3,
    central_fd_x_mps=.0034, command_acceleration_mps2=.05)


def plain(value):
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, np.generic): return value.item()
    if isinstance(value, dict): return {str(k): plain(v) for k,v in value.items()}
    if isinstance(value, (tuple,list)): return [plain(v) for v in value]
    return value


def require_case(case):
    if case != CASE: raise ValueError('Explicit identifiable translation profile required')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def readiness_contract():
    return dict(schema='cr12_identifiable_readiness_observational_v1',
        linear_norm_limit_mps=1e-4, angular_norm_limit_rps=1e-4,
        observational_only=True, drives_motion_admission=False,
        counts='qualifying observations and genuine consecutive qualifying pairs are distinct',
        parking_qualification=False, scanning_qualification=False)


def motion_contract():
    return dict(schema='cr12_identifiable_translation_motion_v1', motion_authorized=True,
        arm_policy=ARM_POLICY, distance_m=D, movement_intervals=N, native_dt_s=H,
        target_calls=TARGET_COUNT, measurement_intervals=MEASUREMENT_COUNT,
        no_submission_intervals=OBSERVE, central_rows=list(CENTRAL_ROWS),
        q_ref_freezes=0, controller_commits=0, joint_target_calls=0, hold_submissions=0,
        root_pose_writes=0, root_velocity_writes=0, joint_state_writes=0,
        external_force_or_torque_writes=0,
        only_setter='original CPU NumPy carrier RigidBodyView.set_kinematic_targets',
        response_limits=dict(RESPONSE_LIMITS), full_mechanism_qualification=False,
        parking_qualification=False, navigation='NOT_RUN')


def backend_contract():
    value=previous.backend_contract()
    value.update(target_getter_count_each='one per acquired legal sample, maximum 95',
        runtime_target_writes=83, joint_target_writes=0, sample_limit=SAMPLE_LIMIT,
        compact_sample_evidence=True, compact_runtime_evidence=True)
    return value


def comparison_contract():
    return dict(previous.comparison_contract(),equality_required_for_capture_completion=True,
        equality_required_before_motion=True,
        after_first_native_match='freeze current target arrays and exact mappings/identity; reject every later change')


def sealing_contract():
    return dict(previous.sealing_contract(), sample_limit=SAMPLE_LIMIT,
        motion_qualification='limited identified translation only',
        static_evidence='fresh source, parameter identities, B0/M0 and compiled targets once',
        dynamic_evidence='durable original packets, setter before/return/exception and per-row numeric checks')


def execution_conditions():
    return dict(previous.execution_conditions(),
        qualification_scope='current 2mm world-X translation, fixed velocity witness and eight no-submission intervals',
        sample_limit=SAMPLE_LIMIT, arm_policy=ARM_POLICY)


def protocol_manifest():
    return dict(schema=CANDIDATE,case=CASE,native_dt_s=H,time_tolerance_s=TIME_TOLERANCE_S,
        initialization_completed_limit=4,measurement_interval_limit=91,target_limit=83,
        drain_completed_limit=4,total_physics_limit=99,callback_limit=95,
        required_observed_phase='OUTSIDE_STEP',sequential_contract=observation_contract(),
        readiness=readiness_contract(),motion=motion_contract(),sealing=sealing_contract(),
        comparison=comparison_contract(),source_checks=sorted(REQUIRED_SOURCE_CHECKS),
        phases=['fresh initialization, maximum four completed intervals',
            'same-owner B0/M0 freeze and P0', '83 fixed next-boundary target consumptions',
            'eight genuine no-submission intervals', 'compact seal and bounded owned closeout'],
        baseline='actual completed b belongs only to initialization; row j is actual completed b+j',
        central_target_indices=list(CENTRAL_TARGETS),central_rows=list(CENTRAL_ROWS),
        endpoint_rows=list(ENDPOINT_ROWS),protocol_endpoint_row=83,
        no_submission_rows=list(NO_SUBMISSION_ROWS),full_mechanism_qualification=False)


def profile_manifest():
    value=previous.profile_manifest()
    value.update(schema=CANDIDATE,case=CASE,source_case_id=CASE,
        historical_prerequisite='approved v2 motion co-design and explicit new independent runtime authorization',
        backend=backend_contract(),protocol=protocol_manifest(),readiness=readiness_contract(),
        motion=motion_contract(),sealing=sealing_contract(),comparison=comparison_contract(),strongest_pass=PASS,
        runtime_target_writes=83,joint_target_writes=0,arm_policy=ARM_POLICY,
        motion_qualification='only the present limited translation protocol',
        q_ref_policy='never freeze; initialize controller once and preserve original state generation zero')
    return value


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def row_contract(baseline_completed, row):
    if type(baseline_completed) is not int or not 2<=baseline_completed<=4:
        raise ValueError('Fresh baseline must be an admitted initialization boundary 2..4')
    if type(row) is not int or not 0<=row<=91:raise ValueError('Relative protocol row outside 0..91')
    return dict(row=row,absolute_completed=baseline_completed+row,
        phase='BASELINE' if row==0 else 'TARGET_CONSUMPTION' if row<=83 else 'NO_SUBMISSION',
        consumed_target_index=row-1 if 1<=row<=83 else None,
        submit_target_index=0 if row==0 else row if row<83 else None,
        central_velocity_witness=row in CENTRAL_ROWS,
        last_possible_completed_with_four_drain=baseline_completed+91+4)


def completion_counts(*, attempted, returned, consumed, measurements, no_submission):
    failures=[]
    for key,value,expected in (('attempted',attempted,83),('returned',returned,83),
            ('consumed',consumed,83),('measurements',measurements,91),('no_submission',no_submission,8)):
        if type(value) is not int or value!=expected:
            failures.append(dict(gate='complete_'+key,value=value,limit=expected))
    return _result(failures,scope='counts only; all independent source/response/velocity/closeout gates remain required')


def _array(value, shape, name):
    result=np.asarray(value,dtype=np.float64)
    if result.shape!=shape or not np.isfinite(result).all():raise ValueError('Invalid finite '+name)
    return result


def _pose(value):
    return pc._transform(value)


def _xyzw(value):
    value=_array(value,(7,),'XYZW pose')
    return pc.pose_from_wxyz(value[:3],value[[6,3,4,5]])


def _result(failures, **fields):
    return dict(passed=not failures,failures=plain(failures),**plain(fields))


def _upper(failures, metrics, name, value, limit):
    value=float(value);limit=float(limit)
    metrics[name]=dict(value=value,limit=limit,margin=limit-value)
    if not math.isfinite(value) or value>limit:
        failures.append(dict(gate=name,value=value,limit=limit))


def _same(failures, name, value, expected):
    if plain(value)!=plain(expected):failures.append(dict(gate=name,value=plain(value),limit=plain(expected)))


def compile_trajectory(B0_xyzw, A0_pose):
    """Compile the only authorized sequence from this App's unrounded B0."""
    B0=_array(B0_xyzw,(7,),'fresh B0')
    if not np.array_equal(B0,B0.astype(np.float32).astype(float)):
        raise ValueError('B0 must retain original native float32 values')
    if np.max(np.abs(B0[:3]))>1.:raise ValueError('Fresh B0 exceeds the approved |XYZ|<=1m domain')
    C0=_xyzw(B0);A0=_pose(A0_pose);M0=pc.inverse_pose(C0)@A0
    # The original authored mount is carrier-to-root, independently checked
    # before this call, with the separate root/agv consistency gate. Applying
    # its 500um threshold directly to A0 would silently narrow that contract.
    rotation_budget=2*math.sin(native.THRESHOLDS['native_rotation_resolution_rad'])*float(np.linalg.norm(M0[:3,3]))
    remaining=RESPONSE_LIMITS['propagation_position_m']-4*native.THRESHOLDS['native_pose_resolution_m']-rotation_budget
    if remaining<=0:raise ValueError('No positive fresh propagation error budget')
    offsets=[];design=[]
    for k in range(TARGET_COUNT):
        u=min(k,N)/N;s=10*u**3-15*u**4+6*u**5
        offset=np.array([D*s,0.,0.]);offsets.append(offset);design.append(B0[:3]+offset)
    offsets=np.asarray(offsets);design=np.asarray(design);targets=design.astype(np.float32)
    targets_xyzw=np.column_stack((targets,np.tile(B0[3:].astype(np.float32),(TARGET_COUNT,1)))).astype(np.float32)
    p=targets.astype(float);velocity=np.zeros_like(p);velocity[1:]=np.diff(p,axis=0)/H
    acceleration=np.zeros_like(p);acceleration[1:]=np.diff(velocity,axis=0)/H
    vmax=float(np.max(np.linalg.norm(velocity,axis=1)));amax=float(np.max(np.linalg.norm(acceleration,axis=1)))
    if not np.isfinite(targets_xyzw).all() or np.max(np.abs(p))>=2.:
        raise ValueError('Compiled target domain or finite check failed')
    if (not np.array_equal(targets_xyzw[0],B0.astype(np.float32))
            or not np.array_equal(targets_xyzw[80],targets_xyzw[81])
            or not np.array_equal(targets_xyzw[81],targets_xyzw[82])
            or not np.array_equal(velocity[-1],np.zeros(3)) or not np.array_equal(acceleration[-1],np.zeros(3))):
        raise ValueError('Identity, final repeats, or no-submission transition differs')
    if np.any(np.diff(p[:,0])<0) or not np.array_equal(p[:,1:],np.tile(B0[1:3],(TARGET_COUNT,1))):
        raise ValueError('Compiled sequence is not the approved world +X translation')
    if vmax>native.THRESHOLDS['base_linear_speed_mps'] or amax>RESPONSE_LIMITS['command_acceleration_mps2'] or amax>AQ:
        raise ValueError('Compiled command velocity or acceleration budget exceeded')
    half_ulp=2.**-24
    computed_aq=10/math.sqrt(3)*D/(N*H)**2+4*half_ulp/H**2
    if computed_aq!=AQ:raise ValueError('Frozen full-coordinate acceleration budget changed')
    central=min(float(velocity[k,0]) for k in CENTRAL_TARGETS)
    witness_margin=central-2*native.THRESHOLDS['native_pose_resolution_m']/H-RESPONSE_LIMITS['central_fd_x_mps']
    if witness_margin<=0:raise ValueError('Fresh quantized sequence lacks the fixed-window witness margin')
    metrics=dict(max_speed_mps=vmax,max_acceleration_mps2=amax,
        command_acceleration_margin_mps2=.05-amax,full_coordinate_acceleration_bound_mps2=AQ,
        effective_displacement_world_m=(p[-1]-p[0]).tolist(),
        max_component_quantization_error_m=float(np.max(np.abs(p-design))),
        first_move_increment_m=(p[1]-p[0]).tolist(),last_move_increment_m=(p[80]-p[79]).tolist(),
        last_repeat_velocities_mps=velocity[-2:].tolist(),last_repeat_accelerations_mps2=acceleration[-2:].tolist(),
        repeated_target_indices=[int(k+1) for k in np.where(np.linalg.norm(np.diff(p,axis=0),axis=1)==0)[0]],
        central_fd_x_mps={str(k):float(velocity[k,0]) for k in CENTRAL_TARGETS},
        central_margin_after_two_end_allowance_mps=witness_margin,submissions=83,measurements=91,no_submission=8)
    return dict(schema='cr12_identifiable_compiled_trajectory_v1',B0_xyzw=B0.copy(),B0_pose=C0.copy(),A0_pose=A0.copy(),M0=M0.copy(),
        targets_xyzw=targets_xyzw,targets=targets,design=design,offsets=offsets,velocity=velocity,acceleration=acceleration,
        metrics=metrics,error_budget=dict(four_end_position_allowance_m=20e-6,
            full_M0_translation_norm_m=float(np.linalg.norm(M0[:3,3])),rotation_lever_allowance_m=rotation_budget,
            remaining_propagation_budget_m=remaining))


def freeze_targets(evidence):
    """Validate numeric capture completeness; provenance is independently bound."""
    if evidence['status']!='COMPLETE' or evidence['comparison']['status']!='SAMPLED_NATIVE_TARGETS_MATCH_SOURCE':
        raise ValueError('Fresh native targets do not match this pre-PLAY source')
    result={}
    for kind,api,unit in (('position','get_dof_position_targets','radian'),('velocity','get_dof_velocity_targets','radian/second')):
        row=evidence[kind];packet=row['packet'];meta=packet['descriptor']
        if (row['valid'] is not True or row['api']!=api or row['unit']!=unit or meta['shape']!=[1,6]
                or meta['dtype']!='float32' or meta['device']!='cpu' or meta['type']!='numpy.ndarray'):
            raise ValueError('Native target packet contract differs')
        values=_array(packet['values'],(1,6),kind+' target')
        if not np.array_equal(values,values.astype(np.float32).astype(float)):
            raise ValueError('Native target copy is not exact float32')
        result[kind]=values.tolist()
    for key in ('mapping','native_mapping_metadata','identity'):
        result[key]=copy.deepcopy(evidence[key])
    return result


def unchanged_arm_state(controller, baseline_controller, drive_evidence, frozen_targets):
    failures=[]
    if controller is None or baseline_controller is None:
        return _result([dict(gate='controller_missing',value=None,limit='same initialized controller')])
    _same(failures,'controller_unchanged',controller,baseline_controller)
    if type(controller.get('generation')) is not int or controller['generation']!=0:
        failures.append(dict(gate='controller_generation',value=controller.get('generation'),limit=0))
    try:
        current=freeze_targets(drive_evidence)
        _same(failures,'native_targets_frozen',current,frozen_targets)
    except (KeyError,TypeError,ValueError) as exc:
        failures.append(dict(gate='native_targets',value=str(exc),limit='complete finite fresh source match'))
    return _result(failures)


def _sample_clock(sample):
    stamp=sample['clock']
    if (not isinstance(stamp,(tuple,list)) or len(stamp)!=2 or type(stamp[0]) is not int
            or stamp[0]<0 or not math.isfinite(float(stamp[1]))):raise ValueError('Invalid actual completed clock')
    return stamp[0],float(stamp[1])


def source_receipt_metrics(sample, receipt):
    """Check binding of completed runtime/reviewer guard calls, never source labels."""
    failures=[]
    if not isinstance(receipt,dict):return _result([dict(gate='source_receipt_missing',value=None,limit='completed original checks')])
    try:
        _sample_clock(sample)
        for key,expected in (('clock',list(sample['clock'])),('identity',sample['identity']),('phase','OUTSIDE_STEP'),('pending',0)):
            if key not in receipt:raise ValueError('Missing receipt '+key)
            _same(failures,'source_receipt_'+key,receipt[key],expected)
        if type(receipt['pending']) is not int or receipt['pending']!=0:raise ValueError('Invalid actual pending count')
        _sample_clock(dict(clock=receipt['clock']))
        if type(receipt['owner_token']) is not int or receipt['owner_token']<1:raise ValueError('Invalid actual owner token')
        checks=receipt['checks']
        if not isinstance(checks,(list,tuple)) or len(checks)!=len(set(checks)) or not REQUIRED_SOURCE_CHECKS<=set(checks):
            raise ValueError('Incomplete actual original source checks')
    except (KeyError,TypeError,ValueError) as exc:
        failures.append(dict(gate='source_receipt_incomplete',value=str(exc),limit=sorted(REQUIRED_SOURCE_CHECKS)))
    return _result(failures)


def residual_budget(sample):
    failures=[];budgets={}
    for name,raw in (('carrier',sample['carrier']['link_velocity_w']),('agv',sample['body_link_velocity_w'][0])):
        twist=_array(raw,(6,),name+' world link-origin twist')
        linear=AQ+float(np.linalg.norm(twist[:3]))/H+2*5e-6/H
        angular=float(np.linalg.norm(twist[3:]))/H+2*5e-6/H
        budgets[name]=dict(actual_twist_world_link=twist.tolist(),initial_to_zero_linear_mps2=float(np.linalg.norm(twist[:3]))/H,
            worst_quantized_command_acceleration_mps2=AQ,linear_total_mps2=linear,linear_margin_mps2=.1-linear,
            angular_total_rps2=angular,angular_margin_rps2=.3-angular)
        if linear>.1:failures.append(dict(gate=name+'_first_interval_linear_budget',value=linear,limit=.1))
        if angular>.3:failures.append(dict(gate=name+'_first_interval_angular_budget',value=angular,limit=.3))
    return _result(failures,budgets=budgets)


def _points(sample):
    return {'carrier':(_pose(sample['carrier']['pose']),_array(sample['carrier']['link_velocity_w'],(6,),'carrier twist')),
        'agv':(_pose(sample['body_poses']['agv']),_array(sample['body_link_velocity_w'][0],(6,),'agv twist')),
        'root':(_pose(sample['root_pose']),_array(sample['root_link_velocity_w'],(6,),'root twist'))}


def source_pose_metrics(sample, *, mount_error=None):
    """Original mount/root-agv gates; share only this call's raw mount error."""
    failures=[];metrics={};points=_points(sample);t=native.THRESHOLDS
    for prefix,left,right,plimit,alimit in (
            ('original_absolute_mount','carrier','root',t['position_tracking_m'],t['rotation_tracking_rad']),
            ('original_root_body','root','agv',t['root_body_position_m'],t['root_body_rotation_rad'])):
        position,angle=(mount_error if prefix=='original_absolute_mount' and mount_error is not None
            else pc.pose_error(points[left][0],points[right][0]))
        _upper(failures,metrics,prefix+'_m',position,plimit)
        _upper(failures,metrics,prefix+'_rad',angle,alimit)
    return _result(failures,metrics=metrics)


def pair_metrics(previous_sample, sample, *,
        acceleration_policy=acceleration_contract.STOP_ON_MODEL_BUDGET,
        acceleration_scope=None, acceleration_sink=None,root_linear_fd_revision=None,work=None):
    from _cr12_demo_fd_diagnostic import validate_revision,observation,angular_enabled
    validate_revision(root_linear_fd_revision)
    linear_diagnostics={};angular_diagnostics={}
    failures=[];metrics={};points={}
    diagnostic=None
    if acceleration_policy != acceleration_contract.STOP_ON_MODEL_BUDGET:
        diagnostic=acceleration_contract.evaluate_acceleration(previous_sample,sample,
            policy=acceleration_policy,scope=acceleration_scope,thresholds=native.THRESHOLDS,h=H)
        if acceleration_sink is not None:acceleration_sink(copy.deepcopy(diagnostic))
    elif acceleration_scope is not None:
        raise ValueError('Legacy/fresh acceleration STOP cannot claim diagnostic scope')
    before=_sample_clock(previous_sample);after=_sample_clock(sample)
    if after[0]!=before[0]+1 or abs(after[1]-before[1]-H)>TIME_TOLERANCE_S:
        failures.append(dict(gate='adjacent_actual_clock',value=[before,after],limit='one completed boundary and h within 1e-12'))
    _same(failures,'pair_articulation_identity',sample['identity'],previous_sample['identity'])
    _same(failures,'pair_carrier_identity',sample['carrier']['identity'],previous_sample['carrier']['identity'])
    prev=_points(previous_sample);current=_points(sample);t=native.THRESHOLDS
    for name,(pose,twist) in current.items():
        fd=native.interval_twist(prev[name][0],pose,H);residual=twist-fd
        points[name]=dict(fd_twist_world=fd.tolist(),native_link_twist_world=twist.tolist(),
            native_minus_fd_world=residual.tolist(),native_acceleration_world=((twist-prev[name][1])/H).tolist())
        if root_linear_fd_revision is not None and name in ('root','agv'):
            d=observation(twist[:3],fd[:3],t['fd_linear_mps'],revision=root_linear_fd_revision);linear_diagnostics[name]=d
            metrics[name+'_fd_linear_mps']=dict(value=d['residual_mps'],limit=t['fd_linear_mps'],
                margin=t['fd_linear_mps']-d['residual_mps'],disposition='DIAGNOSTIC_ONLY')
        else:
            _upper(failures,metrics,name+'_fd_linear_mps',np.linalg.norm(residual[:3]),t['fd_linear_mps'])
        if angular_enabled(root_linear_fd_revision) and name in ('root','agv'):
            d=observation(twist[3:],fd[3:],t['fd_angular_rps'],revision=root_linear_fd_revision,angular=True);angular_diagnostics[name]=d
            metrics[name+'_fd_angular_rps']=dict(value=d['residual_rps'],limit=t['fd_angular_rps'],
                margin=t['fd_angular_rps']-d['residual_rps'],disposition='DIAGNOSTIC_ONLY')
        else:
            _upper(failures,metrics,name+'_fd_angular_rps',np.linalg.norm(residual[3:]),t['fd_angular_rps'])
    pose,twist=current['root'];old_pose,old_twist=prev['root']
    increment_dt = H if work and work.get('schema') == 'cr12_carrier_direct_v1' else pc.DT
    angular_limit = (work or {}).get('actual_yaw_guard_rad_s', t['base_angular_speed_rps'])
    dp,da=pc.pose_error(pose,old_pose);acceleration=(twist-old_twist)/H
    for key,value,limit in (
        ('base_linear_speed_mps',np.linalg.norm(twist[:3]),(work['carrier_actual_guard_m_s'] if work else t['base_linear_speed_mps'])+t['native_linear_velocity_resolution_mps']),
        ('base_angular_speed_rps',np.linalg.norm(twist[3:]),angular_limit+t['native_angular_velocity_resolution_rps']),
        ('base_translation_increment_m',dp,(work['carrier_actual_guard_m_s'] if work else t['base_linear_speed_mps'])*increment_dt+2*t['native_pose_resolution_m']),
        ('base_rotation_increment_rad',da,angular_limit*increment_dt+2*t['native_rotation_resolution_rad']),
        ('base_linear_acceleration_mps2',np.linalg.norm(acceleration[:3]),t['base_linear_acceleration_mps2']+t['native_linear_acceleration_allowance_mps2']),
        ('base_angular_acceleration_rps2',np.linalg.norm(acceleration[3:]),t['base_angular_acceleration_rps2']+t['native_angular_acceleration_allowance_rps2'])):
        if diagnostic is not None and key in acceleration_contract.ACCELERATION_GATES:
            # Preserve the original pair's divide-before-norm numeric report.
            # Only the original writer norm-before-divide predicate generates
            # new-profile events, including a possible one-ULP boundary split.
            metrics[key]=dict(value=float(value),limit=float(limit),margin=float(limit-value),
                arithmetic='norm(delta/h)',disposition='canonical writer diagnostic',
                canonical_value=diagnostic['metrics'][key]['value'])
        else:
            _upper(failures,metrics,key,value,limit)
    result=_result(failures,metrics=metrics,points=points)
    if root_linear_fd_revision is not None:result['root_linear_fd_diagnostic']=linear_diagnostics
    if angular_enabled(root_linear_fd_revision):result['root_angular_fd_diagnostic']=angular_diagnostics
    if diagnostic is not None:result['acceleration']=diagnostic
    return result


def admission_metrics(previous_sample, sample, *, previous_receipt, current_receipt):
    source=source_receipt_metrics(sample,current_receipt);failures=list(source['failures'])
    failures.extend(source_pose_metrics(sample)['failures'])
    pair=None
    if previous_sample is None:
        failures.append(dict(gate='need_previous_valid_sample',value=None,limit='two actual adjacent validated boundaries'))
    else:
        prior=source_receipt_metrics(previous_sample,previous_receipt)
        failures.extend(dict(r,gate='previous:'+r['gate']) for r in prior['failures'])
        failures.extend(dict(r,gate='previous:'+r['gate']) for r in source_pose_metrics(previous_sample)['failures'])
        if (isinstance(previous_receipt,dict) and isinstance(current_receipt,dict)
                and type(previous_receipt.get('owner_token')) is int and type(current_receipt.get('owner_token')) is int
                and current_receipt['owner_token']<=previous_receipt['owner_token']):
            failures.append(dict(gate='pair_owner_sequence',value=current_receipt['owner_token'],limit='greater than previous owner'))
        pair=pair_metrics(previous_sample,sample);failures.extend(pair['failures'])
    budget=residual_budget(sample);failures.extend(budget['failures'])
    return _result(failures,admissible=not failures,budgets=budget['budgets'],pair=pair,
        qualification='MOTION_START_ADMISSION_PASS' if not failures else 'MOTION_START_ADMISSION_NOT_ESTABLISHED')


def endpoint_metrics(baseline, sample, plan):
    failures=[];metrics={};base=_points(baseline);actual=_points(sample)
    dc=actual['carrier'][0][:3,3]-base['carrier'][0][:3,3]
    da=actual['agv'][0][:3,3]-base['agv'][0][:3,3]
    expected=float(np.asarray(plan['targets'])[-1,0])-float(np.asarray(plan['targets'])[0,0])
    _upper(failures,metrics,'carrier_endpoint_displacement_error_m',abs(float(dc[0])-expected),RESPONSE_LIMITS['carrier_position_m'])
    if dc[0]<=0:failures.append(dict(gate='positive_carrier_displacement',value=float(dc[0]),limit='>0'))
    if da[0]<=0:failures.append(dict(gate='positive_agv_displacement',value=float(da[0]),limit='>0'))
    gain=float(da[0]/dc[0]) if dc[0]!=0 else None
    if gain is None or not .9<=gain<=1.1:failures.append(dict(gate='signed_agv_carrier_gain',value=gain,limit=[.9,1.1]))
    for name,value in (('carrier',dc),('agv',da)):
        _upper(failures,metrics,name+'_lateral_m',np.linalg.norm(value[1:]),RESPONSE_LIMITS['lateral_m'])
    return _result(failures,metrics=metrics,carrier_displacement_m=dc.tolist(),agv_displacement_m=da.tolist(),signed_gain=gain)


def response_metrics(baseline, previous_sample, sample, *, row, plan, stop_baseline=None,
        acceleration_policy=acceleration_contract.STOP_ON_MODEL_BUDGET,
        acceleration_scope=None, acceleration_sink=None):
    if type(row) is not int or not 1<=row<=MEASUREMENT_COUNT:raise ValueError('Response row outside 1..91')
    failures=[];metrics={};current=_points(sample);base=_points(baseline)
    b,bt=_sample_clock(baseline);actual=_sample_clock(sample)
    if actual[0]!=b+row or abs(actual[1]-bt-row*H)>TIME_TOLERANCE_S:
        failures.append(dict(gate='absolute_response_clock',value=actual,limit=[b+row,bt+row*H]))
    pair=pair_metrics(previous_sample,sample,acceleration_policy=acceleration_policy,
        acceleration_scope=acceleration_scope,acceleration_sink=acceleration_sink);failures.extend(pair['failures'])
    frozen=pc.inverse_pose(base['carrier'][0])@base['agv'][0]
    if not np.array_equal(np.asarray(plan['M0']),frozen):
        failures.append(dict(gate='frozen_M0_changed',value=np.asarray(plan['M0']).tolist(),limit=frozen.tolist()))
    if not np.array_equal(np.asarray(plan['B0_pose']),base['carrier'][0]):
        failures.append(dict(gate='frozen_B0_changed',value=np.asarray(plan['B0_pose']).tolist(),limit=base['carrier'][0].tolist()))
    target_index=row-1 if row<=TARGET_COUNT else None
    reference_pose=_xyzw(np.asarray(plan['targets_xyzw'])[min(row-1,TARGET_COUNT-1)])
    if target_index is not None:
        pe,ae=pc.pose_error(current['carrier'][0],reference_pose)
        _upper(failures,metrics,'carrier_consumption_position_m',pe,RESPONSE_LIMITS['carrier_position_m'])
        _upper(failures,metrics,'carrier_consumption_rotation_rad',ae,RESPONSE_LIMITS['carrier_rotation_rad'])
    # Original tracking always compares both original points directly to the
    # submitted carrier reference, including the unchanged final target during
    # true no-submission intervals. M0 is only the added AGV propagation gate.
    for name in ('carrier','root'):
        rp,ra=pc.pose_error(current[name][0],reference_pose)
        _upper(failures,metrics,'original_'+name+'_target_tracking_m',rp,native.THRESHOLDS['position_tracking_m'])
        _upper(failures,metrics,'original_'+name+'_target_tracking_rad',ra,native.THRESHOLDS['rotation_tracking_rad'])
    expected=current['carrier'][0]@frozen
    pe,ae=pc.pose_error(current['agv'][0],expected)
    _upper(failures,metrics,'frozen_M0_propagation_m',pe,RESPONSE_LIMITS['propagation_position_m'])
    _upper(failures,metrics,'frozen_M0_propagation_rad',ae,RESPONSE_LIMITS['propagation_rotation_rad'])
    mp,ma=pc.pose_error(current['root'][0],current['carrier'][0])
    _upper(failures,metrics,'original_absolute_mount_m',mp,native.THRESHOLDS['position_tracking_m'])
    _upper(failures,metrics,'original_absolute_mount_rad',ma,native.THRESHOLDS['rotation_tracking_rad'])
    rp,ra=pc.pose_error(current['root'][0],current['agv'][0])
    _upper(failures,metrics,'original_root_body_m',rp,native.THRESHOLDS['root_body_position_m'])
    _upper(failures,metrics,'original_root_body_rad',ra,native.THRESHOLDS['root_body_rotation_rad'])
    for name in ('carrier','agv'):
        delta=current[name][0][:3,3]-base[name][0][:3,3]
        _upper(failures,metrics,name+'_lateral_m',np.linalg.norm(delta[1:]),RESPONSE_LIMITS['lateral_m'])
    central={}
    if row in CENTRAL_ROWS:
        for name in ('carrier','agv'):
            fd=pair['points'][name]['fd_twist_world'];twist=current[name][1]
            central[name]=dict(fd_x_mps=float(fd[0]),native_x_mps=float(twist[0]),
                native_fd_linear_error_mps=pair['metrics'][name+'_fd_linear_mps']['value'])
            if fd[0]<RESPONSE_LIMITS['central_fd_x_mps']:
                failures.append(dict(gate=name+'_central_fd_x',value=fd[0],limit=RESPONSE_LIMITS['central_fd_x_mps']))
    if row in NO_SUBMISSION_ROWS:
        if stop_baseline is None:failures.append(dict(gate='stop_baseline_missing',value=None,limit='frozen actual row83'))
        else:
            if _sample_clock(stop_baseline)[0]!=b+TARGET_COUNT:
                failures.append(dict(gate='stop_baseline_clock',value=list(stop_baseline['clock']),limit=b+83))
            stopped=_points(stop_baseline)
            for name in ('carrier','agv'):
                hp,ha=pc.pose_error(current[name][0],stopped[name][0])
                _upper(failures,metrics,name+'_no_submission_drift_m',hp,RESPONSE_LIMITS['stop_position_m'])
                _upper(failures,metrics,name+'_no_submission_rotation_rad',ha,RESPONSE_LIMITS['stop_rotation_rad'])
    endpoint=endpoint_metrics(baseline,sample,plan) if row in ENDPOINT_ROWS else None
    # Protocol gain/displacement endpoint is fixed at row83. Rows81/91 are
    # recorded explicitly; row91 uses the separately frozen stop retention gate.
    if row==83:failures.extend(endpoint['failures'])
    twist=current['root'][1]
    return _result(failures,row=row,target_index=target_index,metrics=metrics,pair=pair,
        central_velocity_witness=central,endpoint=endpoint,
        old_readiness_observation=bool(np.linalg.norm(twist[:3])<=1e-4 and np.linalg.norm(twist[3:])<=1e-4))
