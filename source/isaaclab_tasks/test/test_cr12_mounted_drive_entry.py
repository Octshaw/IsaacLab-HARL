"""Drive-only routing and pre-PLAY port checks without an App."""
import ast
import copy
import inspect
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import run_cr12_mounted_drive_evidence as entry
import _cr12_mounted_drive_contract as c
import _cr12_mounted_drive_capture as capture
import _cr12_mounted_drive_runtime as runtime
import supervise_cr12_mounted_drive_evidence as supervisor
import supervise_cr12_carrier_poisson_reference as shared


class DriveEntryTests(unittest.TestCase):
    def test_preplay_final_context_is_captured_and_bound_without_mutation(self):
        calls=[];identity={'stage':'currentStage','generation':1};source={'current_composed':True}
        live=SimpleNamespace(identity=identity,set_preplay_evidence=lambda value:calls.append(value))
        demo=SimpleNamespace(context={'info':{'current':'joint mapping'}})
        with patch.object(capture,'capture_preplay_composed',return_value=source) as read:
            self.assertIs(entry.preplay_evidence('stage',demo,live),source)
        args=read.call_args;self.assertEqual(args.args,('stage',demo.context['info']))
        self.assertEqual(args.kwargs['context']['phase'],'STOPPED_PREPLAY')
        self.assertIs(args.kwargs['context']['playing'],False)
        self.assertEqual(identity,{'stage':'currentStage','generation':1});self.assertEqual(calls,[source])

    def test_explicit_runtime_adapter_and_optional_old_hook(self):
        with patch.object(entry.mounted,'run_mounted',return_value='sentinel') as call:
            self.assertEqual(entry.run_evidence(1,2,3,4,5),'sentinel')
        kwargs=call.call_args.kwargs
        self.assertIs(kwargs['candidate_contract'],c)
        self.assertIs(kwargs['runtime_type'],runtime.MountedDriveEvidenceRuntime)
        self.assertIs(kwargs['adapter_type'],capture.DriveEvidenceNumpyAdapter)
        self.assertIs(kwargs['preplay_hook'],entry.preplay_evidence)
        self.assertIsNone(inspect.signature(entry.mounted.run_mounted).parameters['preplay_hook'].default)
        self.assertIsNone(inspect.signature(entry.mounted.minimal.run_candidate).parameters['preplay_hook'].default)
        tree=ast.parse(inspect.getsource(entry.mounted.minimal.run_candidate))
        hook=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='preplay_hook')
        play=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='play')
        config=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='configuration_snapshot')
        self.assertLess(config.lineno,hook.lineno);self.assertLess(hook.lineno,play.lineno)

    def test_budget_route_is_independent_and_old_profile_restored(self):
        fields=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
                'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in fields}
        try:
            self.assertIs(supervisor.configure(),shared)
            self.assertEqual(shared.app_limit(),3);self.assertEqual(shared.cumulative_tree_limit(),2700)
            self.assertEqual(shared.transfer_helpers().contract.CANDIDATE,c.CANDIDATE)
            self.assertEqual(shared.LIMITS['total_physics'],8)
            with self.assertRaises(ValueError):shared.attempt_path(4)
            shared.configure_mounted_readiness()
            self.assertEqual(shared.app_limit(),4);self.assertEqual(shared.cumulative_tree_limit(),3600)
            self.assertEqual(shared.transfer_helpers().contract.CANDIDATE,'cr12_mounted_carrier_numpy_readiness_v2')
        finally:
            for k,v in saved.items():setattr(shared,k,v)


if __name__=='__main__':unittest.main()
