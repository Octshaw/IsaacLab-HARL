"""Artifact-only run separation, actual parent/child path guards, no native App."""
import hashlib,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_two_task_run_group as group
import _cr12_two_task_continuation_profile as profile
import supervise_cr12_two_task_continuation as supervisor
import run_cr12_carrier_transfer as entry

class RunGroupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.auth=Path(self.temp.name)/'authorization.txt';self.auth.write_text('SYNTHETIC authorization',encoding='utf-8')
        self.output=ROOT/'logs/scan_assignment/20990101_cr12_two_task_recovery_cpu'
        self.frozen=dict(candidate=profile.CANDIDATE,case_id=profile.CASE,request_sha256=hashlib.sha256(self.auth.read_bytes()).hexdigest())
        self.frozen['run_group']=dict(schema='cr12_two_task_run_group_v1',group_id=self.output.name,
            output_relative_path=self.output.relative_to(ROOT).as_posix(),
            authorization=dict(path=str(self.auth),sha256=self.frozen['request_sha256']))
    def test_old_default_and_current_group_keep_same_physical_manifest(self):
        before=profile.profile_manifest();old=profile.OUTPUT
        self.assertEqual(group.validate_run_group({},candidate_contract=profile),old)
        shared=supervisor.configure(self.output)
        self.addCleanup(supervisor.configure)
        self.assertEqual(shared.OUTPUT,self.output);self.assertEqual(profile.OUTPUT,old)
        self.assertEqual(profile.profile_manifest(),before)
        self.assertEqual(group.validate_run_group(self.frozen,candidate_contract=profile),self.output)
    def test_old_group_escape_and_wrong_authorization_rejected(self):
        for path in (profile.OUTPUT,ROOT/'other',ROOT/'logs/scan_assignment/../escape'):
            with self.subTest(path=str(path)),self.assertRaises(ValueError):group.validate_output(path)
        self.auth.write_text('changed',encoding='utf-8')
        with self.assertRaises(ValueError):group.validate_run_group(self.frozen,candidate_contract=profile)
    def test_real_child_argument_guard_uses_frozen_output(self):
        output=self.output/'attempt_01'
        args=types.SimpleNamespace(case_id=profile.CASE,run_role=profile.CASE,device='cpu',headless=False,
            enable_cameras=True,livestream=-1,xr=False,output_dir=output,preflight=output/'preflight.json',
            kit_args='--/app/userConfigPath='+str(output/'private_config/user.config.json')+' '+entry.shared.VIEWPORT_DEFER_TOKEN,
            mobile_startup_diagnostics=True)
        real_resolve=Path.resolve
        with patch.object(Path,'resolve',lambda p,strict=False:real_resolve(p,strict=False)),\
             patch('_cr12_policy_startup_recovery.validate_entry_tokens') as tokens:
            entry.validate_arguments(args,self.frozen,candidate_contract=profile)
            tokens.assert_called_once()
            args.output_dir=profile.OUTPUT/'attempt_01';args.preflight=args.output_dir/'preflight.json'
            with self.assertRaises(ValueError):entry.validate_arguments(args,self.frozen,candidate_contract=profile)

if __name__=='__main__':unittest.main()
