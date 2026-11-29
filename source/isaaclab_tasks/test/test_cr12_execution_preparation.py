"""S1 CPU checks using the CSV reader, IK, route compiler, ideal A2 and consumer."""
import csv
import json
from pathlib import Path

import numpy as np

from prepare_cr12_execution_domain import DEFAULT_SEARCH, prepare, read
from _cr12_surface_contract import CONFIG, PREPARED, REVIEWED, ROOT, TASK_SOURCE, natural_record
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_m2_a_representative import contract_from_record, verify_inputs


def test_csv_preparation_and_plan_reuse(tmp_path):
    with (TASK_SOURCE/'configs/viewpoints/cr12_skin_s1_examples_v1.csv').open() as stream:
        samples=list(csv.DictReader(stream))
    cache=tmp_path/'library'
    def run(label,indices,search,scene=CONFIG/'scene.json'):
        folder=tmp_path/label
        folder.mkdir()
        csv_path=folder/'viewpoints.csv'
        with csv_path.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=samples[0])
            writer.writeheader()
            writer.writerows(dict(samples[index],id=t) for t,index in enumerate(indices))
        target=len(indices)-1
        doc=prepare(csv_path,scene,folder,cache,search,[(2,target)])
        replay=load_training_scenario(folder/'execution.json',120)
        assert replay.task_count==len(indices)
        info=read(folder/'preparation.json')
        return doc,info,info['tasks'][0]['pairs']['2']
    initial,source,leg=run('one',[3],DEFAULT_SEARCH)
    assert leg['a2_steps']>0 and not leg['reused']
    duplicate,other,again=run('two',[1,3],DEFAULT_SEARCH)
    assert again['reused'] and duplicate['pairs'][0]['task_id']==1
    assert duplicate['pairs'][0]['world_goal_sha256']==initial['pairs'][0]['world_goal_sha256']
    assert (tmp_path/'two/r2_t1.npz').exists()
    assert source['dependency_id']==other['dependency_id']
    changed,different,missing=run('changed_goal',[1],DEFAULT_SEARCH)
    assert changed['pairs']==[] and missing['status']=='NO_PLAN_IN_BOUNDED_SEARCH'
    assert source['tasks'][0]['scanner_world']!=different['tasks'][0]['scanner_world']
    # Empty station range is an explicit offline resource choice.
    _,limited,missing=run('different_range',[3],dict(DEFAULT_SEARCH,angles=[]))
    assert missing['status']=='NO_PLAN_IN_BOUNDED_SEARCH' and limited['dependency_id']!=source['dependency_id']
    moved=read(CONFIG/'scene.json')
    moved['robots'][2]['initial_station'][0]+=.1
    new_scene=tmp_path/'moved.json'
    new_scene.write_text(json.dumps(moved))
    _,new,moved_pair=run('moved_start',[3],DEFAULT_SEARCH,new_scene)
    assert source['dependency_id']!=new['dependency_id'] and not moved_pair.get('reused')
    assert new['tasks'][0]['counts']['ik_cache_hits']>0


def test_selected_natural_input_and_preserved_plans():
    from _cr12_surface_contract import SurfaceContract
    record=natural_record(PREPARED,ROOT/'logs/scan_assignment/s1_cpu_loader',240,400.,600.)
    verify_inputs(record)
    c=contract_from_record(json.loads(json.dumps(record)))
    old=SurfaceContract(240,input_path=REVIEWED)
    assert c.c1_robots==old.c1_robots and c.frame_pose_guard==old.frame_pose_guard
    assert c.settings['capacity']==[10,300] and c.scenario.task_count==4
    assert c.scenario.planning_policy.identity()==old.scenario.planning_policy.identity()
    assert set(c.scenario.endpoint_seeds)==set(old.scenario.endpoint_seeds)
    for r,t in c.scenario.endpoint_seeds:
        np.testing.assert_array_equal(c.scenario.world_goal(t),old.scenario.world_goal(t))
        if (r,t) not in ((0,0),(2,3)):
            assert c.scenario.station(r,t)==old.scenario.station(r,t)
            assert c.scenario.endpoint_seeds[r,t]==old.scenario.endpoint_seeds[r,t]
