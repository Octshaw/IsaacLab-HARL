"""One authorized session-layer articulation opinion, before PLAY/native views.

These are composed USD observations, not a native sleep-parameter readback.
No native packages are imported here; USD imports occur only in explicit calls.
"""
from __future__ import annotations

import copy
import math

PROFILE = 'cr12_task_station_sleep_off_intervention_v1'
ARM_PROFILE = 'cr12_task_station_arm_positioning_v1'
HOLD_PROFILE = 'cr12_task_station_hold_camera_v1'
LIFECYCLE_PROFILE = 'cr12_task_station_lifecycle_m1n1_v1'
TWO_TASK_PROFILE = 'cr12_task_station_lifecycle_m1n2_v1'
MULTI_ROBOT_PROFILE = 'cr12_task_station_lifecycle_m2n4_baseline_v1'
SHARED_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_v1'
from _cr12_demo_spec import PROFILE as DEMO_PROFILE
SHARED_SPEED_MARGIN_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2'
SCHEMA = 'cr12_articulation_sleep_off_override_v1'
PROPERTY_NAME = 'physxArticulation:sleepThreshold'
EVIDENCE = 'current_composed_USD_configuration_not_native_parameter_readback'


class SleepOverrideError(RuntimeError):
    category = 'SLEEP_OFF_CONFIGURATION_NOT_ESTABLISHED'

    def __init__(self, message, record):
        super().__init__(message)
        self.record = record


def capture_timing(runtime, demo, *, phase):
    """Read existing caller bookkeeping and actual timeline identity, no probe."""
    return dict(phase=str(phase), identity=copy.deepcopy(runtime._identity_check()),
        clock=copy.deepcopy(runtime.clock()), play_armed=bool(runtime._armed),
        simulation_view_creations=runtime.simulation_view_creations,
        source_tensor_start=runtime.source_calls['tensor_start'],
        runtime_simulation_view_absent=runtime.sim_view is None,
        runtime_native_view_absent=runtime.native is None,
        source_simulation_view_absent=demo.sim is None,
        source_native_view_absent=demo._movingRB is None,
        evidence='caller observations before first PLAY and tensor-start callback')


def _timing(timing):
    if not isinstance(timing, dict) or not timing.get('phase'):
        raise ValueError('Explicit scene-construction timing is required')
    identity, clock = timing.get('identity', {}), timing.get('clock', {})
    if (identity.get('playing') is not False or type(identity.get('stage_id')) is not int
            or identity['stage_id'] <= 0 or not identity.get('stage')
            or timing.get('play_armed') is not False
            or any(type(clock.get(k)) is not int or clock[k] != 0
                   for k in ('pre_count', 'post_count', 'pending'))
            or any(type(timing.get(k)) is not int or timing[k] != 0
                   for k in ('simulation_view_creations', 'source_tensor_start'))
            or any(timing.get(k) is not True for k in ('runtime_simulation_view_absent',
                'runtime_native_view_absent', 'source_simulation_view_absent', 'source_native_view_absent'))):
        raise ValueError('Sleep override requires actual stopped Stage before first PLAY/native creation')


def _modules(physx_schema, usd_physics, default_time):
    if physx_schema is None or usd_physics is None or default_time is None:
        from pxr import PhysxSchema, UsdPhysics, Usd
        physx_schema = PhysxSchema if physx_schema is None else physx_schema
        usd_physics = UsdPhysics if usd_physics is None else usd_physics
        default_time = Usd.TimeCode.Default() if default_time is None else default_time
    return physx_schema, usd_physics, default_time


def _attribute(stage, info, physx_schema, usd_physics):
    path = info.get('body_paths', {}).get('agv')
    if not isinstance(path, str) or info.get('articulation_roots') != [path]:
        raise ValueError('Unique fresh AGV articulation-root binding is required')
    prim = stage.GetPrimAtPath(path)
    if (not prim or not prim.IsValid() or str(prim.GetPath()) != path
            or not prim.HasAPI(usd_physics.ArticulationRootAPI)
            or not prim.HasAPI(physx_schema.PhysxArticulationAPI)):
        raise ValueError('Existing AGV articulation schemas are not applied at the bound prim')
    attr = physx_schema.PhysxArticulationAPI(prim).GetSleepThresholdAttr()
    if (not attr or not attr.IsValid() or str(attr.GetTypeName()) != 'float'
            or str(attr.GetPath()) != path+'.'+PROPERTY_NAME):
        raise ValueError('Installed articulation sleepThreshold float property is not correctly bound')
    binding = dict(prim_path=path, articulation_roots=list(info['articulation_roots']),
        agv_path=path, applied_schemas=list(prim.GetAppliedSchemas()))
    return prim, attr, binding


def _snapshot(attr, default_time):
    value = attr.Get()
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
        raise ValueError('Effective articulation sleep threshold must be a finite nonnegative number')
    row = dict(value=float(value), type_name=str(attr.GetTypeName()), property_path=str(attr.GetPath()),
        authored=bool(attr.HasAuthoredValueOpinion()), classification='UNKNOWN',
        resolve_source=None, property_stack=None, metadata_unknown={})
    try:
        resolve = attr.GetResolveInfo()
        row['resolve_source'] = str(resolve.GetSource())
        row['value_is_blocked'] = bool(resolve.ValueIsBlocked())
    except Exception as exc:
        row['metadata_unknown']['resolve_info'] = dict(type=type(exc).__name__, message=str(exc))
    try:
        stack = []
        for spec in attr.GetPropertyStack(default_time):
            authored = bool(spec.HasInfo('default'))
            item = dict(layer_identifier=str(spec.layer.identifier), property_path=str(spec.path),
                authored_default=authored, default=None)
            if authored:
                raw = spec.default
                item['default'] = float(raw) if type(raw) in (float, int) and math.isfinite(raw) else repr(raw)
            stack.append(item)
        row['property_stack'] = stack
    except Exception as exc:
        row['metadata_unknown']['property_stack'] = dict(type=type(exc).__name__, message=str(exc))
    if row.get('value_is_blocked') is True:
        row['classification'] = 'BLOCKED'
    elif row['authored']:
        row['classification'] = 'AUTHORED'
    elif row['resolve_source'] is not None and 'Fallback' in row['resolve_source']:
        row['classification'] = 'SCHEMA_FALLBACK'
    return row


def _other_articulation_properties(prim):
    return {str(a.GetName()): copy.deepcopy(a.Get()) for a in prim.GetAttributes()
            if str(a.GetName()).startswith('physxArticulation:') and str(a.GetName()) != PROPERTY_NAME}


def _readback(stage, info, record, phase, physx_schema, usd_physics, default_time, timing):
    prim, attr, binding = _attribute(stage, info, physx_schema, usd_physics)
    current = _snapshot(attr, default_time)
    session = stage.GetSessionLayer()
    spec = session.GetAttributeAtPath(str(attr.GetPath()))
    local = dict(present=bool(spec), layer_identifier=str(session.identifier),
        authored_default=bool(spec and spec.HasInfo('default')), value=None)
    if local['authored_default']:
        local['value'] = float(spec.default)
    other = _other_articulation_properties(prim)
    stack = current['property_stack']
    strongest = None if stack is None else bool(stack and stack[0]['layer_identifier'] == record['session_layer'])
    row = dict(phase=str(phase), evidence=EVIDENCE, snapshot=current, binding=binding,
        session_opinion=local, session_is_strongest=strongest,
        other_articulation_properties=other,
        non_target_articulation_unchanged=other == record['other_articulation_properties_before'],
        edit_target=str(stage.GetEditTarget().GetLayer().identifier), timing=copy.deepcopy(timing))
    if (current['value'] != 0. or not current['authored']
            or local['layer_identifier'] != record['session_layer']
            or not local['authored_default'] or local['value'] != 0.
            or strongest is False or binding != record['binding']
            or not row['non_target_articulation_unchanged']
            or row['edit_target'] != record['edit_target_before']):
        raise ValueError('Single session sleep-off opinion was not preserved in current composition')
    row['status'] = 'VERIFIED'
    return row


def apply_sleep_off(stage, info, *, profile, timing, physx_schema=None, usd_physics=None, default_time=None):
    """Write the existing articulation attribute once in the anonymous session.

    Other profiles return before touching the Stage or importing USD.  Zero
    initial effective value is not represented as a successful intervention.
    """
    record = dict(schema=SCHEMA, profile=profile, status='NOT_APPLIED', evidence=EVIDENCE,
        attribute_full_name=PROPERTY_NAME, prim_path=None, property_path=None,
        binding=None, before=None, after=None, session_layer=None,
        edit_target_before=None, edit_target_after=None, edit_target_restored=None,
        setter_count=0, timing=copy.deepcopy(timing), non_target_articulation_unchanged=None,
        other_articulation_properties_before=None, other_articulation_properties_after=None,
        asset_save_calls=0, physical_property_write_count=0, setter_succeeded=False,
        physical_property_write_count_semantics='Set call attempts; success is recorded separately')
    if profile not in (PROFILE, ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE, MULTI_ROBOT_PROFILE, SHARED_PROFILE, SHARED_SPEED_MARGIN_PROFILE, DEMO_PROFILE):
        return record
    try:
        _timing(timing)
        physx_schema, usd_physics, default_time = _modules(physx_schema, usd_physics, default_time)
        prim, attr, binding = _attribute(stage, info, physx_schema, usd_physics)
        record.update(binding=binding, prim_path=binding['prim_path'], property_path=str(attr.GetPath()),
            before=_snapshot(attr, default_time),
            other_articulation_properties_before=_other_articulation_properties(prim))
        if record['before']['value'] == 0.:
            raise ValueError('Original effective threshold is already zero: no sleep-off intervention established')
        session = stage.GetSessionLayer()
        if session is None or not bool(session.anonymous):
            raise ValueError('An anonymous current-Stage session layer is required')
        previous = stage.GetEditTarget()
        record.update(session_layer=str(session.identifier), edit_target_before=str(previous.GetLayer().identifier),
            stage_root_layer=str(stage.GetRootLayer().identifier))
        try:
            stage.SetEditTarget(session)
            if stage.GetEditTarget().GetLayer() != session:
                raise ValueError('Session edit target was not activated; refusing any property write')
            record['setter_count'] += 1
            record['physical_property_write_count'] += 1
            if attr.Set(0.0) is not True:
                raise ValueError('Articulation sleepThreshold Set(0.0) did not succeed')
            record['setter_succeeded'] = True
        finally:
            stage.SetEditTarget(previous)
            record['edit_target_after'] = str(stage.GetEditTarget().GetLayer().identifier)
            record['edit_target_restored'] = stage.GetEditTarget() == previous
        if not record['edit_target_restored']:
            raise ValueError('Original edit target was not restored')
        readback = _readback(stage, info, record, 'IMMEDIATELY_AFTER_APPLY',
            physx_schema, usd_physics, default_time, timing)
        record.update(status='CONFIGURED', after=readback['snapshot'], applied_readback=readback,
            other_articulation_properties_after=readback['other_articulation_properties'],
            non_target_articulation_unchanged=readback['non_target_articulation_unchanged'])
        return record
    except Exception as exc:
        record.update(status='NOT_ESTABLISHED', error=dict(type=type(exc).__name__, message=str(exc)))
        raise SleepOverrideError(str(exc), record) from exc


def verify_sleep_off(stage, info, record, *, phase, timing=None,
                     physx_schema=None, usd_physics=None, default_time=None):
    """Read only immediately before first PLAY; never reset or reapply the value."""
    try:
        if record.get('profile') not in (PROFILE, ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE, MULTI_ROBOT_PROFILE, SHARED_PROFILE, SHARED_SPEED_MARGIN_PROFILE, DEMO_PROFILE) or record.get('status') != 'CONFIGURED':
            raise ValueError('A successful explicit sleep-off configuration record is required')
        _timing(timing)
        if timing['identity'] != record['timing']['identity']:
            raise ValueError('Sleep-off verification is not on the original stopped Stage')
        physx_schema, usd_physics, default_time = _modules(physx_schema, usd_physics, default_time)
        return _readback(stage, info, record, phase, physx_schema, usd_physics, default_time, timing)
    except Exception as exc:
        failure = copy.deepcopy(record)
        failure.update(status='NOT_ESTABLISHED', verification_phase=str(phase),
            error=dict(type=type(exc).__name__, message=str(exc)))
        raise SleepOverrideError(str(exc), failure) from exc
