"""Current-byte preparation for one manually requested GUI observation.

Extracted from the accepted fixed5s builder. Historical JSON is only an identity
reference for unchanged installed code/assets/helpers and the closeout policy;
no historical executable or CPU PASS is relabelled as a current validation.
"""
from __future__ import annotations
import ast
import copy
import hashlib
import importlib.abc
import io
import json
import os
from pathlib import Path
import sys
import time
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/preflight_input_final01.json'
FORBIDDEN = {'omni', 'carb', 'isaacsim', 'isaaclab', 'pxr', 'warp', 'cupy', 'usdrt', 'cuda', 'harl'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    path = Path(path)
    if path.suffix == '.jsonl':
        raise ValueError('Preparation does not hash historical raw/ledgers')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def exclusive(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def cpu_context():
    class NoNative(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split('.')[0] in FORBIDDEN:
                raise ImportError('GUI_PREPARATION_CPU_ONLY forbids ' + fullname)
    sys.meta_path.insert(0, NoNative())
    sys.path[:0] = [str(ROOT/'scripts/environments'), str(ROOT/'source/isaaclab_tasks/test')]
    source = ROOT/'source/isaaclab_tasks/isaaclab_tasks'
    for name, path in (('isaaclab_tasks',source), ('isaaclab_tasks.direct',source/'direct'),
                      ('isaaclab_tasks.direct.scan_mobile_manipulator',source/'direct/scan_mobile_manipulator')):
        if name not in sys.modules:
            module=types.ModuleType(name); module.__path__=[str(path)]; module.__package__=name
            sys.modules[name]=module


def module_sources():
    paths = set()
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if isinstance(name, str):
            path = Path(name).resolve()
            if path.suffix == '.py' and path.is_relative_to(ROOT) and path.is_file():
                paths.add(path)
    return paths


def check_current(group, selection="baseline"):
    """Small current checks, not the old qualification suite or a native run."""
    import _cr12_shared_speed_margin_supervision as review
    if selection in ("integrated-demo","central-camera-check","staggered-multidirection-demo","layout-b-m3n50-probe","layout-b-m3n50-first-requests","layout-b-m3n50-reselected-first-requests","layout-b-m3n50-controlled-first-requests","layout-b-m3n50-controlled-short120","layout-b-m3n50-controlled-long27000","layout-b-m3n50-controlled-goal-complete","layout-b-m3n50-tracking-diagnostic-4320"):
        import _cr12_integrated_demo_supervision as review
    import _cr12_shared_speed_margin_profile
    import _cr12_multi_robot_scene
    import supervise_cr12_shared_speed_margin
    from _cr12_gui_observation import manifest
    artifacts=group/'repro/cpu_artifacts'
    artifacts.mkdir()
    os.environ['CR12_CPU_ARTIFACT_ROOT']=str(artifacts)
    suite = unittest.defaultTestLoader.loadTestsFromName('test_cr12_gui_observation')
    if selection in ('baseline','integrated-demo','staggered-multidirection-demo'):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_cr12_initial_anchor_policy'))
    if selection in ('integrated-demo','central-camera-check','staggered-multidirection-demo','layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_cr12_integrated_demo'))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_cr12_demo_fd_diagnostic'))
    if selection=='central-camera-check':
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_cr12_central_camera_check'))
    if selection=='staggered-multidirection-demo':
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_cr12_staggered_demo'))
    registered = {ROOT/p for p in review.required_cpu_inputs(dict(
        observation_selection=selection,candidate=review.contract.CANDIDATE,closeout_contract='failed_closeout_v1', wait_policy='fixed_5s_active_scope_v1', gui_observation=manifest(review.contract.CANDIDATE)))}
    paths = module_sources() | registered
    before = {relative(p):sha(p) for p in sorted(paths)}
    for path in paths:
        ast.parse(path.read_text(encoding='utf-8-sig'))
    stream=io.StringIO(); started=time.monotonic()
    result=unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    after={relative(p):sha(p) for p in sorted(paths)}
    forbidden=[n for n in sys.modules if n.split('.')[0] in FORBIDDEN]
    success=result.wasSuccessful() and before==after and not forbidden
    report=dict(status='PASS' if success else 'FAIL', tests=result.testsRun,
        failures=[str(t)+'\n'+s for t,s in result.failures], errors=[str(t)+'\n'+s for t,s in result.errors],
        scope=('INTEGRATED_DEMO_PRODUCTION_REFERENCE_19_PREFIXES_DLS_MONITOR_CONFIG_MEDIA_CPU_NOT_NATIVE' if selection in ('integrated-demo','central-camera-check','staggered-multidirection-demo','layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320') else 'GUI_PREPARATION_STOP_DISPLAY_FAKE_PORTS_AND_SOURCE_BINDING_NOT_NATIVE'),
        source_sha256_before=before, source_sha256=after, source_hashes_unchanged=before==after,
        registered_input_paths=sorted(relative(p) for p in registered),
        registered_binding_scope='CURRENT_BYTES_AST_NOT_ALL_REGISTERED_TESTS_EXECUTED',
        elapsed_s=time.monotonic()-started, forbidden_imports=forbidden,
        apps_created=0, physics_steps=0, native_operations=0, cuda_operations=0)
    exclusive(group/'repro/cpu_observation.json', report)
    with (group/'repro/cpu_observation.txt').open('x',encoding='utf-8') as log:
        log.write(stream.getvalue())
    print(stream.getvalue(), end='')
    if not success:
        raise RuntimeError('Current GUI CPU checks failed; see repro/cpu_observation.json')
    return report


def build(group, report, selection="baseline"):
    from _cr12_demo_spec import current_contract
    profile=current_contract(selection)
    import _cr12_shared_speed_margin_supervision as review
    if selection in ("integrated-demo","central-camera-check","staggered-multidirection-demo","layout-b-m3n50-probe","layout-b-m3n50-first-requests","layout-b-m3n50-reselected-first-requests","layout-b-m3n50-controlled-first-requests","layout-b-m3n50-controlled-short120","layout-b-m3n50-controlled-long27000","layout-b-m3n50-controlled-goal-complete","layout-b-m3n50-tracking-diagnostic-4320"):
        import _cr12_integrated_demo_supervision as review
    import _cr12_multi_robot_scene as scene
    from _cr12_failure_closeout_contract import CONTRACT, FIXED_WAIT_POLICY, failed_closeout_manifest
    from _cr12_policy_startup_recovery import recovery_manifest
    from _cr12_gui_observation import manifest, SOURCES, TEST
    old=read(REFERENCE)
    for key in ('installed_source_sha256','asset_sha256'):
        for name,digest in old[key].items():
            path=Path(name); path=path if path.is_absolute() else ROOT/path
            if sha(path)!=digest:
                raise ValueError('Historical identity reference no longer matches: '+name)
    for item in old['helper_images'].values():
        if sha(item['path'])!=item['sha256']:
            raise ValueError('Owned helper identity changed')
    sources=review.cpu_source_map(report)
    for name,digest in sources.items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Current CPU input changed after checks: '+name)
    direct=(set(review.REQUIRED)|review.FIXED5S_SOURCES|review.FIXED5S_TESTS|review.CLOSEOUT_TESTS
            |set(sources)|SOURCES|{TEST,relative(REFERENCE)})
    direct.update(relative(p) for p in module_sources())
    if selection=='staggered-multidirection-demo':direct.update(review.STAGGERED_INPUTS)
    if selection=='layout-b-m3n50-reselected-first-requests':
        from _cr12_layout_b_profile import RESELECTED_CONFIG
        direct.update((RESELECTED_CONFIG,'scripts/environments/_cr12_carrier_box_refinement.py',
            'scripts/environments/_cr12_authored_collision_refinement.py','source/isaaclab_tasks/test/test_cr12_layout_b_reselection.py'))
    if selection in ('layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
        from _cr12_layout_b_profile import CONTROLLED_CONFIG,CONTROLLED_SOURCES,CONTROLLED_TEST,SOURCES as layout_sources,TEST as layout_test
        direct.update(CONTROLLED_SOURCES|layout_sources|{CONTROLLED_CONFIG,CONTROLLED_TEST,layout_test})
    direct.update(name for name in old['direct_input_sha256']
                  if name.startswith('scripts/environments/') and name.endswith('.py'))
    auth=group/'invocation.json'
    frozen=dict(observation_selection=selection,candidate=profile.CANDIDATE,case_id=profile.CASE,run_role=profile.CASE,attempt_index=1,
        closeout_contract=CONTRACT,wait_policy=FIXED_WAIT_POLICY,normal_watchdog_s=5.,
        closeout_contract_manifest=failed_closeout_manifest(wait_policy=FIXED_WAIT_POLICY,normal_watchdog_s=5.,profile=profile.CANDIDATE),
        run_group=dict(schema='cr12_shared_speed_margin_run_group_v1',group_id=group.name,
            output_relative_path=relative(group),authorization=dict(path=str(auth),sha256=sha(auth))),
        profile=profile.profile_manifest(),protocol=profile.protocol_manifest(),
        observation_contract=profile.observation_contract(),motion_contract=profile.motion_contract(),
        scene_contract=profile.scene_contract(),geometry_contract=scene.geometry_contract(scenario=profile.load_scenario()),
        backend_contract=profile.backend_contract(),limits=profile.limits(),startup_recovery=recovery_manifest(),
        execution_conditions=profile.execution_conditions(),closeout_policy=copy.deepcopy(old['closeout_policy']),
        helper_images=copy.deepcopy(old['helper_images']),cpu_checks_passed=True,request_sha256=sha(auth),
        gui_observation=manifest(profile.CANDIDATE),
        recovery_reason=dict(kind=review.FIXED5S_FIRST_REASON,previous_attempt=0,
            purpose='One manual shared nearest GUI observation; no automatic retry',
            change='Fresh output/config, opt-in accepted preinit display and operator stop',
            falsifier='Current actual results and original closeout; no old raw replay',
            semantic_impact='Original tasks, nearest/resolver, controller/physics/Camera rules; Stage render visibility changes',
            previous_evidence=[dict(path=name,sha256=sha(ROOT/name),review='Historical prerequisite only')
                for name in review.FIXED5S_REFERENCES if 'AgentRead' not in Path(name).parts]),
        shared_evaluation_references={p:sha(ROOT/p) for p in __import__("_cr12_shared_eval_supervision").REFERENCES},
        speed_margin_references={p:sha(ROOT/p) for p in review.REFERENCES},
        closeout_references={p:sha(ROOT/p) for p in review.CLOSEOUT_REFERENCES},
        fixed5s_references={p:sha(ROOT/p) for p in review.FIXED5S_REFERENCES},
        direct_input_sha256={p:sha(ROOT/p) for p in sorted(direct)},
        installed_source_sha256=old['installed_source_sha256'],asset_sha256=old['asset_sha256'],
        cpu_evidence_sha256={relative(group/'repro'/name):sha(group/'repro'/name)
            for name in ('cpu_observation.json','cpu_observation.txt')},
        cpu_validation_scope=report['scope'],
        preparation_scope=dict(apps_created=0, historical_raw_reads=0, physical_result='NOT_RUN'))
    return frozen


def prepare_input(group, selection="baseline"):
    group=Path(group).resolve()
    cpu_context()
    report=check_current(group,selection)
    frozen=build(group,report,selection)
    exclusive(group/'repro/preflight_input.json',frozen)
    print('Current preflight input: '+str(group/'repro/preflight_input.json'),flush=True)
