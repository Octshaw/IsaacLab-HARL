"""Compose the production stage in core USD and feed numerical samples to the first-post guard."""
import hashlib
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
from test_cr12_carrier_motion_runtime import cpu_usd
from _cr12_authored_collision_refinement import configuration, restore_context
from _cr12_bounded_training_config import TrainingConfig
from _cr12_layout_b_workpiece import geometry
from _cr12_multi_robot_scene import author_mounted_scene, geometry_contract, validate_team_candidates
from _cr12_surface_contract import STARTUP_INPUT, SurfaceContract
from _cr12_workpiece_pairs import KEY, SHAPES, require_pairs


def test_prepared_mesh_first_post_consumer():
    _, _, Usd, _, _ = cpu_usd()
    cfg = TrainingConfig.read(ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json')
    scene = cfg.contract().load_scenario()
    expected = geometry_contract(scenario=scene)['collision_refinement']
    assert expected == configuration(scene.profile, scene.scenario_id)
    historical = SurfaceContract(120, input_path=STARTUP_INPUT, carrier_profile=cfg.carrier_profile).load_scenario()
    assert geometry_contract(scenario=historical)['collision_refinement'] == configuration(historical.profile, historical.scenario_id)
    assert 'collision_refinement' not in geometry_contract()

    stage = Usd.Stage.CreateInMemory()
    team = author_mounted_scene(stage, scenario=scene)
    samples = []
    for robot in team['robots']:
        payload = robot['geometry']['collision_refinement']
        assert payload['config'] == expected and KEY in robot['geometry']
        robot.pop('_collision_refiner')
        restore_context(robot)
        restored = robot['_collision_refiner']
        assert restored.error is None and restored.identity == payload['identity']
        assert {s.path for s in restored.snapshots} == {c['path'] for c in robot['info']['colliders']}
        assert all(hashlib.sha256(s.vertices_bytes).hexdigest() == entry['vertices_sha256']
                   for s, entry in zip(restored.snapshots, payload['snapshots'], strict=True))
        base = np.array(robot['initial_frame_mapping']['desired_agv_world'])
        samples.append(dict(q=np.zeros(6), dq=np.zeros(6), body_poses=robot['model'].forward(np.zeros(6),base),
                            root_pose=base, carrier=dict(pose=base), clock=[1,1/120]))
    checked = validate_team_candidates(team,samples,phases=['PASSIVE']*len(samples))
    assert checked['status']=='PASS'
    for variants in checked['local']:
        for item in variants:
            rows=item['evidence'][KEY]
            assert set(rows)==SHAPES and all(row['separated'] for row in rows.values())

    robot=team['robots'][0]
    wrong=dict(robot, info=dict(robot['info'], collision_refinement_config=configuration(historical.profile,historical.scenario_id)))
    restore_context(wrong)
    assert wrong['_collision_refiner'].error=='REFINEMENT_CONFIGURATION_IDENTITY_MISMATCH'
    # Move the interior of an actual composed end-link solid onto a real workpiece triangle.
    _, mesh, world=geometry(scene)
    tri=world[np.asarray(mesh.faces[0])]
    solid=next(s for s in robot['_collision_refiner'].snapshots if s.body=='link_6')
    intersecting=np.eye(4)
    intersecting[:3,3]=tri.mean(0)-solid.vertices.mean(0)
    with pytest.raises(ValueError,match='MOUNTED_GEOMETRY_FAILURE'):
        require_pairs(robot,intersecting)
