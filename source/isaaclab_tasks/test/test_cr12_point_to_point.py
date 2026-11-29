"""CPU-only checks for the bounded CR12 planar route and its preparation dependencies."""
from _cr12_point_to_point import select
from _cr12_surface_contract import CONFIG
from prepare_cr12_execution_domain import DEFAULT_SEARCH, TASK_SOURCE, prepare, read


def test_roadmap_endpoints_and_search_scope():
    config=read(CONFIG/'route_planner.json')
    bounds=[[-1,-1,0],[1,1,2]]
    a,b=[-2.2,0,.053,-.4],[2.2,0,.053,.6]
    route=select(a,b,bounds,[],config,8)
    assert route['selection']=='detour'
    assert route['waypoints'][0]==a and route['waypoints'][-1]==b
    assert route['length_m']>4.4
    assert select(a,[-2.2,1,.053,.6],bounds,[],config,8)['selection']=='direct'
    assert select(a,b,bounds,[[b[0],b[1],.68]],config,8)['selection']=='goal_blocked'
    assert select(a,b,bounds,[],dict(config,roadmap_corner_offset_m=20.),8)['selection']=='no_roadmap_path'


def test_route_dependencies_invalidate_only_plan_cache(tmp_path):
    config=read(CONFIG/'route_planner.json')
    csv=TASK_SOURCE/'configs/viewpoints/cr12_skin_s1_examples_v1.csv'
    search=dict(DEFAULT_SEARCH,lateral=[-.15],angles=[0],reaches=[.80])
    results=[]
    for i,cfg in enumerate((config,dict(config,roadmap_corner_offset_m=.41))):
        out=tmp_path/str(i)
        prepare(csv,CONFIG/'scene.json',out,tmp_path/'cache',search,[(2,0)],route_config=cfg)
        results.append(read(out/'preparation.json'))
    assert results[0]['dependency_id']!=results[1]['dependency_id']
    assert results[1]['tasks'][0]['counts']['ik_cache_hits']==1
