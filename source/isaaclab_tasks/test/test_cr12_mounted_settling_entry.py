"""Explicit passive profile forwarding and independent budget routes."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import run_cr12_mounted_settling as entry
import supervise_cr12_mounted_settling as supervisor
import supervise_cr12_carrier_poisson_reference as shared


class SettlingEntryTests(unittest.TestCase):
    def test_only_new_entry_injects_sixty_and_compact_capture(self):
        with patch.object(entry.mounted,'run_mounted',return_value='called') as call:
            self.assertEqual(entry.run_settling(1,2,3,4,5),'called')
        kwargs=call.call_args.kwargs
        self.assertIs(kwargs['candidate_contract'],entry.contract)
        self.assertIs(kwargs['runtime_type'].keywords['candidate_contract'],entry.contract)
        self.assertEqual(kwargs['adapter_type'].keywords,dict(sample_limit=60,compact_evidence=True))
        self.assertIs(kwargs['preplay_hook'],entry.preplay_evidence)

    def test_new_budgets_and_old_default_routes(self):
        names=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE','MOUNTED_MODE',
            'OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in names}
        try:
            supervisor.configure()
            self.assertEqual(shared.app_limit(),3);self.assertEqual(shared.cumulative_tree_limit(),2700)
            self.assertEqual(shared.LIMITS['init_physics'],60)
            self.assertEqual(shared.LIMITS['total_physics'],64)
            self.assertEqual(shared.LIMITS['playing_updates'],240)
            self.assertEqual(shared.LIMITS['playing_s'],120)
            self.assertIs(shared.transfer_helpers().contract,entry.contract)
            with self.assertRaises(ValueError):shared.attempt_path(4)
            shared.configure_mounted_drive_evidence()
            self.assertEqual(shared.LIMITS['init_physics'],4);self.assertEqual(shared.LIMITS['total_physics'],8)
            self.assertEqual(shared.LIMITS['playing_updates'],60);self.assertEqual(shared.LIMITS['playing_s'],30)
            shared.configure_mounted_readiness()
            self.assertEqual(shared.app_limit(),4);self.assertEqual(shared.LIMITS['init_physics'],4)
        finally:
            for k,v in saved.items():setattr(shared,k,v)


if __name__=='__main__':unittest.main()
