"""CPU regressions for the supplemental bound-transport route."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'scripts/environments'))
from _cr12_route_refinement import egress_prefix
from _cr12_route_admission import TeamRouteAdmission


@pytest.mark.parametrize('points,expected', [
    ([(0,0),(.6,0),(1.2,0),(2,1)], True),
    ([(.7,0),(-.8,0),(2,0)], 'inward_prefix'),
    ([(.5,0),(1.2,0),(-1.2,0)], 'reentered_disk'),
    ([(.4,0),(1.2,0),(1,0)], 'reentered_disk'),
    ([(0,0),(1,0)], 'no_exit_from_start_disk'),
    ([(2,0),(3,0)], 'no_exit_from_start_disk'),
])
def test_segment_topology(points,expected):
    record=egress_prefix(points,[0,0,.5],.5)
    assert (record['passed'] if expected is True else record['reason'])==expected


def test_quantization_bound_applies_only_before_exit():
    eps=np.finfo(np.float32).eps
    assert egress_prefix([(.5,0),(.5-eps,0),(2,0)],[0,0,.5],.5,position_error=eps)['passed']
    assert not egress_prefix([(.5,0),(1+eps,0),(1-eps,0)],[0,0,.5],.5,position_error=eps)['passed']
    with pytest.raises(ValueError):
        egress_prefix([(.5,0),(2,0)],[0,0,.5],.5,position_error=np.nan)


@pytest.mark.parametrize('phase,departed,kind,reasons,blockers', [
    ('CLAIMED',True,'start_blocked',['peer'],[1]),
    ('WAIT_CONTINUATION_ROUTE',False,'start_blocked',['peer'],[1]),
    ('WAIT_CONTINUATION_ROUTE',True,'goal_blocked',['peer'],[1]),
    ('WAIT_CONTINUATION_ROUTE',True,'start_blocked',['peer'],[1,2]),
    ('WAIT_CONTINUATION_ROUTE',True,'start_blocked',['workpiece'],[1]),
    ('WAIT_CONTINUATION_ROUTE',True,'start_blocked',['peer','coordinate_domain'],[1]),
])
def test_unsupported_refusal_has_no_supplement(phase,departed,kind,reasons,blockers):
    runtime=SimpleNamespace(_handoff_active=True,servo_team=object())
    slot=SimpleNamespace(phase=phase,requests_started=2,continuation_wait={'after_departure':departed})
    assert TeamRouteAdmission(runtime).egress_candidate(slot,dict(selection=kind,blockers=reasons),
                                                         blockers,first_attempt=True) is None


def test_lightweight_route_evidence_preserves_source_and_detour():
    from _cr12_lightweight_recording import project
    source='START_OVERLAP_EGRESS'
    plan=dict(metrics=dict(carrier_input={},float32_metrics={},submissions=3,target_sha256='cpu'),
              scenario=dict(carrier_profile='cpu'),point_to_point=dict(selection='detour'))
    row=project(dict(event='m2_route_begin',candidate_source=source,isolated_start_peer=1,plan=plan))
    assert row['candidate_source']==source and row['isolated_start_peer']==1
    assert row['motion']['path']['selection']=='detour'
    assert project(dict(event='route_egress_validation',reason='goal_blocked'))['reason']=='goal_blocked'


@pytest.mark.parametrize('disks', [[[0.,0.,np.nan]], [[0.,0.]], [[0.,0.,1.],[.2,0.,1.]]])
def test_untraceable_disk_set_fails_closed(disks):
    slot=SimpleNamespace(robot=0, phase='WAIT_CONTINUATION_ROUTE',requests_started=2,
                         continuation_wait={'after_departure':True},sample={'clock':[12,.1]},source_valid=True)
    peers=[SimpleNamespace(robot=i+1,sample=slot.sample,source_valid=True) for i in range(len(disks))]
    runtime=SimpleNamespace(_handoff_active=True,servo_team=object(),slots=[slot,*peers],
                            _check_continuation_route_wait=lambda slot:None)
    route=dict(selection='start_blocked',blockers=['peer'],peer_disks=disks,start=[0.,0.,0.,0.],base_radius_m=.5)
    assert TeamRouteAdmission(runtime).egress_candidate(slot,route,[1],first_attempt=True) is None
