"""Read-only composed/native drive evidence over the existing mounted view.

No USD imports occur until the stopped-stage snapshot is explicitly requested.
No native allocation/view/physics/control is introduced by target capture.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from _cr12_asset_math import JOINT_NAMES
from _cr12_carrier_reference_runtime import array_snapshot, raw_evidence
from _cr12_mobile_native import _paths
from _cr12_mounted_numpy_adapter import _ReadView
from _cr12_mounted_readiness_adapter import ReadinessNumpyAdapter
from _cr12_native_time import NATIVE_DT

SCHEMA = 'cr12_mounted_native_drive_capture_v1'
COMPARISON_POLICY = dict(
    schema='cr12_native_drive_comparison_v1',
    source_position_unit='degree', source_velocity_unit='degree/second',
    native_position_unit='radian', native_velocity_unit='radian/second',
    conversion='float64(source) * (math.pi / 180.0), exactly once',
    zero_rule='native == 0.0; positive and negative zero equivalent',
    nonzero_rule='exact equality to IEEE-754 float32 nearest representation of the converted float64 source',
    absolute_tolerance=0.0, readiness_tolerance_used=False,
    native_api_basis='installed omni.physics.tensors ArticulationView target getters: rotational radians and radians/second',
    rotational_type_basis='installed ArticulationView.get_dof_types: 0 = DofType.Rotation')


def _optional(result, key, operation):
    try:
        result[key] = operation()
    except Exception as exc:
        result[key] = None
        result.setdefault('metadata_unknown', {})[key] = dict(type=type(exc).__name__, message=str(exc))


def attribute_evidence(attribute, *, unit):
    """Inspect a real schema-returned Usd.Attribute, without creating opinions."""
    row = dict(valid=bool(attribute), name=None, type_name=None, unit=unit,
        has_authored_value_opinion=None, value=None, classification='MISSING',
        resolve_source=None, value_is_blocked=None, property_stack=None, source_layers=None)
    if not attribute:
        return row
    row['name'], row['type_name'] = str(attribute.GetName()), str(attribute.GetTypeName())
    _optional(row, 'has_authored_value_opinion', lambda: bool(attribute.HasAuthoredValueOpinion()))
    try:
        value = attribute.Get()
        # Keep None and failed reads distinct from actual scalar zero.
        row['value'] = None if value is None else raw_evidence(float(value))
    except Exception as exc:
        row['read_error'] = dict(type=type(exc).__name__, message=str(exc))
    try:
        resolve = attribute.GetResolveInfo()
        _optional(row, 'resolve_source', lambda: str(resolve.GetSource()))
        _optional(row, 'value_is_blocked', lambda: bool(resolve.ValueIsBlocked()))
    except Exception as exc:
        row.setdefault('metadata_unknown', {})['resolve_info'] = dict(type=type(exc).__name__, message=str(exc))
    try:
        from pxr import Usd
        stack = []
        for spec in attribute.GetPropertyStack(Usd.TimeCode.Default()):
            entry = dict(path=str(spec.path), layer_identifier=str(spec.layer.identifier))
            _optional(entry, 'layer_real_path', lambda: str(spec.layer.realPath))
            _optional(entry, 'default_repr', lambda: repr(spec.default))
            stack.append(entry)
        row['property_stack'] = stack
        row['source_layers'] = list(dict.fromkeys(item['layer_identifier'] for item in stack))
    except Exception as exc:
        row.setdefault('metadata_unknown', {})['property_stack'] = dict(type=type(exc).__name__, message=str(exc))
    if row['value_is_blocked'] is True:
        row['classification'] = 'BLOCKED'
    elif row['has_authored_value_opinion'] is True:
        row['classification'] = 'AUTHORED'
    elif row['resolve_source'] is not None and 'Fallback' in row['resolve_source']:
        row['classification'] = 'SCHEMA_FALLBACK'
    elif row['value'] is None:
        row['classification'] = 'MISSING_VALUE'
    else:
        row['classification'] = 'UNKNOWN'
    return row


def capture_preplay_composed(stage, info, *, context=None):
    """Caller verifies stopped state after original scene authoring, before PLAY."""
    from pxr import PhysxSchema, UsdPhysics
    before = str(stage.GetEditTarget().GetLayer().identifier)
    rows = []
    for name in JOINT_NAMES:
        path = info['joint_paths'][name]
        prim = stage.GetPrimAtPath(path)
        if not prim:
            raise ValueError('Composed joint prim missing: ' + path)
        state, drive = PhysxSchema.JointStateAPI(prim, 'angular'), UsdPhysics.DriveAPI(prim, 'angular')
        rows.append(dict(joint_name=name, prim_name=str(prim.GetName()), prim_path=str(prim.GetPath()),
            joint_type=str(prim.GetTypeName()), applied_schemas=list(prim.GetAppliedSchemas()),
            state_api_valid=bool(state), drive_api_valid=bool(drive), properties=dict(
                state_position=attribute_evidence(state.GetPositionAttr(), unit='degree'),
                state_velocity=attribute_evidence(state.GetVelocityAttr(), unit='degree/second'),
                position_target=attribute_evidence(drive.GetTargetPositionAttr(), unit='degree'),
                velocity_target=attribute_evidence(drive.GetTargetVelocityAttr(), unit='degree/second'))))
    after = str(stage.GetEditTarget().GetLayer().identifier)
    if before != after:
        raise ValueError('Composed snapshot edit target changed')
    return dict(schema=SCHEMA, evidence='PREPLAY_COMPOSED_STATE_AND_TARGET_EVIDENCE',
        context=copy.deepcopy(context), stage_root_layer=str(stage.GetRootLayer().identifier),
        stage_session_layer=str(stage.GetSessionLayer().identifier), edit_target_before=before,
        edit_target_after=after, joints=rows, joint_order=list(JOINT_NAMES),
        source='current final composed Stage schema getters; not native state',
        property_setters=0, scene_edits=0, comparison_policy=copy.deepcopy(COMPARISON_POLICY))


capture_composed_drive_state = capture_preplay_composed


def resolve_target_mapping(source_snapshot, *, native_names, native_paths, native_types, provider_joint_ids):
    """Names and exact prim paths independently establish a six-axis ordering."""
    names, paths = list(native_names), list(native_paths)
    types = [int(value) for value in native_types]
    source_rows = source_snapshot.get('joints', [])
    by_name = {row['joint_name']: row for row in source_rows}
    if (len(source_rows) != 6 or set(by_name) != set(JOINT_NAMES) or len(names) != 6
            or set(names) != set(JOINT_NAMES) or len(paths) != 6 or len(set(paths)) != 6 or len(types) != 6):
        raise ValueError('Source/native six-axis name and path mapping is not established')
    indices = [names.index(name) for name in JOINT_NAMES]
    if indices != list(provider_joint_ids):
        raise ValueError('Drive target ordering differs from admitted original provider mapping')
    result = []
    for name, index in zip(JOINT_NAMES, indices):
        row = by_name[name]
        if (paths[index] != row['prim_path'] or row['prim_name'] != name
                or row['joint_type'] != 'PhysicsRevoluteJoint' or types[index] != 0):
            raise ValueError('Drive source path/type differs from rotational native DOF: ' + name)
        result.append(dict(joint_name=name, source_prim_path=row['prim_path'], source_joint_type=row['joint_type'],
            native_index=index, native_name=names[index], native_path=paths[index], native_dof_type=types[index]))
    return result


def compact_target_comparison(comparison):
    """Keep numeric evidence, referencing the single immutable source snapshot."""
    result = {key: copy.deepcopy(value) for key, value in comparison.items() if key not in ('policy', 'rows')}
    result.update(evidence_format='compact_source_references_v1',
        source_snapshot_ref='mounted_preplay_composed_evidence',
        source_reference_format='joint_name/property_name within source_snapshot_ref.joints[].properties',
        policy_ref=COMPARISON_POLICY['schema'], rows=[])
    for original in comparison['rows']:
        row = {key: copy.deepcopy(value) for key, value in original.items()
            if key not in ('source_state_position', 'source_state_velocity', 'position', 'velocity')}
        prefix = row['joint_name'] + '/'
        row['source_state_position_ref'] = prefix + 'state_position'
        row['source_state_velocity_ref'] = prefix + 'state_velocity'
        for kind in ('position', 'velocity'):
            row[kind] = {key: copy.deepcopy(value) for key, value in original[kind].items() if key != 'source'}
            row[kind]['source_ref'] = prefix + kind + '_target'
        result['rows'].append(row)
    return result


def compare_target_evidence(source_snapshot, mapping, position_values, velocity_values, actual_q, actual_dq, *, compact=False):
    """Pure replay: keep raw native order; comparison rows use checked names."""
    position, velocity = np.asarray(position_values, dtype=np.float64), np.asarray(velocity_values, dtype=np.float64)
    q, dq = np.asarray(actual_q, dtype=np.float64), np.asarray(actual_dq, dtype=np.float64)
    if position.shape != (1, 6) or velocity.shape != (1, 6) or q.shape != (6,) or dq.shape != (6,):
        raise ValueError('Comparison refuses reshape, transpose or inferred columns')
    if not all(np.isfinite(value).all() for value in (position, velocity, q, dq)):
        raise ValueError('Comparison requires finite native values')
    sources = {row['joint_name']: row for row in source_snapshot['joints']}
    rows = []
    for canonical_index, binding in enumerate(mapping):
        name, index = binding['joint_name'], binding['native_index']
        source = sources[name]
        row = dict(joint_name=name, native_index=index, source_prim_path=source['prim_path'],
            source_state_position=copy.deepcopy(source['properties']['state_position']),
            source_state_velocity=copy.deepcopy(source['properties']['state_velocity']),
            actual_q_rad=float(q[canonical_index]), actual_dq_rad_s=float(dq[canonical_index]))
        for label, values, actual, source_key, source_unit in (
                ('position', position, q, 'position_target', 'degree'),
                ('velocity', velocity, dq, 'velocity_target', 'degree/second')):
            prop = source['properties'][source_key]
            native = float(values[0, index])
            entry = dict(source=copy.deepcopy(prop), native=native,
                native_minus_actual=native-float(actual[canonical_index]), source_converted=None,
                source_quantized_float32=None, native_minus_source=None, native_minus_quantized=None,
                status='UNKNOWN', rule=None)
            value = prop.get('value')
            if (prop.get('classification') in ('AUTHORED', 'SCHEMA_FALLBACK')
                    and prop.get('unit') == source_unit and type(value) in (float, int)
                    and math.isfinite(value) and prop.get('read_error') is None):
                converted = float(value) * (math.pi / 180.0)
                if math.isfinite(converted) and abs(converted) <= np.finfo(np.float32).max:
                    quantized = float(np.float32(converted))
                    matched = native == 0.0 if value == 0.0 else native == quantized
                    entry.update(source_converted=converted, source_quantized_float32=quantized,
                        native_minus_source=native-converted, native_minus_quantized=native-quantized,
                        source_quantization_error=quantized-converted,
                        status='MATCH' if matched else 'DIFFERENCE',
                        rule='SIGNED_ZERO_EQUIVALENT' if value == 0.0 else 'EXACT_FLOAT32_QUANTIZED')
            row[label] = entry
        rows.append(row)
    statuses = [row[field]['status'] for row in rows for field in ('position', 'velocity')]
    overall = ('SAMPLED_NATIVE_TARGETS_MATCH_SOURCE' if all(s == 'MATCH' for s in statuses) else
        'DIFFERENCE_OBSERVED' if 'DIFFERENCE' in statuses else 'COMPARISON_UNKNOWN')
    result = dict(policy=copy.deepcopy(COMPARISON_POLICY), rows=rows, status=overall,
        all_comparisons_established='UNKNOWN' not in statuses, step_zero_native_state='UNKNOWN')
    return compact_target_comparison(result) if compact else result


class DriveEvidenceNumpyAdapter(ReadinessNumpyAdapter):
    """Old read/passive guards with an explicit finite, setter-inaccessible window."""
    def __init__(self, *args, source_snapshot=None, capture_context=None,
                 sample_limit=4, compact_evidence=False, **kwargs):
        if type(sample_limit) is not int or sample_limit not in (4, 60):
            raise ValueError('Drive capture permits only explicit 4- or 60-sample profiles')
        if type(compact_evidence) is not bool:
            raise TypeError('compact_evidence must be an explicit bool')
        super().__init__(*args, **kwargs)
        self.sample_limit = sample_limit
        self.compact_evidence = compact_evidence
        self.source_snapshot = copy.deepcopy(source_snapshot)
        self.capture_context = capture_context
        self.drive_target_samples = []
        self.drive_target_attempts = dict(position=0, velocity=0)
        self.drive_target_successes = dict(position=0, velocity=0)
        self.drive_target_sealed = False

    def _call(self, scope, api, operation, *, array=False):
        if api.startswith(('set_', 'write_', 'apply_')) or '_targets_hook' in api:
            self._reject('Drive evidence mode forbids every runtime mutation: ' + scope + '.' + api)
        if scope == 'articulation' and api in ('get_dof_position_targets', 'get_dof_velocity_targets'):
            # Only these two new reads specialize ordering: copy the backend
            # buffer before even reading the after-clock. All old ports retain
            # their original implementation and protection.
            before = self._guard()
            key = scope + '.' + api
            self.calls[key] = self.calls.get(key, 0) + 1
            try:
                value = operation()
                packet = (array_snapshot(value) if isinstance(value, np.ndarray) else
                    dict(type=type(value).__module__ + '.' + type(value).__name__, values='NOT_CPU_NUMPY'))
                after = self._clock()
                self.getter_packets[key] = copy.deepcopy(packet)
                self._emit(dict(event='mounted_native_getter', scope=scope, api=api, packet=packet,
                    before_clock=list(before), after_clock=list(after)))
                if (not isinstance(value, np.ndarray) or value.dtype != np.float32
                        or not value.flags.c_contiguous or str(getattr(value, 'device', 'cpu')) != 'cpu'
                        or not np.isfinite(value).all()):
                    self._reject('Drive getter requires original contiguous finite float32 CPU NumPy data: ' + key)
                if before != after or self._guard() != before:
                    self._reject('Drive native getter crossed its public physics clock: ' + key)
                return value
            except BaseException as exc:
                if self.first_failure is None:
                    self.first_failure = dict(type=type(exc).__name__, message=str(exc), api=key)
                self._emit(dict(event='mounted_native_exception', scope=scope, api=api,
                    before_clock=list(before), after_clock=list(self._clock()), type=type(exc).__name__, message=str(exc)))
                raise
        return super()._call(scope, api, operation, array=array)

    def initialize(self):
        result = super().initialize()
        # The base initializer needs only reads. Revoke its hold-only setter list.
        self.robot.root_physx_view._setters = ()
        return result

    def grant_readiness(self, sample):
        self._reject('Drive evidence mode never grants motion readiness')

    def freeze_q_ref(self, sample):
        self._reject('Drive evidence mode never freezes q_ref')

    def submit_hold(self, sample):
        self._reject('Drive evidence mode never submits or commits a joint hold')

    def _capture_context(self):
        return copy.deepcopy(self.capture_context() if callable(self.capture_context) else None)

    def capture_drive_targets(self, sample, source_snapshot=None):
        if self.drive_target_sealed:
            self._reject('Drive target evidence was already sealed')
        self._validate_sample(sample)
        self.check_passive(sample)
        before = self._guard()
        expected = len(self.drive_target_samples) + 1
        sample_limit = getattr(self, 'sample_limit', 4)
        if (before[0] != expected or expected > sample_limit or abs(before[1] - expected*NATIVE_DT) > 1e-12):
            self._reject('Drive evidence requires exact original completed intervals 1 through ' + str(sample_limit))
        source = self.source_snapshot if source_snapshot is None else source_snapshot
        if source is None:
            self._reject('Pre-PLAY source snapshot is required before native target capture')
        if self.source_snapshot is None:
            self.source_snapshot = copy.deepcopy(source)
        elif self.source_snapshot != source:
            self._reject('Pre-PLAY source snapshot changed during capture')
        view = self.robot.root_physx_view
        if not isinstance(view, _ReadView) or view._raw is not self.articulation or view._adapter is not self:
            self._reject('Drive getters must forward through the original native articulation read view')
        meta = self.articulation.shared_metatype
        native_mapping_metadata = dict(native_names=list(meta.dof_names),
            native_paths=_paths(self.articulation.dof_paths), native_types=[int(v) for v in meta.dof_types],
            provider_joint_ids=list(self.provider.joint_ids))
        mapping = resolve_target_mapping(source, **native_mapping_metadata)
        context = self._capture_context()
        row = dict(schema=SCHEMA, clock=list(before), status='PARTIAL', mapping=mapping,
            native_mapping_metadata=native_mapping_metadata,
            native_mapping_source='current original articulation.shared_metatype and dof_paths; original provider joint_ids',
            identity=copy.deepcopy(self._current_identity()), context=context,
            position=None, velocity=None, comparison=None, actual_q=sample['q'].tolist(), actual_dq=sample['dq'].tolist())
        self.drive_target_samples.append(row)
        try:
            for kind, api, unit in (('position', 'get_dof_position_targets', 'radian'),
                    ('velocity', 'get_dof_velocity_targets', 'radian/second')):
                self.drive_target_attempts[kind] += 1
                self._emit(dict(event='mounted_drive_target_attempt', kind=kind, api=api, clock=list(before),
                    context=copy.deepcopy(context), native_view_id=hex(id(self.articulation)),
                    attempt=self.drive_target_attempts[kind], source='original_public_articulation_getter'))
                getattr(view, api)()
                # _call copied the original storage before its after-clock;
                # preserve that exact raw descriptor rather than describing a copy.
                packet = copy.deepcopy(self.getter_packets['articulation.' + api])
                row[kind] = dict(api=api, unit=unit, packet=packet, valid=False,
                    before_clock=list(before), after_clock=list(self._clock()),
                    context_before=copy.deepcopy(context), context_after=self._capture_context(),
                    native_view_id=hex(id(self.articulation)), source='original_public_native_getter')
                self._emit(dict(event='mounted_drive_target_raw', kind=kind, evidence=copy.deepcopy(row[kind])))
                if packet['descriptor']['shape'] != [1, 6]:
                    self._reject('Drive target getter shape must be exactly [1,6]: ' + api)
                if self._guard() != before or row[kind]['context_after'] != context:
                    self._reject('Drive target getter crossed owner/Stage/PLAY/view/clock identity')
                row[kind]['valid'] = True
                self.drive_target_successes[kind] += 1
                self._emit(dict(event='mounted_drive_target_success', kind=kind, clock=list(before),
                    success=self.drive_target_successes[kind], evidence=copy.deepcopy(row[kind])))
            row['comparison'] = compare_target_evidence(source, mapping,
                row['position']['packet']['values'], row['velocity']['packet']['values'], sample['q'], sample['dq'],
                compact=getattr(self, 'compact_evidence', False))
            row['status'] = 'COMPLETE'
            self._emit(dict(event='mounted_drive_target_sample', evidence=copy.deepcopy(row)))
            if expected == sample_limit:
                self.drive_target_sealed = True
            return copy.deepcopy(row)
        except BaseException as exc:
            row['exception'] = dict(type=type(exc).__name__, message=str(exc))
            self.drive_target_sealed = True
            self._emit(dict(event='mounted_drive_target_partial', evidence=copy.deepcopy(row)))
            raise

    def summary(self, *, compact=False):
        if compact:
            # Do not call the inherited summary first: it deep-copies growing
            # contact and target histories even if subsequently discarded.
            return dict(schema=SCHEMA, evidence_format='compact_backend_state_v1',
                initialized=self.initialized, identity=copy.deepcopy(self.identity),
                first_failure=copy.deepcopy(self.first_failure), calls=dict(self.calls),
                q_ref=None if self.q_ref is None else self.q_ref.tolist(),
                hold_submissions=self.hold_submissions,
                controller_generation=None if self.controller is None else self.controller.generation,
                readiness_controller=self.controller_state(),
                readiness_initial_controller=copy.deepcopy(getattr(self, '_readiness_state', None)),
                readiness_granted_clock=getattr(self, '_ready_clock', None),
                parameter_admission_ref='mounted_parameter_admission',
                contacts_sample_count=len(self.contact_samples), contacts_ref='mounted_contact_sample',
                getter_packets_ref='mounted_native_getter', provider_ref='mounted_native_sample',
                simulation_views_created=0, physics_steps=0, root_pose_writes=0, root_velocity_writes=0,
                joint_state_writes=0, parameter_writes=0, last_hold=copy.deepcopy(self.last_hold),
                drive_target_capture=dict(schema=SCHEMA, sample_limit=getattr(self, 'sample_limit', 4),
                    sample_count=len(self.drive_target_samples),
                    complete_samples=sum(row['status'] == 'COMPLETE' for row in self.drive_target_samples),
                    attempts=dict(self.drive_target_attempts), successes=dict(self.drive_target_successes),
                    sealed=self.drive_target_sealed, source_snapshot_ref='mounted_preplay_composed_evidence',
                    comparison_policy_ref=COMPARISON_POLICY['schema'], samples_ref='mounted_drive_target_sample',
                    partial_samples_ref='mounted_drive_target_partial'))
        return dict(super().summary(), drive_target_capture=dict(schema=SCHEMA,
            samples=copy.deepcopy(self.drive_target_samples), attempts=dict(self.drive_target_attempts),
            successes=dict(self.drive_target_successes), sealed=self.drive_target_sealed,
            source_snapshot=copy.deepcopy(self.source_snapshot), comparison_policy=copy.deepcopy(COMPARISON_POLICY)))
