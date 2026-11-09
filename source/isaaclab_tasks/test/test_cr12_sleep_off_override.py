"""Small synthetic USD ports; no native import, physics, asset write, or App."""
from __future__ import annotations

import copy
import importlib.abc
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))


class _NativeBarrier(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'omni','carb','pxr','torch','isaacsim','isaaclab','cuda','warp','usdrt'}:
            raise ImportError('CPU_ONLY: '+fullname)


sys.meta_path.insert(0, _NativeBarrier())
import _cr12_sleep_off_override as override

PATH = '/World/CR12/agv'
INFO = dict(body_paths=dict(agv=PATH), articulation_roots=[PATH])
TIME = object()
TIMING = dict(phase='SYNTHETIC_SOURCE_CREATE', identity=dict(stage='anon:scene',stage_id=47,playing=False),
    clock=dict(pre_count=0,post_count=0,pending=0), play_armed=False,
    simulation_view_creations=0,source_tensor_start=0,runtime_simulation_view_absent=True,
    runtime_native_view_absent=True,source_simulation_view_absent=True,source_native_view_absent=True)


class Layer:
    def __init__(self, name):
        self.identifier=name; self.anonymous=True; self.properties={}
    def GetLayer(self):return self
    def GetAttributeAtPath(self,path):return self.properties.get(path)


class Spec:
    def __init__(self, layer, path, value):self.layer,self.path,self.default=layer,path,value
    def HasInfo(self,name):return name=='default'


class Attribute:
    def __init__(self,stage,name,value):
        self.stage,self.name,self.value=stage,name,value
        self.type_name='float';self.valid=True;self.stack=[];self.calls=[]
        self.set_return=True;self.ignore_set=False;self.raise_set=None;self.resolve_error=False
    def __bool__(self):return self.valid
    def IsValid(self):return self.valid
    def GetName(self):return self.name
    def GetTypeName(self):return self.type_name
    def GetPath(self):return PATH+'.'+self.name
    def Get(self):return self.value
    def HasAuthoredValueOpinion(self):return bool(self.stack)
    def GetPropertyStack(self,time):
        if time is not TIME:raise AssertionError('Explicit default TimeCode required')
        return self.stack
    def GetResolveInfo(self):
        if self.resolve_error:raise RuntimeError('SYNTHETIC optional metadata unavailable')
        return SimpleNamespace(GetSource=lambda:'Default' if self.stack else 'Fallback',ValueIsBlocked=lambda:False)
    def Set(self,value):
        self.calls.append((self.stage.target,value))
        if self.raise_set:raise self.raise_set
        if not self.ignore_set:
            self.value=value
            spec=Spec(self.stage.target,self.GetPath(),value)
            self.stage.target.properties[self.GetPath()]=spec
            self.stack=[spec]+[s for s in self.stack if s.layer is not self.stage.target]
        return self.set_return


class RootAPI:pass


class PhysxAPI:
    def __init__(self,prim):self.prim=prim
    def GetSleepThresholdAttr(self):return self.prim.stage.attr


class Prim:
    def __init__(self,stage):self.stage=stage;self.valid=True;self.applied=True
    def __bool__(self):return self.valid
    def IsValid(self):return self.valid
    def GetPath(self):return PATH
    def HasAPI(self,api):return self.applied and api in (RootAPI,PhysxAPI)
    def GetAppliedSchemas(self):return ['PhysicsArticulationRootAPI','PhysxArticulationAPI']
    def GetAttributes(self):return [self.stage.attr,*self.stage.other]


class Stage:
    def __init__(self):
        self.root=Layer('anon:scene');self.session=Layer('anon:session');self.target=self.root
        self.edit_calls=[];self.prim=Prim(self)
        self.attr=Attribute(self,override.PROPERTY_NAME,float(0.00005))
        self.other=[Attribute(self,'physxArticulation:stabilizationThreshold',.0001),
                    Attribute(self,'physxArticulation:solverPositionIterationCount',8)]
    def GetPrimAtPath(self,path):return self.prim if path==PATH else None
    def GetSessionLayer(self):return self.session
    def GetRootLayer(self):return self.root
    def GetEditTarget(self):return self.target
    def SetEditTarget(self,target):self.edit_calls.append(target);self.target=target


PHYSX=SimpleNamespace(PhysxArticulationAPI=PhysxAPI)
PHYSICS=SimpleNamespace(ArticulationRootAPI=RootAPI)
MODULES=dict(physx_schema=PHYSX,usd_physics=PHYSICS,default_time=TIME)


def apply(stage, **kwargs):
    values=dict(profile=override.PROFILE,timing=copy.deepcopy(TIMING),**MODULES);values.update(kwargs)
    return override.apply_sleep_off(stage,INFO,**values)


class SleepOffOverrideTests(unittest.TestCase):
    def test_exact_single_session_attribute_restored_and_preplay_readonly(self):
        for authored in (False,True):
            with self.subTest(authored=authored):
                stage=Stage()
                if authored:stage.attr.stack=[Spec(stage.root,stage.attr.GetPath(),stage.attr.value)]
                old=stage.attr.value;record=apply(stage)
                self.assertEqual(record['status'],'CONFIGURED');self.assertEqual(record['before']['value'],old)
                self.assertEqual(record['before']['classification'],'AUTHORED' if authored else 'SCHEMA_FALLBACK')
                self.assertEqual(stage.attr.calls,[(stage.session,0.)]);self.assertIs(stage.target,stage.root)
                self.assertEqual(record['setter_count'],1);self.assertTrue(record['edit_target_restored'])
                self.assertEqual(record['applied_readback']['session_is_strongest'],True)
                self.assertTrue(record['non_target_articulation_unchanged'])
                self.assertEqual(stage.root.properties,{})
                self.assertEqual(set(stage.session.properties),{PATH+'.'+override.PROPERTY_NAME})
                self.assertTrue(all(a.calls==[] for a in stage.other))
                after=override.verify_sleep_off(stage,INFO,record,phase='PREPLAY',timing=TIMING,**MODULES)
                self.assertEqual(after['status'],'VERIFIED');self.assertEqual(len(stage.attr.calls),1)
                json.dumps(record,allow_nan=False)

    def test_old_profile_does_not_touch_stage_or_import_usd(self):
        result=override.apply_sleep_off(object(),{},profile='OLD_PROFILE',timing=None)
        self.assertEqual(result['status'],'NOT_APPLIED');self.assertEqual(result['setter_count'],0)

    def test_no_intervention_or_wrong_object_never_writes(self):
        for case in ('zero','negative','nan','wrong_path','missing_api','wrong_type','wrong_root','file_session'):
            with self.subTest(case=case):
                stage=Stage();info=copy.deepcopy(INFO)
                if case=='zero':stage.attr.value=0.
                elif case=='negative':stage.attr.value=-1.
                elif case=='nan':stage.attr.value=float('nan')
                elif case=='wrong_path':info['body_paths']['agv']='/World/CR12Carrier'
                elif case=='missing_api':stage.prim.applied=False
                elif case=='wrong_type':stage.attr.type_name='double'
                elif case=='wrong_root':info['articulation_roots']=['/World/old_fixed_joint']
                else:stage.session.anonymous=False
                with self.assertRaises(override.SleepOverrideError):
                    override.apply_sleep_off(stage,info,profile=override.PROFILE,timing=TIMING,**MODULES)
                self.assertEqual(stage.attr.calls,[]);self.assertIs(stage.target,stage.root)

    def test_timing_after_play_or_native_creation_cannot_write(self):
        for case in ('playing','armed','pre','post','pending','view_count','tensor_start','native','stage_id'):
            with self.subTest(case=case):
                stage=Stage();timing=copy.deepcopy(TIMING)
                if case=='playing':timing['identity']['playing']=True
                elif case=='armed':timing['play_armed']=True
                elif case in ('pre','post'):timing['clock'][case+'_count']=1
                elif case=='pending':timing['clock']['pending']=1
                elif case=='view_count':timing['simulation_view_creations']=1
                elif case=='tensor_start':timing['source_tensor_start']=1
                elif case=='native':timing['runtime_native_view_absent']=False
                else:timing['identity']['stage_id']=None
                with self.assertRaises(override.SleepOverrideError):apply(stage,timing=timing)
                self.assertEqual(stage.attr.calls,[])

    def test_set_failures_restore_target_and_do_not_claim_configured(self):
        for case in ('raise','false','ignored','wrong_edit_target','changed_other'):
            with self.subTest(case=case):
                stage=Stage()
                if case=='raise':stage.attr.raise_set=RuntimeError('SYNTHETIC write error')
                elif case=='false':stage.attr.set_return=False
                elif case=='ignored':stage.attr.ignore_set=True
                elif case=='wrong_edit_target':stage.SetEditTarget=lambda target:None
                else:
                    original=stage.attr.Set
                    def set_and_change(value):stage.other[0].value=3.;return original(value)
                    stage.attr.Set=set_and_change
                with self.assertRaises(override.SleepOverrideError) as caught:apply(stage)
                self.assertEqual(caught.exception.record['status'],'NOT_ESTABLISHED')
                self.assertIs(stage.target,stage.root)
                if case=='wrong_edit_target':self.assertEqual(stage.attr.calls,[])

    def test_readback_detects_overwrite_and_other_change_without_reapplying(self):
        for case in ('value','stronger','other','stage'):
            with self.subTest(case=case):
                stage=Stage();record=apply(stage);timing=copy.deepcopy(TIMING)
                if case=='value':stage.attr.value=.00005
                elif case=='stronger':stage.attr.stack.insert(0,Spec(stage.root,stage.attr.GetPath(),0.))
                elif case=='other':stage.other[0].value=.2
                else:timing['identity']['stage_id']+=1
                with self.assertRaises(override.SleepOverrideError):
                    override.verify_sleep_off(stage,INFO,record,phase='PREPLAY',timing=timing,**MODULES)
                self.assertEqual(len(stage.attr.calls),1)

    def test_optional_resolve_metadata_unknown_and_repeated_apply_no_second_set(self):
        stage=Stage();stage.attr.resolve_error=True
        record=apply(stage)
        self.assertEqual(record['status'],'CONFIGURED')
        self.assertIn('resolve_info',record['before']['metadata_unknown'])
        self.assertEqual(record['before']['classification'],'UNKNOWN')
        with self.assertRaises(override.SleepOverrideError):apply(stage)
        self.assertEqual(len(stage.attr.calls),1)

    def test_real_source_create_hook_order_and_old_default_isolation(self):
        import run_cr12_mounted_transfer as entry
        import _cr12_mounted_transfer_scene as scene
        class Base:
            def __init__(self,**kwargs):pass
        for enabled in (False,True):
            with self.subTest(enabled=enabled):
                events=[];info=copy.deepcopy(INFO)
                runtime=SimpleNamespace(contract=SimpleNamespace(SLEEP_OFF_INTERVENTION=enabled,CANDIDATE=override.PROFILE),
                    _identity_check=lambda:copy.deepcopy(TIMING['identity']),clock=lambda:copy.deepcopy(TIMING['clock']),
                    _armed=False,simulation_view_creations=0,source_calls={'tensor_start':0},sim_view=None,native=None,
                    emit=lambda row:events.append(row['event']))
                def author(stage):events.append('author');return dict(info=info)
                def configure(stage,actual_info,**kwargs):
                    self.assertIs(actual_info,info);events.append('apply')
                    self.assertEqual(kwargs['timing']['phase'],'SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION')
                    return dict(status='CONFIGURED')
                with mock.patch.object(scene,'author_mounted_scene',author),mock.patch.object(override,'apply_sleep_off',configure):
                    demo=entry.make_source_class(Base,runtime)();demo.create(object())
                self.assertEqual(events,['author','apply','sleep_off_override_applied'] if enabled else ['author'])
                self.assertIsNone(demo.sim);self.assertIsNone(demo._movingRB)
                self.assertEqual('sleep_off_override' in demo.context,enabled)

    def test_real_planar_preplay_wrapper_preserves_old_hook_and_snapshot_return(self):
        import run_cr12_task_station_planar_motion as entry
        for enabled in (False,True):
            with self.subTest(enabled=enabled):
                captured={};events=[];snapshot={'evidence':'SYNTHETIC_ORIGINAL_DRIVE_SNAPSHOT'}
                record={'status':'CONFIGURED'};verification={'status':'VERIFIED'}
                runtime=SimpleNamespace(emit=lambda row:events.append(row))
                demo=SimpleNamespace(context=dict(info=INFO,sleep_off_override=record))
                selected=SimpleNamespace(SLEEP_OFF_INTERVENTION=enabled)
                def run(*args,**kwargs):captured.update(kwargs);return 'CALLED_ORIGINAL_MOUNTED'
                original=mock.Mock(return_value=snapshot)
                with mock.patch.object(entry.mounted,'run_mounted',run),\
                        mock.patch.object(entry,'preplay_evidence',original),\
                        mock.patch.object(override,'capture_timing',return_value=TIMING) as timing_call,\
                        mock.patch.object(override,'verify_sleep_off',return_value=verification) as verify_call:
                    result=entry.run_planar(None,None,None,None,{},candidate_contract=selected)
                    self.assertEqual(result,'CALLED_ORIGINAL_MOUNTED')
                    self.assertIs(captured['candidate_contract'],selected)
                    if not enabled:self.assertIs(captured['preplay_hook'],original)
                    stage=object();actual=captured['preplay_hook'](stage,demo,runtime)
                    self.assertIs(actual,snapshot);original.assert_called_once_with(stage,demo,runtime)
                    if enabled:
                        verify_call.assert_called_once_with(stage,INFO,record,
                            phase='PREPLAY_AFTER_CONFIGURATION',timing=TIMING)
                        timing_call.assert_called_once_with(runtime,demo,phase='PREPLAY_AFTER_CONFIGURATION')
                        self.assertEqual(events,[dict(event='sleep_off_override_verified',verification=verification)])
                    else:
                        self.assertEqual(events,[]);verify_call.assert_not_called();timing_call.assert_not_called()


if __name__=='__main__':unittest.main()
