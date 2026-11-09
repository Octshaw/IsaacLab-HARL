"""Focused CUPTI adapter checks with fake backends and CPU ctypes payloads."""
from __future__ import annotations

import ctypes as C
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_cupti_callback_capture as helper


class FakeBackend:
    def __init__(self,spec,**options):
        self.spec=spec; self.options=options; self.controls=[]; self.stacks=[]
    def loaded_identity(self):
        return dict(handle='0x1000',path=self.options.get('path',self.spec['library_path']))
    def get_version(self): return self.options.get('version',(0,18))
    def subscribe(self,callback):
        self.callback=callback; self.controls.append(('subscribe',False))
        return self.options.get('subscribe',(0,123))
    def control(self,name):
        owners=[cap for cap in helper._ACTIVE_CAPTURES if cap._backend is self]
        held=any(cap._lock._is_owned() for cap in owners)
        self.controls.append((name,held))
        if held: raise AssertionError('CUPTI control called with callback lock held')
    def enable_domain(self,handle,enable):
        self.control('enable' if enable else 'disable')
        return self.options.get('enable' if enable else 'disable',0)
    def unsubscribe(self,handle):
        self.control('unsubscribe'); return self.options.get('unsubscribe',0)
    def stack(self,limit):
        self.stacks.append(limit)
        if self.options.get('stack_error'): raise OSError('fake stack failure')
        return dict(frames=[dict(module='FAKE_NATIVE_CALLER.dll',offset='0x20')],requested=limit,returned=1)


class CuptiCaptureTests(unittest.TestCase):
    def setUp(self):
        self.initial_active=set(helper._ACTIVE_CAPTURES)
        for name in ('CDLL','WinDLL','OleDLL','PyDLL'):
            if hasattr(C,name):
                guard=patch.object(C,name,side_effect=AssertionError('No native loader allowed in CPU tests'))
                guard.start(); self.addCleanup(guard.stop)
        self.addCleanup(self.release_fake_references)

    def release_fake_references(self):
        for capture in set(helper._ACTIVE_CAPTURES)-self.initial_active:
            if not isinstance(capture._backend,FakeBackend):
                self.fail('Test must never retain a real backend')
            helper._ACTIVE_CAPTURES.discard(capture)

    def folder(self):
        value=tempfile.TemporaryDirectory(); self.addCleanup(value.cleanup); return Path(value.name)

    def spec(self,**changes):
        result=dict(tool=helper.TOOL,library_path=helper.LIBRARY,library_sha256=helper.LIBRARY_SHA256,
            file_version='2023.1.1.0',expected_api_version=18,output='capture/cupti_driver.jsonl',
            max_bytes=helper.MAX_BYTES,stack_frames=48,ring_events=256)
        result.update(changes); return result

    def capture(self,*,max_bytes=None,**options):
        folder=self.folder(); instances=[]
        def factory(spec):
            backend=FakeBackend(spec,**options); instances.append(backend); return backend
        cap=helper.Capture(folder,self.spec(**({'max_bytes':max_bytes} if max_bytes else {})),backend_factory=factory)
        def close():
            try: cap.close()
            except helper.CaptureError: pass
        self.addCleanup(close)
        return cap,instances[0]

    def callback(self,cap,cbid=900,name='cuSynthetic',result=0,site=1,params=None,
                 context=0xABC,context_uid=4,correlation=19,symbol=None,domain=1,
                 missing_return=False,missing_name=False):
        name_bytes=C.create_string_buffer(name.encode())
        return_value=C.c_int(result)
        symbol_bytes=C.create_string_buffer(symbol.encode()) if symbol else None
        data=helper.CallbackData(callbackSite=site,
            functionName=None if missing_name else C.addressof(name_bytes),
            functionParams=C.addressof(params) if params is not None else None,
            functionReturnValue=None if missing_return else C.addressof(return_value),
            symbolName=C.addressof(symbol_bytes) if symbol_bytes else None,
            context=context,contextUid=context_uid,correlationData=None,correlationId=correlation)
        before=cap._sequence
        cap._callback(None,domain,cbid,C.addressof(data))
        return cap._ring[-1] if cap._sequence>before and cap._ring else None

    def rows(self,cap):
        return [json.loads(line) for line in cap.path.read_text(encoding='utf-8').splitlines()]

    def test_exact_spec_and_win64_callback_layout_are_rejected_before_backend(self):
        self.assertEqual(C.sizeof(helper.CallbackData),72)
        self.assertEqual(helper.CallbackData.functionParams.offset,16)
        self.assertEqual(helper.CallbackData.functionReturnValue.offset,24)
        self.assertEqual(helper.CallbackData.context.offset,40)
        self.assertEqual(helper.CallbackData.correlationId.offset,64)
        for key,value in (('tool','unknown'),('library_path','other.dll'),('library_sha256','0'*64),
                          ('expected_api_version',True),('output','../outside.jsonl'),
                          ('max_bytes',4095),('max_bytes',helper.MAX_BYTES+1),('max_bytes',True),
                          ('stack_frames',49),('ring_events',257)):
            with self.subTest(invalid=(key,value)):
                with self.assertRaises(helper.CaptureError): helper._validate(self.spec(**{key:value}))
        extra=self.spec(); extra['surprise']=1
        with self.assertRaises(helper.CaptureError): helper._validate(extra)

    def test_null_free_copy_parameters_and_enter_exit_return_lifetime(self):
        cap,backend=self.capture()
        cap.phase('first_play')
        params=helper.FreeHostParams(p=None)
        enter=self.callback(cap,38,'cuMemFreeHost',site=0,params=params,missing_return=True)
        self.assertIsNone(enter['result']); self.assertEqual(enter['params'],{'p':'0x0','p_is_null':True})
        failure=self.callback(cap,38,'cuMemFreeHost',result=1,params=params)
        self.assertEqual(failure['host_phase'],'first_play')
        self.assertIn('not asynchronous operation origin',failure['phase_semantics'])
        self.assertEqual(failure['params']['p'],'0x0')
        self.assertIsNone(cap.first_fatal); cap.check()
        params.p=0x1000
        self.assertEqual(failure['params']['p'],'0x0')
        for cbid in (278,398):
            with self.subTest(copy_cbid=cbid):
                copy=helper.CopyDtoHParams(dstHost=0x1234,srcDevice=0xABCDEF9876,ByteCount=512)
                row=self.callback(cap,cbid,'cuMemcpyDtoH_v2',params=copy)
                self.assertEqual(row['params'],dict(dstHost='0x1234',srcDevice='0xabcdef9876',ByteCount=512))
                copy.ByteCount=999; self.assertEqual(row['params']['ByteCount'],512)
        stream=self.callback(cap,126,'cuStreamSynchronize',params=helper.FreeHostParams(p=0xCAFE))
        self.assertEqual(stream['params'],dict(hStream='0xcafe',hStream_is_null=False))
        self.assertEqual(len(backend.stacks),1)

    def test_successful_alloc_output_scalar_is_read_only_on_successful_exit(self):
        cap,backend=self.capture()
        for cbid,cls in ((37,helper.LegacyHostAllocParams),(39,helper.HostAllocParams),
                         (243,helper.AllocParams),(294,helper.AllocParams)):
            with self.subTest(allocation_cbid=cbid):
                allocated=C.c_void_p(0xFEED0000+cbid)
                params=cls(output=C.addressof(allocated),bytesize=256)
                if cbid==39: params.flags=3
                enter=self.callback(cap,cbid,'cuMemHostAlloc',site=0,params=params,missing_return=True)
                self.assertIsNone(enter['params']['allocated_pointer'])
                failed=self.callback(cap,cbid,'cuMemHostAlloc',result=1,params=params)
                self.assertIsNone(failed['params']['allocated_pointer'])
                success=self.callback(cap,cbid,'cuMemHostAlloc',result=0,params=params)
                expected=hex(allocated.value)
                self.assertEqual(success['params']['allocated_pointer'],expected)
                allocated.value=0; self.assertEqual(success['params']['allocated_pointer'],expected)
                self.assertEqual(success['params']['bytesize'],256)

    def test_successful_launch_context_and_query600_are_not_device_completion_or_failure(self):
        cap,backend=self.capture()
        launch=helper.LaunchParams(f=0x10,gridDimX=2,gridDimY=3,gridDimZ=4,
            blockDimX=32,blockDimY=1,blockDimZ=1,sharedMemBytes=64,hStream=0x20,kernelParams=0x30,extra=None)
        row=self.callback(cap,307,'cuLaunchKernel',params=launch,symbol='fake_kernel',correlation=91)
        self.assertEqual(row['symbol'],'fake_kernel'); self.assertEqual(row['context'],'0xabc')
        self.assertEqual(row['context_uid'],4); self.assertEqual(row['correlation_id'],91)
        self.assertEqual(row['params']['grid'],[2,3,4]); self.assertEqual(row['params']['block'],[32,1,1])
        self.assertEqual(row['params']['kernelParams'],'0x30')
        opaque=self.callback(cap,652,'cuLaunchKernelEx',symbol='opaque_kernel')
        self.assertIsNone(opaque['params']); self.assertEqual(opaque['parameter_layout'],'OPAQUE')
        for index in range(40):
            self.callback(cap,127,'cuStreamQuery' if index%2 else 'cuEventQuery',result=600)
        self.assertEqual(cap._counts['query_not_ready'],40)
        self.assertEqual(cap._counts['nonzero_returns'],40)
        self.assertIsNone(cap.first_error); self.assertIsNone(cap.first_fatal)
        self.assertEqual(backend.stacks,[]); cap.check()
        query_rows=[r for r in self.rows(cap) if r.get('return_semantics')]
        self.assertEqual([r['query_not_ready_count'] for r in query_rows],list(range(1,9))+[16,32])
        self.assertFalse((cap.output_dir/'capture_stop_request.json').exists())

    def test_ring_rollovers_gaps_and_flush_deduplicate_sequence(self):
        cap,backend=self.capture()
        for index in range(300): self.callback(cap,900,'cuUnselected',correlation=index)
        self.assertEqual(len(cap._ring),256); self.assertEqual(cap._rollovers,44)
        self.assertEqual(cap._unpersisted_evictions,44)
        self.callback(cap,901,'cuSyntheticError',result=1)
        self.assertEqual(cap._rollovers,45); self.assertEqual(cap._unpersisted_evictions,45)
        first_written=cap._written
        cap._flush_ring(); self.assertEqual(cap._written,first_written)
        cap.close()
        events=[r for r in self.rows(cap) if r['event']=='driver_api']
        self.assertEqual([r['seq'] for r in events],list(range(46,302)))
        self.assertEqual(len({r['seq'] for r in events}),len(events))
        self.assertEqual(cap.summary()['ring_pending_unpersisted'],0)

    def test_reserved_free_and_first_fatal_stacks_survive_ordinary_stack_budget(self):
        cap,backend=self.capture()
        for index in range(20): self.callback(cap,1000+index,'cuOrdinary'+str(index),result=1)
        self.assertEqual(len(backend.stacks),15)
        free=self.callback(cap,38,'cuMemFreeHost',result=1,params=helper.FreeHostParams(p=None))
        self.assertIsInstance(free['native_stack'],dict); self.assertEqual(len(backend.stacks),16)
        fatal=self.callback(cap,278,'cuMemcpyDtoH_v2',result=700,
            params=helper.CopyDtoHParams(dstHost=1,srcDevice=2,ByteCount=3))
        self.assertIsInstance(fatal['native_stack'],dict); self.assertEqual(len(backend.stacks),17)
        self.callback(cap,278,'cuMemcpyDtoH_v2',result=700)
        self.callback(cap,38,'cuMemFreeHost',result=719,params=helper.FreeHostParams(p=None))
        self.assertEqual(len(backend.stacks),17)
        self.assertTrue(all(limit==48 for limit in backend.stacks))

    def test_first_fatal_and_existing_stop_are_never_overwritten(self):
        for existing_stop in (False,True):
            with self.subTest(preexisting_stop=existing_stop):
                cap,backend=self.capture(); stop=cap.output_dir/'capture_stop_request.json'
                if existing_stop: stop.write_text('{"reason":"earlier driver log fatal"}',encoding='utf-8')
                self.callback(cap,38,'cuMemFreeHost',result=1,params=helper.FreeHostParams(p=None))
                first_error=cap.first_error.copy()
                self.callback(cap,278,'cuMemcpyDtoH_v2',result=700)
                first_fatal=cap.first_fatal.copy(); raw=stop.read_bytes()
                self.callback(cap,126,'cuStreamSynchronize',result=719)
                cap._tool_failure(OSError('cleanup failure'))
                self.assertEqual(cap.first_error,first_error); self.assertEqual(cap.first_fatal,first_fatal)
                self.assertEqual(stop.read_bytes(),raw)
                with self.assertRaises(helper.CaptureError) as raised: cap.check()
                self.assertEqual(raised.exception.category,'NATIVE_FATAL')

    def test_callback_exceptions_are_latched_without_escaping_native_boundary(self):
        for mode in ('null_payload','bad_site','missing_name','missing_return','decode_exception','write_exception'):
            with self.subTest(callback_error=mode):
                cap,backend=self.capture()
                if mode=='null_payload': cap._callback(None,1,38,None)
                elif mode=='bad_site': self.callback(cap,site=3)
                elif mode=='missing_name': self.callback(cap,missing_name=True)
                elif mode=='missing_return': self.callback(cap,missing_return=True)
                elif mode=='decode_exception':
                    with patch.object(helper,'_decode_params',side_effect=RuntimeError('fake decoding failure')):
                        self.callback(cap)
                else:
                    with patch.object(cap,'_write',side_effect=OSError('fake write failure')):
                        self.callback(cap,38,'cuMemFreeHost',result=1)
                self.assertIsNotNone(cap.tool_error)
                with self.assertRaises(helper.CaptureError): cap.check()
        cap,backend=self.capture()
        cap._callback(None,2,38,None)
        self.assertEqual(cap._counts['ignored_domains'],1); self.assertIsNone(cap.tool_error)

    def test_subscription_rejection_and_enable_failure_close_only_owned_handles(self):
        for mode,options,expected in (
                ('subscribe39',dict(subscribe=(39,None)),['subscribe']),
                ('enable_failure',dict(enable=35),['subscribe','enable','unsubscribe']),
                ('bad_version',dict(version=(0,19)),[]),
                ('bad_loaded_path',dict(path='C:/unexpected.dll'),[])):
            with self.subTest(capability=mode):
                instances=[]; output=self.folder()
                def factory(spec):
                    backend=FakeBackend(spec,**options); instances.append(backend); return backend
                with self.assertRaises(helper.CaptureError) as error:
                    helper.Capture(output,self.spec(),backend_factory=factory)
                self.assertEqual(error.exception.category,'TOOL_NOT_APPLICABLE')
                self.assertEqual([v[0] for v in instances[0].controls],expected)
                self.assertFalse(any(v[1] for v in instances[0].controls))
                self.assertFalse(any(cap._backend is instances[0] for cap in helper._ACTIVE_CAPTURES))

    def test_close_controls_run_outside_lock_and_failed_unsubscribe_keeps_reference(self):
        for failed in (False,True):
            with self.subTest(unsubscribe_fails=failed):
                cap,backend=self.capture(unsubscribe=35 if failed else 0)
                self.assertIn(cap,helper._ACTIVE_CAPTURES)
                if failed:
                    with self.assertRaises(helper.CaptureError): cap.close()
                    self.assertIn(cap,helper._ACTIVE_CAPTURES); self.assertIsNotNone(cap._handle)
                else:
                    cap.close(); self.assertNotIn(cap,helper._ACTIVE_CAPTURES); self.assertIsNone(cap._handle)
                self.assertFalse(any(held for name,held in backend.controls))
                self.assertIsNotNone(cap._callback_ref)
                before=cap._sequence; cap._callback(None,1,38,None)
                self.assertEqual(cap._sequence,before); self.assertEqual(cap._counts['late_after_close'],1)
                ends=[r for r in self.rows(cap) if r['event']=='callback_coverage_end']
                self.assertEqual(ends[0]['unsubscribe_completed'],not failed)
                self.assertIn('NOT_COVERED_BY_CUPTI',ends[0]['later_app_close_coverage'])

    def test_output_budget_requests_stop_and_preserves_raw_within_limit(self):
        cap,backend=self.capture(max_bytes=8192)
        for index in range(80): self.callback(cap,38,'cuMemFreeHost',params=helper.FreeHostParams(p=0x1234))
        self.assertTrue(cap.capture_truncated)
        with self.assertRaises(helper.CaptureError) as error: cap.check()
        self.assertEqual(error.exception.category,'CAPTURE_TRUNCATED')
        stop=cap.output_dir/'capture_stop_request.json'; first_stop=stop.read_bytes()
        packet=json.loads(first_stop); self.assertTrue(packet['capture_truncated'])
        before=cap.path.read_bytes(); cap.close(); after=cap.path.read_bytes()
        self.assertTrue(after.startswith(before)); self.assertLessEqual(len(after),8192)
        self.assertEqual(stop.read_bytes(),first_stop)

    def test_subscription_or_close_log_io_failure_still_closes_stream_and_retains_live_handle(self):
        for phase in ('subscribe_log','close_log'):
            for failed_unsubscribe in (False,True):
                with self.subTest(io_phase=phase,unsubscribe_fails=failed_unsubscribe):
                    if phase=='subscribe_log':
                        output=self.folder(); seen=[]; original=helper.Capture._write
                        def write(current,row,**kwargs):
                            if row['event']=='cupti_subscribe':
                                seen.append(current)
                                self.assertIn(current,helper._ACTIVE_CAPTURES)
                                raise OSError('fake subscription log failure')
                            return original(current,row,**kwargs)
                        factory=lambda spec:FakeBackend(spec,unsubscribe=35 if failed_unsubscribe else 0)
                        with patch.object(helper.Capture,'_write',write),self.assertRaises(helper.CaptureError):
                            helper.Capture(output,self.spec(),backend_factory=factory)
                        cap=seen[0]
                    else:
                        cap,backend=self.capture(unsubscribe=35 if failed_unsubscribe else 0)
                        with patch.object(cap,'_write',side_effect=OSError('fake close log failure')), \
                             self.assertRaises(helper.CaptureError):
                            cap.close()
                    self.assertTrue(cap._stream.closed); self.assertTrue(cap._closed)
                    self.assertEqual(cap in helper._ACTIVE_CAPTURES,failed_unsubscribe)
                    self.assertEqual(cap._handle is not None,failed_unsubscribe)
                    self.assertIsNotNone(cap.tool_error)


if __name__=='__main__': unittest.main()
