"""One owned camera product; no stepping, timeline control or runtime imports at import.

The installed Camera updates its buffer first. A narrow subclass then copies the
same frame, checking the product NEW_FRAME payload against ReferenceTime. An
independent subscription remains alive while Camera.pause() drains acquisition.
CPU tests use injected interfaces; only the real application proves rendering.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping
from contextlib import contextmanager
from fractions import Fraction
from functools import wraps
import hashlib
import math
from pathlib import Path
import re
import struct
import threading
import time
from types import MappingProxyType
from typing import NamedTuple
import zlib


def _evidence_activity(*, callback=False, result_revision=False):
    """Exclude consumption while API work runs, without holding a lock over it.

    Enter/exit are the publication protocol. A consumer may only inspect state
    when all registered writers have exited. Nested API helpers are registered
    too; exception exits always publish a new revision and release activity.
    """
    def decorate(method):
        @wraps(method)
        def wrapped(self, *args, **kwargs):
            if not self._completion_guard_enabled:
                return method(self, *args, **kwargs)
            result = None
            with self._evidence_activity_scope(callback=callback, result=lambda: result,
                                               result_revision=result_revision):
                result = method(self, *args, **kwargs)
            return result
        return wrapped
    return decorate


def _evidence_publication(method):
    """Serialize Python-only publications; never decorate an API caller."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        if not self._completion_guard_enabled:
            return method(self, *args, **kwargs)
        with self._evidence_lock:
            self._require_outside_completion_guard()
            try:
                return method(self, *args, **kwargs)
            finally:
                self._evidence_revision += 1
    return wrapped


class CameraCaptureError(RuntimeError):
    def __init__(self, category, message, **details):
        super().__init__(message)
        self.category, self.details = category, details


def _freeze_evidence(value):
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_evidence(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_evidence(item) for item in value)
    if value is None or type(value) in (str, bool, int, float):
        if type(value) is float and not math.isfinite(value):
            raise ValueError('Non-finite evidence is not a boundary identity')
        return value
    raise TypeError('Boundary/candidate evidence must contain copied plain data')


def _plain_evidence(value):
    if isinstance(value, Mapping):
        return {key: _plain_evidence(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain_evidence(item) for item in value]
    return value


class CameraPreclaimReadiness(NamedTuple):
    owner_id: int
    device_ids: tuple
    generation: object
    bound_generation: object
    evidence_revision: int
    boundary: object
    candidate_task: object
    previous_receipt: object
    previous_custody: object

    def summary(self):
        return dict(proof_object_id=id(self), owner_id=self.owner_id, device_ids=list(self.device_ids),
            generation=self.generation, bound_generation=self.bound_generation,
            evidence_revision=self.evidence_revision, boundary=_plain_evidence(self.boundary),
            candidate_task=_plain_evidence(self.candidate_task),
            previous_receipt_object_id=None if self.previous_receipt is None else id(self.previous_receipt),
            previous_custody_object_id=None if self.previous_custody is None else id(self.previous_custody),
            ready_off=True)


class IngressLease(NamedTuple):
    serial: int
    owner_id: int
    device_ids: tuple
    generation_at_entry: object
    ids_at_entry: tuple
    product: str
    stage_id: int
    begin_in_progress: bool


class IngressEnvelope(NamedTuple):
    lease: IngressLease
    product: str
    stage_id: int
    frame: int
    source_time: Fraction
    source_window_generation: object


class RetiredCameraCapture(NamedTuple):
    generation: int
    ids: tuple
    rgba: object
    metadata: object
    pixel_sha256: str
    receipt: object
    retirement: object


def event_evidence(event, parser, product_path=None):
    """Local syntheticdata sensors.py documents parsed product + rational time.

    Its NEW_FRAME listener also exposes payload.swh_frame_number. Do not replace
    a missing source identity with our own event counter.
    """
    parsed = parser(event.payload["product_path_handle"], event.payload["results"])
    if product_path is not None and str(parsed[0]) != product_path:
        return None
    numerator, denominator = int(parsed[1]), int(parsed[2])
    if denominator <= 0 or numerator < 0:
        raise CameraCaptureError("camera_event_identity", "Invalid rendered simulation rational time")
    source_frame = event.payload["swh_frame_number"]
    if isinstance(source_frame, bool) or int(source_frame) != source_frame or source_frame <= 0:
        raise CameraCaptureError("camera_event_identity", "Missing/invalid event SWH frame identity")
    return {"render_product_path": str(parsed[0]), "source_frame": int(source_frame),
            "source_time_numerator": numerator, "source_time_denominator": denominator,
            "source_time": float(Fraction(numerator, denominator))}


def _source_fraction(evidence):
    return Fraction(evidence["source_time_numerator"], evidence["source_time_denominator"])


def validate_frame(frame, event, resolution, *, baseline_frame, on_source_time, on_copy=None):
    """Return an independent RGBA copy after actual event/buffer identity checks."""
    import numpy as np
    number, rendered_time = frame.get("rendering_frame"), frame.get("rendering_time")
    if number == 0:
        return None  # Reject before touching initialize's possibly CUDA zero buffer.
    rgba_value = frame.get("rgba")
    if rgba_value is None:
        return None
    if hasattr(rgba_value, "detach"):
        rgba_value = rgba_value.detach().clone().cpu().numpy()
    rgba = np.asarray(rgba_value)
    if rgba.size == 0:
        return None
    width, height = resolution
    if rgba.shape != (height, width, 4) or rgba.dtype != np.uint8:
        raise CameraCaptureError("camera_frame_invalid", "Expected a real HxWx4 uint8 RGBA buffer",
                                 actual_shape=list(rgba.shape), actual_dtype=str(rgba.dtype))
    rgba = np.array(rgba, dtype=np.uint8, order="C", copy=True)
    if on_copy is not None:
        on_copy(rgba)
    if number != event["source_frame"]:
        raise CameraCaptureError("camera_frame_mismatch", "Camera buffer and product event have different source frames")
    if number <= baseline_frame or _source_fraction(event) < on_source_time:
        return None  # An identifiable old/in-flight frame is not this request.
    if rendered_time is None or not math.isfinite(float(rendered_time)):
        raise CameraCaptureError("camera_frame_invalid", "Camera rendering time is missing or non-finite")
    return rgba


def _camera_subclass(base_class):
    class PostUpdateCamera(base_class):
        def _data_acquisition_callback(self, event):
            owner = self._cr12_capture_owner
            with owner._evidence_activity_scope(callback=True):
                try:
                    evidence = event_evidence(event, self._sdg_interface.parse_rendered_simulation_event,
                                              self.get_render_product_path())
                    # Do not read another product's buffer or relabel its event.
                    if evidence is None:
                        return
                    warmup=getattr(owner,'_initial_scan_warmup',None)
                    if warmup is not None:
                        super()._data_acquisition_callback(event)
                        warmup(evidence,self.get_current_frame(clone=False))
                        return
                    if not owner._claim_camera_event(evidence):
                        return
                    super()._data_acquisition_callback(event)
                    owner._after_camera_update(evidence, self)
                except Exception as exc:
                    owner._record_error("camera_callback", exc)
    return PostUpdateCamera


class OwnedCameraCapture:
    """One device; legacy one/two requests or explicit bounded integration reuse."""

    @classmethod
    def prepare(cls, camera_prim_path, resolution=(640, 480), context_provider=None, *, runtime=None,
                max_requests=1, integration_mode=False, product_name='CR12SingleViewCapture',
                camera_name='cr12_single_view_camera', observer_name='cr12.camera.independent_completion',
                mobile_single_request=False, track_global_render_opportunities=False,
                completion_evidence_guard_enabled=False, mobile_request_limit=None,
                mobile_scenario=None, mobile_robot_id=None):
        """Create force_new product and immediately OFF, before any caller update.

        runtime is a small CPU-test injection seam. Production uses only local
        installed Camera/Replicator/USD APIs; no second render product is made.
        """
        if type(integration_mode) is not bool:
            raise ValueError("integration_mode must be an explicit bool")
        if mobile_scenario is not None:
            from _cr12_shared_task_scenario import SharedTaskScenario
            if not isinstance(mobile_scenario,SharedTaskScenario):
                raise ValueError('Shared mobile reuse requires the immutable formal scenario')
            expected_limit=mobile_scenario.request_limit(mobile_robot_id)
            if mobile_request_limit!=expected_limit or max_requests!=expected_limit:
                raise ValueError('Shared mobile quota must match this scenario robot')
        elif mobile_robot_id is not None:
            raise ValueError('A shared mobile robot requires its immutable scenario')
        mobile_two = mobile_request_limit is not None
        if mobile_two and (type(mobile_request_limit) is not int
                or mobile_request_limit != (2 if mobile_scenario is None else expected_limit)
                or not integration_mode or mobile_single_request or type(max_requests) is not int or max_requests != mobile_request_limit
                or not track_global_render_opportunities or not completion_evidence_guard_enabled):
            raise ValueError('Mobile reuse requires its explicit profile quota, integration, global opportunities and guard')
        if type(mobile_single_request) is not bool or (mobile_single_request and
                (not integration_mode or type(max_requests) is not int or max_requests != 1)):
            raise ValueError('Mobile single request requires explicit integration mode and quota one')
        if type(track_global_render_opportunities) is not bool or (track_global_render_opportunities
                and not (mobile_single_request or mobile_two)):
            raise ValueError('Global render opportunities require the explicit mobile single request')
        if type(completion_evidence_guard_enabled) is not bool or (completion_evidence_guard_enabled
                and not (mobile_single_request or mobile_two)):
            raise ValueError('Completion evidence guard requires explicit mobile single request mode')
        quotas = (1,) if mobile_single_request else ((2, 3, 4, 16) if integration_mode else (1, 2))
        if mobile_scenario is not None and getattr(mobile_scenario, "layout_b_workpiece", False):quotas=(expected_limit,)
        if type(max_requests) is not int or max_requests not in quotas:
            raise ValueError("Legacy supports one/two requests; explicit integration supports two/three/four/sixteen")
        if any(not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]*', name)
               for name in (product_name, camera_name, observer_name)):
            raise ValueError('Camera resource names must be nonempty unambiguous identifiers')
        named_resources = (product_name, camera_name, observer_name) != (
            'CR12SingleViewCapture', 'cr12_single_view_camera', 'cr12.camera.independent_completion')
        if runtime is None:
            from types import SimpleNamespace
            import omni.replicator.core as rep
            import omni.usd
            from isaacsim.sensors.camera import Camera
            runtime = SimpleNamespace(Camera=Camera, create_product=rep.create.render_product,
                context=omni.usd.get_context(), new_frame_type=int(omni.usd.StageRenderingEventType.NEW_FRAME))
            if named_resources:
                import carb
                from omni.replicator.core.scripts.utils import viewport_manager
                prefix = (carb.settings.get_settings().get_as_string(viewport_manager.RP_PREFIX_SETTING)
                          or viewport_manager.LEGACY_RP_PREFIX)
                stage = runtime.context.get_stage()
                runtime.product_path_for_name = lambda name: f'/Render/{prefix}{name}'
                runtime.prim_exists = lambda path: stage.GetPrimAtPath(path).IsValid()
                runtime.product_camera_targets = lambda path: [str(value) for value in
                    stage.GetPrimAtPath(path).GetRelationship('camera').GetTargets()]
        expected_product_path = None
        if named_resources:
            # Replicator otherwise silently appends a suffix for an occupied name.
            expected_product_path = str(runtime.product_path_for_name(product_name))
            if runtime.prim_exists(expected_product_path):
                raise CameraCaptureError('camera_resource_collision', 'Requested render product already exists',
                                         render_product_path=expected_product_path)
        self = cls()
        self._completion_guard_enabled = completion_evidence_guard_enabled
        self._evidence_lock = threading.RLock()
        self._evidence_revision = 0
        self._active_callbacks = self._active_evidence_operations = 0
        self._completion_consumer_thread = None
        self._completion_guard_entries = self._completion_guard_exits = self._completion_guard_rejections = 0
        self._mobile_request_limit = mobile_request_limit
        self._mobile_scenario = mobile_scenario
        self._mobile_robot_id = mobile_robot_id
        self._ingress_local = threading.local()
        self._ingress_serial = 0
        self._active_generation = self._bound_generation = None
        self._bound_ids = None
        self._begin_in_progress = False
        self._request_windows, self._request_bindings = [], []
        self._ingress_count = self._old_duplicate_ingress_count = 0
        self._last_ingress = None
        self._preclaim_proof = None
        self._retired_captures = []
        self._cancel_generation = None
        self.camera_prim_path, self.resolution = str(camera_prim_path), tuple(resolution)
        self._resource_names = dict(product_name=product_name, camera_name=camera_name, observer_name=observer_name)
        self._expected_product_path = expected_product_path
        self._context_provider = context_provider or (lambda: {})
        self._runtime, self._product, self._camera, self._observer = runtime, None, None, None
        self._global_render = None
        self._observing_global_outer = False
        if track_global_render_opportunities:
            stage_id = runtime.context.get_stage_id()
            if isinstance(stage_id, bool) or int(stage_id) != stage_id or stage_id <= 0:
                raise CameraCaptureError('camera_stage_identity', 'Current Stage identity is unavailable')
            self._global_render = {'stage_id': int(stage_id), 'highest': None,
                'new_highest_count': 0, 'duplicate_highest_notifications': 0,
                'late_notifications': 0, 'drained_highest_frame': 0, 'drained_highest_count': 0,
                'last_outer': None, 'consumed_opportunities': 0, 'discarded_candidates': 0,
                'off_baseline': None, 'last_observation': None}
        self.product_path = None
        self._initialized = False
        self._request = self._snapshot = self._off = None
        self._raw_snapshot = None
        self._fresh_identity_validated = self._fsm_acquired_accepted = False
        self._integration_mode, self._request_retired = integration_mode, False
        self._retired_snapshots, self._retirements = [], []
        self._retirement_receipt = None
        self._on_source_time = None
        self._baseline_frame = 0
        self._accepting, self._released = False, False
        self._errors, self._switches = [], []
        self._close_errors = []
        self._product_events, self._global_events, self._camera_updates = 0, 0, 0
        self._last_event = None
        self._initialization_events = 0
        self._discarded_old = 0
        self._rejections = {}
        self._last_rejection = None
        self._release_result = None
        self._max_requests = max_requests
        self._requests, self._request_history, self._accepted_frames = [], [], set()
        self._event_history = {}
        self._camera_event_history = {}
        self._unique_product_events = self._duplicate_events = self._late_events = 0
        self._after_confirmed_off_events = 0
        self._highest_source_frame = 0
        self._last_unique_event = self._last_classification = None
        self._device_ids = self._annotator_ids = None
        self._lifecycle = dict(prepare_calls=1, product_create_calls=0, camera_create_calls=0,
            observer_create_calls=0, initialize_calls=0, begin_calls=0, off_requests=0,
            request_resume_calls=0, request_pause_calls=0, off_confirmed_count=0,
            release_calls=0, release_effective_count=0)
        self._lifecycle.update(retire_calls=0, retire_effective_count=0)
        try:
            self._lifecycle["product_create_calls"] += 1
            self._product = runtime.create_product(self.camera_prim_path, resolution=self.resolution,
                force_new=True, name=product_name)
            self.product_path = str(self._product.path)
            self._set_updates(False, "created_immediate_off")
            self._verify_product_binding()
            camera_class = _camera_subclass(runtime.Camera)
            self._lifecycle["camera_create_calls"] += 1
            self._camera = camera_class(prim_path=self.camera_prim_path, name=camera_name,
                frequency=-1, resolution=self.resolution, render_product_path=self.product_path)
            self._camera._cr12_capture_owner = self
            if (self._camera.get_render_product_path() != self.product_path
                    or self._camera._render_product is not None or self._camera.get_frequency() != -1):
                raise CameraCaptureError("camera_product_ownership", "Camera did not bind our sole product in every-frame mode")
            self._observer = runtime.context.get_rendering_event_stream().create_subscription_to_pop_by_type(
                runtime.new_frame_type, self._observe_event, name=observer_name, order=2000)
            self._lifecycle["observer_create_calls"] += 1
            self._device_ids = self._current_device_ids()
            self._set_updates(False, "prepared_off")
            return self
        except Exception:
            # No scene stepping has occurred here; preserve the original error.
            try:
                self.release()
            except Exception:
                pass
            raise

    def _require_outside_completion_guard(self):
        if self._completion_consumer_thread == threading.get_ident():
            raise CameraCaptureError('camera_completion_guard',
                'Camera API or qualification publication is forbidden inside completion consumption')

    @contextmanager
    def _evidence_activity_scope(self, *, callback=False, result=None, result_revision=False):
        if not self._completion_guard_enabled:
            yield
            return
        # Only the short entry/exit take the lock. Parser, Camera, native and
        # context-provider work run outside it. A guard refuses active work.
        counter = '_active_callbacks' if callback else '_active_evidence_operations'
        owns_lease = False
        with self._evidence_lock:
            self._require_outside_completion_guard()
            setattr(self, counter, getattr(self, counter) + 1)
            self._evidence_revision += 1
            if callback and self._mobile_request_limit is not None and not hasattr(self._ingress_local, 'lease'):
                self._ingress_serial += 1
                self._ingress_local.lease = IngressLease(self._ingress_serial, id(self),
                    self._project_device_ids(), self._active_generation,
                    tuple(self._request_ids().items()) if self._request is not None else (),
                    self.product_path, self._global_render['stage_id'], self._begin_in_progress)
                owns_lease = True
        try:
            yield
        finally:
            with self._evidence_lock:
                setattr(self, counter, getattr(self, counter) - 1)
                self._evidence_revision += 1
                if result_revision and result() is not None:
                    result()['evidence_revision'] = self._evidence_revision
                    result()['active_callbacks'] = self._active_callbacks
                    result()['active_operations'] = self._active_evidence_operations
                if owns_lease:
                    del self._ingress_local.lease
                    if hasattr(self._ingress_local, 'envelope'):
                        del self._ingress_local.envelope

    def _rearm_idle_locked(self):
        self._require_outside_completion_guard()
        if self._mobile_request_limit != (2 if self._mobile_scenario is None else self._mobile_scenario.request_limit(self._mobile_robot_id)):
            raise CameraCaptureError('camera_rearm_mode', 'Explicit bounded mobile profile required')
        if self._active_callbacks or self._active_evidence_operations or self._begin_in_progress:
            raise CameraCaptureError('camera_rearm_active', 'Callback or API publication is still active')
        self._check_error()
        if self._released or not self._initialized or self._observer is None:
            raise CameraCaptureError('camera_rearm_state', 'Initialized live device and independent observer required')
        if len(self._request_bindings) >= self._mobile_request_limit:
            raise CameraCaptureError('camera_rearm_quota', 'This robot mobile request quota has been consumed')
        if self._bound_generation is not None and self._bound_generation >= len(self._retirements):
            raise CameraCaptureError('camera_rearm_unretired', 'Prior bound request remains live')
        if self._request is not None and (not self._request_retired or self._off is None or not self._off['confirmed']):
            raise CameraCaptureError('camera_rearm_unretired', 'Previous receipt retirement and confirmed OFF required')

    def preclaim_readiness(self, *, hold_verified, boundary, candidate_task,
                           previous_receipt=None, previous_custody=None):
        """Read current OFF once, then issue an immutable proof before proposal.

        API work is registered outside the evidence lock. The final pure check
        issues a proof at the resulting revision; validate/bind never reacquire
        native readiness or replace this proof after a claim has happened.
        """
        frozen_boundary, frozen_candidate = _freeze_evidence(boundary), _freeze_evidence(candidate_task)
        if not isinstance(frozen_boundary, Mapping) or not isinstance(frozen_candidate, Mapping) or 'task_id' not in frozen_candidate:
            raise ValueError('Copied boundary and candidate task_id are required')
        if self._mobile_scenario is not None:
            self._mobile_scenario.require_pair(self._mobile_robot_id,candidate_task['task_id'])
            if any(row.get('binding_identity',{}).get('task_id')==candidate_task['task_id'] for row in self._request_bindings):
                raise CameraCaptureError('camera_capture_identity','A completed or bound scenario task cannot be requested again')
        with self._evidence_lock:
            self._rearm_idle_locked()
        with self._evidence_activity_scope():
            self.assert_off('preclaim_ready_off')
            if not self._camera.is_paused() or hold_verified is not True:
                raise CameraCaptureError('camera_rearm_state', 'Current hold and paused OFF receiver required')
            if self._retirements and self._retirements[-1].get('cancelled_before_on'):
                if previous_receipt is not self._retirement_receipt or previous_custody is not None:
                    raise CameraCaptureError('camera_rearm_receipt','Expected the exact no-data retirement')
            elif self._retired_captures:
                archive = self._retired_captures[-1]
                if previous_receipt is not archive.receipt or previous_receipt is not self._retirement_receipt:
                    raise CameraCaptureError('camera_rearm_receipt', 'Exact prior authority receipt must remain held')
                if previous_custody is None:
                    raise CameraCaptureError('camera_rearm_custody', 'Prior typed custody must remain held')
                if isinstance(previous_custody, Mapping):
                    rgba, metadata = previous_custody['rgba'], previous_custody['metadata']
                else:
                    rgba, metadata = previous_custody.rgba, previous_custody.metadata
                if (tuple((key, metadata[key]) for key, _ in archive.ids) != archive.ids
                        or _freeze_evidence(metadata) != archive.metadata
                        or hashlib.sha256(rgba.tobytes(order='C')).hexdigest() != archive.pixel_sha256):
                    raise CameraCaptureError('camera_rearm_custody', 'Prior data or request identity differs from retirement')
            elif previous_receipt is not None or previous_custody is not None:
                raise CameraCaptureError('camera_rearm_receipt', 'First request has no previous delivery')
        with self._evidence_lock:
            self._rearm_idle_locked()
            proof = CameraPreclaimReadiness(id(self), self._project_device_ids(), self._active_generation,
                self._bound_generation, self._evidence_revision, frozen_boundary, frozen_candidate,
                previous_receipt, previous_custody)
            self._preclaim_proof = proof
            return proof

    def validate_preclaim_readiness(self, proof, *, boundary, candidate_task):
        """Pure pre-claim version fence; no API calls and no own revision change."""
        with self._evidence_lock:
            self._rearm_idle_locked()
            if (proof is not self._preclaim_proof or not isinstance(proof, CameraPreclaimReadiness)
                    or proof.owner_id != id(self) or proof.device_ids != self._project_device_ids()
                    or proof.generation != self._active_generation or proof.bound_generation != self._bound_generation
                    or proof.evidence_revision != self._evidence_revision
                    or proof.boundary != _freeze_evidence(boundary) or proof.candidate_task != _freeze_evidence(candidate_task)):
                raise CameraCaptureError('camera_stale_preclaim', 'The exact preclaim proof is no longer current')
            if self._retirements and proof.previous_receipt is not self._retirement_receipt:
                raise CameraCaptureError('camera_rearm_receipt', 'Prior receipt association changed')
            return proof.summary()

    def bind_request(self, ids, *, readiness, boundary, candidate_task,
                     previous_receipt=None, previous_custody=None):
        """Consume the same preclaim object and publish only READY_OFF intent."""
        keys = ('goal_id', 'attempt_id', 'capture_id')
        current_ids = {key: ids.get(key) for key in keys}
        with self._evidence_lock:
            self.validate_preclaim_readiness(readiness, boundary=boundary, candidate_task=candidate_task)
            if (previous_receipt is not readiness.previous_receipt or previous_custody is not readiness.previous_custody):
                raise CameraCaptureError('camera_rearm_custody', 'Bind must consume the same receipt and custody as preclaim')
            if not all(isinstance(value, str) and value for value in current_ids.values()):
                raise CameraCaptureError('camera_capture_identity', 'Complete binding identities required')
            if ids.get('task_id') != readiness.candidate_task['task_id']:
                raise CameraCaptureError('camera_capture_identity', 'Binding task must match the preclaim candidate')
            if self._request_bindings and (current_ids['attempt_id'] != self._request_bindings[0]['ids']['attempt_id']
                    or any(current_ids[key] == old['ids'][key] for old in self._request_bindings for key in ('goal_id', 'capture_id'))):
                raise CameraCaptureError('camera_capture_identity', 'Same attempt and new goal/capture identities required')
            self._bound_generation = len(self._request_bindings)
            self._bound_ids = current_ids
            self._evidence_revision += 1
            record = dict(state='READY_OFF', generation=self._bound_generation, ids=dict(current_ids),
                evidence_revision=self._evidence_revision, preclaim=readiness.summary(), on=False)
            record['binding_identity'] = {key: copy.deepcopy(value) for key, value in ids.items()
                if key in ('goal_id', 'attempt_id', 'capture_id', 'env_id', 'robot_id', 'agent_id', 'task_id',
                           'claim_id', 'claim_token', 'episode_generation', 'run_instance_id',
                           'scenario_id', 'scenario_file_sha256', 'scenario_schema', 'scenario_profile',
                           'world_goal_sha256', 'request_ordinal')}
            self._request_bindings.append(copy.deepcopy(record))
            self._preclaim_proof = None
            return record

    def retired_captures(self):
        """Immutable data/metadata and exact receipt references survive rearm."""
        with self._evidence_lock:
            return tuple(self._retired_captures)

    def request_reuse_state(self):
        """Pure bounded diagnostics; not current native readiness."""
        with self._evidence_lock:
            return dict(mobile_request_limit=self._mobile_request_limit, active_generation=self._active_generation,
                scenario=None if self._mobile_scenario is None else self._mobile_scenario.identity(),
                robot_id=self._mobile_robot_id,
                bound_generation=self._bound_generation, bindings=copy.deepcopy(self._request_bindings),
                windows=[{**{k: v for k, v in window.items() if k not in ('on', 'off')},
                    'on_rational': [window['on'].numerator, window['on'].denominator],
                    'off_rational': None if window['off'] is None else [window['off'].numerator, window['off'].denominator]}
                    for window in self._request_windows], ingress_count=self._ingress_count,
                old_duplicate_ingress_count=self._old_duplicate_ingress_count,
                retired_generations=[item.generation for item in self._retired_captures])

    def completion_evidence_state(self):
        """Python-only diagnostics, not a fresh readback or an authority token."""
        with self._evidence_lock:
            return {'enabled': self._completion_guard_enabled,
                'evidence_revision': self._evidence_revision,
                'active_callbacks': self._active_callbacks,
                'active_operations': self._active_evidence_operations,
                'guard_active': self._completion_consumer_thread is not None,
                'guard_entries': self._completion_guard_entries,
                'guard_exits': self._completion_guard_exits,
                'guard_rejections': self._completion_guard_rejections}

    def _check_evidence_revision_locked(self, expected_revision, *, own_operations=0):
        if (type(expected_revision) is not int or expected_revision != self._evidence_revision
                or self._active_callbacks or self._active_evidence_operations != own_operations):
            raise CameraCaptureError('camera_completion_evidence_changed',
                'Camera qualification changed or publication is still active',
                expected_revision=expected_revision, **self.completion_evidence_state())

    @contextmanager
    def completion_evidence_guard(self, ids, *, expected_revision, hold_verified):
        """Consume current published qualification in a short synchronous scope.

        Obtain actual OFF/identity/hold and typed custody before this scope, then
        pass the revision returned by eligible_to_retire. Inside, only pure
        business pending/report/finalize is permitted. Lock order is Camera
        evidence -> domain, never domain -> Camera. No physics lock may be held.
        This orders project-visible publications, not sensor exposure or future
        events. It does not itself issue C, a receipt, or retirement.
        """
        if not self._completion_guard_enabled:
            raise CameraCaptureError('camera_completion_guard', 'Completion guard is not enabled')
        with self._evidence_lock:
            try:
                self._require_outside_completion_guard()
                self._check_evidence_revision_locked(expected_revision)
                self._require_request_ids(ids)
                self._check_error()
                if (not self._initialized or not self._integration_mode or self._released
                        or self._request_retired or self._observer is None
                        or hold_verified is not True or self._close_errors
                        or self._snapshot is None or not self._fresh_identity_validated
                        or not self._fsm_acquired_accepted or self._accepting
                        or self._off is None or self._off.get('confirmed') is not True
                        or self._off.get('updates_enabled') is not False):
                    raise CameraCaptureError('camera_completion_not_qualified',
                        'Live accepted custody, confirmed OFF and current hold are required')
                evidence = {**self.completion_evidence_state(),
                    'request': {key: self._request[key] for key in ('goal_id', 'attempt_id', 'capture_id')},
                    'snapshot_object_id': id(self._snapshot), 'rgba_object_id': id(self._snapshot['rgba']),
                    'source_frame': self._snapshot['metadata']['source_frame'],
                    'off_confirmed': True, 'holding': True, 'resource_healthy': True,
                    'fresh_identity_validated': True, 'fsm_acquired_accepted': True}
                if self._mobile_request_limit is not None:
                    evidence['project_request_generation'] = self._active_generation
            except Exception:
                self._completion_guard_rejections += 1
                raise
            self._completion_consumer_thread = threading.get_ident()
            self._completion_guard_entries += 1
            evidence.update(guard_active=True, guard_sequence=self._completion_guard_entries)
            try:
                yield evidence
            finally:
                self._completion_consumer_thread = None
                self._completion_guard_exits += 1

    @contextmanager
    def _retirement_publication_guard(self, eligibility):
        if not self._completion_guard_enabled:
            yield
            return
        with self._evidence_lock:
            # retire_request owns one registered operation; its nested actual
            # reads and receipt validation already returned outside this lock.
            self._check_evidence_revision_locked(eligibility['evidence_revision'], own_operations=1)
            self._check_error()
            if self._close_errors or self._off is None or self._off.get('confirmed') is not True:
                raise CameraCaptureError('camera_retirement', 'OFF qualification changed before retirement')
            yield

    @property
    def camera(self):
        self._require_outside_completion_guard()
        return self._camera

    def _current_device_ids(self):
        return {"camera_id": id(self._camera), "product_id": id(self._product),
            "hydra_texture_id": id(self._product.hydra_texture),
            "observer_id": id(self._observer), "render_product_path": self.product_path,
            "camera_prim_path": self.camera_prim_path,
            "semantics": "process-local Python object identities; not persistent/native handle addresses"}

    def _project_device_ids(self):
        # Python references only: no native/property readback while locked.
        return (id(self._camera), id(self._product), id(self._observer),
                id(getattr(self._camera, '_rgb_annotator', None)),
                id(getattr(self._camera, '_fabric_time_annotator', None)))

    @_evidence_activity()
    def _verify_product_binding(self):
        if self._expected_product_path is not None:
            targets = self._runtime.product_camera_targets(self.product_path)
            if self.product_path != self._expected_product_path or targets != [self.camera_prim_path]:
                raise CameraCaptureError('camera_product_ownership', 'Named product path/camera relationship differs',
                    expected_product=self._expected_product_path, actual_product=self.product_path,
                    expected_camera=self.camera_prim_path, actual_camera_targets=targets)

    @_evidence_activity()
    def render_evidence(self):
        """Small owned-product readback; no render, update, clock advance or RGBA copy."""
        self.device_identity()
        return {'product_path': self.product_path, 'updates_enabled': self.read_updates_enabled(),
            'own_unique_completions': self._unique_product_events, 'camera_updates': self._camera_updates,
            'request_ids': None if self._request is None else self._request_ids(),
            'snapshot_source': None if self._snapshot is None else copy.deepcopy(self._snapshot['metadata']),
            'observer_active': self._observer is not None}

    def _request_ids(self):
        keys = ('goal_id', 'attempt_id', 'capture_id', 'env_id', 'robot_id', 'agent_id', 'task_id',
                'claim_id', 'claim_token', 'episode_generation', 'run_instance_id',
                'scenario_id', 'scenario_file_sha256', 'scenario_schema', 'scenario_profile',
                'world_goal_sha256', 'request_ordinal')
        return {key: copy.deepcopy(self._request[key]) for key in keys if key in self._request}

    @_evidence_activity()
    def device_identity(self):
        """Validate live ownership; after release return the recorded owned identities."""
        if not self._released:
            if self._current_device_ids() != self._device_ids:
                error = CameraCaptureError("camera_device_identity", "Owned device/product/observer was replaced")
                self._record_error("camera_device_identity", error, close_invalid=True)
                raise error
            if self._annotator_ids is not None:
                current = [id(self._camera._rgb_annotator), id(self._camera._fabric_time_annotator)]
                if current != self._annotator_ids:
                    error = CameraCaptureError("camera_device_identity", "Owned annotators were replaced")
                    self._record_error("camera_device_identity", error, close_invalid=True)
                    raise error
        return {**copy.deepcopy(self._device_ids),
            "rgb_annotator_id": None if self._annotator_ids is None else self._annotator_ids[0],
            "reference_time_annotator_id": None if self._annotator_ids is None else self._annotator_ids[1]}

    @_evidence_publication
    def _record_error(self, category, exc, *, close_invalid=False):
        item = {"category": getattr(exc, "category", category), "type": type(exc).__name__, "message": str(exc)}
        if not self._errors:
            self._errors.append(item)
        if close_invalid and not self._close_errors:
            self._close_errors.append(item)
        if close_invalid and self._off is not None:
            self._off["confirmed"] = False

    def _check_error(self):
        if self._errors:
            raise CameraCaptureError("camera_capture_backend", "Camera backend recorded a failure", errors=copy.deepcopy(self._errors))

    @_evidence_activity()
    def _updates_enabled(self):
        return bool(self._product.hydra_texture.updates_enabled)

    def read_updates_enabled(self):
        """Actual switch readback remains available after acquisition failures."""
        return self._updates_enabled()

    @_evidence_activity()
    def _set_updates(self, enabled, phase):
        self._product.hydra_texture.updates_enabled = bool(enabled)
        actual = self._updates_enabled()
        item = {"phase": phase, "requested": bool(enabled), "actual": actual,
                "updates_enabled": actual, "render_product_path": self.product_path,
                "wall_time": time.time(), "product": self.product_path}
        self._switches.append(item)
        if actual != bool(enabled):
            raise CameraCaptureError("camera_render_switch", "Hydra updates_enabled readback differs", **item)
        return item

    @_evidence_activity()
    def _rational_now(self):
        values = self._camera._sdg_interface.get_rational_time_of_simulation(self._runtime.context.get_stage_id(), 0)
        if int(values[1]) <= 0:
            raise CameraCaptureError("camera_event_identity", "Invalid simulation source-time boundary")
        return Fraction(int(values[0]), int(values[1]))

    @_evidence_activity()
    def initialize_off(self, physics_sim_view=None):
        if self._initialized or self._released or self._lifecycle["initialize_calls"]:
            raise CameraCaptureError("camera_initialization", "Camera may initialize only once")
        self.assert_off("before_camera_initialize")
        self._lifecycle["initialize_calls"] += 1
        self._camera.initialize(physics_sim_view=physics_sim_view)
        self._camera.pause()
        if getattr(self, 'scan_contract', None) == 'rgbd_pointcloud_v1':
            self._camera.add_distance_to_image_plane_to_frame()
            if getattr(self,'rgb_output',None)=='owned_drawable_rgbd_v1':
                from _cr12_drawable_scan import DrawableScan
                self._drawable_scan=DrawableScan(self)
        output = getattr(self, 'rgb_output', None)
        if output in ('rgb_device_buffer_v1', 'ldr_color_v1'):
            # Replicator 1.11 chooses hostPtr/buffPtr when attaching, not
            # when reading. Preserve Camera's same-event ReferenceTime read.
            from functools import partial
            from omni.replicator.core import AnnotatorRegistry
            if output == 'ldr_color_v1':
                rgb = AnnotatorRegistry.get_annotator('LdrColor', device='cpu')
            else:
                rgb = AnnotatorRegistry.get_annotator('rgb', device='cuda')
                rgb.get_data = partial(rgb.get_data, device='cpu', do_array_copy=True)
            self._camera._rgb_annotator.detach([self.product_path])
            self._camera._rgb_annotator = rgb
            rgb.attach([self.product_path])
        self._set_updates(False, "initialized_off")
        self._verify_product_binding()
        if self._camera.get_render_product_path() != self.product_path or self._camera._render_product is not None:
            raise CameraCaptureError("camera_product_ownership", "Camera.initialize created/rebound a second product")
        self._initialized = True
        self._annotator_ids = [id(self._camera._rgb_annotator), id(self._camera._fabric_time_annotator)]
        self._initialization_events = self._product_events
        return self.assert_off("ready_off")

    @_evidence_activity()
    def assert_off(self, phase):
        self._check_error()
        self.device_identity()
        enabled = self._updates_enabled()
        if enabled:
            raise CameraCaptureError("camera_render_switch", "Product must remain OFF", phase=phase)
        return {"phase": str(phase), "updates_enabled": False, "render_product_path": self.product_path,
                "product_event_count": self._product_events, "camera_initialized": self._initialized}

    def begin_capture(self, ids, boundary):
        if self._mobile_request_limit is None:
            return self._begin_capture(ids, boundary)
        with self._evidence_lock:
            self._require_outside_completion_guard()
            self._check_error()
            if self._active_callbacks or self._active_evidence_operations or self._begin_in_progress:
                raise CameraCaptureError('camera_rearm_active', 'Active publication forbids a new ON window')
            if ({key: ids.get(key) for key in ('goal_id', 'attempt_id', 'capture_id')} != self._bound_ids
                    or self._bound_generation is None or self._bound_generation in (self._active_generation,self._cancel_generation)):
                raise CameraCaptureError('camera_rearm_binding', 'Current unstarted READY_OFF binding required')
            bound_identity = self._request_bindings[-1]['binding_identity']
            if any(key in ids and ids[key] != value for key, value in bound_identity.items()):
                raise CameraCaptureError('camera_rearm_binding', 'ON identities differ from the claimed binding')
            self._begin_in_progress = True
            self._evidence_revision += 1
        try:
            result = self._begin_capture(ids, boundary)
            with self._evidence_lock:
                self._check_error()
                if self._active_callbacks or self._active_evidence_operations:
                    raise CameraCaptureError('camera_rearm_active', 'ON publication raced a callback')
                self._active_generation = self._bound_generation
                self._request_windows.append(dict(generation=self._active_generation,
                    ids=dict(self._bound_ids), baseline=self._baseline_frame, on=self._on_source_time,
                    off=None, product=self.product_path, stage=self._global_render['stage_id']))
            return result
        finally:
            with self._evidence_lock:
                self._begin_in_progress = False
                self._evidence_revision += 1

    @_evidence_activity()
    def _begin_capture(self, ids, boundary):
        self._check_error()
        if not self._initialized or self._released or len(self._requests) >= self._max_requests:
            raise CameraCaptureError("camera_capture_state", "Request limit, initialization or released state forbids capture")
        if self._off is not None and self._request is None and not (
                self._request_retired and self._retirements and self._retirements[-1].get('cancelled_before_on')):
            raise CameraCaptureError("camera_capture_state", "A closed unstarted backend cannot begin a request")
        if self._request is not None:
            if self._integration_mode and not self._request_retired:
                raise CameraCaptureError("camera_capture_state", "Integration requires receipt-acknowledged retirement")
            if self._off is None or not self._off["confirmed"] or (not self._integration_mode and self._snapshot is None):
                raise CameraCaptureError("camera_capture_state", "Previous data and independent OFF confirmation are required")
        if not all(isinstance(ids.get(key), str) and ids[key] for key in ("goal_id", "attempt_id", "capture_id")):
            raise CameraCaptureError("camera_capture_identity", "All request identities are required")
        if self._requests and (ids["attempt_id"] != self._requests[0]["attempt_id"]
                or any(ids["goal_id"] == old["goal_id"] or ids["capture_id"] == old["capture_id"] for old in self._requests)):
            raise CameraCaptureError("camera_capture_identity", "Sequential requests need new goal/capture IDs in the same attempt")
        self.assert_off("arrived_hold_off")
        if not self._camera.is_paused():
            raise CameraCaptureError("camera_receiver", "Receiver must be paused before beginning a request")
        # Only request-local slots change. Prior snapshots and global identities
        # remain independent; no reset/reinitialize/detach occurs here.
        baseline = max(int(self._camera.get_current_frame(clone=True).get("rendering_frame", 0)),
                       self._highest_source_frame)
        on_source_time = self._rational_now()
        self._snapshot, self._off = None, None
        self._raw_snapshot = None
        self._fresh_identity_validated = self._fsm_acquired_accepted = False
        self._request_retired, self._retirement_receipt = False, None
        self._request = copy.deepcopy(ids)
        if self._mobile_request_limit is not None:
            self._request.update(self._request_bindings[-1]['binding_identity'])
        self._baseline_frame, self._on_source_time = baseline, on_source_time
        self._requests.append({key: ids[key] for key in ("goal_id", "attempt_id", "capture_id")})
        self._lifecycle["begin_calls"] += 1
        self._request.update({"boundary": copy.deepcopy(boundary), "product_event_baseline": self._product_events,
            "unique_product_event_baseline": self._unique_product_events,
            "source_frame_baseline": self._baseline_frame,
            "on_source_time_numerator": self._on_source_time.numerator,
            "on_source_time_denominator": self._on_source_time.denominator})
        self._accepting = True
        try:
            self._lifecycle["request_resume_calls"] += 1
            self._camera.resume()
            if self._camera.is_paused() or self._camera.get_frequency() != -1:
                raise CameraCaptureError("camera_receiver", "Every-frame receiver is not ready")
            self._request["receiver_subscription_id"] = id(self._camera._acquisition_callback)
            evidence = self._set_updates(True, "capture_on")
            if getattr(self, 'scan_contract', None) == 'rgbd_pointcloud_v1':
                # Isaac 4.5: reactivate the same export graphs after the Hydra
                # product resumes. Keep ReferenceTime and the receiver intact.
                annotators = (self._camera._rgb_annotator, self._camera._custom_annotators['distance_to_image_plane'])
                for annotator in annotators:
                    annotator.detach([self.product_path])
                for annotator in annotators:
                    annotator.attach([self.product_path])
            return evidence
        except Exception as exc:
            self._record_error("camera_begin", exc)
            raise

    @_evidence_activity()
    def _after_camera_update(self, evidence, camera):
        self._camera_updates += 1
        if not self._accepting or self._snapshot is not None or self._errors:
            return
        if not self._updates_enabled():
            raise CameraCaptureError("camera_render_switch", "Receiver accepted work outside the ON window")
        reason = None
        if evidence["source_frame"] in self._accepted_frames:
            reason = "previously_accepted_source_frame"
        elif _source_fraction(evidence) < self._on_source_time:
            reason = "source_time_before_on"
        elif (self._max_requests > 1 or self._integration_mode) and _source_fraction(evidence) == self._on_source_time:
            reason = "source_time_not_after_on"
        elif evidence["source_frame"] <= self._baseline_frame:
            reason = "source_frame_not_new"
        if reason is not None:
            self._discarded_old += 1
            self._reject_frame(reason, evidence)
            return
        # Called immediately after Camera's own update, within this exact callback.
        reader=getattr(self,'_drawable_scan',None)
        if reader is not None:
            frame=camera.get_current_frame(clone=False)
            reader.note_event(evidence,frame,getattr(self._ingress_local,'envelope',None))
            if not getattr(self,'readback_observation_only',False):
                return
        self._accept_scan_frame(camera.get_current_frame(clone=True),evidence,camera)

    def _accept_scan_frame(self,frame,evidence,camera,*,drawable=None,envelope=None):
        def retain_copy(rgba):
            rgba.setflags(write=False)
            self._publish_retained_copy({"rgba": rgba, "metadata": {
                **self._request_ids(),
                **evidence, "rendering_frame": frame.get("rendering_frame"), "fresh": False}})
        rgba = validate_frame(frame, evidence, self.resolution, baseline_frame=self._baseline_frame,
                              on_source_time=self._on_source_time, on_copy=retain_copy)
        if rgba is None:
            self._reject_frame("buffer_not_ready_or_initial_zero", evidence)
            return
        rgba.setflags(write=False)
        metadata = self._request_ids()
        metadata.update({**evidence, "camera_prim_path": self.camera_prim_path,
            "rendering_frame": int(frame["rendering_frame"]), "rendering_time": float(frame["rendering_time"]),
            "received_wall_time": time.time(), "received_context": copy.deepcopy(self._context_provider()),
            "pose_time_semantics": "receive-time cached state; not an exact exposure pose",
            "resolution": list(self.resolution), "channels": "RGBA", "dtype": "uint8", "fresh": True,
            "freshness_basis": ("owned product NEW_FRAME after ON; event SWH equals Camera ReferenceTime frame; "
                + ("source time strictly after ON" if self._max_requests > 1 or self._integration_mode else "source time at/after ON")
                + "; post-super clone"),
            "data_received_count": 1})
        snapshot = {"rgba": rgba, "metadata": metadata}
        if getattr(self, 'scan_contract', None) == 'rgbd_pointcloud_v1':
            from pxr import UsdGeom
            from _cr12_rgbd_scan import reconstruct
            packet = reconstruct(camera, frame, rgba, UsdGeom.GetStageMetersPerUnit(camera.prim.GetStage()),
                                 drawable=drawable, mounted=True, measurement_profile=getattr(self,'measurement_profile',None))
            if packet is None:
                self._reject_frame("depth_or_cloud_not_ready", evidence)
                return
            if getattr(self,'frame_mount',None) is not None:
                from _cr12_rgbd_scan import verify_mounted_frame
                metadata['frame_pose_check']=verify_mounted_frame(drawable,metadata,self.frame_mount,self.product_path,
                    on_time=self._request['boundary']['simulation_time'],receive_clock=metadata['received_context']['source_clock'])
            arrays, metadata['scan'] = packet
            snapshot.update(arrays)
            if drawable is not None:
                metadata['scan']['drawable']=dict(result_handle=drawable['handle'],swh_frame=drawable['frame'],
                    renderer_frame=drawable['renderer_frame'],product=drawable['product'],view=drawable['view'].tolist(),
                    projection=drawable['projection'].tolist(),generation=drawable['generation'],depth_source=drawable['depth_source'])
                metadata['freshness_basis']='owned drawable SWH matched product NEW_FRAME, SDK ReferenceTime and original ingress window'
        self._publish_validated_snapshot(snapshot, evidence['source_frame'],envelope=envelope)

    @_evidence_publication
    def _publish_retained_copy(self, snapshot):
        if not self._completion_guard_enabled or self._raw_snapshot is None:
            self._raw_snapshot = snapshot

    @_evidence_publication
    def _publish_validated_snapshot(self, snapshot, source_frame, *, envelope=None):
        if self._mobile_request_limit is not None:
            if envelope is None:envelope = getattr(self._ingress_local, 'envelope', None)
            self.recheck_ingress_envelope(envelope)
            snapshot['metadata'].update(project_request_generation=envelope.lease.generation_at_entry,
                project_ingress_serial=envelope.lease.serial,
                source_window_attribution='project-visible source window; not native exposure request identity')
        if not self._completion_guard_enabled or self._snapshot is None:
            self._snapshot = snapshot
            self._fresh_identity_validated = True
            self._accepted_frames.add(source_frame)

    @_evidence_publication
    def _claim_camera_event(self, evidence):
        """Receiver duplicate check is independent of observer callback order."""
        if self._mobile_request_limit is not None and not self._validate_owned_ingress(evidence):
            return False
        frame, source = evidence["source_frame"], _source_fraction(evidence)
        if frame in self._camera_event_history:
            if self._camera_event_history[frame] != source:
                raise CameraCaptureError("camera_event_identity", "Repeated receiver frame changed its rational time")
            self._reject_frame("duplicate_receiver_notification", evidence)
            return False
        self._camera_event_history[frame] = source
        return True

    def _validate_owned_ingress(self, evidence):
        """Project-visible ingress/source-window isolation, not exposure identity."""
        with self._evidence_lock:
            lease = getattr(self._ingress_local, 'lease', None)
            source, frame = _source_fraction(evidence), evidence['source_frame']
            windows = [window for window in self._request_windows
                if window['product'] == evidence['render_product_path'] and frame > window['baseline']
                and source > window['on'] and (window['off'] is None or source <= window['off'])]
            generation = windows[0]['generation'] if len(windows) == 1 else None
            envelope = IngressEnvelope(lease, evidence['render_product_path'],
                self._global_render['stage_id'], frame, source, generation)
            self._ingress_local.envelope = envelope
            self._last_ingress = envelope
            self._ingress_count += 1
            self._evidence_revision += 1
            if len(windows) == 1 and windows[0].get('business_off') and generation != self._active_generation:
                # An unseen completion can arrive after rearm on the same
                # product. Its rational source time is in the closed window.
                if (lease is None or lease.owner_id != id(self) or lease.device_ids != self._project_device_ids()
                        or lease.product != envelope.product or lease.stage_id != envelope.stage_id):
                    raise CameraCaptureError('camera_event_attribution', 'Foreign late completion')
                for history in (self._event_history, self._camera_event_history):
                    if frame in history and history[frame] != source:
                        raise CameraCaptureError('camera_event_identity', 'Late frame changed its source time')
                self._event_history[frame] = source
                self._old_duplicate_ingress_count += int(frame in self._camera_event_history)
                return False
            # Initialization notifications are retained by the original observer
            # and later excluded by the actual ON baseline, never acquired.
            if not self._request_windows and not self._begin_in_progress and self._active_generation is None:
                return True
            if (generation is not None and generation != self._active_generation
                    and self._event_history.get(frame) == source):
                self._old_duplicate_ingress_count += 1
                return False
            self.recheck_ingress_envelope(envelope)
            return True

    def recheck_ingress_envelope(self, envelope):
        """Revalidate an immutable ingress fact before publishing current data."""
        with self._evidence_lock:
            lease = None if envelope is None else envelope.lease
            if (lease is None or lease.owner_id != id(self) or lease.device_ids != self._project_device_ids()
                    or lease.begin_in_progress or self._begin_in_progress
                    or envelope.product != self.product_path or envelope.stage_id != self._global_render['stage_id']
                    or lease.product != envelope.product or lease.stage_id != envelope.stage_id
                    or envelope.source_window_generation is None
                    or envelope.source_window_generation != lease.generation_at_entry
                    or envelope.source_window_generation != self._active_generation
                    or dict(lease.ids_at_entry) != self._request_ids()):
                raise CameraCaptureError('camera_event_attribution',
                    'Old, ambiguous or transition-time event cannot qualify the current request',
                    ingress_generation=None if lease is None else lease.generation_at_entry,
                    source_window_generation=None if envelope is None else envelope.source_window_generation,
                    active_generation=self._active_generation)
            return True

    @_evidence_publication
    def _reject_frame(self, reason, evidence):
        self._rejections[reason] = self._rejections.get(reason, 0) + 1
        self._last_rejection = {"reason": reason, **evidence}

    @_evidence_activity(callback=True)
    def _observe_event(self, event):
        try:
            self._global_events += 1
            if self._global_render is not None:
                evidence = event_evidence(event, self._camera._sdg_interface.parse_rendered_simulation_event)
                self._observe_global_render(evidence)
                if evidence['render_product_path'] != self.product_path:
                    return
            else:
                evidence = event_evidence(event, self._camera._sdg_interface.parse_rendered_simulation_event, self.product_path)
            if evidence is None:
                return
            if getattr(self,'_warmup_before_first_request',False) and not self._request_windows:
                self._highest_source_frame=max(self._highest_source_frame,evidence['source_frame'])
                return
            if self._mobile_request_limit is not None and not self._validate_owned_ingress(evidence):
                return
            self._product_events += 1
            self._last_event = {**evidence, "received_wall_time": time.time()}
            frame, source = evidence["source_frame"], _source_fraction(evidence)
            if frame in self._event_history:
                if source != self._event_history[frame]:
                    raise CameraCaptureError("camera_event_identity", "Repeated source frame changed its rational time")
                self._duplicate_events += 1
                self._last_classification = {"kind": "duplicate_notification", **self._last_event}
                return
            self._event_history[frame] = source
            self._unique_product_events += 1
            late = frame < self._highest_source_frame or (self._on_source_time is not None and source < self._on_source_time)
            self._late_events += int(late)
            self._highest_source_frame = max(self._highest_source_frame, frame)
            self._last_unique_event = copy.deepcopy(self._last_event)
            self._last_classification = {"kind": "late_source_notification" if late else "new_source_completion", **self._last_event}
            if self._off is not None:
                self._off["in_flight_event_count"] += 1
                self._off["last_in_flight_event"] = copy.deepcopy(self._last_event)
                if self._off["confirmed"] and not self._off.get("business_off"):
                    self._after_confirmed_off_events += 1
                    raise CameraCaptureError("camera_output_after_confirmed_off", "New product completion after confirmed OFF", **evidence)
                if _source_fraction(evidence) > self._off_source_time:
                    raise CameraCaptureError("camera_output_after_off", "Product completed a source frame newer than the OFF boundary", **evidence)
        except Exception as exc:
            self._record_error("camera_completion_observer", exc, close_invalid=True)

    def poll_snapshot(self):
        self._check_error()
        reader=getattr(self,'_drawable_scan',None)
        if reader is not None and not getattr(self,'readback_observation_only',False) and self._accepting and self._snapshot is None:
            ready=reader.take()
            if ready is not None:
                slot,(evidence,sim_time,envelope)=ready
                self.recheck_ingress_envelope(envelope)
                buffers=slot['buffers']
                frame=dict(rgba=buffers['LdrColor'],distance_to_image_plane=buffers['DistanceToImagePlaneSD'],
                    rendering_frame=slot['frame'],rendering_time=sim_time)
                with self._evidence_activity_scope():
                    self._accept_scan_frame(frame,evidence,self._camera,drawable=slot,envelope=envelope)
        # The result owns a copy independent of the Camera. It is never overwritten.
        return self._snapshot

    def peek_retained_snapshot(self):
        """Inspect existing Python copies even after errors; no native/API reads.

        A copied buffer may precede failed source validation. Only the explicit
        fresh flag permits acquisition; FSM acceptance is a separate fact.
        """
        snapshot = self._snapshot if self._snapshot is not None else self._raw_snapshot
        return {"snapshot": None if snapshot is None else {
                    **snapshot, "metadata": copy.deepcopy(snapshot["metadata"])},
                "raw_copy_present": snapshot is not None,
                "fresh_identity_validated": self._fresh_identity_validated,
                "fsm_acquired_accepted": self._fsm_acquired_accepted,
                "errors": copy.deepcopy(self._errors)}

    def _require_request_ids(self, ids):
        if not isinstance(ids, dict) or self._request is None or any(
                ids.get(key) != self._request[key] for key in ("goal_id", "attempt_id", "capture_id")):
            raise CameraCaptureError("camera_capture_identity", "Operation must refer to the retained request")

    @_evidence_publication
    def mark_snapshot_accepted(self, ids):
        """Caller records a successful FSM accept; this does not create data."""
        self._require_request_ids(ids)
        self._check_error()
        if self._snapshot is None or not self._fresh_identity_validated or self._request_retired:
            raise CameraCaptureError("camera_capture_state", "No validated active snapshot exists to accept")
        self._fsm_acquired_accepted = True

    @_evidence_activity(result_revision=True)
    def eligible_to_retire(self, ids, *, hold_verified):
        """Recheck live OFF/device health; never clear slots or advance clocks.

        The caller supplies the latest actual hold check. A fresh product event
        without an independently retained/accepted buffer is not a no-data proof.
        """
        self._require_request_ids(ids)
        if not self._integration_mode or self._released:
            raise CameraCaptureError("camera_retirement", "Retirement requires a live integration backend")
        self._check_error()
        try:
            self.device_identity()
            close = None if self._off is None else self.observe_close(render_opportunity=False)
        except Exception as exc:
            self._record_error("camera_handoff_health", exc, close_invalid=True)
            raise
        fresh_events = sum(frame > self._baseline_frame and source > self._on_source_time
                           for frame, source in self._event_history.items())
        retained = self.peek_retained_snapshot()
        reasons = []
        if hold_verified is not True:
            reasons.append("latest_actual_hold_not_verified")
        if close is None or close.get("confirmed") is not True:
            reasons.append("independent_off_not_confirmed")
        if retained["raw_copy_present"] and not (retained["fresh_identity_validated"] and retained["fsm_acquired_accepted"]):
            reasons.append("retained_data_not_validated_and_accepted")
        if not retained["raw_copy_present"] and fresh_events:
            reasons.append("fresh_product_output_without_retained_data")
        return {"eligible": not reasons, "reasons": reasons,
                "request": {key: self._request[key] for key in ("goal_id", "attempt_id", "capture_id")},
                "has_data": retained["raw_copy_present"], "fresh_product_event_count": fresh_events,
                "hold_verified": hold_verified is True, "resource_healthy": True,
                "off": close, "already_retired": self._request_retired}

    @_evidence_activity()
    def retire_request(self, ids, *, authority_receipt, receipt_validator, hold_verified):
        """Retire local reuse eligibility only after the caller validates a receipt.

        The task adapter owns authority semantics. Its validator must verify the
        exact receipt/request association and return True. This backend neither
        manufactures receipts nor forgets prior data, OFF evidence or errors.
        """
        self._lifecycle["retire_calls"] += 1
        eligibility = self.eligible_to_retire(ids, hold_verified=hold_verified)
        if not eligibility["eligible"]:
            raise CameraCaptureError("camera_retirement", "Request is not eligible to retire", evidence=eligibility)
        if authority_receipt is None or not callable(receipt_validator):
            raise CameraCaptureError("camera_retirement_receipt", "A verified authority receipt is required")
        if receipt_validator(authority_receipt, dict(eligibility["request"])) is not True:
            raise CameraCaptureError("camera_retirement_receipt", "Authority receipt/request association was rejected")
        archive_data = None
        if self._mobile_request_limit is not None and not self._request_retired:
            import numpy as np
            if self._snapshot is None:
                raise CameraCaptureError('camera_rearm_custody', 'Mobile completion must retain its accepted data')
            raw = self._snapshot['rgba'].tobytes(order='C')
            archive_data = (np.frombuffer(raw, dtype=np.uint8).reshape(self._snapshot['rgba'].shape),
                            _freeze_evidence(self._snapshot['metadata']), hashlib.sha256(raw).hexdigest())
        eligibility = self.eligible_to_retire(ids, hold_verified=hold_verified)
        if not eligibility["eligible"]:
            raise CameraCaptureError("camera_retirement", "Handoff conditions changed during receipt validation")
        with self._retirement_publication_guard(eligibility):
            if self._request_retired:
                if authority_receipt is not self._retirement_receipt:
                    raise CameraCaptureError("camera_retirement_receipt", "Retirement cannot change its acknowledged receipt")
                return copy.deepcopy(self._retirements[-1])
            record = {"request": dict(eligibility["request"]), "has_data": eligibility["has_data"],
                      "receipt_type": type(authority_receipt).__name__, "receipt_object_id": id(authority_receipt),
                      "authority_receipt_validated": True, "eligibility": eligibility}
            if not getattr(self,'lightweight',False):
                self._retired_snapshots.append(self._snapshot if self._snapshot is not None else self._raw_snapshot)
            self._retirements.append(copy.deepcopy(record))
            self._retirement_receipt, self._request_retired = authority_receipt, True
            self._lifecycle["retire_effective_count"] += 1
            if archive_data is not None:
                self._retired_captures.append(RetiredCameraCapture(self._active_generation,
                    tuple(eligibility['request'].items()), archive_data[0], archive_data[1], archive_data[2],
                    authority_receipt, _freeze_evidence(record)))
            return copy.deepcopy(record)

    def start_pre_on_close(self, ids, boundary):
        with self._evidence_lock:
            self._require_outside_completion_guard()
            self._check_evidence_revision_locked(self._evidence_revision)
            if (self._bound_generation is None or self._bound_generation in (self._active_generation,self._cancel_generation)
                    or self._begin_in_progress or self._accepting or self._released or self._close_errors
                    or any(ids.get(k)!=v for k,v in self._bound_ids.items())):
                raise CameraCaptureError('camera_cancel_identity','Expected current never-opened binding')
            self._cancel_generation=self._bound_generation
            self._request_retired=False
            self._off=None
        self.assert_off('cancel_before_on')
        if not self._camera.is_paused():
            raise CameraCaptureError('camera_receiver','Pre-ON camera receiver is active')
        return self.request_off(dict(boundary, generation=self._cancel_generation, ids=dict(self._bound_ids)),
            pre_on_cancel=getattr(self._mobile_scenario,'execution_recovery',None)=='arm_deadline_v1')

    def _cancel_drawable_pending(self):
        reader=getattr(self,'_drawable_scan',None)
        if reader is None:
            return False
        with reader.lock:
            return reader.pending is not None and reader.pending['generation']==self._bound_generation

    def _pre_on_close_facts(self):
        reader=getattr(self,'_drawable_scan',None)
        pending=False
        if reader is not None:
            with reader.lock:
                pending=reader.pending is not None
        cap=self._bound_ids['capture_id']
        return dict(generation=self._bound_generation,active_generation=self._active_generation,
            never_opened=(self._bound_generation is not None and self._cancel_generation==self._bound_generation
                and self._active_generation!=self._bound_generation and not self._begin_in_progress
                and not any(w['generation']==self._bound_generation for w in self._request_windows)
                and not any(v['capture_id']==cap for v in self._requests)),
            no_data=not any(v is not None and v['metadata'].get('capture_id')==cap for v in (self._snapshot,self._raw_snapshot)),
            drawable_pending=pending,accepting=self._accepting,
            healthy=bool(self._initialized and not self._released and not self._errors and not self._close_errors))

    def _check_pre_on_cancel(self, ids, hold_verified):
        self._check_error()
        off=self._off or {}
        boundary=off.get('boundary') or {}
        if off.get('off_policy')=='never_on_no_data_v1':
            facts=self._pre_on_close_facts()
            if facts!=off.get('pre_on') or not self._pre_on_ready(facts):
                raise CameraCaptureError('camera_cancel_evidence','Current no-data close qualification differs')
        has_copy=any(s is not None and s['metadata'].get('capture_id')==ids['capture_id']
                     for s in (self._snapshot,self._raw_snapshot))
        if (self._cancel_generation is None or self._bound_generation!=self._cancel_generation
                or self._active_generation==self._bound_generation or self._begin_in_progress
                or self._accepting or not self._initialized or self._released or self._observer is None
                or self._close_errors or not hold_verified or off.get('confirmed') is not True
                or off.get('updates_enabled') is not False or boundary.get('generation')!=self._bound_generation
                or boundary.get('ids')!=self._bound_ids or any(ids.get(k)!=v for k,v in self._bound_ids.items())
                or any(w['generation']==self._bound_generation for w in self._request_windows)
                or has_copy or self._cancel_drawable_pending()):
            raise CameraCaptureError('camera_cancel_evidence','Current no-data close qualification differs')

    @_evidence_activity(result_revision=True)
    def eligible_to_cancel(self, ids, *, hold_verified):
        self.assert_off('cancel_handoff')
        if not self._camera.is_paused():
            raise CameraCaptureError('camera_receiver','Cancel receiver is active')
        off=self.observe_close(render_opportunity=False)
        self._check_pre_on_cancel(ids,hold_verified)
        return dict(request=dict(self._bound_ids),generation=self._bound_generation,off=off,has_data=False)

    @contextmanager
    def cancel_evidence_guard(self,ids,*,expected_revision,hold_verified):
        with self._evidence_lock:
            self._require_outside_completion_guard()
            self._check_evidence_revision_locked(expected_revision)
            self._check_pre_on_cancel(ids,hold_verified)
            self._completion_consumer_thread=threading.get_ident()
            try:
                yield dict(self.completion_evidence_state(),request=dict(self._bound_ids), generation=self._bound_generation,
                           off=copy.deepcopy(self._off), has_data=False,evidence_revision=expected_revision,
                           guard_active=True)
            finally:
                self._completion_consumer_thread=None

    def retire_cancel(self,ids,*,authority_receipt,receipt_validator,hold_verified):
        proof=self.eligible_to_cancel(ids,hold_verified=hold_verified)
        if (authority_receipt.pending.outcome!='cancelled' or authority_receipt.pending.custody is not None
                or not receipt_validator(authority_receipt,proof['request'])):
            raise CameraCaptureError('camera_retirement_receipt','No matching release receipt')
        with self.cancel_evidence_guard(ids,expected_revision=proof['evidence_revision'],hold_verified=hold_verified):
            if self._request_retired:
                if authority_receipt is not self._retirement_receipt:
                    raise CameraCaptureError('camera_retirement_receipt','Release receipt changed')
                return copy.deepcopy(self._retirements[-1])
            record=dict(proof,cancelled_before_on=True,authority_receipt_validated=True)
            self._retirements.append(record)
            self._request_retired=True
            self._retirement_receipt=authority_receipt
            self._evidence_revision+=1
            self._lifecycle['retire_effective_count']+=1
            return copy.deepcopy(record)

    @_evidence_activity()
    def request_off(self, boundary=None, *, business_off=False, pre_on_cancel=False):
        if self._off is not None:
            return copy.deepcopy(self._off)
        if self._released:
            raise CameraCaptureError("camera_close_state", "Cannot request OFF after final resource release")
        if business_off and (self._mobile_request_limit is None or not self._request_windows
                or not self._fresh_identity_validated or not self._fsm_acquired_accepted or self._snapshot is None):
            raise CameraCaptureError("camera_close_state", "Business OFF requires window-bound accepted data")
        self._accepting = False
        self._lifecycle["off_requests"] += 1
        switch = self._set_updates(False, "capture_off")
        self._lifecycle["request_pause_calls"] += 1
        self._camera.pause()
        self._off_source_time = self._rational_now()
        if self._mobile_request_limit is not None:
            with self._evidence_lock:
                if self._request_windows and self._request_windows[-1]['off'] is None:
                    self._request_windows[-1]['off'] = self._off_source_time
                    self._request_windows[-1]['business_off'] = business_off
                    self._evidence_revision += 1
        self._off = {"requested": True, "confirmed": False, "updates_enabled": switch["actual"],
            "boundary": copy.deepcopy(boundary), "requested_wall_time": switch["wall_time"],
            "off_source_time_numerator": self._off_source_time.numerator,
            "off_source_time_denominator": self._off_source_time.denominator,
            "opportunity_count": 0, "quiet_opportunities": 0,
            "product_event_count": self._product_events, "in_flight_event_count": 0,
            "last_in_flight_event": None, "independent_observer_active": self._observer is not None}
        self._close_event_baseline = self._unique_product_events
        if business_off:
            self._off.update(business_off=True, off_policy='accepted_window_v1',
                             receiver_stopped=not self._accepting, diagnostic_quiet_confirmed=False)
        if pre_on_cancel:
            self._off.update(off_policy='never_on_no_data_v1',diagnostic_quiet_confirmed=False)
        if self._global_render is not None:
            self._check_global_stage()
            highest = self._global_render['highest']
            baseline = {'stage_id': self._global_render['stage_id'],
                'source_frame': 0 if highest is None else highest['source_frame'],
                'source_time_numerator': self._off_source_time.numerator,
                'source_time_denominator': self._off_source_time.denominator,
                'global_notification_index': self._global_events}
            self._global_render['off_baseline'] = baseline
            self._global_render['drained_highest_frame'] = baseline['source_frame']
            self._global_render['drained_highest_count'] = self._global_render['new_highest_count']
            self._off['global_render_baseline'] = copy.deepcopy(baseline)
        return copy.deepcopy(self._off)

    @_evidence_activity()
    def _check_global_stage(self):
        if self._runtime.context.get_stage_id() != self._global_render['stage_id']:
            exc = CameraCaptureError('camera_stage_identity', 'Render event/query belongs to a different current Stage')
            self._record_error('camera_stage_identity', exc, close_invalid=True)
            raise exc

    @_evidence_activity()
    def _observe_global_render(self, evidence):
        """Record only a highest token, in the existing independent observer."""
        self._check_global_stage()
        state = self._global_render
        token = {**evidence, 'stage_id': state['stage_id'],
                 'global_notification_index': self._global_events}
        previous = state['highest']
        if previous is not None:
            if token['source_frame'] < previous['source_frame']:
                state['late_notifications'] += 1
                return  # Never queue an old frame for later quiet accounting.
            if token['source_frame'] == previous['source_frame']:
                if _source_fraction(token) != _source_fraction(previous):
                    raise CameraCaptureError('camera_event_identity', 'Highest global frame changed its rational source time')
                state['duplicate_highest_notifications'] += 1
                return
        state['highest'] = token
        state['new_highest_count'] += 1

    def global_render_summary(self):
        """Small Python-only global event state; no event queue or native query."""
        return copy.deepcopy(self._global_render)

    @_evidence_activity()
    def observe_close_at_outer(self, outer):
        """One completed outer update can consume at most one actual token.

        Call only after that update and its owned observer callbacks returned.
        All other tokens from the same update are discarded, never replayed.
        """
        if self._global_render is None:
            raise CameraCaptureError('camera_close_state', 'Explicit global render opportunity mode is required')
        if type(outer) is not int or outer < 0:
            raise CameraCaptureError('camera_close_state', 'Outer identity must be a nonnegative integer')
        state = self._global_render
        if state['last_outer'] is not None and outer < state['last_outer']:
            raise CameraCaptureError('camera_close_state', 'Outer identities cannot move backwards')
        if state['last_outer'] == outer:
            repeat = {**copy.deepcopy(state['last_observation']), 'consumed': False,
                      'token': None, 'duplicate_outer': True}
            return {**copy.deepcopy(self._off), 'render_opportunity': repeat}
        if self._off is None or state['off_baseline'] is None:
            raise CameraCaptureError('camera_close_state', 'OFF must precede a global opportunity observation')
        self._check_global_stage()
        token, baseline = state['highest'], state['off_baseline']
        new_count = state['new_highest_count'] - state['drained_highest_count']
        consumed = bool(token is not None and token['source_frame'] > state['drained_highest_frame']
                        and token['source_frame'] > baseline['source_frame']
                        and _source_fraction(token) >= _source_fraction(baseline))
        observation = {'outer': outer, 'consumed': consumed,
            'token': copy.deepcopy(token) if consumed else None,
            'new_highest_tokens': new_count, 'discarded_candidates': max(0, new_count-int(consumed)),
            'owned_unique_completions': self._unique_product_events,
            'global_notification_index': self._global_events}
        state['last_outer'] = outer
        state['drained_highest_frame'] = 0 if token is None else token['source_frame']
        state['drained_highest_count'] = state['new_highest_count']
        state['consumed_opportunities'] += int(consumed)
        state['discarded_candidates'] += observation['discarded_candidates']
        state['last_observation'] = observation
        self._observing_global_outer = True
        try:
            close = self.observe_close(render_opportunity=consumed)
        finally:
            self._observing_global_outer = False
        return {**close, 'render_opportunity': copy.deepcopy(observation)}

    @staticmethod
    def _pre_on_ready(facts):
        return (facts['never_opened'] and facts['no_data'] and not facts['drawable_pending']
                and not facts['accepting'] and facts['healthy'])

    @_evidence_activity()
    def observe_close(self, render_opportunity=True):
        if self._global_render is not None and render_opportunity and not self._observing_global_outer:
            raise CameraCaptureError('camera_close_state', 'Global mode requires a consumed outer token')
        if self._off is None:
            raise CameraCaptureError("camera_close_state", "OFF must be requested before observing drain")
        enabled = self._updates_enabled()
        self._off["updates_enabled"] = enabled
        if enabled or self._observer is None:
            raise CameraCaptureError("camera_close_state", "OFF readback or independent observer was lost")
        if render_opportunity:
            self._off["opportunity_count"] += 1
            self._off["quiet_opportunities"] = (self._off["quiet_opportunities"] + 1
                if self._unique_product_events == self._close_event_baseline else 0)
            self._close_event_baseline = self._unique_product_events
        self._off["product_event_count"] = self._product_events
        self._off["global_event_count"] = self._global_events
        diagnostic = self._off["opportunity_count"] >= 30 and self._off["quiet_opportunities"] >= 6
        if self._off.get('off_policy')=='never_on_no_data_v1':
            paused=bool(self._camera.is_paused())
            with self._evidence_lock:
                facts=self._pre_on_close_facts()
                self._off.update(pre_on=facts,receiver_stopped=paused and not self._accepting,
                    diagnostic_quiet_confirmed=diagnostic and not self._close_errors)
                self._off["confirmed"]=bool((self._observing_global_outer or self._off["confirmed"])
                    and paused and self._pre_on_ready(facts))
        elif self._off.get("business_off"):
            self._off["diagnostic_quiet_confirmed"] = diagnostic and not self._close_errors
            self._off["confirmed"] = not self._accepting and not self._errors and not self._close_errors
        else:
            self._off["confirmed"] = diagnostic and not self._close_errors
        if self._off["confirmed"]:
            self._off.setdefault("confirmed_wall_time", time.time())
            if self._request is not None and not any(row["request"]["capture_id"] == self._request["capture_id"] for row in self._request_history):
                self._lifecycle["off_confirmed_count"] += 1
                self._request_history.append({"request": copy.deepcopy(self._request),
                    "acquired": self._snapshot is not None,
                    "snapshot_metadata": None if self._snapshot is None else copy.deepcopy(self._snapshot["metadata"]),
                    "off": copy.deepcopy(self._off), "device_identity": self.device_identity()})
        return copy.deepcopy(self._off)

    def summary(self):
        self._require_outside_completion_guard()
        # Diagnostics must survive an identity failure instead of hiding the
        # already recorded primary exception with another readback exception.
        try:
            identity = self.device_identity()
            identity_valid = True
        except CameraCaptureError:
            identity, identity_valid = copy.deepcopy(self._device_ids), False
        return {"camera_prim_path": self.camera_prim_path, "render_product_path": self.product_path,
            "resource_names": dict(self._resource_names), "expected_product_path": self._expected_product_path,
            "resolution": list(self.resolution), "initialized": self._initialized,
            "acquired": self._snapshot is not None, "request": copy.deepcopy(self._request),
            "switches": copy.deepcopy(self._switches), "errors": copy.deepcopy(self._errors),
            "close_evidence_errors": copy.deepcopy(self._close_errors),
            "initialization_product_events": self._initialization_events,
            "product_event_count": self._product_events, "global_event_count": self._global_events,
            "camera_update_count": self._camera_updates, "discarded_old_frames": self._discarded_old,
            "max_requests": self._max_requests, "request_count": len(self._requests), "released": self._released,
            "integration_mode": self._integration_mode, "request_retired": self._request_retired,
            "retirements": copy.deepcopy(self._retirements),
            "retained_snapshot_state": {key: value for key, value in self.peek_retained_snapshot().items()
                                        if key not in ("snapshot", "errors")},
            "request_history": copy.deepcopy(self._request_history), "lifecycle": dict(self._lifecycle),
            "device_identity": identity, "device_identity_valid": identity_valid,
            "annotator_object_ids": copy.deepcopy(self._annotator_ids),
            "unique_product_event_count": self._unique_product_events,
            "event_classification": {"notification_count": self._product_events,
                "unique_completions": self._unique_product_events, "duplicate_notifications": self._duplicate_events,
                "late_source_notifications": self._late_events, "new_completions_after_confirmed_off": self._after_confirmed_off_events,
                "highest_source_frame": self._highest_source_frame, "last": copy.deepcopy(self._last_classification)},
            "frame_rejections": dict(self._rejections), "last_frame_rejection": copy.deepcopy(self._last_rejection),
            "last_product_event": copy.deepcopy(self._last_event), "off": copy.deepcopy(self._off),
            "release": copy.deepcopy(self._release_result),
            "global_render": self.global_render_summary(),
            "completion_evidence": self.completion_evidence_state(),
            "request_reuse": self.request_reuse_state()}

    @_evidence_activity()
    def release(self):
        """Release only owned subscriptions/annotators/product; never step/stop."""
        self._lifecycle["release_calls"] += 1
        if self._released:
            return copy.deepcopy(self._release_result)
        errors = []
        def attempt(label, callback):
            try:
                callback()
            except Exception as exc:
                errors.append({"action": label, "type": type(exc).__name__, "message": str(exc)})
        self._accepting = False
        if self._product is not None:
            attempt("product_off", lambda: self._set_updates(False, "release_off"))
        if self._camera is not None:
            attempt("camera_pause", self._camera.pause)
            self._camera._stage_open_callback = None
            self._camera._timer_reset_callback = None
            for name in ("_rgb_annotator", "_fabric_time_annotator"):
                annotator = getattr(self._camera, name, None)
                if annotator is not None:
                    attempt("detach_" + name, lambda a=annotator: a.detach([self.product_path]))
            if getattr(self,'scan_contract',None)=='rgbd_pointcloud_v1':
                attempt('detach_axial_depth',lambda: self._camera.remove_distance_to_image_plane_from_frame())
        self._observer = None
        if getattr(self,'_drawable_scan',None) is not None:
            self._drawable_scan.subscription=None
            self._drawable_scan=None
        if self._product is not None:
            attempt("destroy_owned_product", self._product.destroy)
        self._released = True
        self._lifecycle["release_effective_count"] += 1
        self._release_result = {"complete": not errors, "errors": errors,
                                "render_product_path": self.product_path, "camera_prim_preserved": True}
        if errors:
            raise CameraCaptureError("camera_release", "Owned resource release encountered errors", errors=errors)
        return copy.deepcopy(self._release_result)


def verify_camera_isolation(captures):
    """Require disjoint device resources; source frame/time need not be disjoint."""
    captures = tuple(captures)
    if len(captures) not in (2,3) or len({id(c) for c in captures})!=len(captures):
        raise CameraCaptureError('camera_device_identity', 'Exactly two independent captures are required')
    identities = [item.device_identity() for item in captures]
    keys = ('camera_id', 'product_id', 'hydra_texture_id', 'observer_id', 'rgb_annotator_id',
            'reference_time_annotator_id', 'render_product_path', 'camera_prim_path')
    for key in keys:
        if any(item[key] is None for item in identities) or len({item[key] for item in identities})!=len(captures):
            raise CameraCaptureError('camera_device_identity', 'Camera resources alias or are uninitialized', field=key)
    for owner in captures:
        owner._verify_product_binding()
    paths = [item.product_path for item in captures]
    if any(a.startswith(b) or b.startswith(a) for i,a in enumerate(paths) for b in paths[i+1:]):
        raise CameraCaptureError('camera_device_identity', 'Owned product namespace prefixes overlap')
    if len({id(c.camera._current_frame) for c in captures})!=len(captures):
        raise CameraCaptureError('camera_device_identity', 'Camera frame dictionaries alias')
    return {'pass': True, 'identities': identities, 'distinct_fields': list(keys),
            'frame_dictionaries_distinct': True, 'source_frame_uniqueness_scope': 'per product'}


def save_rgba_png(path, rgba):
    """Save the owned raw RGBA snapshot without image edits or overwriting files."""
    import numpy as np
    data = np.asarray(rgba)
    if data.ndim != 3 or data.shape[2] != 4 or data.dtype != np.uint8 or min(data.shape[:2]) <= 0:
        raise ValueError("Expected nonempty HxWx4 uint8 RGBA")
    height, width, _ = data.shape
    def chunk(tag, payload):
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xffffffff)
    rows = b"".join(b"\0" + row.tobytes() for row in data)
    output = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
              + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    path = Path(path)
    with path.open("xb") as handle:
        handle.write(output)
    return {"path": str(path.resolve()), "bytes": len(output), "sha256": hashlib.sha256(output).hexdigest(),
            "width": width, "height": height, "channels": 4, "channel_name": "RGBA", "saved_wall_time": time.time()}
