"""Stopped, fully composed Layout-B Stage and the representative launch consumer."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))


def test_composed_c1():
    subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve())],check=True)


def check_composition():
    from _cr12_m2_b_c1 import C1Representative
    from _cr12_multi_robot_scene import author_mounted_scene
    from _cr12_mounted_transfer_scene import selected_configuration
    usd = next((Path(sys.prefix)/'Lib/site-packages/isaacsim/extscache').glob('omni.usd.libs-*'))
    sys.path.insert(0, str(usd))
    with os.add_dll_directory(str(usd/'bin')):
        from pxr import Usd, UsdPhysics
        contract = C1Representative()
        stage = Usd.Stage.CreateInMemory()
        team = author_mounted_scene(stage, scenario=contract.scenario)
        def properties():
            return {str(a.GetPath()):str(a.Get()) for p in stage.Traverse() for a in p.GetAttributes()
                    if p.IsA(UsdPhysics.Joint) or any(s in a.GetName() for s in ('mass','Inertia','centerOfMass','principalAxes'))}
        before = properties()
        root = stage.GetRootLayer().ExportToString()
        overlay = contract.apply_c1(stage, team, SimpleNamespace(_armed=False,sim_view=None))
        after = properties()
        paths = [p['path'] for p in overlay['properties']]
        assert after.keys()==before.keys() and {k for k in before if before[k]!=after[k]} == set(paths)
        assert len(paths)==3 and all(p.startswith('/World/CR12_1/') for p in paths)
        assert [p['after'] for p in overlay['properties']] == pytest.approx([150,60,math.radians(300)])
        assert all(p['strongest_layer']==overlay['session'] for p in overlay['properties'])
        assert stage.GetRootLayer().ExportToString()==root
        baseline, _ = selected_configuration()
        for i, ctx in enumerate(team['robots']):
            force = [20,150,60,10,10,5] if i==1 else baseline['effort_limits']
            kp = [200,4000,2000,300,1000,150] if i==1 else baseline['stiffness']
            assert list(ctx['configuration'].EFFORT_LIMITS)==ctx['selected_pd']['effort_limits']==force
            assert ctx['selected_pd']['stiffness']==kp and ctx['selected_pd']['damping']==baseline['damping']


def test_fresh_consumer(tmp_path, monkeypatch):
    import _cr12_m2_b_c1 as c1
    import _cr12_m2_a_representative as m2
    from _cr12_demo_spec import contract_from_frozen
    monkeypatch.setattr(c1, 'C1_GROUP', str(tmp_path))
    record = json.loads(m2.prepare(c1=True).read_bytes())
    contract = contract_from_frozen(record)
    assert type(contract) is c1.C1Representative and not hasattr(contract,'apply_representative_drive')
    assert not hasattr(m2.RepresentativeContract(),'apply_c1')
    assert record['profile']==json.loads(json.dumps(m2.RepresentativeContract().profile_manifest()))
    spec = json.loads(m2.MAP.read_bytes())
    assert spec['pairs']==[record['pair']] and (record['pair']['robot_id'],record['pair']['task_id'])==(1,13)
    assert record['imaging']==contract.scenario._imaging['tasks'][13]
    assert record['c1_experiment']['parameters']==json.loads(subprocess.check_output(
        ['git','show','HEAD:'+c1.CONFIG.relative_to(ROOT).as_posix()],cwd=ROOT))
    with pytest.raises(ValueError,match='Ambiguous'):
        m2.contract_from_record(dict(record,drive_experiment={}))


if __name__=='__main__':
    check_composition()
