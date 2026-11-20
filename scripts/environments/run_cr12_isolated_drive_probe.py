"""Single-App N25 diagnostic entry; reuse mounted startup and normal closeout."""
import copy
import json
from pathlib import Path
import sys
import argparse
import _cr12_isolated_drive_probe as c
import run_cr12_mounted_transfer as mounted
import run_cr12_carrier_transfer as minimal

def apply_scene_condition(stage,selected):
    """During authoring only. The default path makes no additional Stage write."""
    if selected.EXPERIMENT==c.ZERO_GRAVITY:
        stage.GetPrimAtPath(c.SCENE_PATH).GetAttribute('physics:gravityMagnitude').Set(0.)

def scene_condition_evidence(stage,context):
    scene=stage.GetPrimAtPath(c.SCENE_PATH)
    paths=[str(p.GetPath()) for p in stage.Traverse() if p.GetTypeName()=='PhysicsScene']
    bodies={name:stage.GetPrimAtPath(path) for name,path in context['info']['body_paths'].items()}
    return dict(scene_path=c.SCENE_PATH,physics_scenes=paths,
        gravity_magnitude=scene.GetAttribute('physics:gravityMagnitude').Get(),
        gravity_direction=list(scene.GetAttribute('physics:gravityDirection').Get()),
        disable_gravity={name:p.GetAttribute('physxRigidBody:disableGravity').Get() for name,p in bodies.items()},
        body_simulation_owners={name:[str(x) for x in p.GetRelationship('physics:simulationOwner').GetTargets()] for name,p in bodies.items()},
        carrier_simulation_owner=[str(x) for x in stage.GetPrimAtPath(c.BODY_PATH).GetRelationship('physics:simulationOwner').GetTargets()],
        author_frame_mapping=context['initial_frame_mapping'],scope='PRE_PLAY_STAGE_READ_ONLY')

def run_probe(args,frozen,recorder,app,resources):
    selected=c.select_contract(frozen.get('experiment',c.BASELINE));selected.OUTPUT=args.output_dir.parent
    import _cr12_mounted_transfer_scene as scene
    from _cr12_sleep_off_override import apply_sleep_off,capture_timing
    def source_factory(base,runtime):
        original=mounted.make_source_class(base,runtime)
        class IsolatedMounted(original):
            def create(self,stage):
                self._stage=stage;scene.author_mounted_world(stage)
                apply_scene_condition(stage,selected)
                self.context=scene.author_mounted_instance(stage,
                    initial_position=frozen['initial_author_position'],initial_yaw=frozen['initial_author_yaw'],
                    collision_refinement_config=frozen['collision_refinement'])
                record=apply_sleep_off(stage,self.context['info'],profile=scene.DEMO_PROFILE,
                    timing=capture_timing(runtime,self,phase='SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION'))
                self.context['sleep_off_override']=record
                runtime.emit(dict(event='isolated_sleep_off',evidence=record))
        return IsolatedMounted
    def backend(runtime):
        ctx=resources['demo'].context
        return c.ProbeAdapter(runtime.sim_view,runtime.native,info=ctx['info'],model=ctx['model'],
            expected_bodies=ctx['expected']['bodies'],usd_bodies=ctx['info']['bodies'],
            configuration=ctx['configuration'],selected_pd=ctx['selected_pd'],ground_path=ctx['ground_path'],
            clock=runtime.native_clock,guard=runtime._guard,record=runtime.emit,carrier_path=c.BODY_PATH)
    def runtime_class(**kwargs):
        def geometry(s):return scene.validate_current_geometry(resources['demo'].context,s,
            execution_phase='ARM_POSITIONING',profile=scene.DEMO_PROFILE)
        def prediction(s,q):return scene.validate_positioning_prediction(resources['demo'].context,s,q,
            profile=scene.DEMO_PROFILE,execution_phase='ARM_POSITIONING')
        return c.ProbeRuntime(**kwargs,backend_factory=backend,geometry_check=geometry,
            prediction_check=prediction,vref=frozen['v_ref'],diagnostic_path=args.output_dir/'drive_diagnostic.jsonl',
            selected_contract=selected)
    try:
        minimal.run_candidate(args,frozen,recorder,app,resources,candidate_contract=selected,candidate_scene=scene,
            runtime_class=runtime_class,source_class_factory=source_factory,
            preplay_hook=lambda stage,demo,runtime:scene_condition_evidence(stage,demo.context))
    finally:
        rt=resources.get('runtime')
        if rt is not None and rt.diagnostic is not None:
            rt.diagnostic.close(rt)
            recorder.result['tracking_diagnostic_closeout']=rt.diagnostic.summary()
            recorder.result['camera_release']='NOT_APPLICABLE'
            recorder.save()

def main(argv=None):
    values=list(sys.argv[1:] if argv is None else argv)
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--experiment',choices=[c.BASELINE,c.ZERO_GRAVITY],default=c.BASELINE)
    selection,values=parser.parse_known_args(values)
    output=Path(values[values.index('--output-dir')+1]).resolve()
    selected=c.select_contract(selection.experiment);selected.OUTPUT=output.parent
    from _cr12_isolated_drive_supervision import validate_frozen
    return mounted.main(values,candidate_contract=selected,
        validator=lambda frozen:validate_frozen(frozen,experiment=selection.experiment),runner=run_probe)

if __name__=='__main__':raise SystemExit(main())
