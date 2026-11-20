"""Original r2 arm adapter/receipt ports, with explicitly synthetic boundaries."""
import copy
from types import SimpleNamespace
import unittest
import numpy as np
from test_cr12_layout_b_integration import load_scenario
from _cr12_layout_b_scenario import FIRST_REQUEST_PATH
from _cr12_layout_b_profile import LayoutBExecutionContract
from test_cr12_multi_robot_native import TeamFixture
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_multi_robot_control import make_prediction_guard
from _cr12_multi_robot_fixture import make_request
from _cr12_demo_spec import motion_for
from _cr12_mobile_base import se2_pose
from _cr12_native_time import NATIVE_DT
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_arm_positioning_contract import active_source_receipt_metrics
from _cr12_identifiable_translation_contract import REQUIRED_SOURCE_CHECKS
import _cr12_acceleration_diagnostic_contract as acceleration

class ActiveReceiptTests(unittest.TestCase):
    def test_real_r2_arm_transfer_target_ports_and_active_receipt_phases(self):
        scenario=load_scenario(FIRST_REQUEST_PATH);profile=LayoutBExecutionContract(scenario)
        f=TeamFixture(scenario=scenario,adapter_factory=ArmPositioningNumpyAdapter,
            adapter_kwargs=dict(execution_scenario=scenario,motion_profile=motion_for(scenario.profile,scenario=scenario)))
        f.tick=6000 # Synthetic route-end boundary, not a claim that transport ran.
        for r,plant in enumerate(f.fixtures):
            T=se2_pose(*scenario.station(r,r));plant.fx.carrier_pose=T.copy()
            plant.fx.state(T,np.zeros(6));plant.refresh_parameters()
            for k in ('get_dof_position_targets','get_dof_velocity_targets'):plant.art.values[k]=np.zeros((1,6),np.float32)
        f.initialize();sample=f.consume()[2];a=f.team.adapters[2]
        def context():
            clock=dict(pre_count=f.tick,post_count=f.tick,pending=0,completed_time_s=f.tick*NATIVE_DT,phase='OUTSIDE_STEP',play_generation=1)
            return dict(identity=dict(stage='SYNTHETIC_N5',stage_id=1,generation=1),
                view_identity=dict(simulation_view_id=hex(id(f.sim)),rigid_view_id=hex(id(a.raw_carrier))),
                owner=dict(clock=copy.deepcopy(clock),owner_token=f.tick,accepted_sequence=f.tick),clock=clock)
        a.capture_context=context;a.start_controller(sample)
        receipt=dict(clock=list(sample['clock']),identity=sample['identity'],phase='OUTSIDE_STEP',pending=0,
            owner_token=f.tick,checks=sorted(REQUIRED_SOURCE_CHECKS))
        source=dict(event='mounted_native_sample',journal_sequence=1)
        guard=make_prediction_guard(a,f.context['robots'][2],f.rows.append)
        a.begin_arm(sample,profile=scenario.profile,request=make_request(a.model,'SYNTHETIC_N5',2,2,scenario=scenario),
            context=context(),source_receipt=receipt,baseline_completed=2,predicted_guard=guard,source_ref=source,
            first_arm_boundary=f.tick,scenario=scenario)
        command=a.prepare_arm(sample,context=context(),source_ref=source,predicted_guard=guard)
        a.submit_prepared_arm(command,sample,context=context(),source_ref=source)
        session=a.arm_session
        self.assertEqual((session.robot_id,session.task_id,session.commits),(2,2,1))
        self.assertEqual(a.arm_counts['position']['returned'],1);self.assertEqual(a.arm_counts['velocity']['returned'],1)
        # Same runtime receipt function used after source checks. Phase contexts
        # below are synthetic validation inputs, not simulated arrival/holding.
        runtime=object.__new__(MultiRobotRuntime)
        runtime.profile=profile;runtime.scenario=scenario;runtime._initial_post=2
        runtime._seq_owner=dict(owner_token=f.tick);runtime.root_linear_fd_revision=None
        emitted=[];runtime.event=lambda event,**row:emitted.append(dict(event=event,**row))
        slot=SimpleNamespace(sample=sample,session=session,robot=2,source_valid=False,
            source_evidence=dict(phase='ARM_POSITIONING',task_id=2),
            acceleration_ref=dict(event='task_station_planar_acceleration_interval',journal_sequence=2,clock=list(sample['clock']),row=f.tick-2))
        for phase in ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','IDLE_MAINTENANCE'):
            session.phase=phase
            runtime._complete_source_receipt(slot)
            self.assertTrue(slot.source_valid)
            self.assertEqual(slot.receipt['actual_scene'],scenario.identity())
            self.assertTrue(active_source_receipt_metrics(sample,slot.receipt)['passed'])
        for mutate in ('robot','scene','command','checks','clock'):
            bad=copy.deepcopy(slot.receipt)
            if mutate=='robot':bad['robot_id']=3
            elif mutate=='scene':bad['actual_scene']['file_sha256']='wrong'
            elif mutate=='command':bad['controller_generation']=2
            elif mutate=='checks':bad['checks']=[]
            else:bad['clock'][0]+=1
            self.assertFalse(active_source_receipt_metrics(sample,bad)['passed'],mutate)
        legacy=copy.deepcopy(slot.receipt);legacy.pop('actual_scene');legacy['robot_id']=0
        self.assertTrue(active_source_receipt_metrics(sample,legacy)['passed'])
        legacy['robot_id']=2;self.assertFalse(active_source_receipt_metrics(sample,legacy)['passed'])

if __name__=='__main__':unittest.main(verbosity=2)
