"""Fresh conditional mounted probe over the admitted sequential startup loop."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import traceback

import _cr12_mounted_transfer_contract as contract
import run_cr12_carrier_transfer as minimal
import run_cr12_carrier_poisson_reference as shared


def make_source_class(async_base,runtime):
    import _cr12_mounted_transfer_scene as scene
    class MountedCarrierDemo(async_base):
        kit_settings=minimal.make_source_class(async_base).kit_settings
        def __init__(self):
            super().__init__(enable_tensor_api=True,enable_fabric=True)
            self.sim=self._movingRB=None
        def create(self,stage):
            self._stage=stage
            self.context=scene.author_mounted_scene(stage)
            if getattr(getattr(runtime,'contract',None),'SLEEP_OFF_INTERVENTION',False):
                from _cr12_sleep_off_override import apply_sleep_off,capture_timing,SleepOverrideError
                timing=capture_timing(runtime,self,phase='SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION')
                try:
                    record=apply_sleep_off(stage,self.context['info'],
                        profile=runtime.contract.CANDIDATE,timing=timing)
                except SleepOverrideError as exc:
                    runtime.emit(dict(event='sleep_off_override_failed',override=exc.record))
                    raise
                self.context['sleep_off_override']=record
                runtime.emit(dict(event='sleep_off_override_applied',override=record))
        def on_tensor_start(self,api):
            self.sim=api.create_simulation_view('numpy')
            self._movingRB=self.sim.create_rigid_body_view(contract.BODY_PATH)
        def on_physics_step(self,dt):
            runtime.perform_target()
        def on_shutdown(self):
            if getattr(runtime,'compact_exit',False) and runtime._stopped:
                import omni.kit.app
                from _cr12_compact_closeout_io import private_source_shutdown
                self._compact_shutdown_result=private_source_shutdown(self,runtime,
                    omni.kit.app.get_app().get_extension_manager(),runtime.lifecycle_mark)
                return
            self._movingRB=self.sim=None
            super().on_shutdown()
    return MountedCarrierDemo


def run_mounted(args,frozen,recorder,app,resources,*,candidate_contract=contract,runtime_type=None,adapter_type=None,
                preplay_hook=None):
    import _cr12_mounted_transfer_scene as scene
    from _cr12_mounted_transfer_runtime import MountedTransferRuntime
    from _cr12_mounted_numpy_adapter import MountedNumpyAdapter
    contract=candidate_contract
    runtime_type=runtime_type or MountedTransferRuntime
    adapter_type=adapter_type or MountedNumpyAdapter
    def backend(runtime):
        context=resources['demo'].context
        selected={} if not getattr(contract,'HOLD_CAMERA',False) else dict(candidate_profile=contract.CANDIDATE)
        return adapter_type(runtime.sim_view,runtime.native,info=context['info'],model=context['model'],
            expected_bodies=context['expected']['bodies'],usd_bodies=context['info']['bodies'],
            configuration=context['configuration'],selected_pd=context['selected_pd'],ground_path=context['ground_path'],
            clock=runtime.native_clock,guard=runtime._guard,record=runtime.emit,carrier_path=contract.BODY_PATH,
            setter_hook=runtime.submit,**selected)
    def runtime_class(**kwargs):
        if getattr(contract,'ARM_POSITIONING',False):
            kwargs['predicted_geometry_check']=lambda sample,qcmd:scene.validate_positioning_prediction(
                resources['demo'].context,sample,qcmd,profile=contract.CANDIDATE,
                # begin_arm publishes its ARM_POSITIONING session before the
                # first prediction, while runtime still records ARM_ADMISSION.
                # Geometry belongs to the proposal owner, also during transport.
                execution_phase=(resources['runtime'].backend.arm_session.phase
                    if getattr(contract,'TWO_TASK_CONTINUATION',False) else 'ARM_POSITIONING'))
        return runtime_type(**kwargs,backend_factory=backend,
            geometry_check=lambda sample,**phase_kwargs:scene.validate_current_geometry(
                resources['demo'].context,sample,**phase_kwargs))
    extra={} if preplay_hook is None else dict(preplay_hook=preplay_hook)
    minimal.run_candidate(args,frozen,recorder,app,resources,candidate_contract=contract,candidate_scene=scene,
                          runtime_class=runtime_class,source_class_factory=make_source_class,**extra)


def main(argv=None,*,candidate_contract=contract,validator=None,runner=run_mounted,recorder_type=shared.Recorder):
    contract=candidate_contract
    values=list(sys.argv[1:] if argv is None else argv)
    output=Path(values[values.index('--output-dir')+1]).resolve(strict=True)
    case=values[values.index('--case-id')+1]
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    observer=StartupDiagnostics(output/'startup_diagnostics.jsonl')
    observer('entry_begin',dict(argv=values,executable=sys.executable))
    recorder=recorder_type(output,case);resources={};app=None;exit_code=1
    recorder.result.update(candidate=contract.CANDIDATE,no_cr12=False,no_mount=False)
    recorder.save();recorder.emit('process_started',case_id=case)
    try:
        if validator is None:
            from _cr12_mounted_transfer_supervision import validate_frozen
            validator=validate_frozen
        frozen=minimal.early_preflight(values,output,recorder,resources,candidate_contract=contract,validator=validator)
        recorder.result.update(carrier_transfer_milestone=False,mounted_transfer_milestone=True,
            no_cr12=False,no_mount=False,strong_propagation='NOT_ESTABLISHED',
            mechanism_qualification=False,parking_qualification=False,cr12_full_transport_qualified=False)
        recorder.save();observer('app_launcher_import_before')
        from isaaclab.app import AppLauncher
        observer('app_launcher_import_after')
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--output-dir',type=Path,required=True)
        parser.add_argument('--preflight',type=Path,required=True)
        parser.add_argument('--case-id',choices=[contract.CASE],required=True)
        parser.add_argument('--run-role',choices=[contract.CASE],required=True)
        parser.add_argument('--closeout-contract',choices=['failed_closeout_v1'])
        parser.add_argument('--wait-policy')
        parser.add_argument('--normal-watchdog-s',type=float)
        parser.add_argument('--mobile-startup-diagnostics',action='store_true')
        AppLauncher.add_app_launcher_args(parser)
        args=parser.parse_args(values);minimal.validate_arguments(args,frozen,candidate_contract=contract)
        from _windows_runtime_startup import prepare_windows_runtime_args
        recorder.result['startup']=prepare_windows_runtime_args(args,[sys.argv[0],*values])
        if recorder.result['startup']['requested_backend']!='D3D12':raise ValueError('D3D12 required')
        recorder.save();observer('pre_app_validation_complete',dict(args=args))
        recorder.emit('app_constructor_begin');observer('constructor_begin',dict(args=args))
        launcher=AppLauncher(args,fast_shutdown=True);app=launcher.app
        observer('constructor_return',dict(args=args));shared.execution_instrumentation_state(recorder,resources)
        import carb
        import omni.appwindow
        settings=carb.settings.get_settings()
        recorder.result['effective_app_fast_shutdown']=settings.get('/app/fastShutdown')
        if recorder.result['effective_app_fast_shutdown'] is not True:raise minimal.CarrierConfigurationError('Fast shutdown differs')
        effective=dict(experience=launcher._sim_experience_file,kit_log_file=settings.get('/log/file'),vulkan=settings.get('/app/vulkan'),
            headless=launcher._headless,enable_cameras=launcher._enable_cameras,livestream=launcher._livestream,
            xr=launcher._xr,launcher_gpu=launcher.device_id,renderer_gpu=settings.get('/renderer/activeGpu'),
            cuda_device=settings.get('/physics/cudaDevice'),user_config=settings.get('/app/userConfigPath'))
        recorder.result['effective_startup']=effective;recorder.save();recorder.emit('app_ready',**effective);observer('app_ready',effective)
        if (effective['vulkan'] is not False or effective['headless'] or not effective['enable_cameras'] or effective['livestream']!=0
                or effective['xr'] or effective['launcher_gpu']!=0 or effective['renderer_gpu']!=0
                or Path(effective['user_config']).resolve()!=Path(args.private_user_config)):
            raise minimal.CarrierConfigurationError('Actual mounted startup differs')
        from _cr12_policy_startup_recovery import sample_post_app
        recovery=sample_post_app(settings,omni.appwindow.get_default_app_window())
        recorder.result['policy_startup_recovery']=recovery;recorder.save()
        if not recovery['passed']:raise minimal.CarrierConfigurationError('Mounted window startup differs')
        runner(args,frozen,recorder,app,resources)
        recorder.result['status']='PROBE_FINISHED_PENDING_CLOSEOUT'
        if not getattr(recorder,'compact_mode',False):recorder.save()
        recorder.emit('work_done',case_id=case);exit_code=0
    except BaseException as exc:
        category=getattr(exc,'category','UNCLASSIFIED_EXCEPTION')
        failure=dict(category=category,type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        recorder.result['failures'].append(failure);recorder.result.update(status='FAILED',classification=category)
        recorder.save();recorder.emit('work_failed',failure=failure);observer('exception',failure)
    finally:
        if getattr(contract,'HOLD_CAMERA',False):
            runtime=resources.get('runtime')
            if runtime is not None and not getattr(runtime,'failed_closeout_enabled',False):
                try:runtime.close_camera()
                except BaseException as exc:
                    recorder.emit('hold_camera_cleanup_error',type=type(exc).__name__,message=str(exc))
        shared.close_reference(recorder,resources,app,observer)
        recorder.result['entry_exit_code']=exit_code;recorder.save();observer('exit',dict(exit_code=exit_code))
    return exit_code


if __name__=='__main__':raise SystemExit(main())
