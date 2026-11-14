"""One fixed CPU design candidate; not an enabled mobile runtime profile."""
from __future__ import annotations

import copy

SCHEMA = 'cr12_body_fixed_transport_envelope_cpu_v1'
IDENTITY = 'cr12_fixed_lift0_visual_box_v1'
FRAME = 'agv'
_CANDIDATE = {
    'schema': SCHEMA, 'name': 'strict_body_xy', 'geometry_identity': IDENTITY,
    'frame': FRAME, 'units': 'm', 'production_enabled': False,
    'bounds_B_m': {'lower': [-.527, -.430000031, -.053],
                   'upper': [.527, .43000006104, 3.30]},
    'fixed_internal_margin_m': 0., 'moving_internal_margin_m': .020,
    'numerical_tolerance_m': 1e-10,
    'ground_z_B_m': -.053,
    'sources': {
        'xy': 'original agv visual union collision mesh after .001 scale; not merged agv COM or whole robot',
        'z_lower': 'nominal flat ground minus fixed root height .053 m',
        'z_upper': 'zero-pose modeled top Bz=3.2198079834 m plus .020 m, rounded upward to .1 m',
        'moving_margin': '20 mm engineering spatial reserve; not calibrated dynamic or tracking qualification',
        'fixed_margin': 'fixed geometry defines body outline; no impossible positive inward requirement',
    },
    'unmodeled': ['physical cables or covers absent from source meshes', 'unknown real attachments'],
    'dynamic_qualification': 'NOT_ESTABLISHED',
}


def candidate_manifest(name='strict_body_xy'):
    if name == 'integrated_demo':
        value=copy.deepcopy(_CANDIDATE);value['name']=name;value['bounds_B_m']['upper'][0]=1.05
        value['production_enabled']=True
        value['sources']['x_upper']='Reviewed integrated demo source geometry and retained 20mm moving reserve'
        return value
    if name != _CANDIDATE['name']:
        raise ValueError('Only the frozen strict_body_xy CPU candidate exists')
    return copy.deepcopy(_CANDIDATE)


def validate_candidate(value):
    """Reject numerical/type/schema changes, including bool-as-number values."""
    def equal(actual, expected):
        if type(actual) is not type(expected):
            return False
        if isinstance(expected, dict):
            return actual.keys() == expected.keys() and all(equal(actual[k], v) for k,v in expected.items())
        if isinstance(expected, list):
            return len(actual) == len(expected) and all(equal(a,b) for a,b in zip(actual,expected))
        return actual == expected
    if not equal(value, candidate_manifest(value.get('name') if isinstance(value,dict) else None)):
        raise ValueError('Envelope differs from the frozen review-only candidate; it cannot grow with q')

