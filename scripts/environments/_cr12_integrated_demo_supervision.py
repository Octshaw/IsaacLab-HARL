"""Demo-specific contract selection through the unchanged owned supervision chain."""
import _cr12_shared_speed_margin_supervision as prior
import _cr12_integrated_demo_profile as contract
ENTRY='scripts/environments/run_cr12_integrated_demo.py'
DEMO_SOURCES={'scripts/environments/'+n+'.py' for n in (
 '_cr12_central_camera_check','_cr12_camera_mount','_cr12_demo_spec','_cr12_demo_media','_cr12_demo_reference','_cr12_demo_surfaces','_cr12_demo_fd_diagnostic','_cr12_integrated_demo_profile',
 '_cr12_integrated_demo_supervision','run_cr12_integrated_demo','_cr12_collision_refinement')}
DEMO_TESTS={'source/isaaclab_tasks/test/'+n+'.py' for n in ('test_cr12_central_camera_check','test_cr12_integrated_demo','test_cr12_demo_fd_diagnostic','_cr12_demo_fd_fixture',
 'test_cr12_demo_twist_fd_diagnostic','_cr12_demo_twist_fd_fixture')}
REQUIRED=prior.REQUIRED|DEMO_SOURCES|DEMO_TESTS|{
 'scripts/environments/configs/cr12_shared_task_m2n4_central_camera_check_v1.json',
 'scripts/environments/configs/cr12_shared_task_m2n4_integrated_demo_v1.json',
 'scripts/environments/configs/cr12_shared_task_m2n4_integrated_demo_candidate_v1.json'}
STAGGERED_INPUTS={'scripts/environments/_cr12_staggered_demo.py',
 'scripts/environments/configs/cr12_shared_task_m2n4_staggered_multidirection_v1.json',
 'source/isaaclab_tasks/test/test_cr12_staggered_demo.py'}

def required_cpu_inputs(frozen):
    values=prior.required_cpu_inputs(frozen)
    if frozen.get('observation_selection')=='staggered-multidirection-demo':
        values |= {p for p in STAGGERED_INPUTS if p.endswith('.py')}
    return values

def validate_frozen(frozen,*,index=None):
    if frozen.get('profile',{}).get('shared_learned_eval') is not None:
        from _cr12_shared_frozen_policy import SOURCES,TESTS,snapshot_identity
        if not SOURCES|TESTS <= set(frozen.get('direct_input_sha256',{})):
            raise ValueError('Frozen W1 source binding missing')
        if frozen['profile']['shared_learned_eval'] != snapshot_identity():
            raise ValueError('Frozen W1 snapshot identity changed')
        installed=frozen.get('installed_model_source_sha256')
        if not installed:raise ValueError('Frozen W1 requires installed Actor source identities')
        for name,digest in installed.items():
            if prior.sha(name)!=digest:raise ValueError('Installed Actor source changed: '+name)
    if frozen.get('profile',{}).get('shared_learning') is not None:
        from _cr12_shared_learning_profile import SOURCES,TESTS
        if not SOURCES|TESTS <= set(frozen.get('direct_input_sha256',{})):
            raise ValueError('Shared learning source binding missing')
        installed=frozen.get('installed_model_source_sha256')
        if not installed:raise ValueError('Shared learning requires actual installed HARL source identities')
        for name,digest in installed.items():
            if prior.sha(name)!=digest:raise ValueError('Installed learner source changed: '+name)
    if not REQUIRED<=set(frozen.get('direct_input_sha256',{})):raise ValueError('Demo direct source/config binding missing')
    if frozen.get('observation_selection')=='staggered-multidirection-demo' and not STAGGERED_INPUTS<=set(frozen.get('direct_input_sha256',{})):
        raise ValueError('Staggered layout source/config binding missing')
    from _cr12_demo_spec import contract_from_frozen
    return prior.validate_frozen(frozen,index=index,contract=contract_from_frozen(frozen))
def interval_contract(callbacks=None):return prior.interval_contract(callbacks,contract=contract)
def raw_checks(entry,attempt,*,shared):return prior.raw_checks(entry,attempt,shared=shared,contract=contract)
def completion_checks(entry,outer,attempt,*,shared):return prior.completion_checks(entry,outer,attempt,shared=shared,contract=contract)
def __getattr__(name):return getattr(prior,name)
