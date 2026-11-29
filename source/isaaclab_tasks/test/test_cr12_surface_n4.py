"""R6 offline generation and actual Layout-B input/initial OPEN consumers."""
import csv
import json
import subprocess
import sys
from types import SimpleNamespace
import numpy as np
import pytest
import test_cr12_layout_b_integration as layout
from _cr12_surface_contract import CONFIG, INPUT, ROOT, TASK_SOURCE, controlled_initial, natural_record
from _cr12_m2_a_representative import contract_from_record, verify_inputs
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_bounded_continuous_training import BoundedTrainingEpisode
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from review_cr12_surface_results import final_targets


def generate(name,tmp,count=None,seed=None):
    output=tmp/'view.csv'
    manifest=tmp/'meta.json'
    args=[sys.executable,'-B',str(CONFIG.parents[1]/'generate_mesh_viewpoint_csv.py'),'--scenario_config',
          str(TASK_SOURCE/'configs/scenarios'/name),'--output_csv',str(output),'--output_json',str(manifest)]
    for k,v in (('--num_viewpoints',count),('--seed',seed)):
        if v is not None:args.extend([k,str(v)])
    subprocess.run(args,cwd=ROOT,check=True,capture_output=True)
    return output.read_text(),json.loads(manifest.read_bytes())


@pytest.mark.parametrize(('cfg','csv_name'),[
    ('generate_cr12_skin_region_v1.yaml','cr12_skin_pool_v1.csv'),
    ('generate_cr12_skin_supplement_v1.yaml','cr12_skin_supplement_v1.csv'),
    ('generate_component_mesh_jittered_viewpoints.yaml','component_mesh_jittered_n50.csv')])
def test_regenerate_frozen_rows(cfg,csv_name,tmp_path):
    rows,m=generate(cfg,tmp_path)
    assert rows==(TASK_SOURCE/'configs/viewpoints'/csv_name).read_text()
    if m['sampling_mode']=='visible_skin_region':
        for row in m['generation_stats']['candidates']:
            center=row['rays'][4]
            assert center['panel'] and center['in_range'] and center['z_m']==pytest.approx(.3,abs=1e-7)


def test_cardinality_seed(tmp_path):
    name='generate_cr12_skin_region_v1.yaml'
    a,_=generate(name,tmp_path,5,27)
    assert len(list(csv.DictReader(a.splitlines())))==5
    assert a==generate(name,tmp_path,5,27)[0]
    assert a!=generate(name,tmp_path,5,28)[0]


def test_frozen_n4_fk_rays_and_pair_inventory():
    from _cr12_transport_envelope import DEFAULT_URDF
    import _cr12_pose_control as pc
    from _cr12_mobile_base import se2_pose
    scene=load_training_scenario(CONFIG/'execution.json',240)
    directory=TASK_SOURCE/'configs/viewpoints'
    def rows(name):
        with (directory/name).open() as stream:
            return list(csv.DictReader(stream))
    combined=rows('cr12_skin_all32_v1.csv')
    originals=rows('cr12_skin_pool_v1.csv')+rows('cr12_skin_supplement_v1.csv')
    assert combined==[dict(row,id=str(i)) for i,row in enumerate(originals)] and len(combined)==32
    assert final_targets(scene)==json.loads((CONFIG/'final_targets.json').read_bytes())
    rows=json.loads((CONFIG/'pair_inventory.json').read_bytes())
    assert len(rows)==12
    assert {(r['robot_id'],r['task_id']) for r in rows}=={(r,t) for r in range(3) for t in range(4)}
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    for row in rows:
        r,t=row['robot_id'],row['task_id']
        assert row['experiment_permitted']==scene.legal_pair(r,t)
        if scene.legal_pair(r,t):
            assert row['ideal_a2']['passed']
            base=se2_pose(*scene.station(r,t))
            ee=model.forward(np.array(scene.endpoint_seeds[r,t]),base)['link_6']
            p,a=pc.pose_error(pc.scanner_from_ee(ee),scene.world_goal(t))
            assert p<=pc.POSITION_TOLERANCE and a<=pc.ANGLE_TOLERANCE
    for t in (1,2):
        initial=controlled_initial(t)
        assert initial['q']==list(scene.endpoint_seeds[1,t]) and initial['dq']==[0.]*6


def test_natural_selection_and_actual_policy_projection(tmp_path):
    record=natural_record(INPUT,ROOT/'logs/scan_assignment/cpu_surface_loader',240,3000.,4500.)
    verify_inputs(record)
    contract=contract_from_record(json.loads(json.dumps(record)))
    assert [contract.measurement_profile,contract.rgb_output,contract.scan_contract,contract.off_policy]==[
        'trackscan_sharp49_ideal_v1','owned_drawable_rgbd_v1','rgbd_pointcloud_v1','accepted_window_v1']
    assert contract.METHOD=='nearest' and contract.profile_manifest()['training'] is False
    assert contract.TASK_EXECUTION_SECONDS[0]==3000. and contract.LIMITS['owned_tree_s']==4500.
    assert record['wait_policy']=='fixed_8s_active_scope_v1'
    scene=contract.scenario
    f=layout.Fixture(scenario=scene)
    try:
        emitted={}
        runtime=SimpleNamespace(bridge=f.bridge,event=lambda name,**kw:emitted.update(kw),
            nearest_reward_path=tmp_path/'nearest_reward.jsonl',slots=[SimpleNamespace(sample=v) for v in f.samples(1)])
        contract.initial_open(runtime)
        assert json.loads(runtime.nearest_reward_path.read_text())['actual_task_ids']==list(range(4))
        assert emitted['actual']==[3,4] and emitted['mask_shape']==[1,10,301]
        assert [np.flatnonzero(v).tolist() for v in emitted['legal_tasks_by_robot']]==[[0,3],[1,2],[2,3]]
    finally:
        f.close()
    f=layout.Fixture(scenario=scene)
    try:
        episode=BoundedTrainingEpisode(f.bridge,capacity=PolicyCapacity(10,300),taskset_id=scene.taskset_sha256,samples=f.samples(1))
        mask=episode.current.policy_action_mask[0]
        assert not mask[3:].any() and not mask[:3,4:300].any() and mask[:3,300].all()
        assert episode.current.decision_valid_mask[0,:,0].tolist()==[True]*3+[False]*7
    finally:
        f.close()
    for completions,timeout,expected in ((4,None,True),(2,{'source_step':240},False),(2,None,False)):
        bridge=SimpleNamespace(finished=True,administrative_horizon=timeout,counts={'completion_count':completions})
        assert contract.park_after_delivery(SimpleNamespace(bridge=bridge),{'terminal':True})==expected


def test_surface_binding_reaches_each_camera_owner(monkeypatch,tmp_path):
    import threading
    from _cr12_surface_contract import SurfaceContract
    from _cr12_multi_robot_runtime import MultiRobotRuntime
    from _cr12_multi_robot_camera import MultiRobotCameraTeam
    import _cr12_camera_mount as mount
    from run_cr12_isolated_camera import CameraRuntime
    contract=SurfaceContract(240)
    owners={r:SimpleNamespace() for r in range(3)}
    monkeypatch.setattr(mount,'create_camera_only',lambda stage,info,cfg:dict(camera_prim=info['path']))
    monkeypatch.setattr(MultiRobotCameraTeam,'prepare',lambda paths,**kw:SimpleNamespace(owners=owners,isolation=paths))
    runtime=SimpleNamespace(profile=contract,scenario=contract.scenario,camera_team=None,robot_ids=range(3),
        context=dict(robots=[dict(info=dict(path=f'/World/CR12_{r}/link_6/SingleViewCamera')) for r in range(3)]),
        _main_thread=threading.get_ident(),event=lambda *a,**kw:None,output_dir=tmp_path,clock=lambda:None)
    MultiRobotRuntime.prepare_camera(runtime,None)
    assert (runtime.camera_config.resolution,runtime.camera_config.near_m,runtime.camera_config.far_m)==((640,480),.01,10.)
    assert runtime.camera_config.horizontal_fov_deg==pytest.approx(61.9275,abs=.0001)
    for owner in owners.values():
        assert (owner.measurement_profile,owner.rgb_output,owner.scan_contract)==(
            'trackscan_sharp49_ideal_v1','owned_drawable_rgbd_v1','rgbd_pointcloud_v1')
    warmed=[]
    monkeypatch.setattr(CameraRuntime,'warmup_before_binding',lambda context,owner:warmed.append((context.folder.name,owner)))
    contract.warmup_natural_cameras(runtime)
    assert warmed==[(f'r{r}',owners[r]) for r in range(3)]
