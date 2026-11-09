"""CPU-only formal policy and direct writer/pair seams; no physics authority."""
import copy
import importlib.abc
import json
from pathlib import Path
import sys
import unittest


class CpuOnly(importlib.abc.MetaPathFinder):
    forbidden={'omni','carb','pxr','torch','warp','isaacsim','isaaclab','cupy','cuda','usdrt'}
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in self.forbidden:raise ImportError('CPU_ONLY: '+fullname)


sys.meta_path.insert(0,CpuOnly())
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import numpy as np
import _cr12_acceleration_diagnostic_contract as d
import _cr12_identifiable_translation_contract as c
import _cr12_mobile_native as native
import _cr12_pose_control as pc
from _cr12_identifiable_translation_runtime import TranslationGuardWriter


def state(completed,twist=None,pose=None):
    """NOMINAL_MODEL inputs, never labels granting native acquisition authority."""
    twist=np.zeros(6) if twist is None else np.array(twist,dtype=np.float64)
    pose=np.eye(4) if pose is None else np.array(pose,dtype=np.float64)
    return dict(clock=[completed,completed*d.H],source='independent_native_getters',
        identity=dict(stage='CPU_FIXTURE',generation=1),root_pose=pose.copy(),
        root_link_velocity_w=twist.copy(),body_poses={'agv':pose.copy()},
        body_link_velocity_w=np.array([twist.copy()]),carrier=dict(pose=pose.copy(),
            link_velocity_w=twist.copy(),identity=dict(stage='CPU_FIXTURE',view='carrier')))


def scope(row,previous=None,sample=None,*,b=2):
    previous=state(b+row-1) if previous is None else previous
    sample=state(b+row) if sample is None else sample
    return dict(policy_version=d.VERSION,profile=d.PROFILE,attempt_id='CPU_NOMINAL_ATTEMPT',row=row,
        phase=d.phase_for_row(row),baseline_clock=[b,b*d.H],
        admission_ref=dict(event='task_station_planar_admission',journal_sequence=99),
        expected_articulation_identity=copy.deepcopy(sample['identity']),
        expected_carrier_identity=copy.deepcopy(sample['carrier']['identity']),
        raw_refs=dict(previous=dict(event='mounted_native_sample',journal_sequence=100+row*10),
            current=dict(event='mounted_native_sample',journal_sequence=110+row*10)))


def evaluate(row,linear=.18,angular=0.,*,old=None,policy=d.RECORD_MODEL_BUDGET_EVENT):
    previous=state(2+row-1) if old is None else old
    twist=previous['root_link_velocity_w']+np.array([linear*d.H,0,0,0,0,angular*d.H])
    sample=state(2+row,twist)
    return d.evaluate_acceleration(previous,sample,policy=policy,
        scope=scope(row,previous,sample) if policy==d.RECORD_MODEL_BUDGET_EVENT else None),previous,sample


class NumericGuard(TranslationGuardWriter):
    """Isolate actual motion methods; existing tests cover spatial producer gates."""
    def __init__(self,previous):
        self.initial=self.last=copy.deepcopy(previous);self._reference=None
        self.dt=pc.DT;self.measurement_dt=d.H;self.maxima={};self.poisoned=False
        self.first_failure=self.last_record=None;self.observations=self.hold_observations=0
        self.check_counts={key:0 for key in ('clock','root_tracking','root_interval_velocity',
            'base_native_speed','base_actual_increment','base_native_acceleration')}
        self.spatial_calls=0
    def _check_spatial(self,sample):self.spatial_calls+=1


class AccelerationDiagnosticTests(unittest.TestCase):
    def test_original_expressions_and_one_ulp_canonical_split(self):
        limit=.1+.0012
        self.assertNotEqual(limit,.1012)
        delta=np.array([-.00043130389001508665,-.0007122818343356055,-.0001335766754698295])
        before=state(2);after=state(3,np.r_[delta,np.zeros(3)])
        canonical=float(np.linalg.norm(delta)/d.H);legacy=float(np.linalg.norm(delta/d.H))
        self.assertEqual(canonical,limit);self.assertEqual(legacy,np.nextafter(limit,np.inf))
        legacy_pair=c.pair_metrics(before,after)
        self.assertIn(d.ACCELERATION_GATES[0],[f['gate'] for f in legacy_pair['failures']])
        w=NumericGuard(before);w.check_next(after,np.eye(4))
        diagnostic=c.pair_metrics(before,after,acceleration_policy=d.RECORD_MODEL_BUDGET_EVENT,
            acceleration_scope=scope(1,before,after))
        self.assertTrue(diagnostic['passed']);self.assertEqual(diagnostic['acceleration']['events'],[])
        self.assertEqual(diagnostic['metrics'][d.ACCELERATION_GATES[0]]['value'],legacy)
        self.assertEqual(diagnostic['metrics'][d.ACCELERATION_GATES[0]]['canonical_value'],canonical)

    def test_real_failure_pair_original_stop_exact_and_diagnostic_only(self):
        path=ROOT/'logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/failure_pair.json'
        oracle=json.loads(path.read_text(encoding='utf-8'))
        samples=[]
        for row in oracle['pair']:
            sample=copy.deepcopy(row['sample'])
            for key in ('root_pose','root_link_velocity_w','body_link_velocity_w'):
                sample[key]=np.array(sample[key],dtype=np.float64)
            sample['body_poses']={k:np.array(v,dtype=np.float64) for k,v in sample['body_poses'].items()}
            for key in ('pose','link_velocity_w'):sample['carrier'][key]=np.array(sample['carrier'][key],dtype=np.float64)
            samples.append(sample)
        before,after=samples;writer=NumericGuard(before)
        with self.assertRaises(pc.PoseCheckError) as caught:writer._check_base_motion_limits(after,{})
        self.assertEqual(caught.exception.details,oracle['original_first_failure']['details'])
        result=d.evaluate_acceleration(before,after,policy=d.RECORD_MODEL_BUDGET_EVENT,
            scope=scope(695,before,after),thresholds=native.THRESHOLDS)
        self.assertEqual(len(result['events']),1)
        event=result['events'][0]
        self.assertEqual(event['value'],.1030393947562796)
        self.assertEqual(event['limit'],.1+.0012)
        self.assertEqual(event['excess'],.0018393947562795887)
        self.assertEqual(oracle['pair'][-1]['source_status'],'PARTIAL')
        self.assertIsNone(oracle['pair'][-1]['source_receipt'])

    def test_scope_all_boundaries_and_fresh_stop(self):
        phases={1:'P0_CONSUMPTION',2:'MOVE',901:'MOVE',902:'ENDPOINT_REPEAT',
            903:'ENDPOINT_REPEAT_PARK',904:'PARK',1023:'PARK'}
        for row,phase in phases.items():
            with self.subTest(row=row):
                result,_,_=evaluate(row)
                self.assertEqual(result['phase'],phase);self.assertEqual(len(result['events']),1)
        before,after=state(1),state(2,[.18*d.H,0,0,0,0,0])
        old=d.evaluate_acceleration(before,after)
        self.assertEqual(len(old['hard_failures']),1);self.assertEqual(old['events'],[])
        for row in (0,1024,-1,True):
            with self.subTest(invalid_row=row),self.assertRaises(ValueError):d.phase_for_row(row)

    def test_scope_wrong_identity_phase_policy_and_required_references(self):
        before,after=state(2),state(3);valid=scope(1,before,after)
        changes=[('profile','old_profile'),('policy_version','old_version'),('attempt_id',''),
            ('row',0),('row',1024),('phase','PARK'),('baseline_clock',[3,3*d.H]),
            ('expected_articulation_identity',{'wrong':1}),('expected_carrier_identity',{'wrong':1}),
            ('admission_ref',None),('raw_refs',{}),('reference_point','COM'),('frame','body')]
        for key,value in changes:
            bad=copy.deepcopy(valid);bad[key]=value
            with self.subTest(key=key,value=value),self.assertRaises((ValueError,KeyError,TypeError)):
                d.evaluate_acceleration(before,after,policy=d.RECORD_MODEL_BUDGET_EVENT,scope=bad)
        for policy in ('skip',None,False):
            with self.subTest(policy=policy),self.assertRaises(ValueError):
                d.evaluate_acceleration(before,after,policy=policy)
        for side in ('previous','current'):
            bad=copy.deepcopy(valid);bad['raw_refs'][side]['event']='command_cache'
            with self.subTest(side=side),self.assertRaises(ValueError):
                d.evaluate_acceleration(before,after,policy=d.RECORD_MODEL_BUDGET_EVENT,scope=bad)

    def test_nan_inf_shape_clock_h_source_rejected_without_fallback(self):
        for bad_value in (np.nan,np.inf,-np.inf):
            before,after=state(2),state(3,[bad_value,0,0,0,0,0])
            with self.subTest(nonfinite=str(bad_value)),self.assertRaises(ValueError):
                d.evaluate_acceleration(before,after,policy=d.RECORD_MODEL_BUDGET_EVENT,scope=scope(1,before,after))
        for mode in ('shape','stale','skip','wrong_h','source','identity'):
            before,after=state(2),state(3);s=scope(1,before,after);h=d.H
            if mode=='shape':after['root_link_velocity_w']=np.zeros(3)
            if mode=='stale':after['clock']=before['clock'][:]
            if mode=='skip':after['clock']=[4,4*d.H]
            if mode=='wrong_h':h=1/120
            if mode=='source':after['source']='command'
            if mode=='identity':after['identity']['generation']=2
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                d.evaluate_acceleration(before,after,policy=d.RECORD_MODEL_BUDGET_EVENT,scope=s,h=h)

    def test_writer_continues_tracking_fd_and_pair_repeats_same_fact(self):
        before=state(2);after=state(3,[.18*d.H,0,0,0,0,0]);saved=[]
        writer=NumericGuard(before)
        with self.assertRaises(pc.PoseCheckError):writer.check_next(after,np.eye(4))
        self.assertTrue(writer.poisoned)
        writer=NumericGuard(before);s=scope(1,before,after)
        row=writer.check_next(after,np.eye(4),acceleration_policy=d.RECORD_MODEL_BUDGET_EVENT,
            acceleration_scope=s,acceleration_sink=saved.append)
        self.assertTrue(row['checks_passed']);self.assertFalse(writer.poisoned)
        self.assertEqual(writer.check_counts['root_tracking'],1)
        self.assertEqual(writer.check_counts['root_interval_velocity'],1)
        pair=c.pair_metrics(before,after,acceleration_policy=d.RECORD_MODEL_BUDGET_EVENT,acceleration_scope=s)
        self.assertTrue(pair['passed']);self.assertEqual(saved,[pair['acceleration']])
        self.assertEqual(saved[0],row['acceleration'])

    def test_acceleration_fact_survives_other_hard_first_failure(self):
        for mode in ('fd','tracking','speed','sink'):
            before=state(2);after=state(3,[.18*d.H,0,0,0,0,0]);reference=np.eye(4);saved=[]
            if mode=='fd':after['root_link_velocity_w'][0]=.002
            if mode=='tracking':reference[0,3]=.001
            if mode=='speed':after['root_link_velocity_w'][0]=.11
            def sink(value):
                saved.append(value)
                if mode=='sink':raise OSError('synthetic durable write failure')
            writer=NumericGuard(before)
            with self.subTest(mode=mode),self.assertRaises((pc.PoseCheckError,OSError)):
                writer.check_next(after,reference,acceleration_policy=d.RECORD_MODEL_BUDGET_EVENT,
                    acceleration_scope=scope(1,before,after),acceleration_sink=sink)
            self.assertTrue(writer.poisoned);self.assertEqual(writer.observations,0)
            self.assertEqual(len(saved),1);self.assertTrue(saved[0]['events'])
            self.assertFalse(writer.last_record['checks_passed'])
        with self.assertRaises(pc.PoseCheckError):
            NumericGuard(before).check_next(after,reference,acceleration_policy=d.RECORD_MODEL_BUDGET_EVENT,
                acceleration_scope=scope(1,before,after))

    def test_axes_deduplicate_and_sticky_summary_without_target_key(self):
        accumulator=d.AccelerationAccumulator('CPU_NOMINAL_ATTEMPT')
        for row,(linear,angular) in enumerate(((0,0),(.18,0),(0,.5),(.18,.5),(0,0)),1):
            result,_,_=evaluate(row,linear,angular)
            expected=int(linear!=0)+int(angular!=0)
            self.assertEqual(len(accumulator.observe(result)),expected)
            self.assertEqual(accumulator.observe(copy.deepcopy(result)),[])
        summary=accumulator.summary()
        self.assertEqual(summary['observed_interval_count'],5)
        self.assertEqual(summary['event_count'],4)
        self.assertEqual(summary['interval_count_with_deviation'],3)
        self.assertEqual(summary['longest_consecutive_deviation_intervals'],3)
        self.assertEqual(summary['longest_consecutive_deviation_run']['first']['row'],2)
        self.assertEqual(summary['longest_consecutive_deviation_run']['last']['row'],4)
        self.assertEqual(summary['axis_statistics']['linear']['longest_consecutive_deviation_intervals'],1)
        self.assertEqual(summary['axis_statistics']['angular']['longest_consecutive_deviation_intervals'],2)
        self.assertEqual(summary['acceleration_model_consistency'],'DEVIATION')
        self.assertEqual(summary['first_model_deviation']['row'],2)
        self.assertEqual(summary['last_model_deviation']['row'],4)

    def test_unknown_gap_and_changed_duplicate_cannot_form_false_run(self):
        accumulator=d.AccelerationAccumulator('CPU_NOMINAL_ATTEMPT')
        for row in (1,2):accumulator.observe(evaluate(row)[0])
        accumulator.mark_unknown(clock=[5,5*d.H],row=3)
        last=evaluate(4)[0];accumulator.observe(last);accumulator.observe(evaluate(6)[0])
        summary=accumulator.summary()
        self.assertEqual(summary['longest_consecutive_deviation_intervals'],2)
        self.assertEqual(summary['unknown_interval_count'],1);self.assertEqual(summary['coverage_gap_count'],2)
        with self.assertRaises(ValueError):accumulator.observe(last)
        current=evaluate(6)[0];current['events'][0]['value']+=1
        with self.assertRaises(ValueError):accumulator.observe(current)
        self.assertEqual(accumulator.summary()['event_count'],4)

    def test_full_fixed_window_and_deviation_are_independent_of_completion(self):
        accumulator=d.AccelerationAccumulator('CPU_NOMINAL_ATTEMPT')
        for row in range(1,1024):
            result,_,_=evaluate(row,.18 if row in (1,450,903,904,1023) else 0.,0.)
            accumulator.observe(result)
        summary=accumulator.summary()
        self.assertEqual(summary['observed_interval_count'],1023)
        self.assertEqual(summary['event_count'],5)
        self.assertEqual(summary['phase_event_counts']['PARK'],2)
        self.assertEqual(summary['acceleration_model_consistency'],'DEVIATION')
        self.assertEqual(summary['actual_arm_enable'],'BLOCKED')
        self.assertNotIn('execution_complete',summary)
        self.assertLess(len(json.dumps(summary)),15000)

    def test_manifest_original_gate_values_and_forbidden_imports(self):
        manifest=d.policy_manifest()
        self.assertEqual(manifest['comparison_limits'][d.ACCELERATION_GATES[0]],.1+.0012)
        self.assertEqual(manifest['comparison_limits'][d.ACCELERATION_GATES[1]],.3+.0012)
        self.assertEqual(manifest['affected_rows'],[1,1023])
        self.assertEqual(native.THRESHOLDS['fd_linear_mps'],.0017)
        self.assertEqual(native.THRESHOLDS['fd_angular_rps'],.0025)
        self.assertFalse(CpuOnly.forbidden & {key.split('.')[0] for key in sys.modules})


if __name__=='__main__':unittest.main()
