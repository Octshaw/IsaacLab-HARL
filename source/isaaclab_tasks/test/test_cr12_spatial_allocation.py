"""Allocation evidence from the prepared instance and composed collider geometry."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
from test_cr12_carrier_motion_runtime import cpu_usd
from _cr12_bounded_training_config import TrainingConfig
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_scene import author_mounted_scene, validate_team_candidates
from _cr12_runtime_support import DriveCheckError


@pytest.fixture(scope='module')
def geometry():
    _, _, Usd, _, _ = cpu_usd()
    cfg = TrainingConfig.read(ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json')
    contract = cfg.contract()
    scene = contract.load_scenario()
    team = author_mounted_scene(Usd.Stage.CreateInMemory(),scenario=scene)
    return scene,team,contract.build_spatial_allocation(team)


def feedback(robot, station, step=1):
    pose = se2_pose(*station)
    q = np.zeros(6)
    return dict(q=q,dq=q.copy(),clock=(step,step/120),body_poses=robot['model'].forward(q,pose),
                carrier={'pose':pose},root_pose=pose)


def test_temporary_restriction_released_only_after_real_pose_clears(geometry):
    scene,team,spatial = geometry
    poses = [feedback(ctx,scene.initial_station(r)) for r,ctx in enumerate(team['robots'])]
    static = [scene.legal_tasks(r) for r in range(3)]
    initial = spatial.snapshot(poses,[-1]*3)
    assert not initial.blocked.any()
    assert spatial.conflicts(0,12,1,37)
    assert not spatial.conflicts(0,12,2,16)
    selected = spatial.snapshot(poses,[12,-1,16])
    assert selected.reasons[1,37] == ((0,'accepted_station'),)
    assert not selected.blocked[1,33] and not spatial.conflicts(1,33,2,16)
    poses[0] = feedback(team['robots'][0],scene.station(0,12))
    completed = spatial.snapshot(poses,[-1,-1,16])
    assert completed.reasons[1,37] == ((0,'actual'),)
    poses[0] = feedback(team['robots'][0],scene.initial_station(0))
    cleared = spatial.snapshot(poses,[-1,-1,16])
    assert not cleared.blocked[1,37]
    assert completed.blocked[1,37] and not initial.blocked[1,37]
    assert [scene.legal_tasks(r) for r in range(3)] == static
    poses[0]['clock']=(2,2/120)
    with pytest.raises(ValueError,match='common observed team clock'):
        spatial.snapshot(poses,[-1]*3)


def test_lower_guard_still_rejects_uncoordinated_occupancy(geometry):
    scene,team,_ = geometry
    poses = [feedback(ctx,scene.initial_station(r)) for r,ctx in enumerate(team['robots'])]
    poses[1] = feedback(team['robots'][1],scene.initial_station(0))
    with pytest.raises(DriveCheckError,match='Forbidden cross-robot AABB overlap'):
        validate_team_candidates(team,poses,phases=['PASSIVE']*3)


def test_only_measured_rigid_base_is_a_parked_base_witness(geometry):
    scene, team, spatial = geometry
    samples = [feedback(ctx,scene.initial_station(r)) for r,ctx in enumerate(team['robots'])]
    demand = np.zeros(spatial.shape,dtype=bool)
    demand[1,37] = True
    # Synthetic isolated link pose for checking the type of obstruction.
    samples[0]['body_poses']['link_6'] = se2_pose(*scene.station(1,37))
    assert spatial.occupied_by(samples,1,37) == (0,)
    assert spatial.parked_base_blockers(samples,demand) == {}
    samples[0] = feedback(team['robots'][0],scene.station(0,12))
    assert spatial.parked_base_blockers(samples,demand) == {(1,37):(0,)}
    assert spatial.occupied_by(samples,1,37) == (0,)


def test_observation_gaps_share_actual_geometry_and_preserve_blocked_reasons(geometry):
    scene, team, spatial = geometry
    samples = [feedback(ctx, scene.initial_station(r)) for r, ctx in enumerate(team['robots'])]
    owned = [12, -1, 16]
    original = spatial.snapshot(samples, owned)
    current = spatial.snapshot(samples, owned, observation=True)
    assert current.reasons == original.reasons
    np.testing.assert_array_equal(current.blocked, original.blocked)
    np.testing.assert_array_equal(current.reserved_station[0], [*scene.station(0, 12)[:2], 1.])
    np.testing.assert_array_equal(current.reserved_station[1], np.zeros(3))
    legal = np.zeros(spatial.shape, dtype=bool)
    legal[1, 33] = True
    values = current.target_gaps(legal)
    assert np.count_nonzero(values[~legal]) == 0
    from _cr12_point_to_point import base_radius, peer_disks
    from _cr12_multi_robot_scene import _carrier_side_boxes
    def signed_margin(station, boxes):
        return np.maximum(station[:, None, 0] - boxes[None, :, 1],
                          boxes[None, :, 0] - station[:, None, 1]).max(axis=-1).min()
    station = spatial._station(1, 33)
    peers = [0, 2]
    actual = [np.asarray(_carrier_side_boxes(spatial._contexts[r], samples[r])) for r in peers]
    assert values[1, 33, 0] == min(signed_margin(station, boxes) for boxes in actual)
    assert values[1, 33, 1] == min(signed_margin(station, spatial._station(r, owned[r])) for r in peers)
    goal = np.asarray(scene.station(1, 33)[:2])
    disks = peer_disks(samples, 1)
    assert values[1, 33, 2] == min(np.linalg.norm(goal - d[:2]) - base_radius() - d[2] for d in disks)
    for i, sample in enumerate(samples):
        xy = sample['body_poses']['agv'][:2, 3]
        expected = [np.linalg.norm(xy-d[:2]) - base_radius() - d[2] for d in peer_disks(samples, i)]
        np.testing.assert_allclose(current.start_disk[i], expected)
    all_bound = spatial.snapshot(samples, [12, 33, 16], observation=True)
    np.testing.assert_array_equal(all_bound.start_disk, current.start_disk)
    assert not all_bound.target_gaps(np.zeros_like(legal)).any()
    no_reservation = spatial.snapshot(samples, [-1] * 3, observation=True)
    assert not no_reservation.reserved_station.any() and no_reservation.target_gaps(legal)[1, 33, 1] == 0
