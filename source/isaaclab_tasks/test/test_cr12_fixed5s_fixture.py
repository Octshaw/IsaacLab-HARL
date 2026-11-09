"""Formal fixed-5s CPU ports; no dated repro imports or predicate replacement.

All devices, frames, omitted stage histories and clocks are SYNTHETIC. Actual
runtime, authority, controller, Camera FSM, owner and independent reviewer are
production modules. This fixture never creates an App or an owned attempt.
"""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from test_cr12_failed_closeout_fixture import FormalHandoffFixture,install_wait_port,ARTIFACT_ROOT
from test_cr12_failed_closeout_runtime import VirtualClock
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_handoff_review import HandoffReviewSink
from _cr12_multi_robot_stream import review_stream
from _cr12_compact_evidence import TrackedDurableJournal
import _cr12_failure_closeout_contract as contract
import _cr12_shared_speed_margin_profile as profile
import supervise_cr12_carrier_poisson_reference as supervision

ROOT=Path(__file__).resolve().parents[3]
POLICY='fixed_5s_active_scope_v1'
WATCHDOG_SECONDS=5.0
WAIT=dict(wait_policy=POLICY,normal_watchdog_s=WATCHDOG_SECONDS)


def administrative_input(output,clock,*,wait=WAIT):
    """Actual supervisor raw-budget builder; output is a CPU artifact path."""
    output=Path(output).resolve()
    group=output.parent
    frozen=dict(candidate=profile.CANDIDATE,closeout_contract=contract.CONTRACT,attempt_index=1,
        run_group={'output_relative_path':str(group)},limits=profile.limits(),
        execution_conditions=profile.execution_conditions(),diagnostic_environment={},
        direct_input_sha256={},request_sha256='SYNTHETIC_FIXED5S_FORMAL_Q')
    if wait is not None:frozen.update(wait)
    packet=supervision.build_failed_closeout_administrative_budget(frozen,started=0.,issued_at_s=clock(),
        prior_cumulative_s=0.,cumulative_limit_s=13000.,attempt=group/'attempt_01')
    return frozen,packet


def fixed5s_fixture(clock=None):
    clock=clock or VirtualClock()
    output=Path(tempfile.mkdtemp(prefix='fixed5s_software_',dir=ARTIFACT_ROOT))
    frozen,packet=administrative_input(output,clock)
    def factory(**kwargs):
        runtime=MultiRobotRuntime(**kwargs)
        runtime._now=clock
        runtime.configure_failed_closeout(packet)
        runtime.configure_wait_policy(**WAIT)
        return runtime
    fixture=FormalHandoffFixture(output,runtime_class=factory)
    fixture.clock=clock;fixture.runtime._now=clock
    fixture.administrative_packet=copy.deepcopy(packet);fixture.frozen=frozen
    def wait(seconds):
        threading.Event().wait(.001)
        clock.advance(seconds)
    install_wait_port(fixture.runtime.current_boundary_handoff,wait)
    return fixture,clock


def strict_review(fixture,*,expected_wait_policy=WAIT):
    sink=HandoffReviewSink(required=True,closeout_contract=contract.CONTRACT,
        expected_administrative_budget=dict(administrative_budget=copy.deepcopy(fixture.administrative_packet),
            play_hard_deadline_s=fixture.administrative_packet.get('play_hard_deadline_s')),
        expected_wait_policy=copy.deepcopy(expected_wait_policy))
    return review_stream(fixture.journal.path,identity=fixture.journal.identity,sinks=[sink])


def export_fixed5s_entry_prefix(output):
    """Actual run_shared and entry binding; replace only App/Stage/plant IO.

Four copied source boundaries, original actual-speed failure at the fourth.
This is sufficient for the real complete review entry to validate a numerical
prefix, unlike the separately declared completion-control history fixture.
    """
    from test_cr12_shared_speed_margin_runtime import EntryCpuFixture
    from _cr12_compact_closeout_io import CompactRecorder
    import _cr12_compact_closeout_io as compact_io
    import run_cr12_shared_speed_margin as entry
    import run_cr12_carrier_transfer as platform
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    clock=VirtualClock();frozen,packet=administrative_input(output,clock)
    environment,_,_=supervision.build_child_environment(frozen,inherited={},
        attempt=Path(packet['attempt_path']),administrative_budget=packet)
    raw=output/'probe_trace.jsonl'
    identity=dict(scope='SYNTHETIC_FIXED5S_FORMAL_ENTRY_PREFIX',profile=profile.CANDIDATE,App=0)
    resources={'journal':TrackedDurableJournal(raw,identity=identity)}
    recorder=CompactRecorder(output,'SYNTHETIC_FIXED5S_FORMAL_Q')
    recorder.result.update(candidate=profile.CANDIDATE,limits=profile.limits())
    args=SimpleNamespace(output_dir=output)
    def native_platform_port(args,frozen,recorder,app,resources,*,candidate_contract,candidate_scene,
                             runtime_class,source_class_factory,preplay_hook):
        assert candidate_contract is profile
        def configured(**kwargs):
            runtime=runtime_class(**kwargs);runtime._now=clock
            fake_time=SimpleNamespace(monotonic=clock,get_clock_info=time.get_clock_info)
            with patch.object(platform,'time',fake_time):
                platform.configure_failed_closeout_from_entry(runtime,frozen,recorder,resources)
            return runtime
        fixture=EntryCpuFixture(configured,resources);runtime=fixture.runtime
        fixture.clock=clock;runtime._now=clock
        def write(row):
            receipt=platform._write_runtime_evidence(row,journal=resources['journal'],compact=True,
                multi_robot=True,output_dir=output,recorder=recorder)
            fixture.rows.append(copy.deepcopy(row))
            return receipt
        runtime._journal=write
        try:
            for _ in range(3):
                if not fixture.advance():raise AssertionError(runtime.first_failure)
            fixture.inject_speed_at=4
            if fixture.advance():raise AssertionError('Original actual-speed failure was not reached')
            runtime.finalize_failed_closeout()
            return dict(summary=runtime.summary(),source_boundaries=fixture.native.sim.sync_calls,
                entry_binding=copy.deepcopy(recorder.result))
        finally:fixture.close()
    try:
        with patch.dict(os.environ,environment,clear=False),patch.object(platform,'run_candidate',native_platform_port),\
                patch.object(compact_io,'time',SimpleNamespace(monotonic=clock,time=time.time)):
            result=entry.run_shared(args,frozen,recorder,SimpleNamespace(evidence='SYNTHETIC_APP_PORT_NO_APP'),resources)
        prefix=resources['journal'].snapshot_prefix()
    finally:resources['journal'].close()
    # CPU files only; this does not reserve or create a supervisor attempt.
    (output/'preflight.json').write_text(json.dumps(frozen,indent=2),encoding='utf-8')
    expected=dict(administrative_budget=packet,play_hard_deadline_s=None)
    request=dict(path=str(raw),identity=identity,expected_prefixes=[prefix],require_handoff=True,
        expected_administrative_budget=expected,expected_wait_policy=WAIT)
    (output/'review_request.json').write_text(json.dumps(request,indent=2),encoding='utf-8')
    return dict(request=request,summary=result['summary'],entry_binding=result['entry_binding'],
        source_boundaries=result['source_boundaries'],artifact_dir=str(output),
        scope='SYNTHETIC_DEVICES_ACTUAL_FORMAL_ENTRY_RUNTIME_ATOMIC_SEAL_FULL_REVIEW_PREFIX')
