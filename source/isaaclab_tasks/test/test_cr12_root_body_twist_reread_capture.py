"""Small SYNTHETIC CPU ports; no native wrapper, App, or full route is executed."""
from __future__ import annotations

import copy
import importlib.abc
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))


class _NativeBarrier(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'omni','carb','isaacsim','isaaclab','torch','pxr','warp','cupy','cuda','usdrt'}:
            raise ImportError('CPU_ONLY: '+fullname)


sys.meta_path.insert(0, _NativeBarrier())
import _cr12_root_body_twist_reread as probe
from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter
from _cr12_mobile_native import GETTERS
from test_cr12_mounted_numpy_adapter import Fixture, PD
from _cr12_asset_math import APPROVED_BODIES
from _cr12_native_time import NATIVE_DT


def context(completed=921):
    clock = dict(pre_count=completed, post_count=completed, pending=0,
        completed_time_s=completed*NATIVE_DT, phase='OUTSIDE_STEP', play_generation=1)
    return dict(clock=clock, owner=dict(clock=copy.deepcopy(clock), owner_token=completed,
        accepted_sequence=completed, python_thread_id=1),
        identity=dict(stage='SYNTHETIC_STAGE', play_generation=1),
        view_identity=dict(simulation_view_id='SYNTHETIC_SIM', rigid_view_id='SYNTHETIC_CARRIER'))


def pure_fixture():
    r0 = np.zeros((1,6),np.float32); r0[0,4] = -.00015
    l0 = np.zeros((1,7,6),np.float32)
    first = {}
    ctx = context()
    for i, (kind, value) in enumerate((('root',r0),('link',l0))):
        first[kind] = dict(api=probe.APIS[kind], value=value.copy(),
            packet=probe.diagnostic_snapshot(value)[1],
            raw_ref=dict(event='mounted_native_getter',journal_sequence=10+i),
            before_clock=[921,921*NATIVE_DT], after_clock=[921,921*NATIVE_DT])
    scope=dict(profile=probe.PROFILE,attempt_id='SYNTHETIC_ONLY',relative_row=919,baseline_completed=2,
        context=ctx,native_sample_ref=dict(event='mounted_native_sample',journal_sequence=20),
        mapping=dict(root_body_index=0,root_path='/agv',body_paths=['/agv']+['/link'+str(i) for i in range(1,7)]))
    sample=dict(clock=[921,921*NATIVE_DT],root_com_velocity_w=r0[0].astype(np.float64),
        body_com_velocity_w=l0[0].astype(np.float64),q=np.zeros(6))
    trace=[]
    def save(row):
        trace.append(copy.deepcopy(row))
        return dict(event=row['event'],journal_sequence=len(trace))
    ports=dict(sample=sample,original_buffers=dict(root=r0,link=l0),
        context_now=lambda:copy.deepcopy(ctx),read_link=lambda:l0,read_root=lambda:r0,durable_save=save)
    return first,scope,ports,trace


def adapter_fixture(*, enabled=True):
    f=Fixture(); old=f.adapter
    f.adapter=TaskStationPlanarNumpyAdapter(f.sim,f.carrier,info=f.fx.info,model=f.fx.model,
        expected_bodies=APPROVED_BODIES,usd_bodies=f.usd_bodies,configuration=f.configuration,
        selected_pd=PD,ground_path=old.ground_path,clock=f.fx.clock,guard=f.guard,
        record=lambda row:f.rows.append(copy.deepcopy(row)))
    f.fx.tick=921; f.fx.time=921*NATIVE_DT
    f.art.values['get_root_velocities'][0,4]=-.00015
    f.art.values['get_link_velocities'][:]=0
    if enabled:
        f.adapter.enable_root_body_reread(profile=probe.PROFILE,attempt_id='SYNTHETIC_ONLY',
            context_now=lambda:context(f.fx.tick),
            event_ref=lambda event:dict(event=event,journal_sequence=len(f.rows)))
    sample=f.adapter.initialize()['first_sample']
    return f,sample


class RereadCaptureTests(unittest.TestCase):
    def test_default_off_and_original_getter_copy_order(self):
        f,sample=adapter_fixture(enabled=False)
        before=list(f.art.calls)
        result=f.adapter.observe_root_body_reread(sample,relative_row=919,baseline_completed=2)
        self.assertEqual(result['reason'],'DISABLED')
        self.assertEqual(f.art.calls,before)
        self.assertEqual(f.adapter.provider.return_buffers,{})
        self.assertEqual(before[-8:],list(GETTERS))
        self.assertEqual(f.sim.sync_calls,1)

    def test_actual_adapter_port_is_separate_once_and_releases_references(self):
        f,sample=adapter_fixture(); a=f.adapter
        before=copy.deepcopy(a.getter_packets); partial=copy.deepcopy(a.provider.partial_raw_read)
        digest=probe.sample_digest(sample); counts=dict(a.provider.getter_counts); calls=list(f.art.calls)
        def mutation(name, fixture):
            if name=='get_link_velocities':
                fixture.art.values[name][:]=fixture.art.values['get_root_velocities'][:,None,:]
        f.getter_mutation=mutation
        result=a.observe_root_body_reread(sample,relative_row=919,baseline_completed=2,
            native_sample_ref=dict(event='mounted_native_sample',journal_sequence=99))
        self.assertEqual(result['transaction_status'],'COMPLETE')
        self.assertEqual(f.art.calls[len(calls):],['get_link_velocities','get_root_velocities'])
        self.assertEqual(a.getter_packets,before)
        self.assertEqual(a.provider.partial_raw_read,partial)
        self.assertEqual(a.provider.getter_counts,counts)
        self.assertEqual(probe.sample_digest(sample),digest)
        self.assertFalse(result['first_comparison']['exact_equal'])
        self.assertTrue(result['comparisons']['R1_minus_L1_AGV']['exact_equal'])
        self.assertEqual(result['buffers_after']['link']['status'],'CHANGED')
        self.assertEqual(result['native_counts']['link'],dict(attempted=1,returned=1,exception=0))
        self.assertEqual(f.sim.sync_calls,1)
        self.assertFalse(result['source_receipt_issued'])
        again=a.observe_root_body_reread(sample,relative_row=919,baseline_completed=2)
        self.assertEqual(again['reason'],'ALREADY_USED')
        self.assertEqual(len(f.art.calls),len(calls)+2)
        a.release_root_body_reread_buffers()
        self.assertEqual(a.provider.return_buffers,{})

    def test_equal_signed_zero_small_difference_and_domain(self):
        for mode in ('equal','signed_zero','below_old_limit','all_zero'):
            with self.subTest(mode=mode):
                first,scope,ports,trace=pure_fixture()
                if mode in ('equal','all_zero','signed_zero'):
                    first['root']['value'][:]=0
                    if mode=='signed_zero':first['root']['value'][0,0]=-0.
                else:first['root']['value'][0,4]=np.float32(1e-7)
                r=probe.RootBodyTwistReread().observe(first,scope,**ports)
                self.assertEqual(r['triggered'],mode=='below_old_limit')
                if mode!='below_old_limit':self.assertEqual(trace,[])
        f,s=adapter_fixture()
        before=len(f.art.calls)
        for row in (0,1,902,1024):
            with self.subTest(row=row):
                self.assertEqual(f.adapter.observe_root_body_reread(s,relative_row=row,
                    baseline_completed=2)['reason'],'OUTSIDE_PARKING_DOMAIN')
        self.assertEqual(len(f.art.calls),before)

    def test_first_persistence_failure_prevents_reads_and_retry(self):
        first,scope,ports,trace=pure_fixture(); p=probe.RootBodyTwistReread(); calls=[]
        def fail(row):raise OSError('SYNTHETIC durable failure')
        ports.update(durable_save=fail,read_link=lambda:calls.append('L'),read_root=lambda:calls.append('R'))
        r=p.observe(first,scope,**ports)
        self.assertEqual(r['transaction_status'],'PARTIAL'); self.assertEqual(calls,[])
        self.assertEqual(p.observe(first,scope,**ports)['reason'],'ALREADY_USED')

    def test_invalid_returns_are_saved_before_validation_and_stop_root(self):
        cases=[None,'nonarray',np.zeros((1,6),np.float32),np.zeros((1,7,6),np.float64)]
        for value in (np.nan,np.inf,-np.inf):
            x=np.zeros((1,7,6),np.float32);x[0,0,0]=value;cases.append(x)
        for i,value in enumerate(cases):
            with self.subTest(case=i):
                first,scope,ports,trace=pure_fixture(); calls=[]
                ports.update(read_link=lambda:value,read_root=lambda:calls.append('R'))
                r=probe.RootBodyTwistReread().observe(first,scope,**ports)
                self.assertEqual(r['transaction_status'],'PARTIAL');self.assertEqual(calls,[])
                returned=[v for v in trace if v['event'].endswith('_returned')]
                self.assertEqual(len(returned),1)
                json.dumps(returned,allow_nan=False)
                self.assertEqual(r['counts']['link'],dict(attempted=1,returned=1,exception=0))

    def test_after_context_error_or_change_preserves_return(self):
        for mode in ('throw','clock','owner','identity','view'):
            with self.subTest(mode=mode):
                first,scope,ports,trace=pure_fixture(); calls=[]; n=[0]
                def get_context():
                    n[0]+=1
                    if n[0]<3:return copy.deepcopy(scope['context'])
                    if mode=='throw':raise RuntimeError('SYNTHETIC context unavailable')
                    value=copy.deepcopy(scope['context'])
                    if mode=='clock':value['clock']['post_count']+=1
                    elif mode=='owner':value['owner']['owner_token']+=1
                    elif mode=='identity':value['identity']['stage']='CHANGED'
                    else:value['view_identity']['rigid_view_id']='CHANGED'
                    return value
                ports.update(context_now=get_context,read_root=lambda:calls.append('R'))
                r=probe.RootBodyTwistReread().observe(first,scope,**ports)
                self.assertEqual(r['transaction_status'],'PARTIAL');self.assertEqual(calls,[])
                self.assertIn('link',r['repeats'])
                self.assertTrue(any(x['event'].endswith('_returned') for x in trace))

    def test_native_exception_and_owner_failure_are_distinct(self):
        f,s=adapter_fixture();f.fail_getter='get_link_velocities'
        r=f.adapter.observe_root_body_reread(s,relative_row=919,baseline_completed=2)
        self.assertEqual(r['transaction_status'],'PARTIAL')
        self.assertEqual(r['native_counts']['link'],dict(attempted=1,returned=0,exception=1))
        self.assertEqual(r['native_counts']['root']['attempted'],0)
        f.adapter.release_root_body_reread_buffers()
        f,s=adapter_fixture();f.active=False;before=len(f.art.calls)
        with self.assertRaises(RuntimeError):
            f.adapter.observe_root_body_reread(s,relative_row=919,baseline_completed=2)
        self.assertEqual(len(f.art.calls),before)

    def test_partial_keeps_single_valid_return_comparison_without_live_buffer_access(self):
        first,scope,ports,trace=pure_fixture()
        link=first['link']['value'].copy();link[0,0,0]=np.float32(1e-6)
        def fail_root():raise RuntimeError('SYNTHETIC second native read failed')
        ports.update(read_link=lambda:link,read_root=fail_root)
        r=probe.RootBodyTwistReread().observe(first,scope,**ports)
        self.assertEqual(r['transaction_status'],'PARTIAL')
        self.assertIn('L1_minus_L0',r['comparisons'])
        self.assertIn('L1_AGV_minus_R0',r['comparisons'])
        self.assertNotIn('R1_minus_R0',r['comparisons'])
        self.assertEqual(r['return_status']['link'],'VALIDATED_RETURN')
        self.assertEqual(r['return_status']['root'],'NATIVE_OR_PORT_EXCEPTION')
        self.assertEqual(r['buffers_after']['root']['status'],'UNKNOWN')
        self.assertTrue(r['comparison_domain'].startswith('CPU_RECOMPUTED'))
        error=[v for v in trace if v['event'].endswith('_error')][-1]
        self.assertEqual(error['comparisons'],r['comparisons'])

    def test_bad_scope_first_mapping_clock_and_sample_mutation(self):
        for mode in ('profile','baseline','index','path','clock','missing_reference','nonfinite_first'):
            with self.subTest(mode=mode):
                first,scope,ports,trace=pure_fixture()
                if mode=='profile':scope['profile']='OLD_PROFILE'
                elif mode=='baseline':scope['baseline_completed']=3
                elif mode=='index':scope['mapping']['root_body_index']=8
                elif mode=='path':scope['mapping']['root_path']='/wrong'
                elif mode=='clock':first['root']['after_clock'][0]-=1
                elif mode=='missing_reference':first['root']['raw_ref']={}
                else:first['root']['value'][0,0]=np.nan
                with self.assertRaises(probe.RereadEvidenceError):
                    probe.RootBodyTwistReread().observe(first,scope,**ports)
                self.assertEqual(trace,[])
        first,scope,ports,trace=pure_fixture()
        def mutate():
            ports['sample']['q'][0]=1
            return first['root']['value']
        ports['read_root']=mutate
        r=probe.RootBodyTwistReread().observe(first,scope,**ports)
        self.assertEqual(r['transaction_status'],'PARTIAL')
        self.assertFalse(r['original_sample_unchanged'])


if __name__=='__main__':
    unittest.main()
