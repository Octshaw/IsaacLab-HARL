"""Real stopped USD composition and representative profile selection, without Kit."""
import os
import subprocess
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
from _cr12_m2_a_representative import RepresentativeContract
from _cr12_r4_d1_representative import D1Representative, digest
from _cr12_r7_d1_k1 import D1K1Representative, K0, K1


def test_only_one_composed_stiffness_changes():
    # Other CPU fixtures install process-wide import guards for pxr.
    subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve())],check=True)


def check_stopped_stage():
    usd=next((Path(sys.prefix)/'Lib/site-packages/isaacsim/extscache').glob('omni.usd.libs-*'))
    sys.path.insert(0,str(usd))
    with os.add_dll_directory(str(usd/'bin')):
        from pxr import Usd, UsdPhysics
        from _cr12_multi_robot_scene import author_mounted_scene
        from _cr12_mounted_transfer_scene import ASSET
        stage=Usd.Stage.CreateInMemory()
        contract=D1K1Representative()
        team=author_mounted_scene(stage,scenario=contract.scenario)
        layer=stage.GetRootLayer().ExportToString()
        asset=digest(ASSET)
        def properties():
            return {str(a.GetPath()):str(a.Get()) for p in stage.Traverse() for a in p.GetAttributes()
                    if p.IsA(UsdPhysics.Joint) or any(tag in a.GetName() for tag in ('mass','Inertia','centerOfMass','principalAxes'))}
        before=properties()
        evidence=contract.apply_representative_stiffness(stage,team,SimpleNamespace(_armed=False,sim_view=None))
        after=properties()
        assert before.keys()==after.keys()
        assert [path for path in after if before[path]!=after[path]]==[evidence['property_paths'][1]]
        assert evidence['property_paths'][1].startswith('/World/CR12_1/')
        assert np.allclose(np.degrees(evidence['after_Nm_per_degree']),[200,300,200])
        assert stage.GetRootLayer().ExportToString()==layer and digest(ASSET)==asset
        assert [c['selected_pd']['stiffness'] for c in team['robots']]==[K0,K1,K0]
        assert not hasattr(RepresentativeContract(),'apply_representative_stiffness')
        assert not hasattr(D1Representative(),'apply_representative_stiffness')
        assert contract.apply_representative_drive.__func__ is D1Representative.apply_representative_drive


if __name__=='__main__':
    check_stopped_stage()
