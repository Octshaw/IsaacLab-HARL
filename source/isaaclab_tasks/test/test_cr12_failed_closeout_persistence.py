"""One copied-facts persistence seam; no supervisor, process or App attempt."""
import copy,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_supervision_persistence as persistence

R=Path(os.environ.get('CR12_CPU_ARTIFACT_ROOT',tempfile.gettempdir()))
R.mkdir(parents=True,exist_ok=True)

class CopiedFactsTests(unittest.TestCase):
    def test_summary_failures_keep_copied_exit_charge_and_primary(self):
        outcomes=[]
        first=dict(category='SYNTHETIC_ORIGINAL_HANDOFF_TIMEOUT',where='original_handoff',message='copied primary')
        exits=[dict(pid=900001,creation_filetime=123,actual_exit_code=0,ownership='SYNTHETIC_CPU_ONLY')]
        for mode in ('serialization','write_error'):
            with self.subTest(mode=mode):
                output=Path(tempfile.mkdtemp(prefix='synthetic_copied_facts_',dir=R)).resolve()
                self.assertTrue(output.is_relative_to(R.resolve()))
                ledger=[]
                result=dict(candidate='SYNTHETIC_CPU_COPIED_FACTS_NO_PROCESS',elapsed_seconds=12.5,
                    owned_process_exit_records=copy.deepcopy(exits),all_owned_processes_exited=True,
                    forced_termination_any=False,process_created=True,total_physics=7,
                    entry_classification='SYNTHETIC_COPIED_FAILURE',app_close_returned='NOT_OBSERVED')
                # process_created/physics/exit fields are deliberate copied
                # fixture values, not this CPU test's actual operations.
                p=persistence.AttemptPersistence(output,index=1,append_ledger=ledger.append,
                    app_limit=1,cumulative_limit=13000.,
                    read_entry=lambda path:(dict(runtime=dict(first_failure=first),failures=[]),None))
                p.physical_end(result,ledger_common=dict(scope='SYNTHETIC_IN_MEMORY_LEDGER'),elapsed_prior=7.5)
                checkpoint=json.loads((output/'attempt_end.json').read_text(encoding='utf-8'))
                self.assertEqual(checkpoint['known_facts']['owned_process_exit_records'],exits)
                self.assertEqual(checkpoint['cumulative_tree_s'],20.)
                original=persistence.exclusive
                def write(path,value):
                    if mode=='write_error' and Path(path).name=='supervisor_result.json':
                        raise OSError('SYNTHETIC final summary path unavailable')
                    return original(path,value)
                broken=copy.deepcopy(result)
                if mode=='serialization':broken['SYNTHETIC_NON_JSON']=object()
                with patch.object(persistence,'exclusive',side_effect=write):
                    try:p.final_summary(broken)
                    except (TypeError,OSError) as error:self.assertEqual(p.fail(error),1)
                    else:self.fail('Injected summary failure did not occur')
                self.assertEqual(json.loads((output/'attempt_end.json').read_text(encoding='utf-8')),checkpoint)
                if mode=='serialization':
                    saved=json.loads((output/'supervisor_result.json').read_text(encoding='utf-8'))
                    self.assertEqual(saved['original_runtime_first_failure'],first)
                    self.assertEqual(saved['owned_process_exit_records'],exits)
                    self.assertEqual(saved['elapsed_seconds'],12.5);self.assertEqual(saved['cumulative_tree_s'],20.)
                    self.assertFalse(saved['passed']);self.assertFalse(saved['advance_allowed'])
                    self.assertEqual(len(ledger),1);self.assertEqual(ledger[0]['elapsed_seconds'],12.5)
                else:
                    saved=json.loads((output/'supervisor_incomplete.json').read_text(encoding='utf-8'))
                    self.assertEqual(saved['status'],'INCOMPLETE');self.assertTrue(saved['completed_ledger_not_assumed'])
                    self.assertEqual(saved['known_exit_fact_count'],1);self.assertEqual(saved['elapsed_seconds'],12.5)
                    self.assertEqual(saved['cumulative_tree_s'],20.);self.assertEqual(ledger,[])
                    self.assertFalse((output/'supervisor_result.json').exists())
                outcomes.append(dict(mode=mode,path=str(output),saved=saved,
                    checkpoint_unchanged=True,copied_facts_only=True,in_memory_ledger=ledger))
        self.evidence=dict(scope='REAL_ATTEMPT_PERSISTENCE_ONLY_SYNTHETIC_COPIED_FACTS',
            outcomes=outcomes,actual_processes_created=0,actual_apps_created=0,
            actual_physics=0,actual_app_reservations=0,actual_ledger_writes=0,
            original_primary=first,synthetic_copied_elapsed=12.5)
