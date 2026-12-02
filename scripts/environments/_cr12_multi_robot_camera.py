"""Two owned Camera products and request FSMs; no simulation or authority loop.

All device operations are called by the main-thread owner at its legal service
boundary. Completion guards contain only retained evidence and business work.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import copy
import hashlib
from pathlib import Path

from _cr12_camera_capture import OwnedCameraCapture, verify_camera_isolation
from _cr12_single_view_capture import SingleViewRequest


class MultiRobotCameraTeam:
    def __init__(self, owners, *, emit=None, scenario=None):
        self.robot_ids=tuple(range(2 if scenario is None else scenario.robot_count))
        if set(owners) != set(self.robot_ids) or len({id(o) for o in owners.values()})!=len(self.robot_ids):
            raise ValueError('Two distinct robot-owned Camera backends required')
        if any(not isinstance(owner, OwnedCameraCapture) for owner in owners.values()):
            raise TypeError('Actual OwnedCameraCapture instances required')
        self.owners, self.emit = dict(owners), emit
        self.scenario=scenario
        self.team_graphics_limit=4800
        if scenario is not None and any(owner._mobile_scenario is not scenario or owner._mobile_robot_id!=robot
                for robot,owner in owners.items()):
            raise ValueError('Camera owners must bind the same explicit scenario and their own robot')
        self.requests, self.ids, self.proofs = {}, {}, {}
        self.deliveries, self.custodies, self.archives = {}, {}, []
        self.off_outer_attempts = {r:0 for r in self.robot_ids}
        self.off_opportunity_consumptions = {r:0 for r in self.robot_ids}
        self._guard_active = False
        self.isolation = (verify_camera_isolation(tuple(self.owners.values()))
            if all(owner._initialized for owner in self.owners.values()) else None)

    @classmethod
    def prepare(cls, camera_paths, *, context_providers, runtimes=None, emit=None, scenario=None):
        owners = {}
        try:
            for robot in range(2 if scenario is None else scenario.robot_count):
                limit=2 if scenario is None else scenario.request_limit(robot)
                owners[robot] = OwnedCameraCapture.prepare(camera_paths[robot], (640, 480),
                    context_provider=context_providers[robot],
                    runtime=None if runtimes is None else runtimes[robot],
                    max_requests=limit, integration_mode=True, mobile_request_limit=limit,
                    **({} if scenario is None else {'mobile_scenario':scenario,'mobile_robot_id':robot}),
                    track_global_render_opportunities=True, completion_evidence_guard_enabled=True,
                    product_name=f'CR12_R{robot}_Capture', camera_name=f'cr12_r{robot}_camera',
                    observer_name=f'cr12.r{robot}.completion')
            return cls(owners, emit=emit, scenario=scenario)
        except BaseException as error:
            cleanup = {}
            for owner in owners.values():
                try: cleanup[owner.camera_prim_path] = dict(returned=True, result=owner.release())
                except BaseException as close_error:
                    cleanup[owner.camera_prim_path] = dict(returned=False, error=str(close_error))
            error.multi_robot_camera_prepare_cleanup = cleanup
            raise

    def _outside(self):
        if self._guard_active:
            raise RuntimeError('Camera/native/IO service is forbidden inside completion guard')

    def wait_scope_snapshot(self,robot):
        """Copy only current FSM/identity under the existing evidence lock.

        FSM transitions and request replacement belong to the original main
        service. No device read, evidence-consumption or lock survives this call.
        """
        request=self.requests.get(robot)
        if request is None:return None
        owner=self.owners[robot]
        with owner._evidence_lock:
            ids=copy.deepcopy(self.ids[robot])
            owned=getattr(owner,'_request',None)
            bound=getattr(owner,'_bound_ids',None);bound_generation=owner._bound_generation
            active_generation=owner._active_generation
            if bound!=request.ids or bound_generation!=ids.get('request_ordinal'):
                raise ValueError('Camera budget snapshot has a foreign bound request generation')
            current_on=active_generation==bound_generation
            if current_on and (not isinstance(owned,dict) or any(owned.get(key)!=value for key,value in request.ids.items())):
                raise ValueError('Camera budget snapshot has a foreign active ON request')
            if request.state in ('WAITING_DATA','DATA_RECEIVED','CAPTURE_CLOSING') and not current_on:
                raise ValueError('Active Camera FSM has no matching ON generation')
            return dict(state=request.state,request_ids=dict(request.ids),binding=ids,
                capture_boundary=copy.deepcopy(request.capture_boundary),close_boundary=copy.deepcopy(request.close_boundary),
                retired=bool((current_on or owner._cancel_generation==bound_generation) and owner._request_retired),evidence_revision=owner._evidence_revision,
                bound_generation=bound_generation,active_generation=active_generation,
                historical_backend_retired=bool(owner._request_retired),current_on_generation=current_on)

    def _emit(self, event, **payload):
        if self.emit is not None: self.emit(event, **payload)

    def initialize_off(self, physics_sim_view=None, *, now=None, per_camera_seconds=None):
        self._outside()
        results = {}
        for robot in self.robot_ids:
            started = None if now is None else now()
            results[robot] = self.owners[robot].initialize_off(physics_sim_view)
            elapsed = None if started is None else now()-started
            self._emit('m2_camera_initialized_one', robot_id=robot, evidence=results[robot], elapsed_s=elapsed)
            if per_camera_seconds is not None and (elapsed is None or elapsed > per_camera_seconds):
                raise RuntimeError('Per-Camera initialization wall budget exhausted')
        self.isolation = verify_camera_isolation(tuple(self.owners.values()))
        return results

    def preclaim(self, robot, task, *, boundary, hold_verified, candidate_task=None):
        self._outside()
        if self.scenario is None:
            if robot not in (0, 1) or task not in ((0, 1) if robot == 0 else (2, 3)):
                raise ValueError('Task is outside this fixed physical partition')
        else:self.scenario.require_pair(robot,task)
        candidate = dict(task_id=task) if candidate_task is None else dict(candidate_task)
        if candidate.get('task_id') != task: raise ValueError('Preclaim candidate task mismatch')
        if self.scenario is not None:
            goal_sha=hashlib.sha256(self.scenario.world_goal(task).astype('<f8').tobytes(order='C')).hexdigest()
            if candidate.get('goal_sha256',goal_sha)!=goal_sha or candidate.get('scenario',self.scenario.identity())!=self.scenario.identity():
                raise ValueError('Preclaim goal/scenario differs from immutable task input')
            candidate.update(goal_sha256=goal_sha,scenario=self.scenario.identity())
        proof = self.owners[robot].preclaim_readiness(hold_verified=hold_verified,
            boundary=boundary, candidate_task=candidate, previous_receipt=self.deliveries.get(robot),
            previous_custody=self.custodies.get(robot))
        self.proofs[robot] = proof
        self._emit('m2_camera_preclaim', robot_id=robot, proof=proof.summary())
        return proof

    def validate_preclaim(self, robot, proof):
        if self.proofs.get(robot) is not proof: raise RuntimeError('Preclaim object changed')
        return self.owners[robot].validate_preclaim_readiness(proof,
            boundary=proof.boundary, candidate_task=proof.candidate_task)

    def bind(self, robot, binding, proof):
        self._outside()
        if binding.robot_id != robot: raise ValueError('Foreign robot binding')
        self.validate_preclaim(robot, proof)
        keys = ('goal_id', 'attempt_id', 'capture_id', 'env_id', 'robot_id', 'agent_id',
            'task_id', 'claim_id', 'claim_token', 'episode_generation', 'run_instance_id')
        ids = {k: v for k, v in binding.summary().items() if k in keys}
        if self.scenario is not None:
            self.scenario.require_pair(robot,binding.task_id)
            ids.update(scenario_id=self.scenario.scenario_id,scenario_file_sha256=self.scenario.file_sha256,
                scenario_schema=self.scenario.schema_version,scenario_profile=self.scenario.profile,
                world_goal_sha256=proof.candidate_task['goal_sha256'],
                request_ordinal=len(self.owners[robot]._request_bindings))
        result = self.owners[robot].bind_request(ids, readiness=proof, boundary=proof.boundary,
            candidate_task=proof.candidate_task, previous_receipt=proof.previous_receipt,
            previous_custody=proof.previous_custody)
        self.ids[robot] = ids
        self.requests[robot] = SingleViewRequest(ids['goal_id'], ids['attempt_id'],
            self.owners[robot].product_path, ids['capture_id'], delivery_policy='raw-held-with-custody',
            scan_contract=getattr(self.owners[robot], 'scan_contract', None),
            positioning_version=getattr(self.scenario, 'positioning_version', None),
            execution_profile=self.scenario.profile if self.scenario is not None and self.scenario.profile=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1' else None)
        self._emit('m2_camera_bound', robot_id=robot, binding=ids, record=result,
                   **({'scan_contract': self.requests[robot].scan_contract} if self.requests[robot].scan_contract else {}))
        return result

    def start_positioning(self, robot, now, *, session=None):
        """Request local clock starts at arm positioning, not carrier transport."""
        self._outside()
        from _cr12_reselected_control import training_a2
        segment = None
        if training_a2(self.scenario):
            ids = self.ids[robot]
            if (session is None or session.request['scenario'].get('execution_sha256') != self.scenario.execution_sha256
                    or session.robot_id != robot
                    or session.task_id != ids['task_id'] or session.request['attempt_id'] != ids['run_instance_id']
                    or session.request['task']['world_goal_sha256'] != ids['world_goal_sha256']):
                raise ValueError('A2 positioning plan differs from current owned request')
            segment = session.segment
        request = self.requests[robot]
        request.start_motion(self.owners[robot].assert_off('arm_positioning_start'), now, positioning_segment=segment)
        if segment is not None:
            return dict(binding=dict(ids), positioning_version=self.scenario.positioning_version,
                        pose_steps=request.pose_steps, total_steps=request.total_steps, start_step=request.step)

    def observe_tick(self, robot, tick, *, updates_enabled, now):
        self._outside()
        return self.requests[robot].observe_tick(tick, updates_enabled, now)

    def begin_capture(self, robot, now):
        self._outside()
        start = self.requests[robot].capture_starting(now)
        evidence = self.owners[robot].begin_capture(self.ids[robot], start['boundary'])
        self.requests[robot].capture_started(evidence)
        self._emit('m2_camera_on', robot_id=robot, ids=self.ids[robot], evidence=evidence,
            on_boundary=dict(self.owners[robot]._request))
        return evidence

    def accept_snapshot(self, robot, *, now, snapshot=None):
        self._outside()
        owner = self.owners[robot]
        owned = owner.poll_snapshot()
        snapshot = owned if snapshot is None else snapshot
        if snapshot is None: return None
        if snapshot is not owned: raise ValueError('Cross-owner or copied snapshot cannot establish provenance')
        metadata = snapshot['metadata']
        if (metadata.get('render_product_path') != owner.product_path
                or metadata.get('camera_prim_path') != owner.camera_prim_path
                or any(metadata.get(k) != v for k, v in self.ids[robot].items())):
            raise ValueError('Camera product/task/claim/request identity mismatch')
        request = self.requests[robot]
        request.retain_custody(snapshot)
        request.accept_frame(metadata, now)
        owner.mark_snapshot_accepted(self.ids[robot])
        self._emit('m2_camera_data', robot_id=robot, metadata=metadata,
            rgba_sha256=hashlib.sha256(snapshot['rgba'].tobytes(order='C')).hexdigest(),
            rgba_shape=list(snapshot['rgba'].shape), rgba_dtype=str(snapshot['rgba'].dtype))
        return request.peek_custody()

    def request_off(self, robot, now, *, business_off=False):
        self._outside()
        request = self.requests[robot]
        normal = business_off and request.acquired and request.failure is None and request.cancel_requested is None
        result = self.owners[robot].request_off(request.request_close(now), business_off=normal)
        self._emit('m2_camera_off_requested', robot_id=robot, evidence=result,
            unique_product_events=self.owners[robot]._unique_product_events)
        return result

    def cancel_before_on(self,robot,now):
        self._outside()
        request=self.requests[robot]
        if request.state!='MOVING_OFF' or request.capture_boundary is not None or request.acquired:
            raise ValueError('Pre-ON cancellation requires active positioning')
        request.cancel(now)
        result=self.owners[robot].start_pre_on_close(self.ids[robot],request.request_close(now))
        self._emit('m2_camera_cancel_before_on',robot_id=robot,ids=self.ids[robot],evidence=result,
            unique_product_events=self.owners[robot]._unique_product_events)

    def observe_outer(self, outer_index, now):
        """Each monitor consumes its own retained global NEW_FRAME opportunity.

        This method does not render, fabricate tokens, or poll an idle Camera.
        """
        self._outside()
        result = {}
        for robot, request in self.requests.items():
            if request.state in ('CAPTURE_CLOSING', 'CLOSING_AFTER_FAILURE'):
                owner = self.owners[robot]
                new_outer = owner._global_render['last_outer'] != outer_index
                if self.scenario is not None and new_outer:
                    # One monitor's fresh outer performs at most one OFF read
                    # and consumes at most one retained global opportunity.
                    # Fixed initialize/retire/release checks remain separate.
                    if (self.off_outer_attempts[robot] >= 1200*self.scenario.request_limit(robot)
                            or sum(self.off_outer_attempts.values()) >= self.team_graphics_limit):
                        raise RuntimeError('Per-robot/team Camera OFF observation budget exhausted')
                    self.off_outer_attempts[robot] += 1
                evidence = owner.observe_close_at_outer(outer_index)
                if self.scenario is not None:
                    self.off_opportunity_consumptions[robot] += int(
                        evidence['render_opportunity']['consumed'])
                request.observe_close(evidence, now)
                result[robot] = evidence
                self._emit('m2_camera_off_observation', robot_id=robot, ids=self.ids[robot],
                    evidence=evidence, request_state=request.state)
        return result

    def boundary_facts(self, robot, binding):
        """Retained device/FSM facts only; never substitutes for physical hold."""
        owner, request = self.owners[robot], self.requests.get(robot)
        with owner._evidence_lock:
            retained = owner.peek_retained_snapshot()
            healthy = bool(owner._initialized and not owner._released and not retained['errors']
                and not owner._close_errors and (request is None or request.failure is None or (request.failure['category']=='CANCELLED'
                    and owner._cancel_generation is not None and owner._cancel_generation==owner._bound_generation)))
            updates_off = bool(owner._switches and owner._switches[-1]['actual'] is False)
            closed = bool(owner._off is not None and owner._off.get('confirmed') is True
                and owner._off.get('updates_enabled') is False and updates_off)
            if binding is None:
                if request is not None and not owner._request_retired:
                    raise RuntimeError('Unbound Camera has an unretired request')
                off, no_data = (updates_off if request is None else closed), True
            else:
                expected = {key: getattr(binding, key) for key in ('goal_id', 'capture_id', 'attempt_id')}
                if request is None or request.ids != expected or owner._bound_ids != expected:
                    raise RuntimeError('Camera continuation request identity mismatch')
                pre_on = request.capture_boundary is None and request.state in (
                    'READY_OFF', 'MOVING_OFF', 'ARRIVED_HOLD_OFF')
                off = updates_off if pre_on else bool(request.off_confirmed and closed)
                copied = retained.get('snapshot')
                current_copy = copied is not None and all(copied['metadata'].get(k) == v for k, v in expected.items())
                no_data = not (request.acquired or request.peek_custody() is not None or current_copy)
            return dict(off_confirmed=bool(off), no_pending_data=bool(no_data), resource_healthy=healthy,
                request_state=None if request is None else request.state,
                request_acquired=False if request is None else bool(request.acquired),
                retained_request_retired=bool(owner._request_retired), source='retained_camera_request_device_state')

    def prepare_completion(self, robots, physical_boundaries):
        self._outside()
        prepared = {}
        for robot in sorted(robots):
            request, physical = self.requests[robot], physical_boundaries[robot]
            if (request.state != 'SUCCEEDED_OFF' or request.peek_custody() is None
                    or physical.get('joint_pending') is not False
                    or physical.get('holding') is not True or physical.get('continuous_hold') is not True
                    or physical.get('native_valid') is not True):
                raise ValueError('Completion requires current physical hold, final feedback, custody and OFF')
            eligible = self.owners[robot].eligible_to_retire(self.ids[robot], hold_verified=True)
            if eligible['eligible'] is not True: raise ValueError(str(eligible))
            prepared[robot] = dict(ids=dict(self.ids[robot]), revision=eligible['evidence_revision'],
                custody=request.peek_custody(), holding=True, eligibility=eligible)
        return prepared

    @contextmanager
    def completion_guard(self, prepared):
        self._outside()
        with ExitStack() as stack:
            checked = {robot: stack.enter_context((self.owners[robot].cancel_evidence_guard if prepared[robot].get('cancelled')
                    else self.owners[robot].completion_evidence_guard)(
                prepared[robot]['ids'], expected_revision=prepared[robot]['revision'],
                hold_verified=prepared[robot]['holding'])) for robot in sorted(prepared)}
            self._guard_active = True
            try: yield checked
            finally: self._guard_active = False

    def retire(self, robot, receipt, validator, *, hold_verified):
        self._outside()
        retire=self.owners[robot].retire_cancel if receipt.pending.outcome=='cancelled' else self.owners[robot].retire_request
        result = retire(self.ids[robot], authority_receipt=receipt,
            receipt_validator=validator, hold_verified=hold_verified)
        self.deliveries[robot], self.custodies[robot] = receipt, receipt.pending.custody
        if getattr(self,'lightweight',False):
            self.archives.append(dict(robot_id=robot,ids=dict(self.ids[robot]),receipt=receipt.summary()))
        else:
            self.archives.append(dict(robot_id=robot, ids=dict(self.ids[robot]), receipt=receipt,
                custody=receipt.pending.custody, request=self.requests[robot]))
        self._emit('m2_camera_retired', robot_id=robot, receipt=receipt.summary(), result=result)
        return result

    def artifact_path(self, robot):
        ids = self.ids[robot]
        return Path(f"robot_{robot}/task_{ids['task_id']}/claim_{ids['claim_token']}/{ids['capture_id']}/camera_rgba.png")

    def release(self):
        self._outside()
        results = {}
        for robot, owner in self.owners.items():
            try: results[robot] = dict(returned=True, result=owner.release())
            except BaseException as error:
                results[robot] = dict(returned=False, error=dict(type=type(error).__name__, message=str(error)))
        return results
