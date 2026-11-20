"""One owned shared nearest episode using the approved planning margin policy."""
import _cr12_shared_speed_margin_profile as contract
import run_cr12_mounted_transfer as mounted


def run_shared(args, frozen, recorder, app, resources):
    from _cr12_demo_spec import contract_from_frozen
    selected=contract_from_frozen(frozen)
    from _cr12_multi_robot_runtime import run_multi_robot_baseline
    observation=None
    if frozen.get('gui_observation') is not None:
        from _cr12_gui_observation import Observation
        observation=Observation(args.output_dir,recorder,configuration=frozen['gui_observation'])
    try:
        return run_multi_robot_baseline(args, frozen, recorder, app, resources,
                                       candidate_contract=selected,observation=observation)
    finally:
        if observation is not None: observation.finish()


def main(argv=None,selection='baseline',shared_learning=False,shared_learned_eval=False):
    from _cr12_demo_spec import current_contract
    selected=current_contract(selection)
    if shared_learning and shared_learned_eval:raise ValueError('Training and frozen evaluation are exclusive')
    if shared_learned_eval:
        from _cr12_shared_frozen_policy import FrozenW1ExecutionContract
        selected=FrozenW1ExecutionContract(selected)
    if shared_learning:
        from _cr12_shared_learning_profile import SharedLearningExecutionContract
        selected=SharedLearningExecutionContract(selected)
    if selection in ('integrated-demo','central-camera-check','staggered-multidirection-demo','layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
        from _cr12_integrated_demo_supervision import validate_frozen
    else:
        from _cr12_shared_speed_margin_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv, candidate_contract=selected, validator=validate_frozen,
                        runner=run_shared, recorder_type=CompactRecorder)


if __name__ == '__main__':
    raise SystemExit(main())
