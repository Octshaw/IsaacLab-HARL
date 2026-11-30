"""Fresh A+B CPU evidence and frozen input for the existing one-App supervisor."""
import argparse
import ast
from datetime import datetime
import importlib.abc
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]


def prepare(group, *, recovery=False, lifecycle=False, frozen_eval=False, recording_mode=None):
    from _cr12_gui_preparation import build, exclusive, module_sources, relative, sha
    from _cr12_shared_learning_profile import SharedLearningExecutionContract, SOURCES, TESTS
    if frozen_eval:
        if recovery or lifecycle: raise ValueError('Training and frozen evaluation are mutually exclusive')
        from _cr12_shared_frozen_policy import FrozenW1ExecutionContract, SOURCES, TESTS
    from _cr12_demo_spec import current_contract
    import _cr12_integrated_demo_supervision as review
    from _cr12_gui_observation import manifest
    class NoNative(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split('.')[0] in {'omni','carb','isaacsim','isaaclab','pxr','warp','usdrt','cuda','cupy'}:
                raise ImportError('SHARED_LEARNING_CPU_ONLY forbids '+fullname)
    sys.meta_path.insert(0, NoNative())
    sys.path.insert(0, str(ROOT/'source/isaaclab_tasks/test'))
    source = ROOT/'source/isaaclab_tasks/isaaclab_tasks'
    for name, path in (('isaaclab_tasks', source), ('isaaclab_tasks.direct', source/'direct'),
            ('isaaclab_tasks.direct.scan_mobile_manipulator', source/'direct/scan_mobile_manipulator')):
        if name not in sys.modules:
            module = types.ModuleType(name); module.__package__ = name; module.__path__ = [str(path)]
            sys.modules[name] = module
    selection = 'staggered-multidirection-demo'
    contract = (FrozenW1ExecutionContract if frozen_eval else SharedLearningExecutionContract)(current_contract(selection))
    test_names = ('test_cr12_shared_learning.SharedLearningTests.test_no_claim_then_legal_first_claim',
        'test_cr12_shared_learning.SharedLearningTests.test_initial_no_claim_survives_next_source_and_complete_d12',
        'test_cr12_delayed_first_route') if recovery else (
        'test_cr12_shared_learning', 'test_cr12_learning_integration', 'test_cr12_learning_l3_adapter',
        'test_cr12_shared_evaluation_bridge', 'test_cr12_multi_robot_bridge')
    if lifecycle: test_names = ('test_cr12_shared_learning',)
    if frozen_eval: test_names = ('test_cr12_shared_frozen_policy',)
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in test_names)
    registered = review.required_cpu_inputs(dict(observation_selection=selection,
        candidate=contract.CANDIDATE, closeout_contract='failed_closeout_v1',
        wait_policy='fixed_5s_active_scope_v1', gui_observation=manifest(contract.CANDIDATE))) | SOURCES | TESTS
    if recording_mode is not None:
        registered.add('scripts/environments/_cr12_lightweight_recording.py')
    paths = module_sources() | {ROOT/p for p in registered}
    before = {relative(p):sha(p) for p in sorted(paths)}
    for path in paths: ast.parse(path.read_text(encoding='utf-8-sig'))
    stream = io.StringIO(); started = time.monotonic()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    import torch
    import numpy
    after = {relative(p):sha(p) for p in sorted(paths | module_sources())}
    report = dict(status='PASS' if result.wasSuccessful() and all(after[k]==v for k,v in before.items()) else 'FAIL',
        tests=result.testsRun, failures=[str(t)+'\n'+s for t,s in result.failures],
        errors=[str(t)+'\n'+s for t,s in result.errors], source_sha256_before=before, source_sha256=after,
        source_hashes_unchanged=all(after[k]==v for k,v in before.items()),
        scope=('FROZEN_W1_CPU_SYNTHETIC_NOT_NATIVE' if frozen_eval else
            'SHARED_LIFECYCLE_FORCED_CONTINUE_COLLECTOR_CPU_SYNTHETIC_NOT_NATIVE' if lifecycle else
            'B_RECOVERY_NO_CLAIM_THEN_CLAIM_CPU_SYNTHETIC_NOT_NATIVE' if recovery else
            'SHARED_HAPPO_ASYNC_D12_REWARD_SEAL_SNAPSHOT_CPU_SYNTHETIC_NOT_NATIVE'),
        executed_test_names=list(test_names),
        elapsed_s=time.monotonic()-started, registered_binding_scope='CURRENT_BYTES_AST_NOT_ALL_REGISTERED_TESTS_EXECUTED',
        versions=dict(python=sys.version, executable=sys.executable, torch=torch.__version__, numpy=numpy.__version__),
        apps_created=0, physics_steps=0, native_operations=0, cuda_operations=0, forbidden_imports=[])
    if frozen_eval:
        from test_cr12_shared_frozen_policy import EVIDENCE
        report['frozen_policy_checks'] = EVIDENCE
    exclusive(group/'repro/cpu_observation.json', report)
    (group/'repro/cpu_observation.txt').write_text(stream.getvalue(), encoding='utf-8')
    print(stream.getvalue(), flush=True)
    if report['status'] != 'PASS':raise RuntimeError('A verification failed; no App launched')
    frozen = build(group, report, selection)
    frozen.update(profile=contract.profile_manifest(), execution_conditions=contract.execution_conditions(),
        repository_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        dirty_state_classification='explicit shared learning working-tree implementation; source bytes bound')
    frozen['recovery_reason'].update(purpose='Authorized A+B: one shared stochastic trajectory and one reviewed update',
        change='Canonical HAPPO proposal and learner integration; fresh W0 seed 20261114',
        semantic_impact='Original lifecycle, reward and execution controls; no native evaluation or retry')
    if recovery:
        frozen['recovery_reason'].update(purpose='Authorized B-native recovery: one fresh App/episode and at most one reviewed update',
            change='Authorized current-state delayed first-route admission; original fresh window retained; seed 20261114')
    if lifecycle:
        frozen['recovery_reason'].update(purpose='Authorized forced-Continue CPU lifecycle verification and one fresh B-native App',
            change='Existing learned K=0 proposal path; consecutive forced D12 and terminal/reallocation checks; seed 20261114')
    if frozen_eval:
        frozen['dirty_state_classification'] = 'Explicit frozen W1 deployment implementation; source bytes bound'
        frozen['recovery_reason'].update(purpose='Authorized C: one fresh frozen W1 evaluation App/episode; zero training',
            change='Strict accepted B-W1 Actor loading and original masked deterministic inference',
            semantic_impact='Original lifecycle, Resolver and execution controls; no learner or training transaction')
    frozen['installed_model_source_sha256'] = {str(Path(m.__file__).resolve()):sha(m.__file__)
        for name,m in tuple(sys.modules.items()) if name.startswith('harl.') and getattr(m,'__file__', '').endswith('.py')}
    if recording_mode is not None:
        from _cr12_surface_contract import select_recording
        select_recording(frozen,recording_mode)
    review.validate_frozen(frozen, index=1)
    exclusive(group/'repro/preflight_input.json', frozen)
    print('A_PASS_FROZEN_INPUT '+str(group/'repro/preflight_input.json'), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_group', type=Path)
    parser.add_argument('--recovery', action='store_true', help='Run targeted fresh/delayed first-route and NO_CLAIM CPU regressions')
    parser.add_argument('--lifecycle', action='store_true', help='Run the shared learned lifecycle/collector suite only')
    parser.add_argument('--frozen-w1', action='store_true', help='Run targeted frozen B-W1 deployment checks only')
    parser.add_argument('--recording-mode',choices=('full','lightweight'))
    args = parser.parse_args()
    group = args.run_group.resolve()
    group.mkdir(exist_ok=False)
    (group/'repro').mkdir()
    from _cr12_gui_preparation import exclusive
    exclusive(group/'invocation.json', dict(schema='cr12_shared_learning_ab_invocation_v1',
        authorized=('User C attachment; one frozen W1 App/episode, zero training' if args.frozen_w1 else
            'User CPU lifecycle and B-native recovery attachment; at most one fresh App/episode/update, no C' if args.lifecycle else
            'User B-native recovery attachment; at most one fresh App/episode/update, no C' if args.recovery else
            'User A+B attachment; exactly one fresh App/episode/update, no C'),
        initialization_seed=20261114, order_seed=20261114,
        created_at=datetime.now().astimezone().isoformat()))
    prepare(group, recovery=args.recovery, lifecycle=args.lifecycle, frozen_eval=args.frozen_w1,recording_mode=args.recording_mode)
