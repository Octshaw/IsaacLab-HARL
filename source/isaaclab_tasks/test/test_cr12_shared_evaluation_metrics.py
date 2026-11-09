"""Formal reducer hand oracles; physical events are explicitly SYNTHETIC."""
from pathlib import Path
import copy, json, math, sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts/environments"))
from _cr12_shared_evaluation import reduce_trace, solver_clock_costs
EVIDENCE={}
def _meta(**changes):
    value=dict(scenario_id="metrics_hand_oracle_v1", scenario_sha256="SYNTHETIC_FIXED_INPUT",
        method="HAND_TRACE", solver_seed=7, instance_seed=11, source_version="REPRO_ONLY",
        goal_pair_identity="SYNTHETIC_FIXED_WORLD_GOALS", initial_state_reference="SYNTHETIC_INITIAL_SOURCE",
        input_evidence_level="SYNTHETIC_METRIC_ORACLE_NOT_CR12_RUNTIME", observed_until_s=8.,
        evaluation_horizon_s=10., observed_end_reason="TASKS_COMPLETE", resource_closeout_status="PASS",
        business_origin=dict(source_step=2, native_time_s=2/120, source="SYNTHETIC"))
    value.update(changes);return value


def _row(kind, t, **fields):
    if kind.startswith('local_clock_'):fields.setdefault('clock_domain','SYNTHETIC_HAND_MONOTONIC')
    return dict(event_id=f"{kind}:{t}:{json.dumps(fields,sort_keys=True)}", kind=kind, t_s=t,
        source_reference="SYNTHETIC_HAND_TRACE", **fields)


def _bind(r, task):
    return dict(robot_id=r, task_id=task, claim_id=f"claim_{task}", capture_id=f"capture_{task}")


def _complete_trace(times=(2.,2.,6.,6.)):
    """Independent hand fixture; no production authority is invoked here."""
    rows=[]
    for task, t in enumerate(times):
        b=_bind(task%2,task)
        rows.append(_row("claim",0. if task<2 else times[task-2]+.1,**b))
        rows.append(_row("authority_C",t,**b,authority_reference=f"ORACLE_C_{task}",receipt_id=10 if task<2 else 20))
        for offset,kind in enumerate(("receipt_delivery","artifact","camera_retire","adapter_retire"),1):
            extra=dict(path=f"capture_{task}/rgba.png",metadata_reference=f"meta_{task}",rgba_sha256="SAME_PIXELS") if kind=="artifact" else {}
            rows.append(_row(kind,t+.01*offset,**b,receipt_id=10 if task<2 else 20,**extra))
    rows.append(_row("terminal_ACK",max(times)+.1))
    return sorted(rows,key=lambda r:r["t_s"])


class SharedEvaluationMetricTests(unittest.TestCase):
    def test_three_solver_clocks_and_fixed_formal_H(self):
        from _cr12_shared_task_scenario import load_scenario
        scenario=load_scenario();H=scenario.evaluation_horizon_s
        self.assertEqual(H,12696*scenario.physics_dt)
        clocks=solver_clock_costs([dict(solver_wall_ns=10_000_000,solver_process_cpu_ns=4_000_000,solver_calling_thread_cpu_ns=2_000_000),
            dict(solver_wall_ns=20_000_000,solver_process_cpu_ns=6_000_000,solver_calling_thread_cpu_ns=3_000_000)])
        self.assertEqual((clocks['solver_wall_s'],clocks['solver_process_cpu_s'],clocks['solver_calling_thread_cpu_s']),(.03,.01,.005))
        legacy=solver_clock_costs([dict(solver_cpu_ns=10)])
        self.assertIsNone(legacy['solver_process_cpu_s'])
        partial=[r for r in _complete_trace() if r['t_s']<=4]
        r=reduce_trace(_meta(evaluation_horizon_s=H,observed_until_s=4.),partial)
        self.assertIsNone(r['progress']['normalized_auc_H'])
        r=reduce_trace(_meta(evaluation_horizon_s=H,observed_until_s=H),partial)
        self.assertAlmostEqual(r['progress']['normalized_auc_H'],.5*(H-2)/H)

    def test_unknown_clock_domain_and_unpaired_start_remain_null(self):
        rows=[_row('local_clock_start',1.,**_bind(0,0),scope='request',monotonic_s=10.,outer_counter=5,clock_domain=None),
              _row('local_clock_end',2.,**_bind(0,0),scope='request',monotonic_s=11.,outer_counter=7,clock_domain=None),
              _row('local_clock_start',2.,**_bind(1,1),scope='capture',monotonic_s=12.,outer_counter=8)]
        r=reduce_trace(_meta(),rows)
        self.assertTrue(all(v['wall_s'] is None for v in r['timing']['local_durations']))
        self.assertEqual(r['timing']['missing_clock_starts_or_ends'],2)

    def test_same_block_multi_C_shared_receipts_and_identical_pixels(self):
        r=reduce_trace(_meta(),_complete_trace())
        self.assertEqual(r["completion"]["unique_tasks"],[0,1,2,3])
        self.assertEqual(r["completion"]["distinct_completion_receipt_ids"],[10,20])
        self.assertEqual(r["completion"]["artifacts"],4)
        self.assertEqual(r["completion"]["distinct_pixel_hashes"],1)
        self.assertEqual(r["progress"]["points"],[dict(t_s=2.,completed_increment=2,completed_total=2,C=.5),dict(t_s=6.,completed_increment=2,completed_total=4,C=1.)])
        self.assertAlmostEqual(r["progress"]["normalized_auc_H"],.6)  # .5*(6-2)+1*(10-6)=6.
        self.assertEqual(r["timing"]["time_to_all_complete_s"],6.)
        self.assertTrue(r["completion"]["episode_success"])
        self.evidence=dict(hand_auc=.6,counts=r["completion"],progress=r["progress"])

    def test_single_C_peer_continues_forced_row_not_new_decision(self):
        rows=_complete_trace((2.,4.,6.,7.))
        rows.insert(0,_row("decision",0.,window_id=0,rows=[dict(robot_id=0,decision_valid=True,forced_continuation=False,raw_proposal=0,effective_assignment=0,legal_mask=[True]*4,cost_row_m=[1,2,3,4]),dict(robot_id=1,decision_valid=True,forced_continuation=False,raw_proposal=1,effective_assignment=1,legal_mask=[True]*4,cost_row_m=[2,1,4,3])]))
        rows.append(_row("decision",2.1,window_id=1,rows=[dict(robot_id=0,decision_valid=True,forced_continuation=False,raw_proposal=2,effective_assignment=2,legal_mask=[False,False,True,True],cost_row_m=[1,2,.5,1]),dict(robot_id=1,decision_valid=False,forced_continuation=True,raw_proposal=-1,effective_assignment=1)]))
        r=reduce_trace(_meta(),sorted(rows,key=lambda r:r["t_s"]))
        self.assertEqual(r["lifecycle_counts"]["decision_valid_rows"],3)
        self.assertEqual(r["lifecycle_counts"]["forced_continuation_rows"],1)
        self.assertEqual(r["completion"]["per_robot_tasks"],[2,2])
        self.assertAlmostEqual(r["progress"]["normalized_auc_H"],.525)  # (8+6+4+3)/40.
        self.assertGreater(r["workload"]["ownership_seconds_by_robot"][1],r["workload"]["ownership_seconds_by_robot"][0])
        self.assertEqual(r["cost"]["policy_euclidean_m_by_robot"],[1.5,1.])

    def test_early_completion_tail_is_statistics_not_physics(self):
        r=reduce_trace(_meta(observed_until_s=6.1),_complete_trace())
        self.assertAlmostEqual(r["progress"]["normalized_auc_H"],.6)
        self.assertAlmostEqual(r["progress"]["statistical_tail_s"],3.9)
        self.assertEqual(r["timing"]["observed_business_s"],6.1)
        self.assertEqual(r["progress"]["horizon_status"],"ALL_C_ABSORBING_STATISTICAL_TAIL_NO_EXTRA_PHYSICS")

    def test_partial_failure_and_admin_are_right_censored(self):
        rows=[r for r in _complete_trace() if r["t_s"]<=4]
        for reason in ("EXECUTION_FAILURE","ALGORITHM_FAILURE","ADMINISTRATIVE_WALL_TIMEOUT","ENGINEERING_FAILURE_AFTER_START"):
            with self.subTest(reason=reason):
                r=reduce_trace(_meta(observed_until_s=4.,observed_end_reason=reason),rows)
                self.assertIsNone(r["timing"]["time_to_all_complete_s"])
                self.assertTrue(r["timing"]["right_censored"])
                self.assertEqual(r["completion"]["task_completion_rate"],.5)
                self.assertIsNone(r["progress"]["normalized_auc_H"])
                self.assertEqual(r["progress"]["observed_area_s"],1.)
                self.assertEqual(r["progress"]["observed_auc"],.25)

    def test_engineering_start_failure_is_not_zero_time_success(self):
        r=reduce_trace(_meta(observed_until_s=None,observed_end_reason="ENGINEERING_STARTUP_FAILURE"),[])
        self.assertIsNone(r["progress"]["observed_area_s"])
        self.assertIsNone(r["timing"]["observed_business_s"])
        self.assertIsNone(r["timing"]["time_to_all_complete_s"])
        self.assertFalse(r["completion"]["episode_success"])

    def test_full_observed_H_and_same_time_steps_integrate_exactly(self):
        rows=[r for r in _complete_trace() if r["t_s"]<=4]
        r=reduce_trace(_meta(observed_until_s=10.,observed_end_reason="ADMINISTRATIVE_HORIZON"),rows)
        self.assertAlmostEqual(r["progress"]["normalized_auc_H"],.4)
        self.assertEqual(r["progress"]["horizon_status"],"OBSERVED_FULL_HORIZON")

    def test_duplicate_replay_and_duplicate_authority_fact_are_distinct(self):
        rows=_complete_trace(); rows.append(copy.deepcopy(rows[0]))
        r=reduce_trace(_meta(),rows)
        self.assertEqual(r["lifecycle_counts"]["event_replays"],1)
        self.assertTrue(r["completion"]["episode_success"])
        C=next(copy.deepcopy(r) for r in rows if r["kind"]=="authority_C")
        C["event_id"]="NEW_DUPLICATE_C";rows.append(C)
        r=reduce_trace(_meta(),rows)
        self.assertEqual(r["completion"]["task_completion_rate"],1.)
        self.assertEqual(r["lifecycle_counts"]["duplicate_task_C_events"],1)
        self.assertFalse(r["completion"]["episode_success"])

    def test_resource_failure_preserves_all_C_and_separate_timings(self):
        r=reduce_trace(_meta(resource_closeout_status="FAIL",process_costs=dict(solver_wall_s=.004,solver_process_cpu_s=.003,PLAY_wall_s=100.,owned_wall_s=115.,review_wall_s=7.,raw_bytes=1234)),_complete_trace())
        self.assertTrue(r["completion"]["lifecycle_chain_complete"])
        self.assertFalse(r["completion"]["episode_success"])
        self.assertEqual(r["timing"]["time_to_all_complete_s"],6.)
        self.assertEqual(r["timing"]["last_delivery_s"],6.01)
        self.assertEqual(r["timing"]["last_retirement_s"],6.04)
        self.assertEqual(r["timing"]["terminal_ACK_s"],6.1)
        self.assertEqual(r["timing"]["process_costs"]["owned_wall_s"],115.)

    def test_actual_path_yaw_and_idle_are_not_planned_distance_or_work(self):
        rows=[]
        for rid in (0,1):
            for step,(xyz,yaw,phase) in enumerate([([0,0,0],0.,"IDLE"),([1,0,0],.1,"MOVE"),([1,1,0],.2,"MOVE"),([1.1,1,0],.21,"IDLE")]):
                rows.append(_row("source",step,robot_id=rid,step=step,xyz_m=xyz,yaw_rad=yaw,interval_phase=phase))
            rows.append(_row("phase_interval",2.,robot_id=rid,begin_s=0.,end_s=2.,phase="MOVE"))
            rows.append(_row("phase_interval",3.,robot_id=rid,begin_s=2.,end_s=3.,phase="IDLE"))
            rows.append(_row("planned_route",0.,robot_id=rid,route_length_m=1.,plan_duration_s=2.))
        r=reduce_trace(_meta(observed_until_s=3.,source_step_window=[0,3],observed_end_reason="INCOMPLETE"),rows)
        a=r["cost"]["actual_AGV"][0]
        self.assertAlmostEqual(a["total_translation_m"],2.1)
        self.assertAlmostEqual(a["total_abs_yaw_rad"],.21)
        self.assertAlmostEqual(a["observed_segment_subtotals"]["MOVE"]["translation_m"],2.)
        self.assertAlmostEqual(a["observed_segment_subtotals"]["IDLE"]["translation_m"],.1)
        self.assertNotAlmostEqual(a["total_translation_m"],a["endpoint_straight_line_m"])
        self.assertEqual(r["cost"]["planned_routes_by_robot"][0]["length_m"],1.)
        self.assertEqual(r["workload"]["phase_seconds_by_robot"][0]["IDLE"],1.)
        self.assertEqual(r["completion"]["task_completion_rate"],0.)

    def test_missing_source_and_local_wall_are_unknown(self):
        rows=[_row("source",0.,robot_id=0,step=0,xyz_m=[0,0,0],yaw_rad=0.,interval_phase="IDLE"),
              _row("source",2.,robot_id=0,step=2,xyz_m=[2,0,0],yaw_rad=0.,interval_phase="MOVE"),
              _row("local_clock_end",2.,**_bind(0,0),scope="OFF",monotonic_s=102.,outer_counter=42)]
        r=reduce_trace(_meta(observed_until_s=3.,source_step_window=[0,3],observed_end_reason="INCOMPLETE"),rows)
        self.assertIsNone(r["cost"]["actual_AGV"][0]["total_translation_m"])
        self.assertEqual(r["cost"]["actual_AGV"][0]["status"],"UNKNOWN_INCOMPLETE_SOURCE")
        self.assertIsNone(r["timing"]["local_durations"][0]["wall_s"])
        self.assertIsNone(r["timing"]["local_durations"][0]["outer_updates"])
        self.assertIsNone(r["cost"]["policy_euclidean_m_by_robot"][0])
        self.assertIsNone(r["cost"]["planned_routes_by_robot"][0]["length_m"])
        self.assertIsNone(r["workload"]["phase_seconds_by_robot"][0])

    def test_explicit_wall_and_outer_are_not_inferred_from_tick(self):
        rows=[_row("local_clock_start",1.,**_bind(0,0),scope="OFF",monotonic_s=10.,outer_counter=10,source_step=100),
              _row("local_clock_end",1.25,**_bind(0,0),scope="OFF",monotonic_s=12.7,outer_counter=43,source_step=130)]
        r=reduce_trace(_meta(),rows);d=r["timing"]["local_durations"][0]
        self.assertAlmostEqual(d["wall_s"],2.7)
        self.assertEqual(d["outer_updates"],33)
        self.assertNotEqual(d["outer_updates"],30)

    def test_conflict_NO_CLAIM_and_forced_rows_count_separately(self):
        raw=[dict(robot_id=0,decision_valid=True,raw_proposal=0,effective_assignment=0,legal_mask=[True]*4,cost_row_m=[1,2,3,4]),dict(robot_id=1,decision_valid=True,raw_proposal=0,effective_assignment=-1,legal_mask=[True]*4,cost_row_m=[2,3,4,5])]
        rows=[_row("decision",0.,window_id=0,rows=raw),_row("decision",1.,window_id=1,rows=[dict(robot_id=0,decision_valid=False,forced_continuation=True,raw_proposal=-1,effective_assignment=0),dict(robot_id=1,decision_valid=True,raw_proposal=-1,effective_assignment=-1,legal_mask=[False,True,True,True],cost_row_m=[2,3,4,5])])]
        r=reduce_trace(_meta(),rows);c=r["lifecycle_counts"]
        self.assertEqual((c["raw_proposal_conflict_pairs"],c["resolver_rejected_valid_raw_rows"],c["effective_conflict_pairs"]),(1,1,0))
        self.assertEqual(c["no_claim_with_legal_candidate"],1)
        self.assertEqual(c["decision_valid_rows"],3)
        self.assertEqual(c["forced_continuation_rows"],1)

    def test_consistency_failures_do_not_create_or_erase_task_C(self):
        rows=_complete_trace();rows.extend([_row("task_write",7.,**_bind(0,0)),_row("block",.1,start_step=2,end_step=14),_row("block",.2,start_step=26,end_step=38)])
        r=reduce_trace(_meta(),rows)
        self.assertEqual(r["completion"]["unique_tasks"],[0,1,2,3])
        self.assertIn("TASK_WRITE_WITHOUT_CURRENT_CLAIM",r["consistency"]["errors"])
        self.assertIn("MISSING_DUPLICATE_OR_NON_D12_BLOCK",r["consistency"]["errors"])
        self.assertFalse(r["completion"]["episode_success"])
        self.assertEqual(r["lifecycle_counts"].get("explicit_authority_releases",0),0)
        self.assertEqual(r["lifecycle_counts"].get("reassign_claims_after_explicit_release",0),0)

    def test_unconfirmed_C_is_preserved_as_unknown_not_counted_complete(self):
        rows=[_row("claim",-.1,**_bind(0,0)),_row("authority_C",2.,**_bind(0,0),receipt_id=1)]
        r=reduce_trace(_meta(observed_until_s=3.,observed_end_reason="ENGINEERING_FAILURE_AFTER_START"),rows)
        self.assertEqual(r["completion"]["unique_tasks"],[])
        self.assertEqual(r["lifecycle_counts"]["unconfirmed_C_claims"],1)
        self.assertEqual(r["workload"]["ownership_seconds_by_robot"][0],3.)


if __name__ == "__main__": unittest.main()
