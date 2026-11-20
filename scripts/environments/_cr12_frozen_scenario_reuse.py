"""Run-owned static construction reuse, never state/check-result memoization.

The existing entry validates the frozen sources before creating this context.
The callback and main owner activate the same instance explicitly; the reviewer
creates its own. No process-wide cache, disk cache or lifetime registry exists.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import copy
import hashlib
import json
import os
import time

_active = ContextVar('cr12_static_scenario_context', default=None)
_mount_process = dict(attempts=0, completed=0, inclusive_s=0.)


class FrozenScenarioReuse:
    def __init__(self, *, run_id, role, frozen_sources):
        # Source authority is copied from the existing validated entry/preflight.
        # Each context owns its entries even when two runs have identical bytes.
        self.run_id, self.role = str(run_id), str(role)
        self.source_identity = hashlib.sha256(json.dumps(frozen_sources, sort_keys=True,
            separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        self._entries = {}
        self._identity_counts = {}
        self._counts = dict(queries=0, hits=0, constructions=0, failed_constructions=0,
            construction_inclusive_s=0., mount_attempts=0, obj_parses=0, mount_inclusive_s=0.)

    @classmethod
    def from_frozen(cls, frozen, *, run_id, role):
        return cls(run_id=run_id, role=role, frozen_sources={key:copy.deepcopy(frozen.get(key, {}))
            for key in ('direct_input_sha256','asset_sha256','installed_model_source_sha256','installed_source_sha256')})

    @contextmanager
    def activate(self):
        token = _active.set(self)
        try:yield self
        finally:_active.reset(token)

    def resolve(self, identity, construct):
        self._counts['queries'] += 1
        # Non-serializable inputs retain the old validator's error semantics.
        try:key = json.dumps(identity, sort_keys=True, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError):return construct(identity)
        counts=self._identity_counts.setdefault(key,dict(queries=0,hits=0,constructions=0,obj_parses=0))
        counts['queries']+=1
        entry = self._entries.get(key)
        if entry is not None:
            original_identity, scenario = entry
            if identity == original_identity:
                self._counts['hits'] += 1
                counts['hits']+=1
                # Only ~50 small task/transform records, never mesh vertices or
                # mutable native state. Preserve historically independent objects.
                return copy.deepcopy(scenario)
        start = time.perf_counter()
        parses_before=self._counts['obj_parses']
        try:
            scenario = construct(identity)  # All original source/identity checks.
            original_identity = scenario.identity()
            if identity != original_identity:
                raise ValueError('Shared scenario identity differs at consumer')
        except BaseException:
            self._counts['failed_constructions'] += 1
            raise
        finally:self._counts['construction_inclusive_s'] += time.perf_counter() - start
        # Publish only a fully validated, privately owned snapshot.
        self._entries[key] = (copy.deepcopy(original_identity), copy.deepcopy(scenario))
        self._counts['constructions'] += 1
        counts['constructions']+=1
        counts['obj_parses']+=self._counts['obj_parses']-parses_before
        return scenario

    def summary(self):
        return dict(schema='cr12_run_static_scenario_reuse_v1', pid=os.getpid(),
            run_id=self.run_id, role=self.role, source_identity=self.source_identity,
            **self._counts, identities=[copy.deepcopy(v[0]) for v in self._entries.values()],
            per_identity=[dict(identity=copy.deepcopy(v[0]),**self._identity_counts[key]) for key,v in self._entries.items()],
            mount_process_totals=dict(_mount_process),
            timing='perf_counter elapsed; construction and mount inclusive times overlap',
            scope='static interpretation only; all current state/plan/scope checks retained')


def active_context():return _active.get()


def runtime_scope(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        context = getattr(self, 'scenario_reuse', None)
        if context is None:return method(self, *args, **kwargs)
        with context.activate():return method(self, *args, **kwargs)
    return wrapped


def observe_mount(method):
    @wraps(method)
    def wrapped(*args, **kwargs):
        context = _active.get(); start = time.perf_counter()
        _mount_process['attempts'] += 1
        if context is not None:context._counts['mount_attempts'] += 1
        try:
            value = method(*args, **kwargs)
            _mount_process['completed'] += 1
            if context is not None:context._counts['obj_parses'] += 1
            return value
        finally:
            elapsed = time.perf_counter() - start
            _mount_process['inclusive_s'] += elapsed
            if context is not None:context._counts['mount_inclusive_s'] += elapsed
    return wrapped
