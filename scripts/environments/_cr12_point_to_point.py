"""Direct-first planar route selection for the CR12 transport compiler."""
from functools import lru_cache
from itertools import combinations, product
import hashlib
import json
import math
from pathlib import Path

import networkx as nx
import numpy as np

from _cr12_transport_path import _point_segment_distance, _segment_box_distance
from _cr12_transport_envelope_contract import candidate_manifest

CONFIG = Path(__file__).parent/'configs/cr12_m3n4_surface_v1/route_planner.json'


class RouteUnavailable(ValueError):
    def __init__(self, route):
        self.route=route
        super().__init__(f"Point-to-point path unavailable: {route['selection']} {route.get('blockers',route['direct_blockers'])}")


@lru_cache(maxsize=8)
def settings(raw):
    value=json.loads(raw)
    if (value['schema']!='cr12_point_to_point_v1' or value['algorithm']!='networkx.dijkstra_path'
            or value['networkx_version']!=nx.__version__ or not math.isfinite(value['roadmap_corner_offset_m'])
            or value['roadmap_corner_offset_m']<0):
        raise ValueError('Unsupported CR12 route planner selection or installed version')
    return value


def geometry_indices(size, path=None):
    """Use the existing 40-step screen and include both sides of each interior join."""
    indices={size-1,*range(0,size,40)}
    if path is not None:
        junction=0
        for steps in path['segment_intervals'][:-1]:
            junction+=steps
            indices.update((junction-1,junction,junction+1))
    return indices


def base_radius():
    box=candidate_manifest()['bounds_B_m']
    return math.hypot(*(max(abs(box['lower'][i]),abs(box['upper'][i])) for i in range(2)))


@lru_cache(maxsize=1)
def collider_corners():
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_transport_envelope import DEFAULT_URDF
    return [(shape['body'],np.array(list(product(*zip(shape['local_bbox_min'],shape['local_bbox_max'])))))
            for shape in load_accepted_inputs(DEFAULT_URDF)['colliders']]


def measured_disk(sample):
    """Planning footprint of one measured robot, in the WORLD xy plane."""
    from _cr12_pose_control import scanner_from_ee
    poses = sample['body_poses']
    center = np.asarray(poses['agv'])[:2, 3]
    radius = base_radius()
    for body, corners in collider_corners():
        transform = np.asarray(poses[body])
        points = corners @ transform[:2, :3].T + transform[:2, 3]
        radius = max(radius, float(np.linalg.norm(points - center, axis=1).max()))
    scanner = scanner_from_ee(np.asarray(poses['link_6']))
    return [*center, max(radius, float(np.linalg.norm(scanner[:2, 3] - center)))]


def peer_disks(samples, robot):
    return [measured_disk(sample) for index, sample in enumerate(samples) if index != robot]


def select(start,end,bounds,peers,config,domain_m):
    """Roadmap vertices are scene geometry. Search and predecessor selection belong to NetworkX."""
    radius=base_radius()
    lo,hi=bounds
    a,b=tuple(start[:2]),tuple(end[:2])
    def blockers(x,y):
        hits=[]
        if _segment_box_distance(x,y,lo,hi)<=radius:
            hits.append('workpiece')
        if any(_point_segment_distance(p,x,y)<=radius+p[2] for p in peers):
            hits.append('peer')
        if any(abs(v)>=domain_m for point in (x,y) for v in point):
            hits.append('coordinate_domain')
        return hits
    direct=blockers(a,b)
    info=dict(planner=config['algorithm'],version=nx.__version__,config_sha256=hashlib.sha256(
        json.dumps(config,sort_keys=True).encode()).hexdigest(),start=list(start),goal=list(end),
        workpiece_bounds=np.asarray(bounds).tolist(),peer_disks=np.asarray(peers).tolist(),base_radius_m=radius,
        direct_blockers=direct)
    if not direct:
        points=[a,b]
    else:
        for name,point in (('start',a),('goal',b)):
            problems=blockers(point,point)
            if problems:
                return dict(info,selection=name+'_blocked',blockers=problems,waypoints=[])
        padding=config['roadmap_corner_offset_m']
        boxes=[(lo,hi,radius)]+[(p,p,radius+p[2]) for p in peers]
        nodes=[a,b]
        for lower,upper,r in boxes:
            d=r+padding
            nodes.extend(p for p in product((lower[0]-d,upper[0]+d),(lower[1]-d,upper[1]+d))
                         if not blockers(p,p))
        graph=nx.Graph()
        graph.add_nodes_from(nodes)
        for x,y in combinations(graph.nodes,2):
            if not blockers(x,y):
                graph.add_edge(x,y,weight=math.dist(x,y))
        try:
            points=nx.dijkstra_path(graph,a,b,weight='weight')
        except nx.NetworkXNoPath:
            return dict(info,selection='no_roadmap_path',waypoints=[])
    lengths=[math.dist(x,y) for x,y in zip(points,points[1:])]
    total=sum(lengths)
    yaw=(end[3]-start[3]+math.pi)%(2*math.pi)-math.pi
    waypoints=[list(start)]
    for i,p in enumerate(points[1:-1],1):
        waypoints.append([*p,start[2],start[3]+yaw*sum(lengths[:i])/total])
    waypoints.append(list(end))
    return dict(info,selection='detour' if direct else 'direct',waypoints=waypoints,length_m=total)
