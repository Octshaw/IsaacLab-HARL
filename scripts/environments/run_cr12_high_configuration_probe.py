"""Explicit N28 entry; inherited GUI/DX12 startup and normal stop/close path."""
from pathlib import Path
import sys
import _cr12_high_configuration_probe as c
import run_cr12_mounted_transfer as mounted
import run_cr12_carrier_transfer as minimal

def run_probe(args,frozen,recorder,app,resources):
    import _cr12_mounted_transfer_scene as scene
    from _cr12_sleep_off_override import apply_sleep_off,capture_timing
    from _cr12_mounted_drive_capture import capture_preplay_composed
    from run_cr12_isolated_drive_probe import scene_condition_evidence
    from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
    reuse=FrozenScenarioReuse.from_frozen(frozen,run_id=str(args.output_dir),role='N28_NATIVE')
    scenario=c.current_contract(c.SELECTION).scenario
    assert scenario.identity()==frozen['scenario_identity']
    c.OUTPUT=args.output_dir.parent
    def source_factory(base,runtime):
        original=mounted.make_source_class(base,runtime)
        class HighConfigurationMounted(original):
            def create(self,stage):
                self._stage=stage;scene.author_mounted_world(stage)
                self.context=scene.author_mounted_instance(stage,initial_position=frozen['initial_author_position'],
                    initial_yaw=frozen['initial_author_yaw'],collision_refinement_config=frozen['collision_refinement'])
                self.context['sleep_off_override']=apply_sleep_off(stage,self.context['info'],profile=scene.DEMO_PROFILE,
                    timing=capture_timing(runtime,self,phase='SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION'))
        return HighConfigurationMounted
    def backend(runtime):
        ctx=resources['demo'].context
        return c.make_probe_adapter(runtime,runtime.sim_view,runtime.native,info=ctx['info'],model=ctx['model'],
            expected_bodies=ctx['expected']['bodies'],usd_bodies=ctx['info']['bodies'],configuration=ctx['configuration'],selected_pd=ctx['selected_pd'],
            ground_path=ctx['ground_path'],clock=runtime.native_clock,guard=runtime._guard,record=runtime.emit,carrier_path=c.BODY_PATH,
            profile=scenario.profile,execution_scenario=scenario,robot_id=1,
            source_snapshot=resources['n28_preplay'],capture_context=runtime.capture_context,
            setter_hook=lambda target,ids:carrier_submit(runtime,target,ids))
    def carrier_submit(runtime,target,ids):
        runtime._guard();idx=runtime.route_submitted
        c.require(runtime.plan is not None and idx<runtime.plan['metrics']['submissions'],'No current compiled carrier target')
        import numpy as np
        c.require(np.array_equal(target,np.asarray([runtime.plan['targets_xyzw'][idx]],np.float32)),'Carrier differs from current original plan')
        runtime.target_attempts+=1
        runtime.emit(dict(event='n28_carrier_attempt',clock=list(runtime.native_clock()),target_index=idx,target=target,indices=ids))
        value=runtime.backend.raw_carrier.set_kinematic_targets(target,ids)
        c.require(value is not False,'Carrier returned false');runtime._guard();runtime.target_returns+=1
        runtime.emit(dict(event='n28_carrier_commit',clock=list(runtime.native_clock()),target_index=idx,target=target,indices=ids))
        return value
    def runtime_class(**kwargs):
        def geometry(s):
            rt=resources['runtime'];phase='PASSIVE' if rt.session is None else 'ARM_POSITIONING'
            return scene.validate_current_geometry(resources['demo'].context,s,execution_phase=phase,profile=scene.DEMO_PROFILE)
        def prediction(s,q):
            value=scene.validate_positioning_prediction(resources['demo'].context,s,q,profile=scene.DEMO_PROFILE,execution_phase='ARM_POSITIONING')
            c.require(value['status']=='PASS','Original two-point prediction rejected: '+str(value))
            resources['runtime'].emit(dict(event='n28_prediction',clock=list(s['clock']),evidence=value))
            return value
        probe=c.HighConfigurationRuntime(**kwargs,scenario=scenario,static_reuse=reuse,backend_factory=backend,geometry_check=geometry,
            prediction_check=prediction,diagnostic_path=args.output_dir/'drive_diagnostic.jsonl')
        if 'drive_pair' in frozen:
            if 'fresh_pair' in frozen:
                from _cr12_high_configuration_fresh_pair import GROUP
            else:
                from _cr12_high_configuration_drive_pair import GROUP
            assert args.output_dir.resolve()==GROUP/frozen['drive_pair']['arm']/'attempt_01'
            probe.drive_pair=frozen['drive_pair']
        return probe
    def preplay(stage,demo,runtime):
        resources['n28_preplay']=capture_preplay_composed(stage,demo.context['info'])
        return dict(condition=scene_condition_evidence(stage,demo.context),drive=resources['n28_preplay'],
            scenario_input_only=scenario.identity(),task29_goal=scenario.world_goal(29).tolist())
    try:
        minimal.run_candidate(args,frozen,recorder,app,resources,candidate_contract=c,candidate_scene=scene,
            runtime_class=runtime_class,source_class_factory=source_factory,preplay_hook=preplay)
    finally:
        rt=resources.get('runtime')
        if rt is not None and rt.diagnostic is not None:
            rt.diagnostic.close(rt);recorder.result['tracking_diagnostic_closeout']=rt.diagnostic.summary()
            recorder.result['camera_release']='NOT_APPLICABLE';recorder.save()

def main(argv=None):
    values=list(sys.argv[1:] if argv is None else argv)
    output=Path(values[values.index('--output-dir')+1]).resolve();c.OUTPUT=output.parent
    from _cr12_high_configuration_supervision import validate_frozen
    return mounted.main(values,candidate_contract=c,validator=validate_frozen,runner=run_probe)

if __name__=='__main__':raise SystemExit(main())
