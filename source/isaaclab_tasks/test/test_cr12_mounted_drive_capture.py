"""CPU-only tests of the real narrow snapshot/capture adapter; no Kit/App."""
import ast
import copy
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

import _cr12_mounted_drive_capture as capture
from _cr12_mounted_numpy_adapter import _ReadView
from _cr12_native_time import NATIVE_DT


def source_fixture():
    rows = []
    for index, name in enumerate(capture.JOINT_NAMES, 1):
        props = {}
        for field, unit in (('state_position', 'degree'), ('state_velocity', 'degree/second'),
                            ('position_target', 'degree'), ('velocity_target', 'degree/second')):
            value = float(index*9 if 'position' in field else -index*3)
            props[field] = dict(value=value, unit=unit, classification='AUTHORED')
        rows.append(dict(joint_name=name, prim_name=name, prim_path='/World/CR12/joints/'+name,
            joint_type='PhysicsRevoluteJoint', properties=props))
    return dict(joints=rows)


class TargetView:
    def __init__(self, source, permutation=(3, 0, 5, 2, 1, 4)):
        self.shared_metatype = SimpleNamespace(dof_names=[capture.JOINT_NAMES[i] for i in permutation], dof_types=[0]*6)
        self.dof_paths = [[source['joints'][i]['prim_path'] for i in permutation]]
        self.position = np.asarray([[math.radians(source['joints'][i]['properties']['position_target']['value'])
            for i in permutation]], dtype=np.float32)
        self.velocity = np.asarray([[math.radians(source['joints'][i]['properties']['velocity_target']['value'])
            for i in permutation]], dtype=np.float32)
        self.buffer = np.zeros((1, 6), dtype=np.float32)
        self.getter_log = []
        self.position_result = self.velocity_result = None
        self.velocity_error = None
        self.hook = None

    def get_dof_position_targets(self):
        self.getter_log.append('position')
        if self.position_result is not None:
            return self.position_result
        self.buffer[:] = self.position
        return self.buffer

    def get_dof_velocity_targets(self):
        self.getter_log.append('velocity')
        if self.velocity_error:
            raise self.velocity_error
        if self.hook:
            self.hook()
        if self.velocity_result is not None:
            return self.velocity_result
        self.buffer[:] = self.velocity
        return self.buffer


class CpuAdapter(capture.DriveEvidenceNumpyAdapter):
    """Synthetic owner/native identity only; real forwarding and capture methods."""
    def __init__(self, source=None):
        source = source or source_fixture()
        self.source_snapshot = copy.deepcopy(source)
        self.articulation = TargetView(source)
        names = self.articulation.shared_metatype.dof_names
        self.provider = SimpleNamespace(joint_ids=[names.index(name) for name in capture.JOINT_NAMES])
        self.robot = SimpleNamespace(root_physx_view=_ReadView(self, self.articulation, 'articulation'))
        self.completed = 1
        self.clock = lambda: (self.completed, self.completed*NATIVE_DT)
        self.capture_context = lambda: dict(owner='owner1', stage='stage1', play=1, clock=list(self.clock()))
        self.events = []
        self.calls, self.getter_packets = {}, {}
        self.first_failure = None
        self.drive_target_samples = []
        self.drive_target_attempts = dict(position=0, velocity=0)
        self.drive_target_successes = dict(position=0, velocity=0)
        self.drive_target_sealed = False

    def _guard(self):
        if self.first_failure:
            raise RuntimeError('previous failure')
        return self.clock()

    def _emit(self, row):
        self.events.append(copy.deepcopy(row))

    def _current_identity(self):
        return dict(native_view_id=hex(id(self.articulation)))

    def _validate_sample(self, sample):
        if sample['clock'] != self.clock():
            raise ValueError('sample clock')

    def check_passive(self, sample):
        self._validate_sample(sample)

    def sample(self):
        return dict(clock=self.clock(), q=np.arange(6, dtype=float)*.01, dq=np.arange(6, dtype=float)*.02)


class CaptureTests(unittest.TestCase):
    def test_nonzero_permuted_mapping_conversion_and_buffer_independence(self):
        adapter = CpuAdapter()
        expected = adapter.articulation.position.copy()
        row = adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(row['status'], 'COMPLETE')
        self.assertEqual(row['comparison']['status'], 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE')
        self.assertEqual(adapter.articulation.getter_log, ['position', 'velocity'])
        self.assertEqual(row['position']['packet']['values'], expected.tolist())
        self.assertNotEqual(row['position']['packet']['values'], row['velocity']['packet']['values'])
        adapter.articulation.buffer[:] = 800
        self.assertEqual(adapter.drive_target_samples[0]['position']['packet']['values'], expected.tolist())
        self.assertEqual([r['native_index'] for r in row['mapping']], [1, 4, 3, 0, 5, 2])
        self.assertEqual(adapter.drive_target_attempts, dict(position=1, velocity=1))
        self.assertEqual(adapter.drive_target_successes, dict(position=1, velocity=1))

    def test_zero_rule_signed_zero_and_finite_difference_are_not_readiness_epsilon(self):
        source = source_fixture()
        for joint in source['joints']:
            for prop in joint['properties'].values():
                prop['value'] = 0.0
        adapter = CpuAdapter(source)
        adapter.articulation.position[:] = -0.0
        adapter.articulation.velocity[0, 2] = 1e-20
        row = adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(row['comparison']['status'], 'DIFFERENCE_OBSERVED')
        self.assertTrue(all(r['position']['status'] == 'MATCH' for r in row['comparison']['rows']))
        self.assertEqual(row['velocity']['packet']['values'][0][2], float(np.float32(1e-20)))

    def test_missing_source_never_becomes_zero_and_nonzero_one_ulp_diff_retained(self):
        adapter = CpuAdapter()
        adapter.source_snapshot['joints'][0]['properties']['position_target']['value'] = None
        adapter.articulation.position[0, 0] = np.nextafter(adapter.articulation.position[0, 0], np.float32(math.inf))
        row = adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(row['comparison']['rows'][0]['position']['status'], 'UNKNOWN')
        self.assertEqual(row['comparison']['status'], 'DIFFERENCE_OBSERVED')
        self.assertFalse(row['comparison']['all_comparisons_established'])

    def test_native_getter_validation_and_partial_second_failure(self):
        for value in (np.zeros((6,), dtype=np.float32), np.zeros((1,6), dtype=np.float64),
                np.full((1,6), np.nan, dtype=np.float32), np.zeros((1,12), dtype=np.float32)[:,::2], False):
            with self.subTest(value=type(value).__name__):
                adapter = CpuAdapter(); adapter.articulation.position_result = value
                with self.assertRaises(Exception):
                    adapter.capture_drive_targets(adapter.sample())
                self.assertEqual(adapter.drive_target_successes, dict(position=0, velocity=0))
                self.assertEqual(adapter.drive_target_samples[0]['status'], 'PARTIAL')
                self.assertTrue(any(r['event']=='mounted_drive_target_partial' for r in adapter.events))
        adapter = CpuAdapter()
        adapter.articulation.velocity_error = RuntimeError('backend velocity failure')
        with self.assertRaisesRegex(RuntimeError, 'backend velocity failure'):
            adapter.capture_drive_targets(adapter.sample())
        partial = adapter.drive_target_samples[0]
        self.assertTrue(partial['position']['valid'])
        self.assertIsNone(partial['velocity'])
        self.assertEqual(adapter.drive_target_successes, dict(position=1, velocity=0))
        self.assertEqual(adapter.drive_target_attempts, dict(position=1, velocity=1))

    def test_wrong_mapping_type_clock_and_owner_are_rejected(self):
        for mutate in (lambda a:a.articulation.dof_paths[0].reverse(),
                lambda a:a.articulation.shared_metatype.dof_types.__setitem__(0,1),
                lambda a:setattr(a,'completed',2)):
            with self.subTest(mutate=mutate):
                adapter = CpuAdapter(); mutate(adapter)
                with self.assertRaises(Exception):adapter.capture_drive_targets(adapter.sample())
                self.assertEqual(adapter.drive_target_attempts, dict(position=0,velocity=0))
        adapter = CpuAdapter()
        adapter.articulation.hook = lambda:setattr(adapter,'completed',2)
        with self.assertRaises(Exception):adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(adapter.drive_target_successes, dict(position=1,velocity=0))
        adapter = CpuAdapter()
        adapter.articulation.hook = lambda:setattr(adapter,'capture_context',lambda:dict(owner='different'))
        with self.assertRaises(Exception):adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(adapter.drive_target_successes, dict(position=1,velocity=0))

    def test_fixed_four_sample_gate_and_every_control_surface_blocked(self):
        adapter = CpuAdapter()
        for index in range(1,5):
            adapter.completed=index
            self.assertEqual(adapter.capture_drive_targets(adapter.sample())['status'], 'COMPLETE')
        self.assertTrue(adapter.drive_target_sealed)
        self.assertEqual(adapter.drive_target_successes, dict(position=4,velocity=4))
        adapter.completed=5
        with self.assertRaises(Exception):adapter.capture_drive_targets(adapter.sample())
        for method in ('grant_readiness','freeze_q_ref','submit_hold'):
            with self.subTest(method=method):
                fresh=CpuAdapter()
                with self.assertRaises(Exception):getattr(fresh,method)(fresh.sample())
        for api in ('set_dof_position_targets','set_dof_velocity_targets','set_kinematic_targets',
                'set_root_transforms','set_root_velocities','set_dof_positions','apply_forces'):
            with self.subTest(api=api):
                fresh=CpuAdapter(); called=[]
                with self.assertRaises(Exception):fresh._call('test',api,lambda:called.append(True))
                self.assertEqual(called,[])

    def test_installed_public_wrapper_raises_on_false_without_returning_zeros_or_stale_buffer(self):
        api_path=Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py')
        tree=ast.parse(api_path.read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='ArticulationView')
        for name in ('get_dof_position_targets','get_dof_velocity_targets'):
            with self.subTest(name=name):
                node=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)
                namespace={'float32':np.float32}
                exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(api_path),'exec'),namespace)
                backend=SimpleNamespace(**{name:lambda descriptor:False})
                frontend=SimpleNamespace(create_tensor=lambda shape,dtype:(np.zeros(shape,dtype=dtype),object()))
                view=SimpleNamespace(count=1,max_dofs=6,_backend=backend,_frontend=frontend)
                with self.assertRaisesRegex(Exception,'Failed to get DOF'):
                    namespace[name](view)
                buffer=getattr(view,'_'+name.removeprefix('get_')); buffer[:]=123
                with self.assertRaisesRegex(Exception,'Failed to get DOF'):
                    namespace[name](view)
                self.assertTrue(np.all(buffer==123))


class RealUsdSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        usd=Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extscache/omni.usd.libs-1.0.1+d02c707b.wx64.r.cp310')
        schema=Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.usd.schema.physx')
        sys.path.insert(0,str(usd))
        cls.dlls=[os.add_dll_directory(str(usd/'bin')),os.add_dll_directory(str(schema/'bin'))]
        import pxr
        if str(schema/'pxr') not in pxr.__path__:pxr.__path__.append(str(schema/'pxr'))
        from pxr import Plug, Sdf, Usd
        Plug.Registry().RegisterPlugins(str(usd/'bin/usd'))
        Plug.Registry().RegisterPlugins(str(schema/'plugins/PhysxSchema/resources/plugInfo.json'))
        from pxr import UsdPhysics, PhysxSchema
        cls.Sdf,cls.Usd,cls.UsdPhysics,cls.PhysxSchema=Sdf,Usd,UsdPhysics,PhysxSchema

    def test_actual_schema_authored_fallback_blocked_missing_and_read_only_snapshot(self):
        stage=self.Usd.Stage.CreateInMemory()
        paths={}
        for index,name in enumerate(capture.JOINT_NAMES):
            joint=self.UsdPhysics.RevoluteJoint.Define(stage,'/World/CR12/joints/'+name)
            state=self.PhysxSchema.JointStateAPI.Apply(joint.GetPrim(),'angular')
            drive=self.UsdPhysics.DriveAPI.Apply(joint.GetPrim(),'angular')
            drive.CreateTargetPositionAttr().Set(float(index+1)*9)
            if index==1:drive.GetTargetVelocityAttr().Block()
            paths[name]=str(joint.GetPath())
        before=stage.GetRootLayer().ExportToString()
        snapshot=capture.capture_preplay_composed(stage,dict(joint_paths=paths),context=dict(playing=False))
        self.assertEqual(before,stage.GetRootLayer().ExportToString())
        prop=snapshot['joints'][0]['properties']
        self.assertEqual(prop['position_target']['classification'],'AUTHORED')
        self.assertEqual(prop['position_target']['value'],9.0)
        self.assertEqual(prop['state_position']['classification'],'SCHEMA_FALLBACK')
        self.assertEqual(prop['state_position']['value'],0.0)
        self.assertEqual(prop['state_position']['name'],'state:angular:physics:position')
        self.assertEqual(prop['velocity_target']['classification'],'SCHEMA_FALLBACK')
        blocked=snapshot['joints'][1]['properties']['velocity_target']
        self.assertEqual(blocked['classification'],'BLOCKED')
        self.assertIsNone(blocked['value'])
        missing=capture.attribute_evidence(stage.GetPrimAtPath(paths['joint_1']).GetAttribute('not_present'),unit='UNKNOWN')
        self.assertEqual(missing['classification'],'MISSING');self.assertIsNone(missing['value'])
        self.assertFalse(any(name in sys.modules for name in ('torch','omni','isaacsim')))


if __name__=='__main__':unittest.main()
