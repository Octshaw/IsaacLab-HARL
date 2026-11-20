"""Explicit mounted NumPy ports over one caller-owned SimulationView.

No Kit, Lab, Torch, USD, world creation, joint-state setter, or root writer is
used. The caller must admit its fresh OUTSIDE_STEP sequential ownership in
guard(), including Stage/PLAY/view identity and paired public pre/post clocks.
"""
from __future__ import annotations
import copy
import hashlib
import math
from types import SimpleNamespace

import numpy as np

import _cr12_pose_control as pc
from _cr12_asset_math import BODY_NAMES, JOINT_NAMES, JOINT_LIMITS, checked_physx_body_inertia
from _cr12_carrier_reference_runtime import array_snapshot, raw_evidence
from _cr12_kinematic_carrier import CarrierNativeProvider
from _cr12_mobile_native import NativeBaseProvider, _paths
from _cr12_native_time import NATIVE_DT

SCHEMA = 'cr12_mounted_numpy_adapter_v1'
CONTACT_LIMIT_N = .1
PARAMETERS = {'get_masses': (1, 7), 'get_coms': (1, 7, 7), 'get_inertias': (1, 7, 9),
    'get_dof_limits': (1, 6, 2), 'get_dof_stiffnesses': (1, 6), 'get_dof_dampings': (1, 6),
    'get_dof_max_forces': (1, 6), 'get_dof_max_velocities': (1, 6),
    'get_dof_friction_coefficients': (1, 6), 'get_dof_armatures': (1, 6)}


class MountedAdapterError(RuntimeError):
    category = 'MOUNTED_BACKEND_NOT_ESTABLISHED'


class _ReadView:
    """Public getters with raw-first guard; no root/joint-state mutation route."""
    def __init__(self, adapter, raw, scope, setters=()):
        self._adapter, self._raw, self._scope = adapter, raw, scope
        self._setters = tuple(setters)

    def __getattr__(self, name):
        if name.startswith('get_'):
            return lambda *args: self._adapter._call(self._scope, name, lambda: getattr(self._raw, name)(*args), array=True)
        if name in self._setters:
            return lambda *args: self._adapter._call(self._scope, name, lambda: getattr(self._raw, name)(*args))
        if name in ('count', 'max_links', 'max_dofs', 'max_shapes', 'is_homogeneous',
                    'shared_metatype', 'prim_paths', 'link_paths', 'dof_paths', 'sensor_paths', 'filter_paths',
                    'sensor_count', 'filter_count'):
            return getattr(self._raw, name)
        raise AttributeError('Read-only mounted view forbids ' + name)


class _Carrier(CarrierNativeProvider):
    """Only the new shape-count identity and explicit target hook differ."""
    def __init__(self, adapter, view, path):
        self.adapter = adapter
        super().__init__(view, path=path, clock=adapter.clock, expected_device='cpu',
            initialization={'source': 'one_caller_owned_numpy_simulation_view'},
            composition={'source': 'separately_admitted_mounted_overlay', 'max_shapes': 1})

    def _identity(self):
        if self.view.count != 1 or _paths(self.view.prim_paths) != [self.path] or self.view.max_shapes != 1:
            raise MountedAdapterError('Mounted carrier requires one original shaped NumPy rigid view')
        return dict(view_object_id=id(self.view), native_view_object_id=id(self.adapter.raw_carrier),
            count=int(self.view.count), prim_paths=_paths(self.view.prim_paths), max_shapes=int(self.view.max_shapes),
            device=self.expected_device, kinematic_native_flag='NOT_AVAILABLE_IN_INSTALLED_VIEW_API')


class _CarrierView(_ReadView):
    def set_kinematic_targets(self, values, indices):
        adapter = self._adapter
        # The caller's hook owns the bounded target protocol and invokes the
        # same public raw setter. It must not forward to this proxy recursively.
        if adapter.setter_hook is not None:
            return adapter._call('carrier', 'set_kinematic_targets_hook',
                lambda: adapter.setter_hook(values, indices))
        return adapter._call('carrier', 'set_kinematic_targets',
            lambda: self._raw.set_kinematic_targets(values, indices))


def guarded_native_call(adapter, scope, api, operation, *, array=False):
    """Shared recording mechanics; callers must establish their own capability."""
    before = adapter._guard()
    key = scope + '.' + api
    adapter.calls[key] = adapter.calls.get(key, 0) + 1
    if not array:
        adapter._emit(dict(event='mounted_native_call', scope=scope, api=api, before_clock=list(before)))
    try:
        value = operation()
        after = adapter._clock()
        if array:
            if not isinstance(value, np.ndarray):
                adapter._emit(dict(event='mounted_native_getter', scope=scope, api=api,
                    packet=dict(type=type(value).__module__ + '.' + type(value).__name__, values='NOT_CPU_NUMPY'),
                    before_clock=list(before), after_clock=list(after)))
                adapter._reject('Mounted native getter did not return a CPU NumPy array: ' + key)
            packet = array_snapshot(value)
            adapter.getter_packets[key] = copy.deepcopy(packet)
            adapter._emit(dict(event='mounted_native_getter', scope=scope, api=api, packet=packet,
                before_clock=list(before), after_clock=list(after)))
            if (adapter._root_body_reread is not None and scope == 'articulation'
                    and api in ('get_root_velocities', 'get_link_velocities')):
                adapter._reread_first_refs[api] = dict(raw_ref=adapter._reread_event_ref('mounted_native_getter'),
                    before_clock=list(before), after_clock=list(after))
            if (adapter._sleep_state_diagnostic is not None and scope == 'articulation'
                    and api in ('get_root_velocities', 'get_link_velocities')):
                adapter._sleep_first_refs[api] = dict(raw_ref=adapter._sleep_event_ref('mounted_native_getter'),
                    before_clock=list(before), after_clock=list(after))
            if (value.dtype != np.float32 or not value.flags.c_contiguous
                    or str(getattr(value, 'device', 'cpu')) != 'cpu' or not np.isfinite(value).all()):
                adapter._reject('Mounted getter requires contiguous finite native float32 CPU data: ' + key)
        else:
            adapter._emit(dict(event='mounted_native_return', scope=scope, api=api,
                returned=value if value is None or type(value) in (bool, int, float, str) else 'OBJECT:' + type(value).__name__,
                before_clock=list(before), after_clock=list(after)))
            if value is False:
                adapter._reject('Official native call explicitly returned False: ' + key)
        if before != after or adapter._guard() != before:
            adapter._reject('Native operation crossed its public physics clock: ' + key)
        return value
    except BaseException as exc:
        if adapter.first_failure is None:
            adapter.first_failure = dict(type=type(exc).__name__, message=str(exc), api=key)
        adapter._emit(dict(event='mounted_native_exception', scope=scope, api=api,
            before_clock=list(before), after_clock=list(adapter._clock()), type=type(exc).__name__, message=str(exc)))
        raise


class MountedNumpyAdapter:
    def __init__(self, sim_view, carrier_view, *, info, model, expected_bodies, usd_bodies,
                 configuration, selected_pd, ground_path, clock, guard, record,
                 carrier_path='/World/CR12Carrier', setter_hook=None,
                 synchronize=None, defer_initial_capture=False, peer_body_paths=(),
                 robot_id=None, candidate_profile=None, team_robot_count=2, static_obstacle_paths=()):
        if not all(callable(x) for x in (clock, guard, record)) or (setter_hook is not None and not callable(setter_hook)):
            raise TypeError('Native clock, sequential guard, durable record and optional setter hook must be callable')
        self.sim, self.raw_carrier = sim_view, carrier_view
        self.info, self.model = copy.deepcopy(info), model
        self.expected_bodies, self.usd_bodies = copy.deepcopy(expected_bodies), copy.deepcopy(usd_bodies)
        self.configuration, self.selected_pd = configuration, copy.deepcopy(selected_pd)
        self.ground_path, self.carrier_path = ground_path, carrier_path
        self.clock, self.guard, self.record, self.setter_hook = clock, guard, record, setter_hook
        if synchronize is not None and not callable(synchronize):
            raise TypeError('Common scene synchronization receipt consumer must be callable')
        if (synchronize is None) != (not defer_initial_capture):
            raise ValueError('Common synchronization and deferred capture must be selected together')
        self.shared_synchronize = synchronize
        self.defer_initial_capture = bool(defer_initial_capture)
        self.peer_body_paths = tuple(peer_body_paths)
        self.static_obstacle_paths=tuple(static_obstacle_paths)
        if team_robot_count not in (2,3):raise ValueError('Only existing M2 or Layout-B M3 supported')
        self.robot_id, self.candidate_profile = robot_id, candidate_profile
        from _cr12_shared_task_scenario import PROFILES as SHARED_PROFILES
        if synchronize is not None and (candidate_profile not in ('cr12_task_station_lifecycle_m2n4_baseline_v1',*SHARED_PROFILES)
                or type(robot_id) is not int or robot_id not in range(team_robot_count) or len(self.peer_body_paths)!=8*(team_robot_count-1)):
            raise ValueError('Common receipt mode requires explicit M2 identity and all peer contacts')
        if self.peer_body_paths:
            from _cr12_multi_robot_fixture import PROFILE, paths
            if candidate_profile not in (PROFILE,*SHARED_PROFILES) or type(robot_id) is not int or robot_id not in range(team_robot_count):
                raise ValueError('Peer contacts require the explicit M2 robot/profile')
            peers=[paths(r,robot_count=team_robot_count) for r in range(team_robot_count) if r!=robot_id]
            expected=tuple(path for peer in peers for path in (*(peer['robot']+'/'+n for n in BODY_NAMES),peer['carrier']))
            if (self.peer_body_paths != expected or carrier_path != paths(robot_id,robot_count=team_robot_count)['carrier']
                    or info['body_paths']['agv'] != paths(robot_id,robot_count=team_robot_count)['articulation']):
                raise ValueError('Exact own and peer body/carrier paths required')
        self.articulation = self.provider = self.robot = self.carrier = None
        self.initialized = False
        self.identity = self.first_sample = self.parameter_admission = None
        self.first_failure = None
        self.calls, self.getter_packets, self.contacts = {}, {}, {}
        self.contact_samples = []
        self.controller = self.q_ref = self._reference_bytes = None
        self._controller_id = self._initial_anchor = self._trust = None
        self.last_hold_clock = None
        self.hold_submissions = 0
        self.last_hold = None
        self._initializing = False
        self._root_body_reread = None
        self._sleep_state_diagnostic = None
        self._sleep_mode = None

    def _emit(self, row):
        self.record(dict(row, adapter_schema=SCHEMA, **({} if self.robot_id is None else {'robot_id':self.robot_id})))

    def _reject(self, message):
        error = MountedAdapterError(message)
        if self.first_failure is None:
            self.first_failure = dict(type=type(error).__name__, message=message)
        raise error

    def _clock(self):
        value = self.clock()
        if (not isinstance(value, (tuple, list)) or len(value) != 2 or type(value[0]) is not int
                or value[0] < 0 or type(value[1]) not in (float, int) or not math.isfinite(value[1])):
            self._reject('Mounted native clock must be the actual completed public count/time')
        return (value[0], float(value[1]))

    def _current_identity(self):
        sim, carrier = self.sim, self.raw_carrier
        identity = dict(simulation_view_id=hex(id(sim)), frontend=type(sim._frontend).__name__,
            backend_ordinal=int(sim.device_ordinal), valid=bool(sim.is_valid),
            carrier_view_id=hex(id(carrier)), carrier_count=int(carrier.count),
            carrier_paths=_paths(carrier.prim_paths), carrier_max_shapes=int(carrier.max_shapes),
            carrier_frontend_is_sim_frontend=carrier._frontend is sim._frontend)
        if self.articulation is not None:
            view = self.articulation; meta = view.shared_metatype
            identity['articulation'] = dict(native_view_id=hex(id(view)), count=int(view.count),
                homogeneous=bool(view.is_homogeneous), max_links=int(view.max_links), max_dofs=int(view.max_dofs),
                max_shapes=int(view.max_shapes), fixed_base=bool(meta.fixed_base),
                link_count=int(meta.link_count), dof_count=int(meta.dof_count),
                body_names=list(meta.link_names), joint_names=list(meta.dof_names),
                prim_paths=_paths(view.prim_paths), link_paths=_paths(view.link_paths), dof_paths=_paths(view.dof_paths),
                frontend_is_sim_frontend=view._frontend is sim._frontend)
        return identity

    def _guard(self):
        if self.first_failure is not None:
            raise MountedAdapterError('Mounted adapter is closed after its first failure')
        self.guard()  # Caller checks actual OUTSIDE_STEP, pre==post and owner.
        identity = self._current_identity()
        if (identity['frontend'] != 'FrontendNumpy' or identity['backend_ordinal'] != -1
                or not identity['valid'] or identity['carrier_count'] != 1
                or identity['carrier_paths'] != [self.carrier_path] or identity['carrier_max_shapes'] != 1
                or not identity['carrier_frontend_is_sim_frontend']):
            self._reject('Caller must supply one valid CPU NumPy simulation and its shaped carrier view')
        if self.identity is not None and identity != self.identity:
            self._reject('Mounted native view/metatype/path identity changed')
        return self._clock()

    def _call(self, scope, api, operation, *, array=False):
        return guarded_native_call(self, scope, api, operation, array=array)

    def enable_root_body_reread(self, *, profile, attempt_id, context_now, event_ref):
        """Enable only the authorized profile before first native acquisition."""
        from _cr12_root_body_twist_reread import PROFILE, RootBodyTwistReread
        if (profile != PROFILE or self.initialized or self._initializing
                or self._root_body_reread is not None or self._sleep_state_diagnostic is not None
                or not isinstance(attempt_id, str) or not attempt_id
                or not callable(context_now) or not callable(event_ref)):
            raise ValueError('Explicit fresh root/body reread profile and evidence callbacks required')
        self._root_body_reread = RootBodyTwistReread()
        self._reread_profile, self._reread_attempt_id = profile, attempt_id
        self._reread_context_callback, self._reread_event_ref = context_now, event_ref
        self._reread_first_refs = {}
        self._reread_native_counts = {k:dict(attempted=0, returned=0, exception=0) for k in ('link', 'root')}
        self._reread_active = False

    def _reread_context(self):
        self._guard()
        return copy.deepcopy(self._reread_context_callback())

    def _reread_save(self, row):
        # _emit is the original runtime durable writer. Retrieve its receipt
        # only after it returns; no diagnostic read proceeds on failed storage.
        self._emit(row)
        ref = self._reread_event_ref(row['event'])
        if (not isinstance(ref, dict) or ref.get('event') != row['event']
                or type(ref.get('journal_sequence')) is not int or ref['journal_sequence'] < 1):
            raise MountedAdapterError('Diagnostic durable event reference missing')
        return copy.deepcopy(ref)

    def _reread_native(self, kind):
        from _cr12_root_body_twist_reread import APIS
        if not self._reread_active or self._root_body_reread is None:
            raise MountedAdapterError('Diagnostic getter requires the active one-use owner transaction')
        self._guard()
        counts = self._reread_native_counts[kind]
        if counts['attempted']:
            raise MountedAdapterError('Diagnostic native getter was already attempted')
        counts['attempted'] += 1
        try:
            # Deliberately bypass business _call/_get: their packet/cache maps
            # must continue to describe the original first reads. The pure
            # transaction copies this return before any after-context check.
            value = getattr(self.articulation, APIS[kind])()
            counts['returned'] += 1
            return value
        except Exception:
            counts['exception'] += 1
            raise

    def observe_root_body_reread(self, sample, *, relative_row, baseline_completed,
                                native_sample_ref=None):
        from _cr12_root_body_twist_reread import APIS, RereadEvidenceError, plain
        if self._root_body_reread is None:
            return dict(triggered=False, transaction_status='NOT_RUN', reason='DISABLED')
        if type(relative_row) is not int or not 903 <= relative_row <= 1023:
            return dict(triggered=False, transaction_status='NOT_RUN', reason='OUTSIDE_PARKING_DOMAIN')
        context = self._reread_context()
        first = {}
        for kind, api in APIS.items():
            packet = copy.deepcopy(self.getter_packets.get('articulation.'+api))
            ref = copy.deepcopy(self._reread_first_refs.get(api))
            if packet is None or ref is None or packet.get('descriptor', {}).get('dtype') != 'float32':
                raise RereadEvidenceError('Original getter packet/reference is missing: ' + api)
            first[kind] = dict(api=api, packet=packet,
                value=np.asarray(packet['values'], dtype=np.float32), **ref)
        body_ids = self.provider.body_ids
        if (list(sample['clock']) != [context['clock']['post_count'], context['clock']['completed_time_s']]
                or not np.array_equal(first['root']['value'][0].astype(np.float64), sample['root_com_velocity_w'])
                or not np.array_equal(first['link']['value'][0, body_ids].astype(np.float64), sample['body_com_velocity_w'])):
            raise RereadEvidenceError('First raw packets and original copied sample differ')
        scope = dict(profile=self._reread_profile, attempt_id=self._reread_attempt_id,
            relative_row=relative_row, baseline_completed=baseline_completed, context=context,
            native_sample_ref=copy.deepcopy(native_sample_ref),
            mapping=dict(root_body_index=body_ids[0], body_indices=list(body_ids),
                root_path=self.info['body_paths']['agv'], body_paths=list(self.provider.identity['body_paths']),
                body_names=list(self.robot.body_names), native_view_id=hex(id(self.articulation)),
                frame='world', reference_point='COM', linear_unit='m/s', angular_unit='rad/s'))
        buffers = {kind:self.provider.return_buffers[api] for kind, api in APIS.items()
                   if api in self.provider.return_buffers}
        self._reread_active = True
        try:
            result = self._root_body_reread.observe(first, scope, sample=sample,
                original_buffers=buffers, context_now=self._reread_context,
                read_link=lambda:self._reread_native('link'), read_root=lambda:self._reread_native('root'),
                durable_save=self._reread_save)
            result['native_counts'] = copy.deepcopy(self._reread_native_counts)
            # Counters refer to actual raw getter invocation, distinct from an
            # attempted port rejected before native entry by its owner guard.
            if result['triggered']:
                try:
                    ref = self._reread_save(dict(event='root_body_twist_reread_native_counts',
                        schema=result['schema'], scope=plain(scope), native_counts=result['native_counts'],
                        transaction_status=result['transaction_status']))
                    result['refs'].append(ref)
                except Exception as exc:
                    result.update(transaction_status='PARTIAL', error=dict(type=type(exc).__name__,
                        message=str(exc), category='ROOT_BODY_TWIST_REREAD_INCONCLUSIVE'))
                self._root_body_reread.last_result = copy.deepcopy(result)
            return result
        finally:
            self._reread_active = False

    def release_root_body_reread_buffers(self):
        if self.provider is not None:
            self.provider.release_return_buffers()

    def root_body_reread_summary(self):
        if self._root_body_reread is None:
            return dict(enabled=False, triggered=False, transaction_status='NOT_RUN')
        return dict(self._root_body_reread.summary(), enabled=True,
            native_counts=copy.deepcopy(self._reread_native_counts))

    def enable_sleep_state_diagnostic(self, *, profile, attempt_id, query_sleep,
                                     encode_body_path, context_now, event_ref, severe_error=None):
        """Inject the existing App's one optional query; no native import/probe."""
        from _cr12_root_link_sleep_state import PROFILE, RootLinkSleepState
        if profile != PROFILE:
            raise ValueError('Explicit one-query sleep profile required')
        self._enable_sleep_port(profile=profile, attempt_id=attempt_id, query_sleep=query_sleep,
            encode_body_path=encode_body_path, context_now=context_now, event_ref=event_ref,
            severe_error=severe_error, diagnostic=RootLinkSleepState(), mode='ONE_QUERY', query_limit=1)

    def enable_sleep_off_observations(self, *, profile, attempt_id, query_sleep,
                                     encode_body_path, context_now, event_ref, severe_error=None):
        from _cr12_sleep_off_observation import PROFILE, ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE, QUERY_LIMIT, SleepOffObservations
        if profile not in (PROFILE, ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE):
            raise ValueError('Explicit sleep-off intervention profile required')
        self._enable_sleep_port(profile=profile, attempt_id=attempt_id, query_sleep=query_sleep,
            encode_body_path=encode_body_path, context_now=context_now, event_ref=event_ref,
            severe_error=severe_error, diagnostic=SleepOffObservations(profile=profile), mode='SLEEP_OFF', query_limit=QUERY_LIMIT)

    def _enable_sleep_port(self, *, profile, attempt_id, query_sleep, encode_body_path,
                           context_now, event_ref, severe_error, diagnostic, mode, query_limit):
        if (self.initialized or self._initializing
                or self._root_body_reread is not None or self._sleep_state_diagnostic is not None
                or not isinstance(attempt_id, str) or not attempt_id
                or not callable(context_now) or not callable(event_ref)
                or (severe_error is not None and not callable(severe_error))):
            raise ValueError('Explicit fresh sleep profile and separate evidence callbacks required')
        self._sleep_state_diagnostic = diagnostic
        self._sleep_mode, self._sleep_query_limit = mode, query_limit
        self._sleep_profile, self._sleep_attempt_id = profile, attempt_id
        self._sleep_query_callback, self._sleep_encoder = query_sleep, encode_body_path
        self._sleep_context_callback, self._sleep_event_ref = context_now, event_ref
        self._sleep_severe_error = severe_error
        self._sleep_first_refs = {}
        self._sleep_native_counts = dict(attempted=0, returned=0, exception=0)
        self._sleep_active = False
        self._sleep_active_used = False

    def _sleep_context(self):
        from _cr12_root_link_sleep_state import SleepContextError
        # Reuse the existing owner and clock checks.  The completed first-read
        # path already established view validity: do NOT add is_valid/check().
        try:
            if self.first_failure is not None:
                raise MountedAdapterError('Mounted adapter is closed after its first failure')
            self.guard()
            clock = self._clock()
            context = copy.deepcopy(self._sleep_context_callback())
            if list(clock) != [context['clock']['post_count'], context['clock']['completed_time_s']]:
                raise MountedAdapterError('Sleep context differs from the actual public clock')
            return context
        except Exception as exc:
            raise SleepContextError(str(exc)) from exc

    def _sleep_save(self, row):
        self._emit(row)
        ref = self._sleep_event_ref(row['event'])
        if (not isinstance(ref, dict) or ref.get('event') != row['event']
                or type(ref.get('journal_sequence')) is not int or ref['journal_sequence'] < 1):
            raise MountedAdapterError('Sleep diagnostic durable event reference missing')
        return copy.deepcopy(ref)

    def _sleep_query(self, stage_id, encoded_body_path):
        from _cr12_root_link_sleep_state import SleepContextError
        if (not self._sleep_active or self._sleep_active_used
                or self._sleep_native_counts['attempted'] >= self._sleep_query_limit):
            raise SleepContextError('Sleep query requires its unused active owner transaction')
        context = self._sleep_context()
        if context['identity'].get('stage_id') != stage_id:
            raise SleepContextError('Sleep query Stage ID changed before native entry')
        self._sleep_native_counts['attempted'] += 1
        self._sleep_active_used = True
        try:
            # False is a legitimate answer.  Never use business _call(), whose
            # False-return policy and packet maps belong to original sources.
            value = self._sleep_query_callback(stage_id, encoded_body_path)
        except Exception:
            self._sleep_native_counts['exception'] += 1
            raise
        self._sleep_native_counts['returned'] += 1
        return value

    def observe_sleep_state(self, sample, *, relative_row, baseline_completed, native_sample_ref=None):
        return self._observe_sleep_port(sample, relative_row=relative_row, baseline_completed=baseline_completed,
            native_sample_ref=native_sample_ref, mode='ONE_QUERY')

    def observe_sleep_off(self, sample, *, relative_row, baseline_completed, native_sample_ref=None):
        return self._observe_sleep_port(sample, relative_row=relative_row, baseline_completed=baseline_completed,
            native_sample_ref=native_sample_ref, mode='SLEEP_OFF')

    def _observe_sleep_port(self, sample, *, relative_row, baseline_completed, native_sample_ref, mode):
        from _cr12_root_link_sleep_state import APIS, SCHEMA as SLEEP_SCHEMA, EVENT_PREFIX, SleepEvidenceError, plain
        scheduled = mode == 'SLEEP_OFF'
        if scheduled:
            from _cr12_sleep_off_observation import SCHEMA as SLEEP_SCHEMA, EVENT_PREFIX
        quiet = dict(triggered=False, transaction_status='NOT_RUN', sleep_query='NOT_RUN',
            sleep_state='UNKNOWN', original_guard_allowed=True, context_valid=True,
            original_sample_unchanged=True)
        if self._sleep_state_diagnostic is None or self._sleep_mode != mode:
            return dict(quiet, reason='DISABLED')
        if type(relative_row) is not int or not 903 <= relative_row <= 1023:
            return dict(quiet, reason='OUTSIDE_PARKING_DOMAIN')
        context = self._sleep_context()
        first = {}
        for kind, api in APIS.items():
            packet = copy.deepcopy(self.getter_packets.get('articulation.'+api))
            ref = copy.deepcopy(self._sleep_first_refs.get(api))
            if packet is None or ref is None or packet.get('descriptor', {}).get('dtype') != 'float32':
                raise SleepEvidenceError('Original sleep-trigger getter packet/reference is missing: ' + api)
            first[kind] = dict(api=api, packet=packet,
                value=np.asarray(packet['values'], dtype=np.float32), **ref)
        body_ids = list(self.provider.body_ids)
        if (list(sample['clock']) != [context['clock']['post_count'], context['clock']['completed_time_s']]
                or not np.array_equal(first['root']['value'][0].astype(np.float64), sample['root_com_velocity_w'])
                or not np.array_equal(first['link']['value'][0, body_ids].astype(np.float64), sample['body_com_velocity_w'])):
            raise SleepEvidenceError('Original first packets and copied sample differ')
        scope = dict(profile=self._sleep_profile, attempt_id=self._sleep_attempt_id,
            relative_row=relative_row, baseline_completed=baseline_completed, context=context,
            native_sample_ref=copy.deepcopy(native_sample_ref),
            mapping=dict(root_body_index=body_ids[0], body_indices=body_ids,
                root_path=self.info['body_paths']['agv'], body_paths=list(self.provider.identity['body_paths']),
                articulation_paths=list(self.identity['articulation']['prim_paths']),
                body_names=list(self.robot.body_names), native_view_id=hex(id(self.articulation)),
                frame='world', reference_point='COM', linear_unit='m/s', angular_unit='rad/s'))
        self._sleep_active = True
        self._sleep_active_used = False
        native_before = copy.deepcopy(self._sleep_native_counts)
        try:
            result = self._sleep_state_diagnostic.observe(first, scope, sample=sample,
                context_now=self._sleep_context,
                query_sleep=self._sleep_query if callable(self._sleep_query_callback) else None,
                encode_body_path=self._sleep_encoder, durable_save=self._sleep_save,
                severe_error=self._sleep_severe_error)
            result['native_counts'] = ({key:self._sleep_native_counts[key]-native_before[key]
                for key in native_before} if scheduled else copy.deepcopy(self._sleep_native_counts))
            if scheduled:
                result['cumulative_native_counts'] = copy.deepcopy(self._sleep_native_counts)
            if result['triggered']:
                try:
                    counts_event = dict(event=EVENT_PREFIX+'native_counts',
                        schema=SLEEP_SCHEMA, scope=plain(result['scope'] if scheduled else scope), native_counts=result['native_counts'],
                        transaction_status=result['transaction_status'])
                    if scheduled:
                        counts_event['cumulative_native_counts'] = copy.deepcopy(self._sleep_native_counts)
                    result['refs'].append(self._sleep_save(counts_event))
                except Exception as exc:
                    result.update(transaction_status='INCONCLUSIVE', original_guard_allowed=False,
                        sleep_state='UNKNOWN', error=dict(type=type(exc).__name__, message=str(exc),
                            category='ROOT_LINK_SLEEP_STATE_INCONCLUSIVE'))
                if scheduled:
                    self._sleep_state_diagnostic.record_result(result)
                else:
                    self._sleep_state_diagnostic.last_result = copy.deepcopy(result)
            return result
        finally:
            self._sleep_active = False

    def sleep_state_summary(self):
        if self._sleep_state_diagnostic is None or self._sleep_mode != 'ONE_QUERY':
            return dict(enabled=False, triggered=False, transaction_status='NOT_RUN',
                sleep_query='NOT_RUN', sleep_state='UNKNOWN')
        return dict(self._sleep_state_diagnostic.summary(), enabled=True,
            native_counts=copy.deepcopy(self._sleep_native_counts))

    def sleep_off_observations_summary(self):
        if self._sleep_state_diagnostic is None or self._sleep_mode != 'SLEEP_OFF':
            return dict(enabled=False, observations=[])
        return dict(self._sleep_state_diagnostic.summary(), enabled=True,
            total_native_counts=copy.deepcopy(self._sleep_native_counts))

    def record_sleep_off_original(self, row, *, guard, source_status, error=None):
        if self._sleep_state_diagnostic is None or self._sleep_mode != 'SLEEP_OFF':
            return None
        return self._sleep_state_diagnostic.record_original(row, guard=guard, source_status=source_status, error=error)

    def initialize(self):
        if self.initialized or self._initializing:
            self._reject('Mounted adapter initialization may run exactly once')
        self._initializing = True
        before = self._guard()
        self.articulation = self._call('simulation', 'create_articulation_view',
            lambda: self.sim.create_articulation_view(self.info['body_paths']['agv']))
        identity = self._current_identity(); arti = identity['articulation']
        self._emit(dict(event='mounted_adapter_identity', identity=identity, clock=list(before)))
        if (arti['count'] != 1 or not arti['homogeneous'] or arti['max_links'] != 7 or arti['max_dofs'] != 6
                or arti['max_shapes'] != 10 or arti['fixed_base'] or arti['link_count'] != 7 or arti['dof_count'] != 6
                or not arti['frontend_is_sim_frontend']):
            self._reject('Fresh articulation is not the original floating 7-body/6-DOF/10-shape NumPy view')
        self.identity = copy.deepcopy(identity)
        view = _ReadView(self, self.articulation, 'articulation',
            setters=('set_dof_position_targets', 'set_dof_velocity_targets'))
        self.robot = SimpleNamespace(is_initialized=True, is_fixed_base=False, num_instances=1,
            num_bodies=7, num_joints=6, body_names=arti['body_names'], joint_names=arti['joint_names'], root_physx_view=view)
        self.carrier = _Carrier(self, _CarrierView(self, self.raw_carrier, 'carrier'), self.carrier_path)
        self.provider = NativeBaseProvider(self.robot, self.info, self.model,
            clock=self.clock, synchronize=self.shared_synchronize or (lambda: self._call('simulation', 'update_articulations_kinematic',
                self.sim.update_articulations_kinematic)),
            physics_in_progress=self._outside_rejected, expected_device='cpu',
            layout='carrier_floating', carrier_provider=self.carrier,
            retain_return_buffers=self._root_body_reread is not None)
        self.parameter_admission = self._read_parameters(view)
        self.carrier.admit_parameters()
        self._create_contacts()
        # Original writer consumes this one explicit same-clock capture; no
        # second synchronization/getter pass and no fabricated warm2 origin.
        if not self.defer_initial_capture:
            self.first_sample = self.provider.capture_post_physics()
        self.initialized = True
        self._initializing = False
        self._emit(dict(event='mounted_initial_native_state', clock=list(before),
            sample=raw_evidence(_plain(self.first_sample)), initial_sample_queued_for_original_writer=not self.defer_initial_capture))
        return dict(provider=self.provider, first_sample=self.first_sample,
            parameter_admission=copy.deepcopy(self.parameter_admission), native_identity=copy.deepcopy(self.identity))

    def _outside_rejected(self):
        self._guard()  # Raises on any active/unpaired/wrong-owner boundary.
        return False

    def _read_parameters(self, view):
        values = {}
        for name, shape in PARAMETERS.items():
            value = getattr(view, name)()
            if value.shape != shape:
                self._reject('Native parameter shape differs: ' + name)
            values[name] = value.astype(np.float64, copy=True)
        bids, jids = self.provider.body_ids, self.provider.joint_ids
        masses = values['get_masses'][0, bids]
        coms = values['get_coms'][0, bids]
        tensors = values['get_inertias'][0, bids].reshape(7, 3, 3)
        body_result = {}
        for index, name in enumerate(BODY_NAMES):
            wanted = self.expected_bodies[name]
            tensor = checked_physx_body_inertia(tensors[index], coms[index, 3:], self.usd_bodies[name]['diagonalInertia'])
            expected_tensor = np.asarray(wanted.get('inertia3x3', wanted.get('inertia')), dtype=np.float64)
            if (not np.isclose(masses[index], wanted['mass'], rtol=1e-5, atol=1e-6)
                    or not np.allclose(coms[index, :3], wanted['com'], rtol=0, atol=1e-5)
                    or not np.allclose(tensor, expected_tensor, rtol=1e-4, atol=1e-6)):
                self._reject('Original CR12 native mass/COM/inertia differs: ' + name)
            eigenvalues = np.linalg.eigvalsh(tensor)
            if eigenvalues[0] <= 0 or eigenvalues[0] + eigenvalues[1] < eigenvalues[2] - 1e-6:
                self._reject('Original CR12 native inertia is not physically valid: ' + name)
            body_result[name] = dict(mass=float(masses[index]), com=coms[index].tolist(), inertia=tensor.tolist())
        if not np.isclose(masses.sum(), self.configuration.EXPECTED_TOTAL_MASS_KG, rtol=1e-5, atol=1e-6):
            self._reject('Original CR12 native total mass differs')
        expected = {'get_dof_limits': JOINT_LIMITS, 'get_dof_stiffnesses': self.selected_pd['stiffness'],
            'get_dof_dampings': self.selected_pd['damping'], 'get_dof_max_forces': self.configuration.EFFORT_LIMITS,
            'get_dof_max_velocities': [self.configuration.VELOCITY_LIMIT] * 6,
            'get_dof_friction_coefficients': [0.] * 6, 'get_dof_armatures': [0.] * 6}
        joints = {}
        for name, wanted in expected.items():
            actual = values[name][0, jids]
            rtol = 0 if name in ('get_dof_friction_coefficients', 'get_dof_armatures') else 1e-4
            if not np.allclose(actual, wanted, rtol=rtol, atol=1e-6):
                self._reject('Original CR12 native drive/limit differs: ' + name)
            joints[name] = actual.tolist()
        result = dict(source='same_numpy_articulation_public_parameter_getters', bodies=body_result,
            joints=joints, total_mass_kg=float(masses.sum()), body_order=list(BODY_NAMES), joint_order=list(JOINT_NAMES),
            old_parameter_tolerances_unchanged=True, no_parameter_setters=True)
        self._emit(dict(event='mounted_parameter_admission', clock=list(self._clock()), evidence=result))
        return result

    def _create_contacts(self):
        for index, name in enumerate(BODY_NAMES):
            targets = [self.info['body_paths'][other] for j, other in enumerate(BODY_NAMES) if abs(index - j) > 1]
            if name != 'agv': targets.append(self.ground_path)
            targets.append(self.carrier_path)
            targets.extend(self.peer_body_paths)
            targets.extend(self.static_obstacle_paths)
            self._create_contact(name, self.info['body_paths'][name], targets)
        self._create_contact('carrier', self.carrier_path,
            [self.info['body_paths'][name] for name in BODY_NAMES] + [self.ground_path] + list(self.peer_body_paths)+list(self.static_obstacle_paths))

    def _create_contact(self, name, path, targets):
        if len(set(targets)) != len(targets) or path in targets:
            self._reject('Contact body/filter identities are not unique')
        view = self._call('simulation', 'create_rigid_contact_view:' + name,
            lambda: self.sim.create_rigid_contact_view(path, targets))
        self.contacts[name] = dict(view=view, path=path, targets=list(targets), view_id=id(view))
        self._contact_identity(name)

    def _contact_identity(self, name):
        row = self.contacts[name]; view = row['view']
        sensors, filters = _paths(view.sensor_paths), _paths(view.filter_paths)
        if (id(view) != row['view_id'] or view._frontend is not self.sim._frontend or view.sensor_count != 1
                or sensors != [row['path']] or view.filter_count != len(row['targets'])
                or len(filters) != len(row['targets']) or len(set(filters)) != len(filters)
                or set(filters) != set(row['targets'])):
            self._reject('Direct contact native mapping changed: ' + name)
        return dict(sensor_paths=sensors, filter_paths=filters, sensor_count=1, filter_count=len(filters),
            native_view_id=hex(id(view)), source='same_numpy_simulation_contact_child')

    def read_contacts(self):
        before = self._guard()
        if self.contact_samples:
            old = self.contact_samples[-1]['clock']
            if before[0] != old[0] + 1 or abs(before[1] - old[1] - NATIVE_DT) > 1e-12:
                self._reject('Contact sampling must advance by one actual completed physics interval')
        result = dict(clock=list(before), native_dt_s=NATIVE_DT, source='direct_native_contact_view',
            lab_sensor_timestamp='NOT_APPLICABLE', forbidden_pair_limit_n=CONTACT_LIMIT_N, bodies={}, complete=False)
        self.contact_samples.append(result)
        for name, item in self.contacts.items():
            identity = self._contact_identity(name)
            view = item['view']
            forces = self._call('contact:' + name, 'get_contact_force_matrix',
                lambda: view.get_contact_force_matrix(NATIVE_DT), array=True)
            net = self._call('contact:' + name, 'get_net_contact_forces',
                lambda: view.get_net_contact_forces(NATIVE_DT), array=True)
            body = dict(identity=identity, force_matrix=forces.tolist(), net_forces=net.tolist())
            result['bodies'][name] = body
            self._emit(dict(event='mounted_contact_sample', body=name, clock=list(before), native_dt_s=NATIVE_DT,
                source='direct_native_contact_view', lab_sensor_timestamp='NOT_APPLICABLE', evidence=body))
            if forces.shape != (1, identity['filter_count'], 3) or net.shape != (1, 3):
                self._reject('Direct contact native matrix shape differs: ' + name)
            norms = np.linalg.norm(forces.astype(np.float64)[0], axis=-1)
            body['max_forbidden_pair_force_n'] = float(norms.max())
            if body['max_forbidden_pair_force_n'] > CONTACT_LIMIT_N:
                self._reject('Forbidden body pair exceeds original 0.1 N: ' + name)
        if self._guard() != before: self._reject('Contact group crossed physics clock')
        result['complete'] = True
        return copy.deepcopy(result)

    def freeze_q_ref(self, sample):
        self._validate_sample(sample)
        if self.controller is not None: self._reject('Current actual q_ref can be frozen exactly once')
        self.controller = pc.CommandIntegrator(sample['q'], limits=self.parameter_admission['joints']['get_dof_limits'])
        self.controller.check_actual(sample['q'], sample['dq'])
        preview = self.controller.propose(sample['q'], sample['dq'], sample['q'])
        self._reference_bytes = np.asarray(sample['q'], dtype='<f8').tobytes()
        self.q_ref = np.frombuffer(self._reference_bytes, dtype='<f8')
        self._controller_id = id(self.controller)
        self._initial_anchor, self._trust = self.controller.initial_q.copy(), self.controller.trust_radians.copy()
        evidence = dict(clock=list(self._clock()), source=sample['source'], actual_q=sample['q'].tolist(),
            reference_sha256=hashlib.sha256(self._reference_bytes).hexdigest(), controller='original_CommandIntegrator',
            generation=self.controller.generation, preview_q=preview.q.tolist(), preview_dq=preview.dq.tolist(), submitted=False)
        self._emit(dict(event='mounted_q_ref_frozen', evidence=evidence))
        return evidence

    def _validate_sample(self, sample):
        before = self._guard()
        if (self.provider is None or tuple(sample['clock']) != before or sample['identity'] != self.provider.identity
                or sample['source'] != 'independent_native_getters'):
            self._reject('Joint control requires the current independent native sample')
        for field, getter in (('q', 'get_dof_positions'), ('dq', 'get_dof_velocities')):
            packet = self.getter_packets.get('articulation.' + getter)
            actual = None if packet is None else np.asarray(packet['values'], dtype=np.float64)[0, self.provider.joint_ids]
            if actual is None or not np.array_equal(sample[field], actual):
                self._reject('Joint control sample differs from its copied native getter: ' + field)

    def submit_hold(self, sample):
        self._validate_sample(sample)
        c = self.controller; before = self._clock()
        if (c is None or id(c) != self._controller_id or c.generation != self.hold_submissions
                or not np.array_equal(c.initial_q, self._initial_anchor) or not np.array_equal(c.trust_radians, self._trust)
                or self.q_ref.tobytes() != self._reference_bytes):
            self._reject('Original joint controller/reference continuity differs')
        if self.last_hold_clock is not None and (before[0] != self.last_hold_clock[0] + 1
                or abs(before[1] - self.last_hold_clock[1] - NATIVE_DT) > 1e-12):
            self._reject('Only one original joint hold command per physical boundary is allowed')
        proposal = c.propose(sample['q'], sample['dq'], self.q_ref)
        q, dq = np.zeros((1, 6), np.float32), np.zeros((1, 6), np.float32)
        q[0, self.provider.joint_ids], dq[0, self.provider.joint_ids] = proposal.q, proposal.dq
        indices = np.array([0], np.uint32)
        evidence = dict(clock=list(before), generation=c.generation,
            actual_q=sample['q'].tolist(), actual_dq=sample['dq'].tolist(), q_ref=self.q_ref.tolist(),
            q=array_snapshot(q), dq=array_snapshot(dq), indices=array_snapshot(indices),
            nominal_control_dt_s=pc.DT, native_callback_dt_s=NATIVE_DT)
        self.last_hold = evidence
        self._emit(dict(event='mounted_joint_hold_before', evidence=evidence))
        self.robot.root_physx_view.set_dof_position_targets(q, indices)
        self.robot.root_physx_view.set_dof_velocity_targets(dq, indices)
        actual_q = self.robot.root_physx_view.get_dof_position_targets()
        actual_dq = self.robot.root_physx_view.get_dof_velocity_targets()
        evidence['actual_target_readback'] = dict(q=array_snapshot(actual_q), dq=array_snapshot(actual_dq))
        self._emit(dict(event='mounted_joint_hold_return', evidence=evidence, after_clock=list(self._clock())))
        if actual_q.shape != (1, 6) or actual_dq.shape != (1, 6) or not np.array_equal(actual_q, q) or not np.array_equal(actual_dq, dq):
            self._reject('Public native joint target readback differs from admitted original controller buffers')
        if self._guard() != before: self._reject('Joint hold submission crossed physics clock')
        c.commit(proposal, actual_q[0, self.provider.joint_ids], actual_dq[0, self.provider.joint_ids])
        self.hold_submissions += 1
        self.last_hold_clock = before
        return copy.deepcopy(evidence)

    def summary(self):
        return dict(schema=SCHEMA, initialized=self.initialized, identity=copy.deepcopy(self.identity),
            first_failure=copy.deepcopy(self.first_failure), calls=dict(self.calls), getter_packets=copy.deepcopy(self.getter_packets),
            parameter_admission=copy.deepcopy(self.parameter_admission), contacts=copy.deepcopy(self.contact_samples),
            provider=None if self.provider is None else self.provider.summary(),
            q_ref=None if self.q_ref is None else self.q_ref.tolist(),
            q_ref_sha256=None if self._reference_bytes is None else hashlib.sha256(self._reference_bytes).hexdigest(),
            hold_submissions=self.hold_submissions, controller_generation=None if self.controller is None else self.controller.generation,
            last_hold=copy.deepcopy(self.last_hold), simulation_views_created=0, physics_steps=0,
            root_pose_writes=0, root_velocity_writes=0, joint_state_writes=0, parameter_writes=0,
            project_cupti_registration=False, sensor_time_source='direct_same_boundary_native_contact_getter_no_Lab_timestamp')


def _plain(value):
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, np.generic): return value.item()
    if isinstance(value, dict): return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [_plain(v) for v in value]
    return value
