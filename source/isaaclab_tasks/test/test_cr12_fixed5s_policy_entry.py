"""Formal policy/entry/review regression; fresh CPU child imports no test shim."""
from __future__ import annotations
import copy,json,math,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_cr12_fixed5s_fixture import (ROOT,WAIT,POLICY,ARTIFACT_ROOT,fixed5s_fixture,
    administrative_input,export_fixed5s_entry_prefix,VirtualClock)
import _cr12_failure_closeout_contract as contract
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
import run_cr12_carrier_transfer as entry
import supervise_cr12_carrier_poisson_reference as supervision
from _cr12_multi_robot_supervision import expected_wait_policy
from _cr12_multi_robot_handoff_review import HandoffReviewSink


class Fixed5sPolicyEntryTests(unittest.TestCase):
    def test_default_explicit_invalid_policy_and_scope_category(self):
        self.assertEqual(contract.validate_wait_policy(),dict(wait_policy=None,normal_watchdog_s=1.))
        self.assertEqual(contract.validate_wait_policy(None,1.),dict(wait_policy=None,normal_watchdog_s=1.))
        self.assertEqual(contract.validate_wait_policy(**WAIT),WAIT)
        self.assertNotIn('wait_policy',contract.failed_closeout_manifest())
        self.assertEqual(contract.failed_closeout_manifest()['normal_watchdog_s'],1.)
        self.assertEqual(contract.failed_closeout_manifest(**WAIT)['wait_policy'],POLICY)
        for policy,value in ((None,5.),('unknown',5.),(True,5.),(POLICY,None),(POLICY,1.),
                (POLICY,True),(POLICY,'5'),(POLICY,float('nan')),(POLICY,float('inf'))):
            with self.subTest(policy=policy,value=repr(value)),self.assertRaises(ValueError):
                contract.validate_wait_policy(policy,value)
        invalid=SimpleNamespace(_now=lambda:float('nan'),wait_policy=POLICY,normal_watchdog_s=5.)
        with self.assertRaises(ReferenceFailure) as observed:MultiRobotRuntime.normal_wait_budget(invalid)
        self.assertEqual(observed.exception.category,'M2_HANDOFF_NOT_ESTABLISHED')
        self.assertTrue(str(observed.exception).startswith('Active wait scope invalid:'))
        self.evidence=dict(scope='FORMAL_POLICY_VALIDATOR_AND_SCOPE_EXCEPTION',old_default=1.,explicit=WAIT)

    def test_supervisor_environment_entry_and_external_identity_binding(self):
        fixture,clock=fixed5s_fixture();self.addCleanup(fixture.close)
        frozen=fixture.frozen;packet=fixture.administrative_packet
        env,_,_=supervision.build_child_environment(frozen,inherited={},
            attempt=Path(packet['attempt_path']),administrative_budget=packet)
        rec=SimpleNamespace(result={});resources={}
        with patch.object(entry,'time',SimpleNamespace(monotonic=clock,get_clock_info=time.get_clock_info)):
            self.assertEqual(entry.read_wait_policy_entry(frozen,environ=env,
                values=['--wait-policy',POLICY,'--normal-watchdog-s','5.0']),WAIT)
            entry.configure_failed_closeout_from_entry(fixture.runtime,frozen,rec,resources,environ=env)
        self.assertEqual({k:rec.result[k] for k in WAIT},WAIT)
        self.assertEqual(fixture.runtime.normal_wait_budget()['timeout_s'],5.)
        for label,badenv,values in (
                ('missing_env',{k:v for k,v in env.items() if k!='CR12_WAIT_POLICY_JSON'},None),
                ('wrong_env',dict(env,CR12_WAIT_POLICY_JSON=json.dumps(dict(wait_policy=None,normal_watchdog_s=1.))),None),
                ('missing_cli',env,[]),
                ('wrong_cli',env,['--wait-policy',POLICY,'--normal-watchdog-s','1'])):
            with self.subTest(case=label),self.assertRaises(ValueError):
                entry.read_wait_policy_entry(frozen,environ=badenv,values=values)
        legacy=copy.deepcopy(frozen)
        for key in WAIT:legacy.pop(key,None)
        oldenv,_,removed=supervision.build_child_environment(legacy,inherited=env,
            attempt=Path(packet['attempt_path']),administrative_budget=packet)
        self.assertNotIn('CR12_WAIT_POLICY_JSON',oldenv)
        self.assertIn('CR12_WAIT_POLICY_JSON',removed)
        self.assertEqual(entry.read_wait_policy_entry(legacy,environ=oldenv),dict(wait_policy=None,normal_watchdog_s=1.))
        directory=Path(tempfile.mkdtemp(prefix='fixed5s_binding_files_',dir=ARTIFACT_ROOT))
        small=dict(candidate=frozen['candidate'],closeout_contract=contract.CONTRACT,**WAIT)
        def save(name,value):(directory/name).write_text(json.dumps(value),encoding='utf-8')
        command=dict(small,argv=['--wait-policy',POLICY,'--normal-watchdog-s','5.0'],
            child_environment_overrides={'CR12_WAIT_POLICY_JSON':json.dumps(WAIT)})
        save('preflight.json',dict(frozen));save('command.json',command)
        expected,binding=expected_wait_policy(small,directory)
        self.assertEqual(expected,WAIT)
        for name in ('preflight.json','command.json'):
            original=json.loads((directory/name).read_text(encoding='utf-8'))
            save(name,dict(original,normal_watchdog_s=1.))
            with self.subTest(file=name),self.assertRaises(ValueError):expected_wait_policy(small,directory)
            save(name,original)
        budget=fixture.runtime.normal_wait_budget();row=dict(event='m2_handoff_budget',outer_id=1,
            closeout_contract=contract.CONTRACT,wait_began_s=clock(),deadline_monotonic=clock()+5.,
            actual_timeout_s=5.,budget=budget,**WAIT)
        # Check raw-vs-external selection before any readiness event can grant authority.
        for outside in (None,dict(wait_policy=None,normal_watchdog_s=1.)):
            sink=HandoffReviewSink(required=True,closeout_contract=contract.CONTRACT,expected_wait_policy=outside)
            sink.outer=1;sink.active=True;sink.returned=True
            sink.consume(row,{'journal_sequence':1})
            self.assertTrue(sink.errors)
            self.assertIn('differs from external selection',sink.errors[0]['message'])
        self.evidence=dict(scope='ACTUAL_SUPERVISOR_ENV_ENTRY_FROZEN_COMMAND_EXTERNAL_POLICY',
            policy=expected,binding=binding,legacy=1.,raw_cannot_select_own_W=True)

    def test_fresh_actual_review_entry_validates_short_atomic_prefix(self):
        directory=Path(tempfile.mkdtemp(prefix='fixed5s_entry_prefix_',dir=ARTIFACT_ROOT))
        exported=export_fixed5s_entry_prefix(directory)
        self.assertEqual(exported['source_boundaries'],4)
        self.assertEqual(exported['summary']['first_failure']['category'],'MOBILE_NATIVE')
        # Child receives byte-binding paths, not preloaded module objects. It
        # imports actual production entry/reviewer independently of this test.
        paths=sorted({str(Path(module.__file__).resolve()) for module in tuple(sys.modules.values())
            if isinstance(getattr(module,'__file__',None),str) and Path(module.__file__).suffix=='.py'
            and Path(module.__file__).resolve().is_relative_to(ROOT) and Path(module.__file__).is_file()})
        paths=sorted(set(paths)|{str(ROOT/'scripts/environments'/name) for name in
            ('_cr12_multi_robot_provenance_review.py','_cr12_shared_evaluation_stream.py',
             '_cr12_authored_collision_refinement.py','_cr12_collision_refinement.py')})
        child_request=dict(exported['request'],source_paths=paths)
        request_path=directory/'fresh_review_request.json'
        request_path.write_text(json.dumps(child_request),encoding='utf-8')
        code=r'''
import sys,json,hashlib,importlib.abc
from pathlib import Path
class Barrier(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname.split('.')[0] in {'omni','carb','isaacsim','isaaclab','pxr','warp','cupy','usdrt','cuda','harl'}:
   raise ImportError('FORMAL_CPU_REVIEW forbids '+fullname)
sys.meta_path.insert(0,Barrier())
root=Path(sys.argv[1]);request=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
sys.path.insert(0,str(root/'scripts/environments'))
import run_cr12_shared_speed_margin
from _cr12_multi_robot_review import review_attempt_raw
def loaded():
 return {Path(m.__file__).resolve() for m in tuple(sys.modules.values()) if isinstance(getattr(m,'__file__',None),str) and Path(m.__file__).suffix=='.py' and Path(m.__file__).resolve().is_relative_to(root) and Path(m.__file__).is_file()}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
paths={Path(p) for p in request.pop('source_paths')}|loaded()
before={str(p):sha(p) for p in paths}
result=review_attempt_raw(**request)
after_paths=paths|loaded();after={str(p):sha(p) for p in after_paths}
value=dict(result=result,source_before=before,source_after=after,source_after_only=sorted(str(p) for p in after_paths-paths),source_hashes_unchanged=all(after[k]==v for k,v in before.items()),test_imports=[n for n in sys.modules if n.startswith('test_') or 'cpu_support' in n],actual_entry='run_cr12_shared_speed_margin',actual_review='_cr12_multi_robot_review.review_attempt_raw',interpreter=sys.executable)
Path(sys.argv[3]).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'verified':result['verified'],'complete':result['complete'],'errors':result['errors'],'test_imports':value['test_imports'],'after_only':value['source_after_only']}))
raise SystemExit(0 if result['verified'] and value['source_hashes_unchanged'] and not value['source_after_only'] and not value['test_imports'] else 1)
'''
        out=directory/'fresh_actual_review.json'
        command=[sys.executable,'-X','utf8','-B','-c',code,str(ROOT),str(request_path),str(out)]
        run=subprocess.run(command,capture_output=True,text=True,encoding='utf-8')
        (directory/'fresh_review_stdout.txt').write_text(run.stdout,encoding='utf-8')
        (directory/'fresh_review_stderr.txt').write_text(run.stderr,encoding='utf-8')
        self.assertEqual(run.returncode,0,run.stdout+'\n'+run.stderr)
        actual=json.loads(out.read_text(encoding='utf-8'))
        self.assertTrue(actual['result']['verified']);self.assertFalse(actual['result']['complete'])
        self.assertTrue(actual['result']['handoff']['wait_policy_cross_bound'])
        self.assertEqual(actual['test_imports'],[])
        self.evidence=dict(scope=exported['scope'],artifact_dir=str(directory),source_boundaries=4,
            first_failure=exported['summary']['first_failure'],fresh_child_command=command,
            actual_review='review_attempt_raw',verified=True,complete=False,
            actual_entry_binding=exported['entry_binding'],child_source_after_only=actual['source_after_only'])


if __name__=='__main__':unittest.main(verbosity=2)
