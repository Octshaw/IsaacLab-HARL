"""Finite budget reconstruction from formal frozen scenario and execution policy.

No dated imports/fixtures, target compilation, simulation or workload replay.
The two first/later caps are not substituted for the legal per-edge durations.
"""
from pathlib import Path
import itertools
import math
import sys
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_shared_task_scenario as shared
import _cr12_shared_eval_profile as old_profile
import _cr12_shared_speed_margin_profile as new_profile


def target_count(distance,yaw,velocity,h):
    if not all(math.isfinite(v) for v in (distance,yaw,velocity,h)) or min(distance,yaw)<0 or min(velocity,h)<=0:
        raise ValueError('Finite distance/yaw and positive velocity/native h required')
    return max(900,math.ceil(max(900*h,1.875*distance/velocity,1.875*yaw/.15)/h))+3


def reconstruct(scenario):
    h=scenario.physics_dt
    speed=.1 if scenario.planning_policy is None else scenario.planning_policy.planning_v_max
    tasks=[scenario.legal_tasks(r) for r in (0,1)]
    edges=[]
    for robot in (0,1):
        for before in (None,*tasks[robot]):
            for task in tasks[robot]:
                if before==task:continue
                a=scenario.initial_station(robot) if before is None else scenario.station(robot,before)
                b=scenario.station(robot,task)
                d=math.hypot(b[0]-a[0],b[1]-a[1]);yaw=abs((b[3]-a[3]+math.pi)%(2*math.pi)-math.pi)
                edges.append(dict(robot_id=robot,start_task=before,task_id=task,distance_m=d,yaw_rad=yaw,
                    nominal_targets=target_count(d,yaw,speed,h),
                    upper_targets=target_count(d+.0005,yaw+.001,speed,h),
                    lower_targets=target_count(max(0.,d-.0005),max(0.,yaw-.001),speed,h)))
    by_edge={(e['robot_id'],e['start_task'],e['task_id']):e for e in edges}
    align=lambda n:12*math.ceil(n/12)
    orders=[]
    for owner in (0,1):
        assigned=([0,1],[2,3]) if owner==0 else ([1],[0,2,3])
        for sequences in itertools.product(*(itertools.permutations(t) for t in assigned)):
            chains=[]
            for robot,sequence in enumerate(sequences):
                end=0;before=None;carrier=0;segments=[]
                for ordinal,task in enumerate(sequence):
                    target=by_edge[robot,before,task]['upper_targets'];observe=120 if ordinal==0 else 0
                    following=align(end+target+observe+1800+1)
                    segments.append(dict(task_id=task,begin=end,end=following,targets=target,observe=observe,
                        completion_tail=following-end-target-observe-1800))
                    end=following;before=task;carrier+=target
                chains.append(dict(robot_id=robot,tasks=list(sequence),end=end,carrier=carrier,segments=segments))
            orders.append(dict(shared_t0_owner=owner,chains=chains,business=max(c['end'] for c in chains)))
    business=max(o['business'] for o in orders);source=business+4
    first_cap=max(e['upper_targets'] for e in edges if e['start_task'] is None)
    later_cap=max(e['upper_targets'] for e in edges if e['start_task'] is not None)
    earliest=[min(e['lower_targets'] for e in edges if e['robot_id']==r and e['start_task'] is None)+120 for r in (0,1)]
    joint=[business-e for e in earliest]
    getter=[source+j+4 for j in joint]
    carrier=[max(o['chains'][r]['carrier'] for o in orders) for r in (0,1)]
    coupled=max(sum(c['carrier'] for c in o['chains']) for o in orders)
    ratio=max(source/3194,sum(joint)/4338)
    play=math.ceil(1734.046*ratio*1.20/500)*500
    local=[align(first_cap+120+1800+1),align(later_cap+1800+1)]
    wall=[math.ceil(n*play/business/500)*500 for n in (local[0],local[1],local[1])]
    return dict(profile=scenario.profile,planning_speed_mps=speed,edges=edges,orders=orders,
        first_route_cap_tight=first_cap,continuation_route_cap_tight=later_cap,
        business_interval_limit=business,business_transition_limit=business//12,
        source_limit=source,source_robot_rows=2*source,physics_limit=business+8,
        earliest_arm_intervals=earliest,joint_limits=joint,carrier_limits=carrier,carrier_total=coupled,
        target_getter_limits=getter,target_getter_total=2*sum(getter),
        evaluation_horizon_s=business*h,logical_horizon_s=business/120.,
        playing_s=play,owned_tree_s=play+500,playing_updates=source+4*1200+240,
        task_execution_seconds=wall,position_tolerance_m=.0005,yaw_tolerance_rad=.001,
        wall_estimator_scope='cached historical engineering scale, not throughput guarantee')


class SpeedMarginBudgetTests(unittest.TestCase):
    def test_exact_v2_and_legacy_budget_reconstruction(self):
        evidence=[]
        for selected,expected in ((old_profile,dict(business=12696,D12=1058,source=12700,physics=12704,
                joint=[10999,11673],carrier=[5887,7157],coupled=8737,getter=[23703,24377],getters=96160,
                earliest=[1697,1023],first_tight=3034,later_tight=2853,outer=17740,play=11000,owned=11500,wall=4500)),
                (new_profile,dict(business=14100,D12=1175,source=14104,physics=14108,
                joint=[12093,13077],carrier=[7043,8563],coupled=10453,getter=[26201,27185],getters=106772,
                earliest=[2007,1023],first_tight=3630,later_tight=3413,outer=19144,play=12500,owned=13000,wall=5000))):
            with self.subTest(profile=selected.CANDIDATE):
                scenario=selected.load_scenario();computed=reconstruct(scenario);formal=scenario.execution_contract()
                self.assertEqual(len(computed['edges']),13);self.assertEqual(len(computed['orders']),10)
                mapped=dict(business_interval_limit='business',business_transition_limit='D12',source_limit='source',
                    physics_limit='physics',joint_limits='joint',carrier_limits='carrier',carrier_total='coupled',
                    target_getter_limits='getter',target_getter_total='getters',earliest_arm_intervals='earliest',
                    first_route_cap_tight='first_tight',continuation_route_cap_tight='later_tight',
                    playing_updates='outer',playing_s='play',owned_tree_s='owned')
                for key,name in mapped.items():self.assertEqual(computed[key],expected[name],key)
                for key in ('business_interval_limit','business_transition_limit','source_limit','source_robot_rows',
                            'physics_limit','joint_limits','carrier_limits','carrier_total','target_getter_limits',
                            'target_getter_total','evaluation_horizon_s','playing_s','owned_tree_s','playing_updates'):
                    self.assertEqual(computed[key],formal[key],key)
                self.assertEqual(computed['task_execution_seconds'],[expected['wall']]*3)
                self.assertEqual(computed['task_execution_seconds'],formal['task_execution_seconds'])
                self.assertLessEqual(computed['first_route_cap_tight'],formal['first_route_cap'])
                self.assertLessEqual(computed['continuation_route_cap_tight'],formal['continuation_route_cap'])
                if selected is new_profile:
                    self.assertEqual((formal['first_route_cap'],formal['continuation_route_cap']),(3630,3413))
                    self.assertEqual(computed['evaluation_horizon_s'],117.50000612810254)
                    self.assertEqual(computed['logical_horizon_s'],117.5)
                    self.assertEqual((formal['apps'],formal['owned_tree_s'],formal['cumulative_tree_s']),(1,13000,13000))
                else:
                    self.assertEqual((formal['first_route_cap'],formal['continuation_route_cap']),(3035,2854))
                    self.assertEqual((formal['apps'],formal['cumulative_tree_s']),(2,23000))
                limits=selected.limits()
                self.assertEqual(limits['measurement_intervals'],computed['business_interval_limit'])
                self.assertEqual(limits['source_robot_rows'],computed['source_robot_rows'])
                self.assertEqual(limits['joint_commands_each_robot'],computed['joint_limits'])
                self.assertEqual(limits['carrier_targets_each_robot_by_id'],computed['carrier_limits'])
                self.assertEqual(limits['joint_target_getters_each_kind_by_id'],computed['target_getter_limits'])
                self.assertEqual(limits['joint_target_getters_total'],computed['target_getter_total'])
                self.assertEqual(limits['camera_query_limits_by_id'],[2400,3600])
                for key in ('camera_pose_queries','off_opportunity_consumptions','off_outer_readbacks'):
                    self.assertEqual(limits[key],4800)
                self.assertEqual(limits['rgba_bytes'],4915200)
                self.assertEqual(limits['constructor_s'],180);self.assertEqual(limits['stage_s'],120)
                self.assertEqual(limits['stage_updates'],120);self.assertEqual(limits['closing_s'],60)
                evidence.append(computed)
        self.evidence=dict(scope='FINITE_FORMAL_BUDGET_RECONSTRUCTION_NO_COMPILER_OR_RUNTIME',versions=evidence)

    def test_legal_orders_tails_and_no_individual_max_sum(self):
        computed=reconstruct(new_profile.load_scenario())
        for index,order in enumerate(computed['orders']):
            with self.subTest(order=index):
                self.assertEqual(sorted(t for chain in order['chains'] for t in chain['tasks']),[0,1,2,3])
                self.assertEqual(order['business']%12,0)
                self.assertEqual(sum(0 in c['tasks'] for c in order['chains']),1)
                for r,chain in enumerate(order['chains']):
                    self.assertLessEqual(len(chain['tasks']),[2,3][r])
                    for i,segment in enumerate(chain['segments']):
                        self.assertEqual(segment['observe'],120 if i==0 else 0)
                        self.assertTrue(1<=segment['completion_tail']<=12)
                        self.assertEqual(segment['end']%12,0)
        self.assertLess(computed['carrier_total'],sum(computed['carrier_limits']))
        self.assertEqual(computed['physics_limit'],computed['business_interval_limit']+4+4)
        self.assertEqual(computed['source_limit'],computed['business_interval_limit']+4)
        self.assertEqual(computed['playing_updates'],computed['source_limit']+4*1200+240)
        for bad in (math.nan,math.inf,-math.inf,0.,-.1):
            with self.subTest(invalid_speed=str(bad)),self.assertRaises(ValueError):target_count(.7,.2,bad,new_profile.H)
        self.evidence=dict(orders=10,edges=13,completion_tail_bounds=[1,12],first_observation_only=120,
            individual_carrier_maxima=computed['carrier_limits'],coupled_carrier_maximum=computed['carrier_total'],
            no_additional_ticks_for_logical_native_dt_difference=True)


if __name__=='__main__':unittest.main(verbosity=2)
