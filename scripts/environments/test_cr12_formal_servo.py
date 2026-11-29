"""Exercise the formal team handoff and recorded next-source effort using a shuffled native view."""
import json
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np
from _cr12_formal_servo import FormalServoTeam
from _cr12_standard_joint_servo import settings
from _cr12_surface_contract import ROOT,R4,natural_record
from _cr12_m2_a_representative import contract_from_record,verify_inputs
from test_cr12_standard_joint_servo import FixtureView

def test_new_and_archived_mode():
    old=json.loads((ROOT/'logs/scan_assignment/s2_b_assigned/attempt_01/pilot.json').read_bytes())
    assert not contract_from_record(old,offline_review=True).standard_servo
    current=natural_record(R4,ROOT/'logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01',30000,28800,46800)
    verify_inputs(current)
    assert contract_from_record(json.loads(json.dumps(current))).standard_servo

def test_binding_and_next_source():
    import torch
    from _cr12_standard_joint_servo import JointServo
    from test_cr12_standard_joint_servo import original_method
    view=FixtureView()
    view.get_dof_max_velocities=lambda:np.full((1,6),.2)
    view.get_dof_max_forces=lambda:np.array(settings()['effort_limit'][::-1])[None,:]
    view.get_dof_stiffnesses=view.get_dof_dampings=lambda:np.zeros((1,6))
    drive=JointServo.__new__(JointServo)
    drive.view=view
    drive.ids=list(range(5,-1,-1))
    drive.owner=('run',0,None)
    drive.closed=False
    drive.offset=6
    drive.write_started=drive.last=None
    drive.torch=torch
    drive.action=NS
    root=ROOT/'source/isaaclab/isaaclab/actuators'
    class PD:
        compute=original_method(root/'actuator_pd.py','IdealPDActuator','compute',dict(torch=torch))
        _clip_effort=original_method(root/'actuator_base.py','ActuatorBase','_clip_effort',dict(torch=torch))
    drive.actuator=PD()
    for key,cfg in [('stiffness','kp'),('damping','kd'),('effort_limit','effort_limit')]:
        setattr(drive.actuator,key,torch.tensor(settings()[cfg]))
    events=[]
    sample=dict(q=np.zeros(6),dq=np.zeros(6),clock=[1,1/120])
    slot=NS(robot=0,binding=None,session=None,sample=sample,source_ref=1,adapter=NS(articulation=view),phase='NO_CLAIM')
    rt=NS(run_instance_id='run',profile=NS(record_software_gains=False),context={'robots':[{'model':None}]},_guard=lambda:None,native_clock=lambda:sample['clock'],
          event=lambda name,**fields:events.append((name,fields)))
    team=FormalServoTeam.__new__(FormalServoTeam)
    team.pure=False  # This fixture injects the explicit actuator without running the constructor.
    team.runtime,team.cfg,team.drives=rt,settings(),{0:drive}
    team.holds,team.prepared,team.last={},{},{}
    for step,capture in enumerate((None,'t0',None,'t1'),1):
        sample['clock']=[step,step/120]
        slot.source_ref=step
        slot.binding=NS(capture_id=capture) if capture else None
        if step>1:assert team.feedback(slot)['step']==step-1
        cmd=team.prepare(slot)
        np.testing.assert_array_equal(cmd['q_ref'],sample['q'])
        team.commit(slot,cmd)
    assert [v['owner'][2] for n,v in events if n=='r4_servo_commit']==[None,'t0',None,'t1']
    assert [v['phase'] for n,v in events if n=='r4_servo_parameters']==['claim','idle','claim']
    assert [v['prior_step'] for n,v in events if n=='r4_servo_feedback']==[1,2,3]
