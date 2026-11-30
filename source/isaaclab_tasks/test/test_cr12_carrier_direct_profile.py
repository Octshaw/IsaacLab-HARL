"""Configuration and instance boundaries for the shared CR12 Carrier contract (CPU)."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ENV = Path(__file__).resolve().parents[3] / 'scripts/environments'
sys.path.insert(0, str(ENV))
from _cr12_speed_integration import CONFIG, freeze_carrier, motion_config, work_for


def test_shared_profile_is_snapshotted_and_number_independent():
    profile = json.loads((CONFIG / 'cr12_carrier_direct_v1.json').read_bytes())
    frozen = freeze_carrier(profile)
    cfg = motion_config(frozen)
    scene = SimpleNamespace(carrier_profile_bytes=frozen, work_motion=cfg,
                            shared_work_items=tuple(cfg['profiles']['work'].items()))
    profile['carrier_acceleration_m_s2'] = 0.15
    assert freeze_carrier(profile) != frozen
    assert 'robot_profile' not in cfg
    for robot in range(10):
        assert work_for(scene, robot)['carrier_acceleration_m_s2'] == 0.20
    work_for(scene, 9)['carrier_acceleration_m_s2'] = 1
    assert work_for(scene, 9)['carrier_acceleration_m_s2'] == 0.20
    historical = SimpleNamespace(work_motion=motion_config())
    assert work_for(historical, 0)['carrier_acceleration_m_s2'] == 0.04


@pytest.mark.parametrize('invalid', [None, float('inf'), float('nan'), True, 0, -1])
def test_invalid_direct_budget(invalid):
    profile = json.loads((CONFIG / 'cr12_carrier_direct_v1.json').read_bytes())
    profile['input_linear_acceleration_m_s2'] = invalid
    with pytest.raises(ValueError, match='Carrier motion profile'):
        freeze_carrier(profile)
