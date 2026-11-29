"""Narrow original-solver provider; no task state, resolver or native imports."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import threading
import time

import torch

VERSION = 'cr12_original_solver_provider_v1'
EXTERNAL_INITIAL = 'EXTERNAL_INITIAL_ASSIGNMENT_INTEGRATION'
_RNG_LOCK = threading.RLock()


def original_solver(method):
    """Load unchanged solver leaves without importing task registration."""
    leaf, name = {'nearest': ('nearest_solver', 'NearestAssignmentSolver'),
                  'seeded_random': ('random_solver', 'RandomAssignmentSolver')}[method]
    path = Path(__file__).resolve().parents[2] / ('source/isaaclab_tasks/isaaclab_tasks/direct/'
        'scan_mobile_manipulator/solvers') / (leaf + '.py')
    key = '_cr12_offline_original_' + leaf
    module = sys.modules.get(key)
    if module is None:
        spec = importlib.util.spec_from_file_location(key, path, submodule_search_locations=[str(path.parent)])
        if spec is None or spec.loader is None:
            raise ImportError('Original solver leaf loader unavailable')
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(key, None)
            raise
    if Path(module.__file__).resolve() != path:
        raise ImportError('Original solver leaf identity differs')
    return getattr(module, name)


class ProposalProvider:
    """Decoded task IDs; seed belongs to the solver, not the environment.

    Random state persists between OPEN calls and outer CPU RNG is restored.
    The original solver still owns row order, deduplication and random draws.
    """
    def __init__(self, method='nearest', solver_seed=None):
        if method not in ('nearest', 'seeded_random'):
            raise ValueError('Only original nearest or seeded_random providers')
        if method == 'nearest' and solver_seed is not None:
            raise ValueError('Nearest has no solver seed')
        if method == 'seeded_random' and solver_seed != 17:
            raise ValueError('This fixed evaluation authorizes solver seed 17')
        self.method, self.solver_seed = method, solver_seed
        self.solver = original_solver(method)()
        self._rng_state = None
        if method == 'seeded_random':
            # CPU-only local Generator initialization does not touch global RNG.
            self._rng_state = torch.Generator(device='cpu').manual_seed(solver_seed).get_state()
        self.calls = 0
        self.last_call = None

    def identity(self):
        return dict(method=self.method, provider_version=VERSION, solver_seed=self.solver_seed)

    def solve(self, problem):
        wall, process, thread = time.perf_counter_ns(), time.process_time_ns(), time.thread_time_ns()
        if self.method == 'seeded_random':
            with _RNG_LOCK, torch.random.fork_rng(devices=[]):
                torch.set_rng_state(self._rng_state)
                try:
                    result = self.solver.solve(problem)
                finally:
                    self._rng_state = torch.get_rng_state().clone()
        else:
            result = self.solver.solve(problem)
        clocks = dict(solver_wall_ns=time.perf_counter_ns()-wall,
            solver_process_cpu_ns=time.process_time_ns()-process,
            solver_calling_thread_cpu_ns=time.thread_time_ns()-thread)
        self.calls += 1
        self.last_call = dict(**self.identity(), provider_call=self.calls, **clocks)
        return result
