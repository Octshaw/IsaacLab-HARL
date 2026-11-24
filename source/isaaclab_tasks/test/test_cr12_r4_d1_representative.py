"""Exercise the actual M3 takeover and target ports on a synthetic parked boundary."""
from types import SimpleNamespace

import numpy as np
import pytest

from test_cr12_high_configuration_drive_pair import ForceDevice
from test_cr12_layout_b_integration import Fixture as Business
from test_cr12_multi_robot_native import TeamFixture
from test_cr12_m3n50_a2_integration import preclaim
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_demo_spec import motion_for
from _cr12_identifiable_translation_contract import REQUIRED_SOURCE_CHECKS
from _cr12_m2_a_representative import RepresentativeContract
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_runtime import MultiRobotRuntime, Slot, plain
from _cr12_r4_d1_representative import BASE, D1, D1Representative


@pytest.mark.parametrize('fault', [None, 'exception', 'mismatch'])
def test_real_takeover_ports(fault):
    profile = D1Representative()
    scene = profile.scenario
    assert not hasattr(RepresentativeContract(), 'apply_representative_drive')
    f = TeamFixture(scenario=scene, adapter_factory=ArmPositioningNumpyAdapter, adapter_kwargs=dict(
        execution_scenario=scene, motion_profile=motion_for(scene.profile, scenario=scene)))
    f.tick = 1043
    devices = []
    for r, plant in enumerate(f.fixtures):
        if r == 1:
            base = se2_pose(*scene.station(1, 13))
            plant.fx.carrier_pose = base.copy()
            plant.fx.state(base, np.zeros(6))
            plant.refresh_parameters()
        for api in ('get_dof_position_targets', 'get_dof_velocity_targets'):
            plant.art.values[api] = np.zeros((1, 6), np.float32)
        devices.append(ForceDevice(plant.art, fault if r == 1 else None))
    f.initialize()
    slots = [Slot(r) for r in range(3)]
    for slot, adapter, sample in zip(slots, f.team.adapters, f.consume()):
        slot.adapter, slot.sample = adapter, sample
    slot = slots[1]
    a = slot.adapter
    def context():
        clock = dict(pre_count=f.tick, post_count=f.tick, pending=0, completed_time_s=f.clock()[1],
                     phase='OUTSIDE_STEP', play_generation=1)
        return dict(identity=dict(stage='SYNTHETIC_R4', stage_id=1, generation=1),
                    view_identity=dict(simulation_view_id=hex(id(f.sim)), rigid_view_id=hex(id(a.raw_carrier))),
                    owner=dict(clock=clock.copy(), owner_token=f.tick, accepted_sequence=f.tick), clock=clock)
    a.capture_context = context
    a.start_controller(slot.sample)
    b = Business(scenario=scene)
    try:
        b.bridge.begin_block(b.samples(1), preclaim(1))
        b.bridge.set_business_origin(*f.clock())
        slot.binding = b.bridge.adapter.binding_for(1)
        slot.request = scene.make_request(a.model, b.bridge.run_instance_id, 1, 13)
        slot.needs_arm = slot.source_valid = True
        slot.receipt = dict(clock=list(f.clock()), identity=slot.sample['identity'], phase='OUTSIDE_STEP',
                            pending=0, owner_token=f.tick, checks=sorted(REQUIRED_SOURCE_CHECKS))
        slot.source_ref = dict(event='mounted_native_sample', journal_sequence=1)
        runtime = SimpleNamespace(profile=profile, scenario=scene, slots=slots, team=f.team, bridge=b.bridge,
            native_clock=f.clock, _initial_post=2, _handoff_active=True, _capture_context=lambda r:context(),
            _now=lambda:0., _scope=lambda *args:None, context=f.context, emit=f.rows.append, camera_team=b.team,
            tracking_diagnostic=None, event=lambda event,**fields:f.rows.append(plain(dict(event=event,**fields))))
        syncs = f.sim.sync_calls
        if fault:
            with pytest.raises((ValueError, RuntimeError), match='synthetic force|readback mismatch'):
                MultiRobotRuntime._begin_arm.__wrapped__(runtime, slot)
            assert slot.session.commits == 0 and a.arm_transactions == 0
        else:
            MultiRobotRuntime._begin_arm.__wrapped__(runtime, slot)
            assert [d.storage[0].tolist() for d in devices] == [BASE, D1, BASE]
            assert slot.session.commits == 0 and f.rows[-1]['stage'] == 'POST_WRITE_READBACK_MATCHED'
            cmd = a.prepare_arm(slot.sample, context=context(), source_ref=slot.source_ref, predicted_guard=slot.prediction)
            a.submit_prepared_arm(cmd, slot.sample, context=context(), source_ref=slot.source_ref)
            assert slot.session.commits == 1
            with pytest.raises(ValueError, match='before first'):
                profile.apply_representative_drive(runtime, slot)
        assert [d.calls.count('set') for d in devices] == [0, 1, 0]
        assert f.sim.sync_calls == syncs and f.tick == 1043
        with pytest.raises(RuntimeError, match='forbids every runtime mutation'):
            a._call('articulation','set_dof_max_forces',lambda: pytest.fail('unscoped setter invoked'))
    finally:
        b.close()
