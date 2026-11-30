"""Charged, new-only carrier mechanism transfer. Root supervisor launches App.

Startup/readiness/closeout helpers are reused. The scene, input generator and
runtime are explicit new candidates; no Poisson scene or old qualification is
inherited. Importing this entry never imports Kit/Isaac/torch/pxr.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
from pathlib import Path
import sys
import threading
import time
import traceback

import _cr12_carrier_transfer_contract as contract
import _cr12_carrier_transfer_scene as scene
import run_cr12_carrier_poisson_reference as shared

ROOT = Path(__file__).resolve().parents[2]


class CarrierConfigurationError(RuntimeError):
    category = 'CONFIGURATION_NOT_ESTABLISHED'


def read_wait_policy_entry(frozen, *, environ=None, values=None):
    """Bind the selected administrative wait policy before constructing an App."""
    from _cr12_failure_closeout_contract import validate_wait_policy
    expected=validate_wait_policy(frozen.get('wait_policy'),frozen.get('normal_watchdog_s'))
    if values is not None:
        supplied={}
        for flag,key in (('--wait-policy','wait_policy'),('--normal-watchdog-s','normal_watchdog_s')):
            if values.count(flag)>1:raise ValueError('Duplicate wait policy argument: '+flag)
            value=None
            if flag in values:
                at=values.index(flag)+1
                if at>=len(values):raise ValueError('Missing wait policy argument: '+flag)
                value=values[at]
                if key=='normal_watchdog_s':value=float(value)
            supplied[key]=value
        if validate_wait_policy(**supplied)!=expected:
            raise ValueError('Entry and frozen wait policy differ')
    environment=os.environ if environ is None else environ
    encoded=environment.get('CR12_WAIT_POLICY_JSON')
    if expected['wait_policy'] is not None:
        if (frozen.get('candidate') not in ('cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
                or frozen.get('closeout_contract')!='failed_closeout_v1'):
            raise ValueError('Explicit wait policy requires the existing speed-margin failed-closeout profile')
        if encoded is None:raise ValueError('Missing supervisor wait policy binding')
    if encoded is not None:
        received=json.loads(encoded)
        if not isinstance(received,dict) or set(received)!=set(expected):
            raise ValueError('Supervisor wait policy fields differ')
        if validate_wait_policy(**received)!=expected:
            raise ValueError('Supervisor and frozen wait policy differ')
    return expected


def read_failed_closeout_entry_budget(frozen, *, environ=None, values=None):
    """Consume original supervisor hard deadlines once; never grant new time."""
    selected=frozen.get('closeout_contract')
    if values is not None:
        supplied=None
        if '--closeout-contract' in values:
            if values.count('--closeout-contract')!=1:raise ValueError('Duplicate closeout contract argument')
            supplied=values[values.index('--closeout-contract')+1]
        if supplied!=selected:raise ValueError('Entry and frozen closeout contract differ')
    if selected is None:return None
    profile=frozen.get('candidate')
    if selected!='failed_closeout_v1' or profile not in ('cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
        raise ValueError('Explicit failed_closeout_v1 requires the existing speed-margin profile')
    environment=os.environ if environ is None else environ
    budget=json.loads(environment['CR12_FAILED_CLOSEOUT_BUDGET_JSON'])
    output=(ROOT/frozen['run_group']['output_relative_path']).resolve()
    if (budget.get('schema')!='cr12_failed_closeout_administrative_budget_v1'
            or budget.get('closeout_contract')!=selected or budget.get('candidate')!=profile
            or budget.get('clock_domain')!='python.time.monotonic.system_wide'
            or budget.get('source')!='owned_supervisor_before_resume'
            or Path(budget['run_group']).resolve()!=output
            or Path(budget['attempt_path']).resolve()!=output/'attempt_01'
            or budget.get('attempt_index')!=frozen['attempt_index'] or frozen['attempt_index']!=1):
        raise ValueError('Original administrative budget identity differs')
    from _cr12_failure_closeout_contract import SOFT_PLAN, validate_administrative_budget
    validate_administrative_budget(budget)
    soft = bool(frozen['limits'].get('soft_resource_wall'))
    if soft != (budget['deadline_kind'] == SOFT_PLAN):
        raise ValueError('Resource deadline mode differs from frozen input')
    for key in ('supervisor_started_s','issued_at_s'):
        if type(budget.get(key)) not in (int,float) or not math.isfinite(budget[key]):
            raise ValueError('Missing finite administrative time: '+key)
    for key,value in (('closing_seconds',60.),('closing_reserve_s',5.),
                      ('owned_reserve_s',10.),('cumulative_reserve_s',10.)):
        if budget.get(key)!=value:raise ValueError('Original administrative limit/reserve differs: '+key)
    now=time.monotonic()
    if not (budget['supervisor_started_s']<=budget['issued_at_s']<=now
            and (soft or now<min(budget['owned_hard_deadline_s'],budget['cumulative_hard_deadline_s']))):
        raise ValueError('Administrative budget is expired or not in the shared monotonic domain')
    return budget


def configure_failed_closeout_from_entry(runtime,frozen,recorder,resources,*,environ=None):
    """Pure entry binding, also used by CPU tests of the actual production port."""
    wait_selection=read_wait_policy_entry(frozen,environ=environ)
    budget=resources.get('failed_closeout_administrative_budget')
    if budget is None:budget=read_failed_closeout_entry_budget(frozen,environ=environ)
    if budget is None:return
    runtime.configure_failed_closeout(copy.deepcopy(budget))
    if wait_selection['wait_policy'] is not None:
        runtime.configure_wait_policy(**wait_selection)
        resources['wait_policy_selection']=copy.deepcopy(wait_selection)
        recorder.result.update(wait_selection)
    resources['failed_closeout_administrative_budget']=copy.deepcopy(budget)
    recorder.result.update(closeout_contract='failed_closeout_v1',
        failed_closeout_administrative_budget=copy.deepcopy(budget),
        administrative_budget_received_at_s=time.monotonic(),
        monotonic_implementation=time.get_clock_info('monotonic').implementation)


def _write_runtime_evidence(row, *, journal, compact, multi_robot, output_dir, recorder):
    """Persist one row and, for an explicit M2 seal, its acknowledged probe."""
    if compact and multi_robot and row.get('event') == 'probe_sealed':
        receipt=journal.write_probe_seal(row)
        row=dict(row,probe=receipt['sealed_probe'])
    else:
        receipt=journal.write(row,return_prefix=True) if multi_robot else journal.write(row)
    if row.get('event') == 'probe_sealed':
        if compact:
            from _cr12_compact_closeout_io import atomic_compact_json
            recorder.mark('probe_write_begin')
            size=atomic_compact_json(output_dir/'probe_result.json',row['probe'])
            recorder.mark('probe_write_return',file_bytes=size)
        else:shared.atomic_json(output_dir/'probe_result.json',row['probe'])
    return receipt


def project_lifecycle_business_transitions(result,candidate_contract):
    """Future explicit profile output; authority remains the original domain."""
    if getattr(candidate_contract,'LIFECYCLE_RECONNECTION',False):
        runtime=result.get('runtime') or {}
        if 'lifecycle_reconnection' not in runtime:
            result['business_transitions']=None
            result['business_transition_status']='UNKNOWN_PARTIAL_RUNTIME_SNAPSHOT'
        else:
            business=runtime['lifecycle_reconnection']['business']
            result['business_transitions']=0 if business is None else business['blocks_completed']


def early_preflight(values, output, recorder, resources, *, candidate_contract=contract, validator=None):
    """Frozen/no-instrumentation admission before importing AppLauncher."""
    from _cr12_carrier_transfer_supervision import validate_frozen
    contract = candidate_contract
    frozen = json.loads((output/'preflight.json').read_text(encoding='utf-8'))
    (validate_frozen if validator is None else validator)(frozen)
    from _cr12_two_task_run_group import validate_run_group
    expected_output = validate_run_group(frozen,candidate_contract=contract)
    case = contract.require_case(values[values.index('--case-id')+1])
    if (output.parent != expected_output or values[values.index('--run-role')+1] != case
            or frozen['case_id'] != case
            or Path(values[values.index('--preflight')+1]).resolve() != output/'preflight.json'):
        raise ValueError('Carrier early attempt identity differs')
    shared.reject_execution_instrumentation(frozen, values)
    wait_selection=read_wait_policy_entry(frozen,values=values)
    if wait_selection['wait_policy'] is not None:
        resources['wait_policy_selection']=copy.deepcopy(wait_selection)
        recorder.result.update(wait_selection)
    budget=read_failed_closeout_entry_budget(frozen,values=values)
    if budget is not None:
        resources['failed_closeout_administrative_budget']=copy.deepcopy(budget)
        recorder.result.update(closeout_contract=frozen['closeout_contract'],
            failed_closeout_administrative_budget=copy.deepcopy(budget))
    recorder.result.update(candidate=contract.CANDIDATE, case_id=case,run_role=case,
        carrier_transfer_milestone=True,profile=frozen['profile'],protocol=frozen['protocol'],
        original_r1_qualification=False,original_d1_qualification=False,source_case_id=case,
        project_native_capture='NOT_APPLICABLE',external_native_injection='UNKNOWN_NOT_AUDITED',
        uninstrumented_environment={k:'UNSET' for k in contract.DIAGNOSTIC_ENV_KEYS},
        current_fresh_initialization_required=True,historical_initialization_is_current_app=False,
        execution_conditions=frozen['execution_conditions'],closeout_policy=frozen['closeout_policy'],
        sequential_contract=contract.observation_contract(),recovery_milestone=True)
    shared.execution_instrumentation_state(recorder, resources)
    recorder.save()
    return frozen


def validate_arguments(args, frozen, *, candidate_contract=contract):
    contract = candidate_contract
    from _cr12_failure_closeout_contract import validate_wait_policy
    if validate_wait_policy(getattr(args,'wait_policy',None),getattr(args,'normal_watchdog_s',None))!=validate_wait_policy(
            frozen.get('wait_policy'),frozen.get('normal_watchdog_s')):
        raise ValueError('Parsed wait policy differs from frozen authorization')
    if getattr(args,'closeout_contract',None)!=frozen.get('closeout_contract'):
        raise ValueError('Parsed closeout contract differs from frozen authorization')
    from _cr12_policy_startup_recovery import validate_entry_tokens
    if (contract.require_case(args.case_id) != args.run_role or args.case_id != frozen['case_id']
            or args.device != 'cpu' or args.headless or not args.enable_cameras
            or args.livestream not in (-1,0) or getattr(args,'xr',False) or getattr(args,'distributed',False)
            or sys.flags.utf8_mode != 1):
        raise ValueError('Carrier requires explicit case, CPU frontend, GUI/D3D12/GPU0')
    if any(os.environ.get(k) not in (None,'','0') for k in ('HEADLESS','LIVESTREAM','XR')):
        raise ValueError('Environment changes GUI startup')
    if os.environ.get('ENABLE_CAMERAS') not in (None,'','1'):
        raise ValueError('Environment changes extension loading')
    args.output_dir = args.output_dir.resolve(strict=True)
    args.preflight = args.preflight.resolve(strict=True)
    from _cr12_two_task_run_group import validate_run_group
    if (args.output_dir.parent != validate_run_group(frozen,candidate_contract=contract) or args.output_dir.name not in
            tuple(f'attempt_{i:02d}' for i in range(1,5)) or args.preflight != args.output_dir/'preflight.json'):
        raise ValueError('Independent supervisor-prepared attempt required')
    private = args.output_dir/'private_config/user.config.json'
    tokens = args.kit_args.split()
    selected = [v for v in tokens if v.startswith('--/app/userConfigPath=')]
    if len(selected) != 1 or Path(selected[0].split('=',1)[1]).resolve(strict=True) != private:
        raise ValueError('Single task-private user config required')
    if [v for v in tokens if v.startswith('--'+shared.VIEWPORT_DEFER_KEY+'=')] != [shared.VIEWPORT_DEFER_TOKEN]:
        raise ValueError('Reviewed deferred viewport token required')
    if not args.mobile_startup_diagnostics:
        raise ValueError('Startup observer required')
    args.private_user_config = str(private)
    validate_entry_tokens(args,frozen)


def make_source_class(async_base, runtime=None):
    """Original AsyncDemoBase subscription/dispatch, new-only scene and targets."""
    from _cr12_carrier_transfer_runtime import carrier_on_tensor_start, carrier_on_physics_step
    class MinimalRigidCarrierDemo(async_base):
        kit_settings = {'/persistent/simulation/minFrameRate':120,
                        '/physics/updateToUsd':True,'/physics/updateVelocitiesToUsd':False}
        def __init__(self):
            # Establish the same extension baseline, then explicitly disable Fabric
            # before the experimental Stage. No Fabric-on physics is executed.
            super().__init__(enable_tensor_api=True,enable_fabric=True)
            self.sim = self._movingRB = None
        def create(self, stage):
            self._stage = stage
            self._carrier_target_index = 0
            self.author_evidence = scene.author_minimal_scene(stage)
        on_tensor_start = carrier_on_tensor_start
        on_physics_step = carrier_on_physics_step
        def on_shutdown(self):
            self._movingRB = self.sim = None
            super().on_shutdown()
    return MinimalRigidCarrierDemo


def make_fabric_observer(case, *, candidate_contract=contract, **kwargs):
    contract = candidate_contract
    from _cr12_fabric_intervention import FabricIntervention
    # Reuse its event capture and exact effective-state enforcement. The legacy
    # constructor's family selector emits nothing; public identity is replaced
    # before registration, without inheriting its qualification or scene checks.
    observer = FabricIntervention(run_role='OFF_NUMPY_TARGET',execution_case='OFF_NUMPY_TARGET',**kwargs)
    observer.role = observer.execution_case = contract.require_case(case)
    observer.evidence['role'] = case
    observer.evidence['profile'] = contract.CANDIDATE
    return observer


def run_candidate(*args, **kwargs):
    for _ in candidate_outer_steps(*args, **kwargs):
        pass


def create_execution_journal(args, frozen, contract):
    """Construct the same execution writer in the child and CPU integration tests."""
    from _cr12_carrier_reference_runtime import DurableJournal
    from _cr12_lightweight_recording import selected
    compact = bool(getattr(contract,'COMPACT_RUNTIME_EVIDENCE',False))
    if selected(frozen,contract) == 'lightweight':
        compact = True
        from _cr12_lightweight_recording import LightweightJournal
        import platform
        journal = LightweightJournal(args.output_dir/'experiment',
            identity=dict(mode='lightweight', episode=str(args.output_dir.resolve()), frozen=frozen,
                          python=platform.python_version(), platform=platform.platform(),
                          trajectory='WORLD AGV and carrier 3x4 row-major metres; actual q rad, dq rad/s; carrier WORLD twist'))
    elif compact:
        from _cr12_compact_evidence import TrackedDurableJournal
        journal = TrackedDurableJournal(args.output_dir/'probe_trace.jsonl',
            identity=dict(attempt=str(args.output_dir.resolve()),attempt_index=frozen['attempt_index'],
                profile=contract.CANDIDATE,case_id=args.case_id))
    else:
        journal = DurableJournal(args.output_dir/'probe_trace.jsonl')
    return compact, journal


def candidate_outer_steps(args, frozen, recorder, app, resources, *, candidate_contract=contract,
                  candidate_scene=scene, runtime_class=None, source_class_factory=make_source_class,
                  preplay_hook=None, main_update_hook=None):
    contract, scene = candidate_contract, candidate_scene
    import carb
    import carb.logging
    import omni.kit.app
    import omni.usd
    import omni.timeline
    import omni.physx
    from omni.physx.bindings._physx import SimulationEvent
    from _cr12_carrier_transfer_runtime import CarrierTransferRuntime, build_carrier_demo
    runtime_class = CarrierTransferRuntime if runtime_class is None else runtime_class
    settings = carb.settings.get_settings()
    extensions = omni.kit.app.get_app().get_extension_manager()
    timeline = resources['timeline'] = omni.timeline.get_timeline_interface()
    if timeline.is_playing(): raise CarrierConfigurationError('Unexpected pre-existing PLAY')
    physx = omni.physx.get_physx_interface()
    compact, journal = create_execution_journal(args, frozen, contract)
    resources['journal'] = journal
    stop = resources['stop_request'] = threading.Event()
    started = time.monotonic()
    limits = contract.limits(args.case_id)
    def write(row):
        return _write_runtime_evidence(row,journal=journal,compact=compact,
            multi_robot=getattr(contract,'MULTI_ROBOT_BASELINE',False),
            output_dir=args.output_dir,recorder=recorder)
    def request_stop(reason):
        with recorder.lock:
            first = not stop.is_set()
            stop.set()
            if first:
                if compact:
                    recorder.note_stop_intent(reason)
                    return
                recorder.result['first_stop_request_monotonic_seconds'] = time.monotonic()
                recorder.result['first_stop_request_unix_seconds'] = time.time()
                recorder.emit('execution_stop_requested',reason=str(reason),
                    monotonic_seconds=recorder.result['first_stop_request_monotonic_seconds'],
                    unix_seconds=recorder.result['first_stop_request_unix_seconds'])
    def native_check():
        shared.execution_instrumentation_state(recorder,resources)
        if stop.is_set(): raise CarrierConfigurationError('Stop latch forbids further candidate operations')
        errors = [r for r in recorder.result['native_errors'] if r.get('physics_relevant') or r.get('graphics_relevant')]
        if errors: raise CarrierConfigurationError('Native error observed: '+errors[0]['message'])
    def identity():
        context = omni.usd.get_context(); stage = context.get_stage()
        return dict(stage=str(stage.GetRootLayer().identifier) if stage is not None else None,
            stage_id=int(context.get_stage_id()),scene=scene.SCENE_PATH,generation=1,playing=bool(timeline.is_playing()))
    def endpoint(phase='initialization_endpoint'):
        shared.execution_instrumentation_state(recorder,resources)
        state = resources['fabric_observer'].snapshot(phase)
        # Geometry admission is before PLAY; do not mistake USD output for a
        # native target sample. These are immutable physics attributes only.
        prim = omni.usd.get_context().get_stage().GetPrimAtPath(scene.SCENE_PATH)
        state['current_scene_attributes'] = {name:prim.GetAttribute(name).Get() for name in (
            'physxScene:enableGPUDynamics','physxScene:broadphaseType','physxScene:solverType',
            'physxScene:timeStepsPerSecond','physxScene:updateType','physxScene:enableExternalForcesEveryIteration')}
        admitted = recorder.result['carrier_configuration']['evidence']['geometry']['objects'][scene.SCENE_PATH]['attributes']
        if any(admitted.get(k) != v for k,v in state['current_scene_attributes'].items()):
            raise CarrierConfigurationError('Physics scene configuration changed after pre-PLAY admission')
        # snapshot() returns a copy. Persist the actual augmented endpoint in
        # the observer result as well as the runtime's durable endpoint packet.
        resources['fabric_observer'].evidence['snapshots'][phase] = copy.deepcopy(state)
        recorder.save()
        return state
    def view_ready(native, sim):
        facts = dict(backend_ordinal=int(sim.device_ordinal),frontend=type(sim._frontend).__name__,
            count=int(native.count),valid=bool(sim.is_valid),max_shapes=int(native.max_shapes),
            prim_paths=list(native.prim_paths),simulation_view_id=hex(id(sim)),rigid_view_id=hex(id(native)))
        recorder.result['native_view'] = facts; recorder.save()
        if (facts['backend_ordinal'] != -1 or facts['frontend'] != 'FrontendNumpy' or facts['count'] != 1
                or not facts['valid'] or facts['prim_paths'] != [scene.BODY_PATH] or facts['max_shapes'] != 1):
            raise CarrierConfigurationError('Independent NumPy shaped carrier native view not established')
        return facts
    runtime = resources['runtime'] = runtime_class(execution_case=args.case_id,run_role=args.run_role,
        journal=write,request_stop=request_stop,identity=dict(stage='fresh_current_stage',scene=scene.SCENE_PATH,generation=1),
        native_error_check=native_check,view_ready=view_ready,identity_check=identity,
        endpoint_state_check=endpoint,expected_phase=getattr(contract,'EXPECTED_PHASE',None))
    configure_failed_closeout_from_entry(runtime,frozen,recorder,resources)
    def logger(source, level, filename, line, message):
        if int(level) < int(carb.logging.LEVEL_ERROR): return
        row = dict(source=str(source),level=int(level),filename=str(filename),line=int(line),message=str(message),
            physics_relevant=any(w in (str(source)+' '+str(message)).lower() for w in ('physx','physics','tensor','cooking')),
            graphics_relevant=str(source).lower().startswith('carb.graphics') or str(source)=='omni.kit.renderer.plugin',
            unix_seconds=time.time(),pid=os.getpid(),native_thread_id=threading.get_native_id(),
            construction_phase=resources.get('construction_phase','UNKNOWN'))
        with recorder.lock: recorder.result['native_errors'].append(row)
        recorder.row(dict(event='native_error',**row)); recorder.save()
        if row['physics_relevant'] or row['graphics_relevant']:
            runtime.abort(str(message),category='NATIVE_PHYSICS_ERROR',where='native_logger')
    resources['logging'] = carb.logging.acquire_logging()
    resources['logger_handle'] = resources['logging'].add_logger(logger)
    def error_event(event):
        packet = shared.error_event_packet(event,resources.get('construction_phase','UNKNOWN'),runtime.clock())
        try: write(packet)
        finally: runtime.abort(packet,category='NATIVE_PHYSICS_ERROR',where='physx_error_event')
    resources['physics_errors'] = physx.get_error_event_stream().create_subscription_to_pop(error_event)
    if not getattr(contract, 'training_horizon', None) and 'representative' not in frozen:
        import omni.ui
        from omni.kit.viewport.utility import get_active_viewport_and_window
        shared.stage_marker(recorder,resources,'viewport_restore_before',settings)
        shared.restore_deferred_viewport(app,timeline,settings,omni.ui.Workspace,get_active_viewport_and_window,
            recorder,native_check,started)
    shared.stage_marker(recorder,resources,'extensions_before',settings)
    for name in ('omni.physx.demos','omni.physx.commands'):
        extensions.set_extension_enabled_immediate(name,True)
        if not extensions.is_extension_enabled(name): raise CarrierConfigurationError('Required extension absent: '+name)
    import omni.physxdemos as demos
    native_check()
    resources['pre'] = physx.subscribe_physics_on_step_events(runtime.on_pre,True,0)
    resources['post'] = physx.subscribe_physics_on_step_events(runtime.on_post,False,0)
    Wrapped = build_carrier_demo(source_class_factory(demos.AsyncDemoBase,runtime),runtime,
        is_stopped_event=lambda event:event.type==int(SimulationEvent.STOPPED))
    omni.usd.get_context().close_stage()
    def fabric_record(row): write(row); recorder.save()
    observer = resources['fabric_observer'] = make_fabric_observer(args.case_id,candidate_contract=contract,manager=extensions,
        settings=settings,timeline=timeline,stage_getter=lambda:omni.usd.get_context().get_stage(),record=fabric_record)
    recorder.result['fabric_intervention'] = observer.evidence
    observer.register_events()
    shared.stage_marker(recorder,resources,'demo_constructor_before',settings)
    demo = resources['demo'] = Wrapped(); demo.on_startup()
    observer.apply_before_stage(); recorder.save(); native_check()
    stage_sequence = 0
    def stage_boundary(phase, stage=None):
        nonlocal stage_sequence
        if frozen.get('observation_selection') != 'layout-b-training':
            return
        try:
            stage_sequence += 1
            recorder.row(dict(event='stage_boundary', phase=phase, sequence=stage_sequence,
                              monotonic_ns=time.monotonic_ns(), pid=os.getpid(),
                              python_thread_id=threading.get_ident(), native_thread_id=threading.get_native_id(),
                              namespace=runtime.run_instance_id,
                              stage_python_id='NOT_AVAILABLE' if stage is None else hex(id(stage))))
        except Exception:
            # A failed trace write must not change the SDK call or its exception path.
            pass

    loading = dict(done=False,error=None,stage=None)
    def opened(ok,error):
        stage_boundary('OPENED_CALLBACK_ENTERED')
        try:
            if not ok or error: raise CarrierConfigurationError('Fresh Stage creation failed: '+str(error))
            current = omni.usd.get_context().get_stage()
            shared.stage_marker(recorder,resources,'source_create_before',settings)
            stage_boundary('DEMO_CREATE_ENTERED', current)
            demo.create(current)
            stage_boundary('DEMO_CREATE_RETURNED', current)
            shared.stage_marker(recorder,resources,'source_create_return',settings)
            observer.snapshot('after_stage')
            loading.update(done=True,stage=current)
        except BaseException as exc: loading.update(done=True,error=exc)
    stage_boundary('STAGE_OPEN_REQUEST')
    demos.Manager.open_new_stage(demo,opened)
    stage_boundary('STAGE_OPEN_REQUEST_RETURNED', loading['stage'])
    applied = dict(done=False)
    def update(event):
        if not loading['done'] or loading['error'] or applied['done']: return
        applied['done'] = True
        try:
            recorder.result['source_kit_settings'] = shared.apply_source_settings(demo,settings)
            stage_boundary('FIRST_SOURCE_UPDATE_ENTERED', loading['stage'])
            demo.update(loading['stage'],event.payload['dt'],None,physx)
            stage_boundary('FIRST_SOURCE_UPDATE_RETURNED', loading['stage'])
            recorder.save()
        except BaseException as exc: loading['error'] = exc
    resources['source_update'] = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(update)
    while not loading['done'] or (not loading['error'] and not applied['done']):
        native_check()
        if recorder.result['stage_outer_updates'] >= limits['stage_updates'] or time.monotonic()-started >= limits['stage_s']:
            raise CarrierConfigurationError('Stage/readiness budget exceeded')
        recorder.result['stage_outer_updates'] += 1; app.update()
    if loading['error']: raise loading['error']
    shared.wait_stopped_readiness(app,timeline,omni.physx.get_physx_cooking_interface(),
        omni.usd.get_context(),recorder,native_check,started)
    observer.snapshot('pre_play')
    config_kwargs = dict(context=demo.context) if hasattr(demo,'context') else {}
    config = scene.configuration_snapshot(loading['stage'],settings,physx,extensions,contract.scene_contract(),**config_kwargs)
    recorder.result['carrier_configuration'] = config
    recorder.result['scene_admission'] = dict(status='PASS' if not config['admission_problems'] else 'NOT_ESTABLISHED',
        checks=dict(scene_exact=config['observed']==frozen['scene_contract'],
                    geometry_valid=config['evidence']['geometry_admission']['status']=='PASS'))
    write(dict(event='carrier_scene_configuration',configuration=config))
    runtime.identity.update({k:v for k,v in identity().items() if k != 'playing'})
    recorder.result['stage_identity'] = copy.deepcopy(runtime.identity)
    write(dict(event='source_stage_identity',identity=runtime.identity)); recorder.save()
    if config['admission_problems'] or not all(recorder.result['scene_admission']['checks'].values()):
        raise CarrierConfigurationError('Current candidate scene not admitted: '+str(config['admission_problems']))
    if preplay_hook is not None:
        native_check()
        if timeline.is_playing(): raise CarrierConfigurationError('Composed evidence requires stopped pre-PLAY Stage')
        recorder.result['preplay_drive_evidence'] = preplay_hook(loading['stage'], demo, runtime)
        recorder.save()
        if timeline.is_playing(): raise CarrierConfigurationError('Read-only evidence changed timeline')
    resources['stopped'] = threading.Event()
    def stopped(event):
        if event.type == int(SimulationEvent.STOPPED):
            resources['stopped_callback_active']=True
            resources['stopped_callback_thread_id']=threading.get_ident()
            try:
                resources['stopped'].set()
                if compact:recorder.mark('STOPPED_observed')
                recorder.result['simulation_stopped_event_observed'] = True
                recorder.result['source_cleanup'] = 'OBSERVED' if (runtime._stopped if compact else runtime.summary()['stopped_event_observed']) else 'NOT_OBSERVED'
                recorder.row(dict(event='simulation_stopped',time=time.monotonic())); recorder.save()
            finally:
                resources['stopped_callback_active']=False
                resources['stopped_callback_python_return_at_s']=time.monotonic()
    resources['stopped_sub'] = physx.get_simulation_event_stream_v2().create_subscription_to_pop(stopped)
    recorder.result['stage_elapsed_s'] = time.monotonic()-started; recorder.save()
    if recorder.result['stage_elapsed_s'] > limits['stage_s']: raise CarrierConfigurationError('Stage wall budget exceeded')
    native_check(); runtime.arm_play(scene_identity=scene.SCENE_PATH,generation=1)
    recorder.emit('reference_play_begin',case_id=args.case_id)
    timeline.play(); resources['played'] = True
    shared.stage_marker(recorder,resources,'first_play',settings)
    started = time.monotonic()
    if getattr(contract,'LIFECYCLE_RECONNECTION',False):
        runtime.original_play_started_at = started
    if getattr(runtime,'failed_closeout_enabled',False):
        if not limits.get('soft_resource_wall'):
            runtime.set_closeout_play_deadline(started+limits['playing_s'])
        if getattr(runtime, 'begin_waypoint_closeout', None):
            limits['playing_s'] = runtime.profile.LIMITS['playing_s']
        recorder.result['failed_closeout_play_hard_deadline_s']=None if limits.get('soft_resource_wall') else started+limits['playing_s']
        recorder.result['failed_closeout_play_started_s']=started
        recorder.save()
    try:
        while not stop.is_set():
            if main_update_hook is not None and not main_update_hook(runtime):
                break
            native_check()
            if recorder.result['playing_outer_updates'] >= limits['playing_updates'] or (not limits.get('soft_resource_wall') and time.monotonic()-started >= limits['playing_s']):
                runtime.abort('PLAY outer-update/time limit',category='BUDGET_OR_CLOSEOUT_FAILURE'); break
            recorder.result['playing_outer_updates'] += 1
            if getattr(contract,'MULTI_ROBOT_BASELINE',False):
                from _cr12_multi_robot_handoff import advance_original_outer_update
                resources['entry_update_active']=True
                try:continued=advance_original_outer_update(app,runtime,recorder.result['playing_outer_updates'],stop=stop)
                finally:resources['entry_update_active']=False
                complete_learning=getattr(runtime,'complete_pending_learning',None)
                if complete_learning is not None:
                    complete_learning(entry_update_active=resources['entry_update_active'])
                if not continued:break
            else:app.update()
            if getattr(contract,'HOLD_CAMERA',False) and not getattr(contract,'MULTI_ROBOT_BASELINE',False):
                runtime.after_outer_update(recorder.result['playing_outer_updates'])
            yield runtime
    finally:
        learning=getattr(runtime,'learning',None)
        if learning is not None:
            if runtime.first_failure is not None and learning.state.get('status') != 'FAILED_PREFIX_PRESERVED':
                learning.fail(RuntimeError(str(runtime.first_failure)))
            else:learning.end_collection();learning.persist()
        if getattr(runtime,'failed_closeout_enabled',False):
            # No device teardown in the PLAY-loop finally. The original main
            # close_reference establishes its actual STOPPED/callback context.
            if runtime.first_failure is not None:
                runtime.current_boundary_handoff.close('STOP_OR_FAILURE')
        elif getattr(contract,'HOLD_CAMERA',False):runtime.close_camera()
    if compact:recorder.mark('main_stop_received',owner_active=runtime._seq_owner is not None)
    recorder.result['playing_elapsed_s'] = time.monotonic()-started
    if not limits.get('soft_resource_wall') and recorder.result['playing_elapsed_s'] > limits['playing_s']:
        runtime.abort('PLAY update returned beyond wall limit',category='BUDGET_OR_CLOSEOUT_FAILURE')
    runtime_result=(runtime.failed_closeout_summary_copy()
        if getattr(runtime,'failed_closeout_enabled',False) and runtime.first_failure is not None else runtime.summary())
    recorder.result.update(runtime=runtime_result,sealed_probe=copy.deepcopy(runtime.sealed_probe))
    project_lifecycle_business_transitions(recorder.result,contract)
    if compact:recorder.result['status']='PROBE_FINISHED_PENDING_CLOSEOUT'
    recorder.save()


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    output = Path(values[values.index('--output-dir')+1]).resolve(strict=True)
    case = values[values.index('--case-id')+1]
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    observer = StartupDiagnostics(output/'startup_diagnostics.jsonl')
    observer('entry_begin',dict(argv=values,executable=sys.executable))
    recorder = shared.Recorder(output,case); resources = {}; app = None; exit_code = 1
    recorder.result['candidate'] = contract.CANDIDATE; recorder.save()
    recorder.emit('process_started',case_id=case)
    try:
        frozen = early_preflight(values,output,recorder,resources)
        observer('app_launcher_import_before')
        from isaaclab.app import AppLauncher
        observer('app_launcher_import_after')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--output-dir',type=Path,required=True)
        parser.add_argument('--preflight',type=Path,required=True)
        parser.add_argument('--case-id',choices=sorted(contract.ACTIVE_CASES),required=True)
        parser.add_argument('--run-role',choices=sorted(contract.ACTIVE_CASES),required=True)
        parser.add_argument('--mobile-startup-diagnostics',action='store_true')
        AppLauncher.add_app_launcher_args(parser)
        args = parser.parse_args(values); validate_arguments(args,frozen)
        from _windows_runtime_startup import prepare_windows_runtime_args
        recorder.result['startup'] = prepare_windows_runtime_args(args,[sys.argv[0],*values])
        if recorder.result['startup']['requested_backend'] != 'D3D12': raise ValueError('D3D12 required')
        recorder.save(); observer('pre_app_validation_complete',dict(args=args))
        recorder.emit('app_constructor_begin'); observer('constructor_begin',dict(args=args))
        launcher = AppLauncher(args,fast_shutdown=True); app = launcher.app
        observer('constructor_return',dict(args=args))
        shared.execution_instrumentation_state(recorder,resources)
        import carb
        import omni.appwindow
        settings = carb.settings.get_settings()
        recorder.result['effective_app_fast_shutdown'] = settings.get('/app/fastShutdown')
        if recorder.result['effective_app_fast_shutdown'] is not True: raise CarrierConfigurationError('Fast shutdown differs')
        effective = dict(experience=launcher._sim_experience_file,kit_log_file=settings.get('/log/file'),
            vulkan=settings.get('/app/vulkan'),headless=launcher._headless,enable_cameras=launcher._enable_cameras,
            livestream=launcher._livestream,xr=launcher._xr,launcher_gpu=launcher.device_id,
            renderer_gpu=settings.get('/renderer/activeGpu'),cuda_device=settings.get('/physics/cudaDevice'),
            user_config=settings.get('/app/userConfigPath'))
        recorder.result['effective_startup'] = effective; recorder.save()
        recorder.emit('app_ready',**effective); observer('app_ready',effective)
        if (effective['vulkan'] is not False or effective['headless'] or not effective['enable_cameras']
                or effective['livestream'] != 0 or effective['xr'] or effective['launcher_gpu'] != 0
                or effective['renderer_gpu'] != 0 or Path(effective['user_config']).resolve() != Path(args.private_user_config)):
            raise CarrierConfigurationError('Actual startup differs')
        from _cr12_policy_startup_recovery import sample_post_app
        recovery = sample_post_app(settings,omni.appwindow.get_default_app_window())
        recorder.result['policy_startup_recovery'] = recovery; recorder.save()
        if not recovery['passed']: raise CarrierConfigurationError('Window startup differs')
        run_candidate(args,frozen,recorder,app,resources)
        recorder.result['status'] = 'PROBE_FINISHED_PENDING_CLOSEOUT'
        recorder.save(); recorder.emit('work_done',case_id=case); exit_code = 0
    except BaseException as exc:
        category = getattr(exc,'category','UNCLASSIFIED_EXCEPTION')
        failure = dict(category=category,type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        recorder.result['failures'].append(failure)
        recorder.result.update(status='FAILED',classification=category)
        recorder.save(); recorder.emit('work_failed',failure=failure); observer('exception',failure)
    finally:
        shared.close_reference(recorder,resources,app,observer)
        recorder.result['entry_exit_code'] = exit_code; recorder.save()
        observer('exit',dict(exit_code=exit_code))
    return exit_code


if __name__ == '__main__': raise SystemExit(main())
