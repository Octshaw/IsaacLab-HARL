"""CPU checks for the explicitly extended capture and optional USD metadata fix."""
import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import _cr12_mounted_drive_capture as capture
from _cr12_native_time import NATIVE_DT
import test_cr12_mounted_drive_capture as prior


def passive_adapter():
    adapter = prior.CpuAdapter()
    adapter.sample_limit = 60
    adapter.compact_evidence = True
    return adapter


class SettlingCaptureTests(unittest.TestCase):
    def test_explicit_window_configuration_preserves_old_default(self):
        with patch.object(capture.ReadinessNumpyAdapter, '__init__', return_value=None):
            old = capture.DriveEvidenceNumpyAdapter()
            new = capture.DriveEvidenceNumpyAdapter(sample_limit=60, compact_evidence=True)
            self.assertEqual(old.sample_limit, 4)
            self.assertFalse(old.compact_evidence)
            self.assertEqual(new.sample_limit, 60)
            self.assertTrue(new.compact_evidence)
            for limit in (0, 3, 8, 59, 61, 120, True, 60.0):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    capture.DriveEvidenceNumpyAdapter(sample_limit=limit)
            with self.assertRaises(TypeError):
                capture.DriveEvidenceNumpyAdapter(sample_limit=60, compact_evidence=1)
        old = prior.CpuAdapter()
        for step in range(1, 5):
            old.completed = step
            row = old.capture_drive_targets(old.sample())
        self.assertTrue(old.drive_target_sealed)
        self.assertIn('policy', row['comparison'])
        self.assertIn('source', row['comparison']['rows'][0]['position'])

    def test_sixty_original_getter_pairs_and_fixed_stop(self):
        adapter = passive_adapter()
        for step in range(1, 61):
            adapter.completed = step
            row = adapter.capture_drive_targets(adapter.sample())
            self.assertEqual(row['clock'], [step, step*NATIVE_DT])
            self.assertEqual(row['status'], 'COMPLETE')
            self.assertEqual(adapter.drive_target_sealed, step == 60)
        self.assertEqual(adapter.drive_target_attempts, dict(position=60, velocity=60))
        self.assertEqual(adapter.drive_target_successes, dict(position=60, velocity=60))
        self.assertEqual(len(adapter.articulation.getter_log), 120)
        self.assertEqual(len(adapter.drive_target_samples), 60)
        for late_step in range(61, 65):
            adapter.completed = late_step
            with self.assertRaises(Exception):adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(len(adapter.articulation.getter_log), 120)
        self.assertEqual(adapter.drive_target_samples[-1]['clock'][1], 60*NATIVE_DT)
        self.assertEqual(60*NATIVE_DT-NATIVE_DT, 59*NATIVE_DT)

    def test_compact_comparison_preserves_numeric_values_and_resolvable_source_refs(self):
        adapter = passive_adapter()
        for step in range(1, 61):
            adapter.completed = step
            if step == 17:adapter.articulation.position[0, 2] += np.float32(.01)
            row = adapter.capture_drive_targets(adapter.sample())
            full = capture.compare_target_evidence(adapter.source_snapshot, row['mapping'],
                row['position']['packet']['values'], row['velocity']['packet']['values'],
                row['actual_q'], row['actual_dq'])
            self.assertEqual(row['comparison'], capture.compact_target_comparison(full))
            self.assertEqual(row['comparison']['status'], 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE'
                if step < 17 else 'DIFFERENCE_OBSERVED')
            for item in row['comparison']['rows']:
                source = next(j for j in adapter.source_snapshot['joints'] if j['joint_name'] == item['joint_name'])
                for kind in ('position', 'velocity'):
                    self.assertNotIn('source', item[kind])
                    self.assertEqual(item[kind]['source_ref'], source['joint_name']+'/'+kind+'_target')
            self.assertNotIn('policy', row['comparison'])
            self.assertLess(len(json.dumps(row['comparison'])), len(json.dumps(full)))
        saved = copy.deepcopy(adapter.drive_target_samples[0]['position']['packet'])
        adapter.articulation.buffer[:] = 999
        self.assertEqual(saved, adapter.drive_target_samples[0]['position']['packet'])

    def test_compact_backend_summary_omits_progressive_histories(self):
        adapter = passive_adapter()
        adapter.initialized = True; adapter.identity = dict(view='cpu_double')
        adapter.q_ref = None; adapter.hold_submissions = 0; adapter.controller = None
        adapter.contact_samples = []; adapter.last_hold = None
        for step in range(1, 61):
            adapter.completed = step
            adapter.capture_drive_targets(adapter.sample())
            adapter.contact_samples.append(dict(clock=[step, step*NATIVE_DT], complete=True))
        # Calling super.summary would copy every earlier contact/target row.
        with patch.object(capture.ReadinessNumpyAdapter, 'summary', side_effect=AssertionError('full summary called')):
            compact = adapter.summary(compact=True)
        self.assertNotIn('contacts', compact)
        self.assertNotIn('getter_packets', compact)
        self.assertNotIn('parameter_admission', compact)
        target = compact['drive_target_capture']
        self.assertNotIn('samples', target); self.assertNotIn('source_snapshot', target)
        self.assertEqual(target['sample_count'], 60)
        self.assertEqual(target['complete_samples'], 60)
        self.assertEqual(target['source_snapshot_ref'], 'mounted_preplay_composed_evidence')
        self.assertEqual(compact['contacts_sample_count'], 60)
        self.assertIsNone(compact['q_ref'])

    def test_late_second_getter_failure_and_skipped_clock_preserve_prefix(self):
        adapter = passive_adapter()
        for step in range(1, 18):
            adapter.completed = step; adapter.capture_drive_targets(adapter.sample())
        adapter.completed = 18
        adapter.articulation.velocity_error = RuntimeError('late native second getter failure')
        with self.assertRaisesRegex(RuntimeError, 'late native second getter failure'):
            adapter.capture_drive_targets(adapter.sample())
        self.assertEqual(adapter.drive_target_successes, dict(position=18, velocity=17))
        self.assertTrue(adapter.drive_target_samples[-1]['position']['valid'])
        self.assertIsNone(adapter.drive_target_samples[-1]['velocity'])
        self.assertEqual(adapter.drive_target_samples[-1]['status'], 'PARTIAL')
        self.assertTrue(adapter.drive_target_sealed)
        other = passive_adapter()
        for step in range(1, 5):
            other.completed=step; other.capture_drive_targets(other.sample())
        other.completed=6
        with self.assertRaises(Exception):other.capture_drive_targets(other.sample())
        self.assertEqual(len(other.drive_target_samples), 4)


class SettlingUsdMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.RealUsdSchemaTests.setUpClass()
        cls.Usd = prior.RealUsdSchemaTests.Usd
        cls.Sdf = prior.RealUsdSchemaTests.Sdf
        cls.UsdPhysics = prior.RealUsdSchemaTests.UsdPhysics
        cls.PhysxSchema = prior.RealUsdSchemaTests.PhysxSchema

    def test_installed_default_time_property_stack_and_source_layers(self):
        stage = self.Usd.Stage.CreateInMemory()
        weak = self.Sdf.Layer.CreateAnonymous('weaker_drive.usda')
        weak_stage = self.Usd.Stage.Open(weak)
        paths = {}
        for index, name in enumerate(capture.JOINT_NAMES):
            path = '/World/CR12/joints/' + name
            weak_joint = self.UsdPhysics.RevoluteJoint.Define(weak_stage, path)
            self.UsdPhysics.DriveAPI.Apply(weak_joint.GetPrim(), 'angular').CreateTargetPositionAttr().Set(3.0)
            joint = self.UsdPhysics.RevoluteJoint.Define(stage, path)
            self.PhysxSchema.JointStateAPI.Apply(joint.GetPrim(), 'angular')
            drive = self.UsdPhysics.DriveAPI.Apply(joint.GetPrim(), 'angular')
            drive.CreateTargetPositionAttr().Set(float(index+1)*9)
            if index == 1:drive.GetTargetVelocityAttr().Block()
            paths[name] = path
        stage.GetRootLayer().subLayerPaths.append(weak.identifier)
        before = (stage.GetRootLayer().ExportToString(), weak.ExportToString())
        snapshot = capture.capture_preplay_composed(stage, dict(joint_paths=paths), context=dict(playing=False))
        self.assertEqual(before, (stage.GetRootLayer().ExportToString(), weak.ExportToString()))
        prop = snapshot['joints'][0]['properties']
        target = prop['position_target']
        self.assertEqual(target['classification'], 'AUTHORED')
        self.assertEqual(target['value'], 9.0)
        self.assertEqual(target['source_layers'], [stage.GetRootLayer().identifier, weak.identifier])
        self.assertEqual(len(target['property_stack']), 2)
        self.assertEqual(target['property_stack'][0]['default_repr'], '9.0')
        self.assertEqual(prop['state_position']['property_stack'], [])
        self.assertEqual(prop['state_position']['source_layers'], [])
        self.assertEqual(prop['state_position']['classification'], 'SCHEMA_FALLBACK')
        self.assertEqual(snapshot['joints'][1]['properties']['velocity_target']['classification'], 'BLOCKED')
        self.assertFalse(any(p.get('metadata_unknown') for j in snapshot['joints'] for p in j['properties'].values()))

    def test_optional_stack_error_does_not_change_critical_value(self):
        stage = self.Usd.Stage.CreateInMemory()
        joint = self.UsdPhysics.RevoluteJoint.Define(stage, '/joint')
        attribute = self.UsdPhysics.DriveAPI.Apply(joint.GetPrim(), 'angular').CreateTargetPositionAttr()
        attribute.Set(27.0)
        class BrokenOptionalMetadata:
            def __bool__(self):return bool(attribute)
            def __getattr__(self, name):return getattr(attribute, name)
            def GetPropertyStack(self, time):
                if not time.IsDefault():raise AssertionError('Expected legitimate default time')
                raise RuntimeError('CPU optional stack failure')
        row = capture.attribute_evidence(BrokenOptionalMetadata(), unit='degree')
        self.assertEqual(row['value'], 27.0)
        self.assertEqual(row['classification'], 'AUTHORED')
        self.assertEqual(row['resolve_source'], 'Usd.ResolveInfoSourceDefault')
        self.assertEqual(row['metadata_unknown']['property_stack']['message'], 'CPU optional stack failure')
        self.assertIsNone(row['property_stack']);self.assertIsNone(row['source_layers'])


if __name__ == '__main__':unittest.main()
