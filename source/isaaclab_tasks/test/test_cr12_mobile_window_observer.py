"""Stdlib/fake WinAPI tests. No App, target injection or real window sampling."""
import ast
import copy
import ctypes as ct
from ctypes import wintypes as wt
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT/'scripts/environments/_cr12_mobile_window_observer.py'
spec = importlib.util.spec_from_file_location('mobile_window_observer_tested', SOURCE)
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


def ok(value): return {'status': 'OK', 'value': value}


class FakeAPI:
    def __init__(self):
        self.windows = [{'hwnd': 101, 'pid': 10, 'tid': 11, 'enumeration_kind': 'top_level'}]
        self.identities = {101:(10,11),102:(10,12),201:(20,21)}
        self.details_calls = []
        self.enumerations = 0
        self.birth = 12345678
        self.on_details = None
        self.enumeration_error = None
    def observer_context(self):
        return {'pid':999,'thread_id':998,'thread_dpi':ok({'awareness':0,'context':'0xffff'}),
                'scope':'observer current thread only'}
    def process(self,pid):
        return {'pid':pid,'creation_filetime':ok(self.birth),'session_id':ok(1),
                'process_dpi_awareness':ok({'awareness':1,'scope':'specified process API result'})}
    def enumerate_owned(self,pids):
        self.enumerations+=1
        if self.enumeration_error: raise self.enumeration_error
        return {'status':'OK','windows':copy.deepcopy(self.windows),'truncated':False}
    def identity(self,hwnd): return self.identities[hwnd]
    def window(self,hwnd):
        self.details_calls.append(hwnd)
        if self.on_details: self.on_details(hwnd)
        return {'window_rect':ok({'rect':[0,0,120,0],'width':120,'height':0}),
            'client_rect':ok({'rect':[0,0,100,0],'width':100,'height':0}),
            'parent_or_owner':ok('0x65' if hwnd==102 else None),
            'ancestor_parent':ok('0x65' if hwnd==102 else None),
            'visible':ok(False),'iconic':ok(False),'zoomed':ok(False),
            'window_dpi_context':ok({'awareness':2,'context':'0xfffc'}),'window_dpi':ok(144),
            'remote_thread_current_dpi':observer._unknown('Remote thread not queried')}


class WindowObserverTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path=Path(self.directory.name)/'windows.jsonl'
        self.api=FakeAPI()
        self.wall,self.mono=1000.,10.
    def make(self,api=None):
        return observer.OwnedWindowObserver(self.path,attempt_id='cpu_fake_attempt',
            api=self.api if api is None else api,wall_clock=lambda:self.wall,monotonic_clock=lambda:self.mono)
    def lines(self): return [json.loads(line) for line in self.path.read_text(encoding='utf-8').splitlines()]
    def test_empty_owned_set_records_no_windows_without_enumerating_foreign_desktop(self):
        record=self.make().collect([], 'before_process', force=True)
        self.assertEqual(self.api.enumerations,0)
        self.assertEqual(self.api.details_calls,[])
        self.assertEqual(record['window_observation'],'NO_OWNED_WINDOWS_OBSERVED')
        self.assertEqual(self.lines()[0]['owned_pids'],[])
    def test_defensive_pid_filter_never_reads_foreign_details(self):
        self.api.windows += [{'hwnd':201,'pid':20,'tid':21,'enumeration_kind':'top_level'},
            {'hwnd':102,'pid':10,'tid':12,'enumeration_kind':'child'}]
        self.make().collect([10], 'constructor_pending',target_pid=10)
        self.assertEqual(self.api.details_calls,[101,102])
        rows=self.lines()[0]['windows']
        self.assertEqual([row['pid'] for row in rows],[10,10])
        self.assertEqual(rows[1]['details']['ancestor_parent']['value'],'0x65')
    def test_zero_height_is_observation_not_swapchain_identity_or_failure(self):
        self.make().collect([10], 'constructor_pending')
        row=self.lines()[0]['windows'][0]
        self.assertEqual(row['status'],'OK')
        self.assertEqual(row['details']['window_rect']['value']['height'],0)
        self.assertEqual(row['swapchain_association'],'UNKNOWN')
        self.assertEqual(row['window_creation_time'],'UNKNOWN')
        self.assertEqual(row['first_seen']['wall_time_s'],1000.)
    def test_observer_process_window_and_remote_thread_dpi_are_distinct(self):
        self.make().collect([10], 'constructor_pending')
        record=self.lines()[0]
        self.assertEqual(record['observer_context']['value']['pid'],999)
        self.assertEqual(record['processes'][0]['pid'],10)
        self.assertEqual(record['windows'][0]['thread_id'],11)
        self.assertEqual(record['windows'][0]['details']['window_dpi_context']['value']['awareness'],2)
        self.assertEqual(record['windows'][0]['details']['remote_thread_current_dpi']['status'],'UNKNOWN')
        self.assertIn('DPI-virtualized',record['semantics']['rect_units'])
    def test_changed_identity_before_or_during_read_discards_all_details(self):
        for during in (False,True):
            with self.subTest(during=during):
                self.path=Path(self.directory.name)/f'race{during}.jsonl'
                self.api=FakeAPI()
                if during: self.api.on_details=lambda hwnd:self.api.identities.update({hwnd:(20,21)})
                else: self.api.identities[101]=(20,21)
                self.make().collect([10], 'constructor_pending')
                row=self.lines()[0]['windows'][0]
                self.assertEqual(row['status'],'UNKNOWN')
                self.assertNotIn('details',row)
                self.assertEqual(len(self.api.details_calls),int(during))
    def test_disappearing_window_and_reappearing_pid_birth_do_not_merge_sightings(self):
        item=self.api.windows[0].copy()
        watched=self.make();watched.collect([10],'constructor_pending')
        self.wall+=1;self.mono+=1;self.api.windows=[]
        watched.collect([10],'constructor_pending')
        self.wall+=1;self.mono+=1;self.api.windows=[item];self.api.birth+=1
        watched.collect([10],'constructor_pending')
        records=self.lines()
        self.assertEqual(records[1]['windows'],[])
        first,last=records[0]['windows'][0],records[2]['windows'][0]
        self.assertNotEqual(first['process_creation_filetime'],last['process_creation_filetime'])
        self.assertEqual(last['first_seen']['wall_time_s'],1002.)
    def test_unknown_process_birth_does_not_claim_stable_cross_sample_identity(self):
        self.api.process=lambda pid:{'pid':pid,'creation_filetime':observer._unknown('denied')}
        watched=self.make();watched.collect([10],'constructor_pending')
        self.wall+=.1;self.mono+=.1;watched.collect([10],'constructor_pending')
        self.assertNotEqual(self.lines()[0]['windows'][0]['process_creation_filetime'],
                            self.lines()[1]['windows'][0]['process_creation_filetime'])
    def test_unknown_optional_getters_preserve_other_readable_fields(self):
        original=self.api.window
        def missing(hwnd):
            result=original(hwnd);result['window_dpi']=observer._unknown('API missing');return result
        self.api.window=missing
        self.make().collect([10],'constructor_pending')
        details=self.lines()[0]['windows'][0]['details']
        self.assertEqual(details['window_dpi']['status'],'UNKNOWN')
        self.assertEqual(details['client_rect']['status'],'OK')
    def test_enumeration_error_is_unknown_not_proof_of_no_window(self):
        self.api.enumeration_error=OSError('not readable')
        record=self.make().collect([10],'constructor_pending')
        self.assertEqual(record['window_observation'],'UNKNOWN')
        self.assertEqual(self.lines()[0]['enumeration']['status'],'UNKNOWN')
    def test_unavailable_platform_is_durable_unknown(self):
        with patch.object(observer,'WindowsWindowAPI',side_effect=OSError('unavailable')):
            watched=observer.OwnedWindowObserver(self.path,attempt_id='cpu_fake')
        watched.collect([10],'constructor_pending')
        self.assertEqual(watched.summary()['api_error']['status'],'UNKNOWN')
        self.assertEqual(self.lines()[0]['window_observation'],'UNKNOWN')
    def test_changes_stage_force_and_heartbeat_are_flushed_and_deduplicated(self):
        watched=self.make()
        self.assertTrue(watched.collect([10],'constructor_pending')['record_written'])
        self.wall+=.1;self.mono+=.1
        self.assertFalse(watched.collect([10],'constructor_pending')['record_written'])
        self.wall+=5;self.mono+=5
        self.assertTrue(watched.collect([10],'constructor_pending')['record_written'])
        self.assertEqual(self.lines()[-1]['record_reason'],'heartbeat')
        self.assertTrue(watched.collect([10],'constructor_exception',force=True)['record_written'])
        self.assertEqual(len(self.lines()),3)  # File readable before any normal constructor return.
        self.assertEqual(watched.summary()['poll_count'],4)
        self.assertEqual(watched.summary()['record_count'],3)
    def test_other_target_pid_is_not_queried_or_promoted_to_owned(self):
        watched=self.make();watched.collect([10],'constructor_pending',target_pid=20)
        self.assertFalse(self.lines()[0]['target_pid_in_owned_snapshot'])
        self.assertEqual([row['pid'] for row in self.lines()[0]['processes']],[10])
    def test_existing_evidence_and_bad_pid_clock_inputs_rejected(self):
        watched=self.make()
        with self.assertRaises(FileExistsError): self.make()
        for value in ([True],[0],[-1],[1.5],[1,True],[True,1]):
            with self.subTest(value=value),self.assertRaises(ValueError):watched.collect(value,'pending')
        self.wall=float('nan')
        with self.assertRaises(ValueError):watched.collect([10],'pending')
        self.assertEqual(self.lines(),[])
    def test_native_enumeration_reads_only_identities_outside_owned_pid(self):
        reader=object.__new__(observer.WindowsWindowAPI)
        reader.callback_type=ct.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
        probes=[]
        identities={101:(10,11),102:(10,12),201:(20,21),202:(10,13)}
        reader.identity=lambda hwnd:(probes.append(int(hwnd)) or identities[int(hwnd)])
        def children(hwnd,callback,data):
            for child in ({101:[102],201:[202]}.get(int(hwnd),[])):callback(child,data)
            return 0  # EnumChildWindows return is not a reliable success/error predicate.
        def tops(callback,data):
            for hwnd in (101,201):callback(hwnd,data)
            return 1
        reader.user=SimpleNamespace(EnumWindows=tops,EnumChildWindows=children)
        result=reader.enumerate_owned({10})
        self.assertEqual({row['hwnd'] for row in result['windows']},{101,102,202})
        self.assertEqual(result['status'],'OK')
        self.assertEqual(probes,[101,102,201,202])
    def test_abi_and_source_are_read_only_no_titles_hooks_or_runtime_imports(self):
        self.assertEqual(ct.sizeof(observer.MONITORINFO),40)
        self.assertEqual(ct.sizeof(wt.RECT),16)
        self.assertEqual(observer._rect(wt.RECT(-100,-20,20,0))['width'],120)
        tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
        calls={node.func.attr for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)}
        for name in ('SetWindowPos','MoveWindow','ShowWindow','SetThreadDpiAwarenessContext','SetProcessDpiAwareness',
                     'GetWindowTextW','GetClassNameW','SetWindowsHookExW','CreateWindowExW','SendMessageW'):
            with self.subTest(name=name):self.assertNotIn(name,calls)
        imports={node.name for node in ast.walk(tree) if isinstance(node,ast.alias)}
        self.assertFalse(any(name.split('.')[0] in ('torch','isaacsim','omni','carb') for name in imports))


if __name__=='__main__': unittest.main()
