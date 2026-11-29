"""Pure active-phase source/response checks for the approved single fixture.

These functions validate copied facts. Only the serial runtime or independent
raw review can establish that the referenced native checks actually executed.
"""
from __future__ import annotations
import copy
import math
import numpy as np
import _cr12_pose_control as pc
import _cr12_task_station_planar_contract as planar
import _cr12_identifiable_translation_contract as original
import _cr12_acceleration_diagnostic_contract as acceleration

ARM_PROFILE = acceleration.ARM_PROFILE
HOLD_PROFILE = acceleration.HOLD_PROFILE
LIFECYCLE_PROFILE = acceleration.LIFECYCLE_PROFILE
TWO_TASK_PROFILE = acceleration.TWO_TASK_PROFILE
MULTI_ROBOT_PROFILE = acceleration.MULTI_ROBOT_PROFILE
SHARED_MULTI_ROBOT_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_v1'
SHARED_MULTI_ROBOT_PROFILES = acceleration.SHARED_PROFILES
ACTIVE_SOURCE_CHECKS = (original.REQUIRED_SOURCE_CHECKS-
    {'geometry_envelope','controller_unchanged','native_targets'}) | frozenset(
    ('geometry_collision','controller_transaction','native_targets_committed','fixed_station','active_diagnostics'))


def active_source_receipt_metrics(sample,receipt):
    if isinstance(receipt,dict) and receipt.get('profile') in (MULTI_ROBOT_PROFILE,*SHARED_MULTI_ROBOT_PROFILES):
        return _multi_robot_receipt_metrics(sample,receipt)
    failures=[]
    try:
        original._sample_clock(sample)
        if not isinstance(receipt,dict):raise ValueError('Active source receipt missing')
        profile = receipt.get('profile')
        if profile not in (ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE,TWO_TASK_PROFILE):raise ValueError('Active receipt profile differs')
        command=receipt['last_committed_command_id']
        expected_phase=acceleration.phase_for_row(1023+command, profile, phase_context=receipt)
        for key,expected in [('clock',list(sample['clock'])),('identity',sample['identity']),
                ('phase','OUTSIDE_STEP'),('pending',0),('execution_phase',expected_phase)]:
            if receipt.get(key)!=expected:raise ValueError('Active receipt '+key+' differs')
        if type(receipt['pending']) is not int or type(receipt['owner_token']) is not int or receipt['owner_token']<1:
            raise ValueError('Active owner/clock invalid')
        checks=receipt['checks']
        required=ACTIVE_SOURCE_CHECKS
        if profile==TWO_TASK_PROFILE and expected_phase=='TRANSPORT_JOINT_HOLD':
            required=(required-{'fixed_station'})|{'geometry_envelope','carrier_response'}
        if (not isinstance(checks,(list,tuple)) or len(checks)!=len(set(checks)) or
                not required<=set(checks) or
                ({'controller_unchanged','native_targets'}|({'geometry_envelope'} if expected_phase!='TRANSPORT_JOINT_HOLD' else set())) & set(checks)):
            raise ValueError('Active checks missing or passive checks falsely claimed')
        generation=receipt['controller_generation']
        maximum = 4521 if profile == TWO_TASK_PROFILE else 1809 if profile == LIFECYCLE_PROFILE else 1801 if profile == HOLD_PROFILE else 960
        if type(generation) is not int or type(command) is not int or not 1<=command<=maximum or generation!=command:
            raise ValueError('Active command/generation relationship invalid')
        interval=receipt['acceleration']['interval_ref']
        if (receipt['acceleration'].get('profile')!=profile or
                receipt['acceleration'].get('policy_version')!=acceleration.VERSION or
                receipt['acceleration'].get('policy')!=acceleration.RECORD_MODEL_BUDGET_EVENT or
                interval.get('event')!='task_station_planar_acceleration_interval' or
                type(interval.get('journal_sequence')) is not int or interval['journal_sequence']<1 or
                interval.get('clock')!=list(sample['clock']) or interval.get('row')!=1023+command):
            raise ValueError('Active source acceleration receipt differs')
    except (KeyError,TypeError,ValueError) as exc:
        failures.append(dict(gate='active_source_receipt',value=str(exc),limit='complete current active checks'))
    return dict(passed=not failures,failures=failures)


def _multi_robot_receipt_metrics(sample,receipt):
    failures=[]
    try:
        original._sample_clock(sample)
        profile=receipt['profile']
        row=receipt['relative_row'];phase=acceleration.phase_for_row(row,profile,phase_context=receipt)
        if receipt.get('clock')!=list(sample['clock']) or receipt.get('identity')!=sample['identity']:
            raise ValueError('M2 receipt actual clock/identity differs')
        if receipt.get('phase')!='OUTSIDE_STEP' or receipt.get('pending')!=0 or type(receipt.get('owner_token')) is not int or receipt['owner_token']<1:
            raise ValueError('M2 receipt current outside-step owner missing')
        command=receipt['last_committed_command_id'];generation=receipt['controller_generation']
        if profile in SHARED_MULTI_ROBOT_PROFILES:
            robot=receipt.get('robot_id')
            from _cr12_shared_task_scenario import execution_contract_for_profile,scenario_from_identity
            scenario=None if receipt.get('actual_scene') is None else scenario_from_identity(receipt['actual_scene'])
            if scenario is not None and scenario.profile!=profile:raise ValueError('Shared active receipt scene/profile differs')
            if type(robot) is not int or robot not in range(2 if scenario is None else scenario.robot_count):
                raise ValueError('Shared active receipt robot differs')
            budget=execution_contract_for_profile(profile) if scenario is None else scenario.execution_contract()
            maximum=budget['joint_limits'][robot]
        else:maximum=4653
        if type(command) is not int or not 1<=command<=maximum or generation!=command:
            raise ValueError('M2 last command/generation differs')
        required=ACTIVE_SOURCE_CHECKS
        if receipt.get('actuation_mode')=='effort':
            required=(required-{'native_targets_committed'})|{'native_effort_committed'}
        if phase=='TRANSPORT_JOINT_HOLD':required=(required-{'fixed_station'})|{'geometry_envelope','carrier_response'}
        checks=receipt.get('checks')
        if (not isinstance(checks,(list,tuple)) or len(checks)!=len(set(checks)) or not required<=set(checks)
                or {'controller_unchanged','native_targets'}&set(checks)):
            raise ValueError('M2 source checks incomplete or passive claims reused')
        acc=receipt['acceleration'];ref=acc['interval_ref']
        if (acc.get('profile')!=profile or acc.get('policy_version')!=acceleration.VERSION
                or acc.get('policy')!=acceleration.RECORD_MODEL_BUDGET_EVENT
                or ref.get('event')!='task_station_planar_acceleration_interval'
                or ref.get('clock')!=list(sample['clock']) or ref.get('row')!=row
                or type(ref.get('journal_sequence')) is not int or ref['journal_sequence']<1):
            raise ValueError('M2 source acceleration reference differs')
    except (KeyError,TypeError,ValueError) as exc:
        failures.append(dict(gate='multi_robot_active_source_receipt',value=str(exc),limit='current independently checked slot'))
    return dict(passed=not failures,failures=failures)


def active_response_metrics(baseline,previous,sample,*,row,plan,stop_baseline,acceleration_scope,motion_baseline=None):
    if not isinstance(acceleration_scope,dict):raise ValueError('Explicit active acceleration scope required')
    profile=acceleration_scope.get('profile')
    if profile not in (ARM_PROFILE,HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE):raise ValueError('Active response profile differs')
    maximum=5544 if profile==TWO_TASK_PROFILE else 2832 if profile==LIFECYCLE_PROFILE else 2824 if profile==HOLD_PROFILE else 1983
    if type(row) is not int or not 1024<=row<=maximum:
        raise ValueError('Active response row outside 1024..'+str(maximum))
    phase=acceleration.phase_for_row(row,profile,phase_context=acceleration_scope)
    if acceleration_scope.get('row')!=row or acceleration_scope.get('phase')!=phase:
        raise ValueError('Active response/scope row differs')
    pair=original.pair_metrics(previous,sample,acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
        acceleration_scope=acceleration_scope)
    failures=copy.deepcopy(pair['failures']);metrics={}
    pose=original.source_pose_metrics(sample);failures.extend(pose['failures']);metrics.update(pose['metrics'])
    station=planar.station_metrics(sample['body_poses']['agv'],plan.get('station'));failures.extend(station['failures'])
    b,bt=original._sample_clock(baseline);step,time=original._sample_clock(sample)
    if step!=b+row or abs(time-bt-row*acceleration.H)>acceleration.TIME_TOLERANCE_S:
        failures.append(dict(gate='active_response_clock',value=[step,time],limit=[b+row,bt+row*acceleration.H]))
    motion_baseline=baseline if motion_baseline is None else motion_baseline
    points=original._points(sample);start=original._points(motion_baseline)
    for key in ('identity',):
        if sample[key]!=baseline[key]:failures.append(dict(gate='active_'+key,value='changed',limit='same fresh identity'))
    if sample['carrier']['identity']!=baseline['carrier']['identity']:
        failures.append(dict(gate='active_carrier_identity',value='changed',limit='same fresh identity'))
    frozen=pc.inverse_pose(start['carrier'][0])@start['agv'][0]
    if not np.array_equal(np.asarray(plan['M0']),frozen):raise ValueError('Frozen M0 changed')
    reference=original._xyzw(np.asarray(plan['targets_xyzw'])[-1])
    for name in ('carrier','root'):
        pe,ae=pc.pose_error(points[name][0],reference)
        original._upper(failures,metrics,'original_'+name+'_target_tracking_m',pe,.0005)
        original._upper(failures,metrics,'original_'+name+'_target_tracking_rad',ae,.001)
    if stop_baseline is None:raise ValueError('Original fixed row903 drift baseline missing')
    if (original._sample_clock(stop_baseline)[0]!=original._sample_clock(motion_baseline)[0]+903 or
            stop_baseline['identity']!=baseline['identity']):raise ValueError('Original stopped baseline changed')
    stopped=original._points(stop_baseline)
    diagnostics={}
    def diagnostic(name,value,limit):
        if not math.isfinite(value):raise ValueError('Nonfinite active diagnostic')
        diagnostics[name]=dict(value=value,original_limit=limit,exceeded=value>limit,disposition='ACTIVE_DIAGNOSTIC')
    pe,ae=pc.pose_error(points['agv'][0],points['carrier'][0]@frozen)
    diagnostic('frozen_M0_propagation_m',pe,50e-6);diagnostic('frozen_M0_propagation_rad',ae,.001)
    for name in ('carrier','agv'):
        pe,ae=pc.pose_error(points[name][0],stopped[name][0])
        diagnostic(name+'_no_submission_drift_m',pe,50e-6)
        diagnostic(name+'_no_submission_drift_rad',ae,.001)
    return dict(passed=not failures,failures=failures,row=row,phase=phase,
        metrics=metrics,station=station,pair=pair,active_diagnostics=diagnostics)
