"""Approved private M1N1 task-station motion, fixed parking and read-only handoff."""
import _cr12_task_station_planar_contract as contract
import run_cr12_mounted_transfer as mounted
from run_cr12_mounted_drive_evidence import preplay_evidence


def run_planar(args, frozen, recorder, app, resources, *, candidate_contract=contract):
    from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter
    from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
    if getattr(candidate_contract,'TWO_TASK_CONTINUATION',False):
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        from _cr12_two_task_continuation_runtime import TwoTaskContinuationRuntime
        selected_adapter,selected_runtime=ArmPositioningNumpyAdapter,TwoTaskContinuationRuntime
    elif getattr(candidate_contract,'LIFECYCLE_RECONNECTION',False):
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        from _cr12_lifecycle_reconnection_runtime import LifecycleReconnectionRuntime
        selected_adapter,selected_runtime=ArmPositioningNumpyAdapter,LifecycleReconnectionRuntime
    elif getattr(candidate_contract,'HOLD_CAMERA',False):
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        from _cr12_hold_camera_runtime import HoldCameraRuntime
        selected_adapter,selected_runtime=ArmPositioningNumpyAdapter,HoldCameraRuntime
    elif getattr(candidate_contract,'ARM_POSITIONING',False):
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        from _cr12_arm_positioning_runtime import ArmPositioningRuntime
        selected_adapter,selected_runtime=ArmPositioningNumpyAdapter,ArmPositioningRuntime
    else:selected_adapter,selected_runtime=TaskStationPlanarNumpyAdapter,TaskStationPlanarRuntime

    def runtime_type(**kwargs):
        if getattr(candidate_contract,'HOLD_CAMERA',False):kwargs['output_dir']=args.output_dir
        if (getattr(candidate_contract, 'ROOT_LINK_SLEEP_STATE', False)
                or getattr(candidate_contract, 'SLEEP_OFF_INTERVENTION', False)):
            # Only this authorized App imports native modules. Unavailable optional
            # interfaces remain UNKNOWN at the diagnostic boundary; no probe App.
            query = encoder = None
            try:
                import omni.physx
                from pxr import PhysicsSchemaTools
                interface = omni.physx.get_physx_simulation_interface()
                query = getattr(interface, 'is_sleeping', None)
                encoder = getattr(PhysicsSchemaTools, 'sdfPathToInt', None)
            except Exception as exc:
                recorder.mark('root_link_sleep_state_interface_unavailable',
                    exception_type=type(exc).__name__, exception=str(exc))
            kwargs.update(sleep_state_query=query, sleep_body_path_encoder=encoder)
        return selected_runtime(**kwargs, candidate_contract=candidate_contract,
            evidence_prefix=resources['journal'].snapshot_prefix,
            stop_intent=recorder.note_stop_intent, lifecycle_mark=recorder.mark,
            fixture_attempt_id=args.output_dir.name)

    def preplay(stage, demo, runtime):
        result = preplay_evidence(stage, demo, runtime)
        if getattr(candidate_contract, 'SLEEP_OFF_INTERVENTION', False):
            from _cr12_sleep_off_override import verify_sleep_off, capture_timing
            phase = 'PREPLAY_AFTER_CONFIGURATION'
            verification = verify_sleep_off(stage, demo.context['info'],
                demo.context['sleep_off_override'], phase=phase,
                timing=capture_timing(runtime, demo, phase=phase))
            runtime.emit(dict(event='sleep_off_override_verified', verification=verification))
        if getattr(candidate_contract,'HOLD_CAMERA',False):
            runtime.prepare_camera(stage,demo.context)
        return result

    return mounted.run_mounted(args, frozen, recorder, app, resources,
        candidate_contract=candidate_contract, runtime_type=runtime_type,
        adapter_type=selected_adapter,
        preplay_hook=preplay if getattr(candidate_contract, 'SLEEP_OFF_INTERVENTION', False) else preplay_evidence)


def main(argv=None):
    from _cr12_task_station_planar_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv, candidate_contract=contract, validator=validate_frozen,
        runner=run_planar, recorder_type=CompactRecorder)


if __name__ == '__main__':
    raise SystemExit(main())
