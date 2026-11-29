"""Explicit ideal scanner selection. Legacy scans carry no measurement profile."""
from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path
import numpy as np

NAME = 'trackscan_sharp49_ideal_v1'


@lru_cache(maxsize=1)
def profile(name=NAME):
    if name != NAME:
        raise ValueError('Unknown scanner measurement profile')
    data = json.loads((Path(__file__).with_name('configs')/(NAME+'.json')).read_bytes())
    if data['name'] != name:
        raise ValueError('Measurement profile identity differs')
    return data


def configure(camera, name):
    params = profile(name)['derived_simulation_parameter']
    near,far = profile(name)['simulation_assumption']['render_clipping_range_m']
    return replace(camera, resolution=tuple(params['resolution']),horizontal_fov_deg=params['horizontal_fov_deg'],
                   near_m=near,far_m=far)


def measured(depth, render_valid, name):
    data = profile(name)
    low,high = data['derived_simulation_parameter']['measurement_depth_range_m']
    valid = render_valid & (depth>=low) & (depth<=high)
    return valid, dict(measurement_profile=name,measurement_depth_min_m=low,measurement_depth_max_m=high,
        measurement_filter='render valid AND inclusive axial Z in measurement interval, metres',
        effective_point_count=int(np.count_nonzero(valid)),near_excluded=int(np.count_nonzero(render_valid & (depth<low))),
        far_excluded=int(np.count_nonzero(render_valid & (depth>high))),raw_invalid=int(depth.size-np.count_nonzero(render_valid)),
        model=data)
