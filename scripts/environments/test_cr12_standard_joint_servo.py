"""CPU contract tests. Standalone Python has no Kit carb module."""
import ast
import sys
import unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import patch

import numpy as np
import torch

import _cr12_standard_joint_servo as servo


def original_method(path,cls,name,ns):
    tree=ast.parse(path.read_text(encoding='utf8'))
    base=next(node for node in tree.body if getattr(node,'name',None)==cls)
    method=next(node for node in base.body if getattr(node,'name',None)==name)
    code=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias('annotations')],level=0),method],type_ignores=[])
    exec(compile(ast.fix_missing_locations(code),str(path),'exec'),ns)
    return ns[name]


class FixtureView:
    def __init__(self):
        self.shared_metatype=SimpleNamespace(fixed_base=False,dof_names=servo.JOINT_NAMES[::-1])
        self.count=1
        self.gravity=np.arange(1,7,dtype=np.float32)*np.array([1,-1,1,-1,1,-1],np.float32)
        self.bad_read=False

    def get_gravity_compensation_forces(self):
        return np.r_[0.,0.,800.,0.,0.,0.,self.gravity[::-1]].astype(np.float32)[None,:]

    def set_dof_actuation_forces(self,data,indices):
        np.testing.assert_array_equal(indices,np.array([0],np.uint32))
        self.submitted=data.copy()

    def get_dof_actuation_forces(self):
        return self.submitted+int(self.bad_read)


class TestServo(unittest.TestCase):
    def test_frozen_nonzero_start_and_terminal_hold(self):
        import json
        from _cr12_mobile_base import se2_pose
        from _cr12_reselected_control import ActualStartReference
        from _cr12_pose_control import KinematicModel, scanner_from_ee
        from _cr12_asset_math import JOINT_LIMITS
        from _cr12_transport_envelope import DEFAULT_URDF
        folder=Path(__file__).parent/'configs/cr12_m3n4_surface_v1'
        pair=next(p for p in json.loads((folder/'s2a_execution.json').read_bytes())['pairs']
                  if (p['robot_id'],p['task_id'])==(1,1))
        q0=np.array(json.loads((folder/'s2a_departures.json').read_bytes())['r1_t2'])
        base=se2_pose(*pair['station_xyzyaw'])
        model=KinematicModel.from_derived_urdf(DEFAULT_URDF)
        seed=pair['endpoint_seed']
        goal=scanner_from_ee(model.forward(seed,base)['link_6'])
        seg=ActualStartReference(dict(q=q0,body_poses=model.forward(q0,base)),goal,model,np.array(JOINT_LIMITS),seed)
        np.testing.assert_array_equal(seg.q0,q0)
        for step in (1,seg.arc_steps//2,seg.arc_steps,seg.arc_steps+1,seg.total_steps):
            q,v=servo.reference(seg,step)
            np.testing.assert_array_equal(q,seg.joint(step))
            np.testing.assert_allclose(v*servo.DT,seg.joint(step)-seg.joint(step-1))
            if step>seg.arc_steps:
                np.testing.assert_array_equal(v,np.zeros(6))
                np.testing.assert_allclose(q,seed,atol=1e-6)

    def test_transaction(self):
        root=Path(__file__).resolve().parents[2]/'source/isaaclab/isaaclab/actuators'
        class IsolatedPD:
            compute=original_method(root/'actuator_pd.py','IdealPDActuator','compute',dict(torch=torch))
            _clip_effort=original_method(root/'actuator_base.py','ActuatorBase','_clip_effort',dict(torch=torch))
            def __init__(self,cfg,names,ids,count,device):
                for key in ('stiffness','damping','effort_limit'):
                    setattr(self,key,torch.tensor([[getattr(cfg,key)[n] for n in names]],dtype=torch.float32))
        actuator=ModuleType('isaaclab.actuators')
        actuator.IdealPDActuator,actuator.IdealPDActuatorCfg=IsolatedPD,SimpleNamespace
        types=ModuleType('isaaclab.utils.types')
        types.ArticulationActions=SimpleNamespace
        with patch.dict(sys.modules,{'isaaclab.actuators':actuator,'isaaclab.utils.types':types}):
            view=FixtureView()
            ctrl=servo.JointServo(view,servo.settings(),'A')
        rows=[]
        q=np.zeros(6)
        target=np.array([1000.,-1000.,1000.,-1000.,1000.,-1000.])
        cfg=servo.settings()
        cmd=ctrl.prepare('A',9,q,q,target,q,view.gravity)
        np.testing.assert_allclose(cmd['raw'],target*cfg['kp']+view.gravity,rtol=2e-7)
        np.testing.assert_array_equal(cmd['effort'],np.sign(target)*cfg['effort_limit'])
        np.testing.assert_array_equal(cmd['q_ref'],target)
        ctrl.commit('A',cmd,lambda:(9,0),rows.append)
        self.assertEqual(rows[-1]['kind'],'commit')
        np.testing.assert_array_equal(view.submitted[0],cmd['effort'][::-1])
        ctrl.handoff('A','B')
        with self.assertRaises(ValueError):ctrl.prepare('A',10,q,q,q,q,view.gravity)
        with self.assertRaises(ValueError):ctrl.prepare('B',9,q,q,q,q,view.gravity)
        cmd=ctrl.prepare('B',10,q,q,q,q,view.gravity)
        view.bad_read=True
        with self.assertRaises(ValueError):ctrl.commit('B',cmd,lambda:(10,0),rows.append)
        self.assertTrue(rows[-1]['setter_returned'])
        self.assertEqual(ctrl.last,9)
        self.assertTrue(ctrl.closed)
        with self.assertRaises(ValueError):
            servo.select_gravity(view.get_gravity_compensation_forces(),view.shared_metatype,servo.JOINT_NAMES,-view.gravity)


if __name__=='__main__':
    unittest.main()
