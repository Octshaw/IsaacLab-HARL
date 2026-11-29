"""Arm-only gravity selection on the composed Stage and its mounted Tensor views."""
import json
from pathlib import Path
import numpy as np

CONFIG=Path(__file__).with_name('configs')/'cr12_r6d_arm_link_gravity_disabled_v1.json'
ATTR='physxRigidBody:disableGravity'

def load(p):
    return json.loads(p.read_bytes())

def selection(stage,team):
    from pxr import UsdPhysics
    groups=[]
    for ctx in team['robots']:
        info=ctx['info']
        paths=info['body_paths']
        assert set(paths)=={'agv',*(f'link_{i}' for i in range(1,7))}
        chosen=[]
        for i,name in enumerate(load(CONFIG)['joints'],1):
            joint=UsdPhysics.RevoluteJoint(stage.GetPrimAtPath(info['joint_paths'][name]))
            child=[str(x) for x in joint.GetBody1Rel().GetTargets()]
            parent=[str(x) for x in joint.GetBody0Rel().GetTargets()]
            assert parent==[paths['agv' if i==1 else f'link_{i-1}']] and child==[paths[f'link_{i}']]
            assert stage.GetPrimAtPath(child[0]).HasAPI(UsdPhysics.RigidBodyAPI)
            chosen.extend(child)
        for frame,owner in [('scanner','link_6'),('base_link','agv'),('elevate','agv')]:
            prim=stage.GetPrimAtPath(info['frame_paths'][frame])
            while prim and not prim.HasAPI(UsdPhysics.RigidBodyAPI):
                prim=prim.GetParent()
            assert prim and str(prim.GetPath())==paths[owner]
        groups.append(chosen)
    assert len({p for group in groups for p in group})==18
    return groups

def apply_gravity(stage,team):
    from pxr import Sdf,Usd,UsdPhysics
    groups=selection(stage,team)
    prims={str(p.GetPath()):p for p in stage.Traverse() if p.HasAPI(UsdPhysics.RigidBodyAPI)}
    def flags():
        return {key:p.GetAttribute(ATTR).Get() for key,p in prims.items()}
    def scenes():
        return {str(p.GetPath()):[list(UsdPhysics.Scene(p).GetGravityDirectionAttr().Get()),
                                  float(UsdPhysics.Scene(p).GetGravityMagnitudeAttr().Get())]
                for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)}
    before,global_before=flags(),scenes()
    with Usd.EditContext(stage,stage.GetSessionLayer()):
        for group in groups:
            for path in group:
                assert not before[path]
                attr=prims[path].CreateAttribute(ATTR,Sdf.ValueTypeNames.Bool,custom=False)
                assert attr.Set(True)
                assert attr.GetPropertyStack(Usd.TimeCode.Default())[0].layer==stage.GetSessionLayer()
    after=flags()
    changed={p for p in before if before[p]!=after[p]}
    assert changed==set(sum(groups,[])) and all(after[p] is True for p in changed)
    assert global_before==scenes()
    return dict(groups=groups,before=before,after=after,global_scene=global_before,session=stage.GetSessionLayer().identifier)

def native_readback(runtime):
    grav=runtime.sim_view.get_gravity()
    world=[float(grav[i]) for i in range(3)]
    rows=[]
    for slot,ctx in zip(runtime.slots,runtime.context['robots']):
        a=slot.adapter
        names=list(a.articulation.shared_metatype.link_names)
        bits=np.asarray(a.articulation.get_disable_gravities()).copy().reshape(-1)
        carrier=np.asarray(a.raw_carrier.get_disable_gravities()).copy().reshape(-1)
        row=dict(names=names,flags=bits.tolist(),carrier=carrier.tolist(),carrier_path=ctx['carrier_path'])
        rows.append(row)
    receipt=dict(global_gravity=world,robots=rows,reference=getattr(getattr(runtime,'motion',None),'sha','ACTUAL_START_PENDING'))

    np.testing.assert_allclose(world,[0.,0.,-9.81],atol=.001,rtol=0)
    for ctx,group,row in zip(runtime.context['robots'],runtime.gravity_usd['groups'],rows):
        paths=ctx['info']['body_paths']
        assert set(row['names'])==set(paths)
        assert row['flags']==[int(paths[n] in group or bool(runtime.gravity_usd['before'][paths[n]])) for n in row['names']]
        assert row['carrier']==[int(bool(runtime.gravity_usd['before'][row['carrier_path']]))]
    return receipt
