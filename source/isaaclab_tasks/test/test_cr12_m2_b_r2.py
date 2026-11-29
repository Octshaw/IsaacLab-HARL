"""CPU regressions for the W8 representative run and its evidence modes."""
import copy
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))

from _cr12_compact_evidence import TrackedDurableJournal, _OwnedPlainRuntimeRow
from _cr12_multi_robot_runtime import MultiRobotRuntime, owned_runtime_packet, plain
from _cr12_failure_closeout_contract import W8_POLICY
from _cr12_multi_robot_scene import geometry_record
from run_cr12_carrier_transfer import _write_runtime_evidence, read_wait_policy_entry

WAIT = dict(wait_policy=W8_POLICY, normal_watchdog_s=8.)
OLD = ROOT/'logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl'


def write(journal, packet):
    return _write_runtime_evidence(packet, journal=journal, compact=True, multi_robot=True,
                                   output_dir=journal.path.parent, recorder=None)


def test_freeze_and_entry(tmp_path, monkeypatch):
    import _cr12_m2_a_representative as module
    import _cr12_m2_b_c1 as c1
    monkeypatch.setattr(c1,'R2_GROUP',str(tmp_path))
    saved=json.loads(module.prepare(r2=True).read_bytes())
    profile=module.contract_from_record(saved)
    assert profile.geometry_evidence=='compact_pass_v1' and profile.owned_plain_rows
    assert read_wait_policy_entry(saved,environ={'CR12_WAIT_POLICY_JSON':json.dumps(WAIT)},
        values=['--wait-policy',W8_POLICY,'--normal-watchdog-s','8'])==WAIT
    for values in ({'normal_watchdog_s':5.},{'evidence_revision':{}},{'wait_policy':None}):
        with pytest.raises(ValueError):
            module.contract_from_record(dict(saved,**values))
    with pytest.raises(ValueError):
        read_wait_policy_entry(saved,environ={'CR12_WAIT_POLICY_JSON':'{}'})


def test_w8_wait_and_failure():
    from test_cr12_fixed5s_fixture import fixed5s_fixture, strict_review
    from test_cr12_fixed5s_handoff import Fixed5sHandoffTests
    fixture,clock=fixed5s_fixture()
    try:
        runtime=fixture.runtime
        runtime.configure_wait_policy(**WAIT)
        for _ in range(2):
            assert fixture.advance()
        helper=Fixed5sHandoffTests()
        for delay in (.2,5.7,8.):
            origin=clock()
            observed=helper.delayed_boundary(fixture,clock,ready_at=origin+delay,notify_count=1)
            assert observed['result'] and runtime.current_boundary_handoff.deadline==origin+8.
        correct=strict_review(fixture,expected_wait_policy=WAIT)['sinks'][0]
        assert not correct['errors']
        stats=correct['w8_observations']
        assert stats['over_five_count']==2 and stats['ready_count']==3
        assert sum(stats['over_five_by_phase'].values())==2
        assert strict_review(fixture)['sinks'][0]['errors']
        observed=helper.delayed_boundary(fixture,clock,ready_at=clock()+8.,timeout=True)
        assert not observed['result'] and observed['first_io'][0]['first']
        assert not fixture.advance()
    finally:
        fixture.close()


def test_second_owner_remaining():
    waits=[]
    fake=SimpleNamespace(_seq_owner={},_seq_lock=None,_legacy_busy=True,_now=lambda:15.,
        clock=lambda:{},_owner_wait_timeout=lambda:8.,wait_policy=W8_POLICY,
        current_boundary_handoff=SimpleNamespace(deadline=16.25),
        _camera_owner_idle=SimpleNamespace(wait=waits.append),camera_owner_wait_count=0,
        camera_owner_wait_seconds=0.,event=lambda *a,**kw:None)
    fake._seq_lock=SimpleNamespace(locked=lambda:True)
    MultiRobotRuntime._wait_for_original_owner(fake)
    fake.current_boundary_handoff.deadline=14.
    MultiRobotRuntime._wait_for_original_owner(fake)
    assert waits==[1.25,0.]


def test_writer_isolation_and_specials(tmp_path):
    import numpy as np
    original={'event':'值','a':[{'b':np.array([1.,-0.])}]}
    owned=owned_runtime_packet(original)
    assert type(owned) is _OwnedPlainRuntimeRow
    original['a'][0]['b'][0]=99
    journal=TrackedDurableJournal(tmp_path/'rows',identity={'id':2})
    with ThreadPoolExecutor(4) as pool:
        receipts=list(pool.map(lambda _: write(journal,owned),range(24)))
    assert sorted(r['last_sequence'] for r in receipts)==list(range(1,25))
    rows=list(map(json.loads,journal.path.read_bytes().splitlines()))
    assert all(r['a'][0]['b']==[1.,-0.] for r in rows)
    assert rows[0]['journal_identity']=={'id':2} and 'journal_identity' not in rows[1]
    assert 'journal_sequence' not in owned
    for value in ({'event':'x',1:0,'1':2},{'event':'x','obj':np.array([{'x':[]}],dtype=object)},
                  {'event':'x','journal_sequence':999}):
        packet=owned_runtime_packet(value)
        assert type(packet) is dict and packet==plain(value)
        write(journal,packet)
    for key in ('a','journal_sequence','journal_identity'):
        j=TrackedDurableJournal(tmp_path/key,identity={'id':1})
        with pytest.raises(ValueError):
            write(j,owned_runtime_packet({'event':'bad',key:float('nan')}))
        assert j.snapshot_prefix()['failure'] and not j.path.exists()


@pytest.mark.parametrize('failure',['short','flush','fsync'])
def test_writer_faults(tmp_path,monkeypatch,failure):
    j=TrackedDurableJournal(tmp_path/failure,identity={'id':1})
    before=write(j,owned_runtime_packet({'event':'before'}))
    if failure=='fsync':
        def fail(fd): raise OSError('fsync')
        monkeypatch.setattr(os,'fsync',fail)
    else:
        original=Path.open
        class Stream:
            def __enter__(self): return self
            def __exit__(self,*args): self.stream.close()
            def __init__(self,stream): self.stream=stream
            def tell(self): return self.stream.tell()
            def write(self,data): return self.stream.write(data[:1] if failure=='short' else data)
            def flush(self): raise OSError('flush')
        monkeypatch.setattr(Path,'open',lambda path,*a,**kw:Stream(original(path,*a,**kw)))
    with pytest.raises(OSError):
        write(j,owned_runtime_packet({'event':'fault'}))
    after=j.snapshot_prefix()
    assert after['prefix_sha256']==before['prefix_sha256'] and after['byte_end']==before['byte_end']
    with pytest.raises(ValueError,match='poisoned'):
        j.write_probe_seal({'event':'probe_sealed','probe':{'raw_evidence_ref':before}})


def test_geometry_modes_and_tampering():
    from test_cr12_multi_robot_numeric_review import short_prefix
    from _cr12_multi_robot_numeric_review import NumericSourceSink
    ctx,rows=short_prefix()
    i=next(i for i,r in enumerate(rows) if r['event']=='m2_common_geometry')
    full=rows[i]
    compact=dict(full,**geometry_record(full['result'],full['phases'],full['clock']))
    compact['carrier_poses']=[None,None]
    assert compact['geometry_evidence']=='compact_pass_v1'
    for mode,record,ok in [(None,full,True),('compact_pass_v1',compact,True),(None,compact,False),
            ('compact_pass_v1',full,False),('compact_pass_v1',dict(compact,q_commands=None),False),
            ('compact_pass_v1',dict(compact,result=dict(compact['result'],configurations_checked=1)),False),
            ('compact_pass_v1',dict(compact,phases=['INVALID']*2),False)]:
        sink=NumericSourceSink(ctx,geometry_evidence=mode)
        for n,row in enumerate(rows[:i]+[record],1):
            sink.consume(row,{'journal_sequence':n})
        assert (sink.failure is None)==ok, sink.failure
    for result in (dict(full['result'],status='FAIL'),dict(full['result'],cross=[])):
        assert geometry_record(result,full['phases'],full['clock'])==dict(geometry_evidence='full_diagnostic_v1',result=result)


def benchmark(directory):
    with OLD.open('rb') as stream:
        stream.seek(6261700787)
        data=stream.read(889223)
    records=[json.loads(line) for line in data.splitlines()]
    assert [r.pop('journal_sequence') for r in records]==list(range(1289412,1289588))
    results={'old':[],'owned':[]}
    for index,mode in enumerate(('old','owned','owned','old','old','owned')):
        journal=TrackedDurableJournal(directory/str(index),identity={'test':'bounded real window'})
        # Use the real sequence numbers; the local digest starts at this window.
        journal._sequence=1289411
        cpu=time.process_time_ns();wall=time.perf_counter_ns()
        for record in records:
            receipt=write(journal,owned_runtime_packet(record) if mode=='owned' else plain(record))
        results[mode].append(dict(cpu_ms=(time.process_time_ns()-cpu)/1e6,wall_ms=(time.perf_counter_ns()-wall)/1e6))
        assert journal.path.read_bytes()==data and receipt['byte_end']==len(data)
        assert receipt['prefix_sha256']==hashlib.sha256(data).hexdigest() and receipt['last_sequence']==1289587
    return dict(records=len(records),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),runs=results,
        medians={m:{k:statistics.median(r[k] for r in rs) for k in rs[0]} for m,rs in results.items()})


@pytest.mark.skipif(not OLD.exists(),reason='Optional historical window unavailable in this checkout')
def test_writer_real_window(tmp_path):
    result=benchmark(tmp_path)
    print('R2_WRITER_BENCHMARK',json.dumps(result))


@pytest.mark.skipif(not OLD.exists(),reason='Optional historical three-robot evidence')
def test_actual_three_robot_geometry():
    from _cr12_multi_robot_review import NativeAndNumericSink
    from _cr12_multi_robot_numeric_review import source_copy
    from _cr12_m2_b_c1 import C1Representative
    from _cr12_multi_robot_scene import validate_team_candidates
    profile=C1Representative()
    profile.geometry_evidence='compact_pass_v1'
    reader=NativeAndNumericSink(scenario=profile.scenario,contract=profile)
    with OLD.open('rb') as stream:
        stream.seek(2420004)
        ctx=json.loads(stream.read(1804965))
        stream.seek(6261700787)
        rows=list(map(json.loads,stream.read(889223).splitlines()))
    reader.consume(ctx,{'journal_sequence':ctx['journal_sequence']})
    assert not reader.errors and reader.numeric
    sink=reader.numeric
    source=next(r for r in rows if r['event']=='m2_source_boundary')
    sink.sources=list(map(source_copy,source['samples']))
    geometries=[r for r in rows if r['event']=='m2_common_geometry']
    assert len(geometries)==2
    assert geometries[0]['q_commands']==[None]*3 and geometries[1]['q_commands'][1] is not None
    for row in geometries:
        checked=validate_team_candidates(sink.context,sink.sources,row['q_commands'],row['carrier_poses'],row['phases'])
        assert plain(checked)==row['result']
        record=dict(row,**geometry_record(row['result'],row['phases'],row['clock']))
        assert record['geometry_evidence']=='compact_pass_v1'
        assert sink.consume(record,{'journal_sequence':row['journal_sequence']}),sink.failure
    bad=dict(record,phases=['INVALID']*3,journal_sequence=row['journal_sequence']+1)
    assert not sink.consume(bad,{'journal_sequence':bad['journal_sequence']})
    assert 'geometry' in sink.failure['message'].lower()

