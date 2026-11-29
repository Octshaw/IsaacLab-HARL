"""One-view, two-target capability for the explicitly selected arm phase.

Old mutation bans and the read-only proxy remain intact. The only write route
below is an adapter-owned, one-command capability; shared recording mechanics
are called after capability validation, never via a parent _call bypass.
"""
from __future__ import annotations

import copy
import numpy as np

from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter
from _cr12_mounted_numpy_adapter import guarded_native_call
from _cr12_mobile_native import _paths
from _cr12_arm_positioning_session import (ArmPositioningSession, ArmPositioningError,
    PROFILE, HOLD_PROFILE, HOLD_MAX_COMMANDS, LIFECYCLE_PROFILE, LIFECYCLE_MAX_COMMANDS,
    TWO_TASK_PROFILE, TWO_TASK_MAX_COMMANDS, SCHEMA, require, plain, digest, controller_state,
    SHARED_MULTI_ROBOT_PROFILE, SHARED_MULTI_ROBOT_PROFILES, MULTI_ROBOT_PROFILES)
from _cr12_acceleration_diagnostic_contract import MULTI_ROBOT_PROFILE


class ArmPositioningNumpyAdapter(TaskStationPlanarNumpyAdapter):
    def __init__(self, *args, sample_limit=None, compact_evidence=True, profile=PROFILE,
                 candidate_profile=None, execution_scenario=None, **kwargs):
        if candidate_profile is not None:
            if profile != PROFILE and profile != candidate_profile:
                raise ValueError('Arm candidate profile arguments disagree')
            profile = candidate_profile
        self.execution_scenario=execution_scenario
        if execution_scenario is not None:
            from _cr12_shared_task_scenario import require_scenario
            require_scenario(execution_scenario,profile=profile)
        if profile in SHARED_MULTI_ROBOT_PROFILES:
            from _cr12_shared_task_scenario import execution_contract_for_profile
            expected_limit=(execution_contract_for_profile(profile) if execution_scenario is None
                else execution_scenario.execution_contract())['source_limit']
        else:expected_limit = 5680 if profile==MULTI_ROBOT_PROFILE else 5548 if profile == TWO_TASK_PROFILE else 2836 if profile == LIFECYCLE_PROFILE else 2828 if profile == HOLD_PROFILE else 1987
        sample_limit = expected_limit if sample_limit is None else sample_limit
        if sample_limit != expected_limit or compact_evidence is not True or profile not in (PROFILE,HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES):
            raise ValueError('Arm positioning requires its explicit profile and compact source limit')
        if profile in MULTI_ROBOT_PROFILES:kwargs['candidate_profile']=profile
        super().__init__(*args, sample_limit=1027, compact_evidence=True, **kwargs)
        self.sample_limit = sample_limit
        self.arm_profile = profile
        self.arm_session = None
        self.__arm_setters = None
        self.__arm_view = None
        self.__arm_scope = None
        self.__arm_prepared = None
        self.arm_transactions = 0
        self.arm_last_transaction = None
        self.arm_counts = {kind:dict(attempted=0, returned=0, exception=0)
            for kind in ('position','velocity')}
        self.arm_readback_counts = {kind:dict(attempted=0, returned=0, exception=0)
            for kind in ('position','velocity')}

    def _call(self, scope, api, operation, *, array=False):
        # Both original source acquisition and post-write readback enter here.
        # The counter belongs to the existing raw-call wrapper; a refused next
        # invocation must neither consume its allowance nor call the device.
        if (self.candidate_profile in SHARED_MULTI_ROBOT_PROFILES and scope == 'articulation'
                and api in ('get_dof_position_targets','get_dof_velocity_targets')):
            m=2 if self.execution_scenario is None else self.execution_scenario.robot_count
            if type(self.robot_id) is not int or self.robot_id not in range(m):
                self._reject('Shared target getter budget requires the original robot identity')
            from _cr12_shared_task_scenario import execution_contract_for_profile
            budget=(execution_contract_for_profile(self.candidate_profile) if self.execution_scenario is None
                else self.execution_scenario.execution_contract())
            limit = budget['target_getter_limits'][self.robot_id]
            if self.calls.get(scope+'.'+api,0) >= limit:
                self._reject('Shared per-kind target getter budget exhausted')
        return super()._call(scope,api,operation,array=array)

    def initialize(self):
        result = super().initialize()
        require(self.robot.root_physx_view._setters == (), 'Original read-only proxy must remain blocked')
        self.__arm_view = self.articulation
        self.__arm_setters = {
            'position':self.articulation.set_dof_position_targets,
            'velocity':self.articulation.set_dof_velocity_targets}
        require(all(callable(v) for v in self.__arm_setters.values()), 'Two native target ports unavailable')
        return result

    def _arm_context(self, expected):
        from _cr12_root_body_twist_reread import validate_context
        actual = self._capture_context()
        validate_context(actual, expected)
        return actual

    def begin_arm(self, sample, *, profile, request, context, source_receipt,
                  baseline_completed, predicted_guard, source_ref, first_arm_boundary=None, scenario=None, standard_servo=False):
        self._validate_sample(sample)
        self.check_passive(sample)
        self._arm_context(context)
        require(self.arm_session is None and profile == self.arm_profile and profile in (PROFILE,HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES),
                'Arm transfer is allowed once for this explicit profile')
        require(self.__arm_setters is not None and self.__arm_view is self.articulation,
                'Arm ports must belong to the original initialized articulation')
        require(callable(predicted_guard), 'Original short predicted geometry guard required')
        factory=ArmPositioningSession
        if profile in MULTI_ROBOT_PROFILES:
            from _cr12_multi_robot_control import MultiRobotArmSession
            factory=MultiRobotArmSession
        session = factory(sample, profile=profile, model=self.model, request=request,
            old_controller=self.controller, context=context, source_receipt=source_receipt,
            baseline_completed=baseline_completed, source_ref=source_ref, record=self._emit,
            first_arm_boundary=first_arm_boundary,scenario=scenario,standard_servo=standard_servo)
        self.arm_session = session
        try:
            # Compute and validate the first proposal before publishing a usable
            # transferred capability. No target is written by begin_arm.
            if not standard_servo:
                command = session.prepare(sample, context=context, source_ref=source_ref)
                predicted_guard(sample, command['proposal'].q)
            self._arm_context(context)
            self._emit(dict(event='arm_positioning_transfer', evidence=copy.deepcopy(session.transfer)))
            return copy.deepcopy(session.transfer)
        except Exception as exc:
            session.stop(exc)
            raise

    def check_arm(self, sample, *, context):
        self._validate_sample(sample)
        require(self.arm_session is not None, 'Arm session has not been transferred')
        self._arm_context(context)
        require(self.arm_writes_valid(), 'A forbidden runtime write occurred')
        return self.arm_session.check_sample(sample, context)

    def _authorized_arm_target(self, kind, values, indices, sample, context):
        scope = self.__arm_scope
        require(scope is not None and kind in ('position','velocity'), 'No explicit arm write capability')
        require(self.arm_session is scope['session'] and self.__arm_view is self.articulation,
                'Arm capability/view owner changed')
        require(scope['next_kind'] == kind, 'Two target ports must be used once in position/velocity order')
        self.arm_session.validate_command(scope['command'], sample, context)
        self._arm_context(context)
        require(self.robot.root_physx_view._setters == (), 'Read-only proxy unexpectedly gained setters')
        require(isinstance(values,np.ndarray) and values.dtype == np.float32 and values.shape == (1,6)
            and values.flags.c_contiguous and np.isfinite(values).all()
            and isinstance(indices,np.ndarray) and indices.dtype == np.uint32 and indices.shape == (1,)
            and indices.flags.c_contiguous and indices.tolist() == [0], 'Arm native argument dtype/shape/index differs')
        require(np.array_equal(values, scope[kind]), 'Arm argument differs from admitted proposal')
        scope['next_kind'] = 'velocity' if kind == 'position' else 'DONE'
        api = 'set_dof_'+kind+'_targets'
        def operation():
            self.arm_counts[kind]['attempted'] += 1
            try:
                value = self.__arm_setters[kind](values, indices)
            except Exception:
                self.arm_counts[kind]['exception'] += 1
                raise
            self.arm_counts[kind]['returned'] += 1
            return value
        return guarded_native_call(self, 'articulation', api, operation, array=False)

    def submit_arm(self, sample, *, context, source_ref, predicted_guard):
        self.check_arm(sample,context=context)
        require(self.__arm_scope is None and callable(predicted_guard),'Arm transaction is reentrant or lacks geometry guard')
        command=self.arm_session.prepare(sample,context=context,source_ref=source_ref)
        return self._submit_arm_command(command,sample,context=context,source_ref=source_ref,predicted_guard=predicted_guard)

    def prepare_arm(self,sample,*,context,source_ref,predicted_guard):
        """Prepare one immutable proposal before common team geometry/writes."""
        self.check_arm(sample,context=context)
        require(self.__arm_scope is None and callable(predicted_guard),'Arm preparation requires original prediction guard')
        command=self.arm_session.prepare(sample,context=context,source_ref=source_ref)
        predicted_guard(sample,command['proposal'].q)
        self.arm_session.validate_command(command,sample,context)
        self.__arm_prepared=dict(command=command,source_digest=digest(sample),context=plain(context))
        return command

    def submit_prepared_arm(self,command,sample,*,context,source_ref):
        """Consume the exact prepared proposal; never call prepare again."""
        prepared=self.__arm_prepared
        require(prepared is not None and prepared['command'] is command and prepared['source_digest']==digest(sample)
            and prepared['context']==plain(context),'Prepared arm/source/owner capability differs')
        return self._submit_arm_command(command,sample,context=context,source_ref=source_ref,predicted_guard=None)

    def _submit_arm_command(self,command,sample,*,context,source_ref,predicted_guard):
        self.check_arm(sample, context=context)
        session = self.arm_session
        require(self.__arm_scope is None and (callable(predicted_guard) or self.__arm_prepared is not None
            and self.__arm_prepared['command'] is command),'Arm transaction is reentrant or lacks admitted geometry')
        session.validate_command(command,sample,context)
        p, e = command['proposal'], command['evidence']
        before_digest = digest(sample)
        q, dq = np.empty((1,6),np.float32), np.empty((1,6),np.float32)
        ids = list(self.provider.joint_ids)
        require(sorted(ids) == list(range(6)), 'Arm target mapping must cover exactly six named joints')
        q[0,ids], dq[0,ids] = p.q, p.dq
        indices = np.array([0],dtype=np.uint32)
        for value in (q,dq,indices):
            value.setflags(write=False)
        tx = plain(dict(schema=SCHEMA, command_id=e['command_id'], clock=sample['clock'],
            context=context, source_ref=source_ref, source_digest=before_digest,
            controller_before=controller_state(session.controller), generation_before=session.controller.generation,
            model_q=p.q, model_dq=p.dq, position=q, velocity=dq, joint_ids=ids,
            indices=indices, dtype='float32', indices_dtype='uint32', status='PARTIAL',
            setter_attempts=[], setter_returns=[], readbacks={}, committed=False, pending=None))
        if self.arm_profile in (HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES):
            tx['phase_context'] = session.phase_context()
        self.arm_last_transaction = tx
        try:
            if predicted_guard is not None:predicted_guard(sample, p.q)
            session.validate_command(command, sample, context)
            self._arm_context(context)
            self._emit(dict(event='arm_positioning_intent', evidence=copy.deepcopy(tx)))
            self.arm_transactions += 1
            self.__arm_scope = dict(session=session, command=command, position=q, velocity=dq, next_kind='position')
            for kind,value in (('position',q),('velocity',dq)):
                self._emit(dict(event='arm_positioning_target_attempt', command_id=e['command_id'],
                    kind=kind, api='set_dof_'+kind+'_targets', clock=list(sample['clock'])))
                tx['setter_attempts'].append(kind)
                returned = self._authorized_arm_target(kind,value,indices,sample,context)
                tx['setter_returns'].append(kind)
                self._emit(dict(event='arm_positioning_target_return', command_id=e['command_id'],
                    kind=kind, returned_type=type(returned).__module__+'.'+type(returned).__name__,
                    returned=returned if returned is None or type(returned) in (bool,int,float,str) else 'OBJECT',
                    clock=list(self._clock())))
                self._arm_context(context)
            copied = {}
            for kind,expected in (('position',q),('velocity',dq)):
                api = 'get_dof_'+kind+'_targets'
                self.arm_readback_counts[kind]['attempted'] += 1
                self._emit(dict(event='arm_positioning_readback_attempt', command_id=e['command_id'], kind=kind,
                    api=api, clock=list(sample['clock'])))
                try:
                    getattr(self.robot.root_physx_view,api)()
                except Exception:
                    self.arm_readback_counts[kind]['exception'] += 1
                    raise
                self.arm_readback_counts[kind]['returned'] += 1
                packet = copy.deepcopy(self.getter_packets['articulation.'+api])
                tx['readbacks'][kind] = packet
                self._emit(dict(event='arm_positioning_readback', command_id=e['command_id'], kind=kind,
                    api=api, packet=packet, clock=list(self._clock())))
                raw = np.asarray(packet['values'],dtype=np.float32)
                require(packet['descriptor']['shape'] == [1,6] and np.array_equal(raw,expected),
                        'Arm native '+kind+' target readback differs from submitted float32 values')
                copied[kind] = raw.copy()
                self._arm_context(context)
            require(digest(sample) == before_digest, 'Pre-submission source was mutated')
            session.validate_command(command,sample,context)
            self._emit(dict(event='arm_positioning_commit_ready', command_id=e['command_id'],
                clock=list(sample['clock']), generation_before=session.controller.generation,
                position_and_velocity_returned=True, readbacks_match=True))
            pending = session.committed(command,sample,context,copied['position'][0,ids],copied['velocity'][0,ids])
            tx.update(committed=True, generation_after=session.controller.generation,
                controller_after=controller_state(session.controller), pending=pending,
                status='TARGETS_READBACK_MATCHED_AND_COMMITTED')
            self._emit(dict(event='arm_positioning_commit', evidence=copy.deepcopy(tx)))
            return copy.deepcopy(tx)
        except Exception as exc:
            # Failure is never retried or swallowed. In-memory commit/pending
            # truth precedes the ack, and remains truthful if persistence fails.
            session.stop(exc)
            tx.update(status='COMMIT_DONE_ACK_FAILED' if tx['committed'] else 'STOP_NO_COMMIT',
                generation_after=session.controller.generation, pending=copy.deepcopy(session.pending),
                error=dict(type=type(exc).__name__,message=str(exc),category=getattr(exc,'category','ARM_TRANSACTION')))
            if self.first_failure is None:
                self.first_failure = copy.deepcopy(tx['error'])
            try:
                self._emit(dict(event='arm_positioning_transaction_failure', evidence=copy.deepcopy(tx)))
            except Exception as record_exc:
                tx['failure_record_error'] = dict(type=type(record_exc).__name__,message=str(record_exc))
            raise
        finally:
            self.__arm_scope = None
            self.__arm_prepared = None

    def capture_arm_targets(self, sample):
        """One source-bound target pair; distinct from same-boundary post-write reads."""
        context = self._capture_context()
        self.check_arm(sample, context=context)
        session = self.arm_session
        require(session.last_committed is not None, 'Active target source needs a committed command')
        before = self._guard()
        require(before[0] == len(self.drive_target_samples)+1 and before[0] <= self.sample_limit,
                'Arm target source must advance the original acquisition sequence once')
        meta = self.articulation.shared_metatype
        row = dict(schema=SCHEMA,phase=session.phase,clock=list(before),status='PARTIAL',
            identity=copy.deepcopy(self._current_identity()), context=context,
            mapping=copy.deepcopy(self.frozen_targets['mapping']),
            native_mapping_metadata=dict(native_names=list(meta.dof_names),native_paths=_paths(self.articulation.dof_paths),
                native_types=[int(v) for v in meta.dof_types],provider_joint_ids=list(self.provider.joint_ids)),
            actual_q=sample['q'].tolist(),actual_dq=sample['dq'].tolist(),position=None,velocity=None,comparison=None,
            expected_command=copy.deepcopy(session.last_committed))
        self.drive_target_samples.append(row)
        try:
            for kind,unit in (('position','radian'),('velocity','radian/second')):
                api='get_dof_'+kind+'_targets'
                self.drive_target_attempts[kind] += 1
                self._emit(dict(event='mounted_drive_target_attempt',kind=kind,api=api,clock=list(before),
                    context=context,phase=session.phase,attempt=self.drive_target_attempts[kind],
                    native_view_id=hex(id(self.articulation)),source='original_public_articulation_getter'))
                getattr(self.robot.root_physx_view,api)()
                packet=copy.deepcopy(self.getter_packets['articulation.'+api])
                row[kind]=dict(api=api,unit=unit,packet=packet,valid=False,before_clock=list(before),
                    after_clock=list(self._clock()),context_before=context,context_after=self._capture_context(),
                    native_view_id=hex(id(self.articulation)),source='original_public_native_getter')
                self._emit(dict(event='mounted_drive_target_raw',kind=kind,evidence=copy.deepcopy(row[kind])))
                require(packet['descriptor']['shape']==[1,6], 'Active native target packet shape differs')
                expected=session.last_committed['q_cmd' if kind=='position' else 'dq_cmd']
                actual=np.asarray(packet['values'],dtype=np.float32)[0,self.provider.joint_ids]
                require(np.array_equal(actual,np.asarray(expected,dtype=np.float32)), 'Active target differs from last committed command')
                self._arm_context(context)
                require(self._guard()==before, 'Active native target source crossed a physics boundary')
                row[kind]['valid']=True
                self.drive_target_successes[kind] += 1
                self._emit(dict(event='mounted_drive_target_success',kind=kind,clock=list(before),
                    success=self.drive_target_successes[kind],evidence=copy.deepcopy(row[kind])))
            row['comparison']=dict(status='MATCH_LAST_COMMITTED_COMMAND',command_id=session.last_committed['command_id'],
                generation=session.controller.generation,all_comparisons_established=True)
            row['status']='COMPLETE'
            self._emit(dict(event='mounted_drive_target_sample',evidence=copy.deepcopy(row)))
            return copy.deepcopy(row)
        except Exception as exc:
            row['exception']=dict(type=type(exc).__name__,message=str(exc))
            session.stop(exc)
            self._emit(dict(event='mounted_drive_target_partial',evidence=copy.deepcopy(row)))
            raise

    def observe_arm(self, sample, *, context, source_ref):
        self.check_arm(sample,context=context)
        return self.arm_session.observe(sample,context=context,source_ref=source_ref)

    def arm_writes_valid(self):
        allowed={'carrier.set_kinematic_targets_hook','articulation.set_dof_position_targets',
                 'articulation.set_dof_velocity_targets'}
        bad=[k for k in self.calls if any(v in k for v in ('.set_','.write_','.apply_')) and k not in allowed]
        limit=(0 if self.arm_session is None else self.arm_session.command_limit) if self.arm_profile in SHARED_MULTI_ROBOT_PROFILES else (
            4653 if self.arm_profile==MULTI_ROBOT_PROFILE else TWO_TASK_MAX_COMMANDS if self.arm_profile==TWO_TASK_PROFILE else LIFECYCLE_MAX_COMMANDS if self.arm_profile==LIFECYCLE_PROFILE else HOLD_MAX_COMMANDS if self.arm_profile==HOLD_PROFILE else 960)
        return (not bad and self.hold_submissions==0 and
            all(v['attempted']<=limit
                for v in self.arm_counts.values()) and
            (self.arm_session is not None or all(v['attempted']==0 for v in self.arm_counts.values())))

    def arm_summary(self):
        return plain(dict(enabled=True, profile=self.arm_profile, transactions=self.arm_transactions,
            target_calls=self.arm_counts,post_submit_readbacks=self.arm_readback_counts,
            forbidden_runtime_writes_zero=self.arm_writes_valid(),last_transaction=self.arm_last_transaction,
            session=None if self.arm_session is None else self.arm_session.summary()))

    def summary(self, *, compact=False):
        value=super().summary(compact=compact)
        value['arm_positioning']=self.arm_summary()
        return value
