"""One-pass authenticated M2 journal transport; semantics live in explicit sinks.

Only the current decoded row is owned here. Consumers must retain finite state
or compact indices and expose their retention metrics. A valid hash is not a
successful execution or a successful semantic review.
"""
from __future__ import annotations
import hashlib,json,time
from pathlib import Path
import psutil
from _cr12_compact_evidence import EvidenceIntegrityError,PREFIX_SCHEMA

def require(condition,message):
    if not condition:raise EvidenceIntegrityError(message)
def reject_constant(value):raise EvidenceIntegrityError('Nonfinite JSON value: '+value)
def prefix_check(reference,*,sequence,byte_end,digest,identity,filename):
    require(isinstance(reference,dict) and reference.get('schema')==PREFIX_SCHEMA,'Missing typed raw prefix')
    require(reference.get('identity')==identity and reference.get('relative_path')==filename,'Wrong raw prefix identity/path')
    require(reference.get('last_sequence')==reference.get('write_count')==sequence,'Wrong raw prefix sequence')
    require(reference.get('first_sequence')==(1 if sequence else None),'Wrong raw prefix start')
    require(reference.get('byte_end')==byte_end and reference.get('prefix_sha256')==digest,'Raw prefix bytes/SHA differ')
    require(reference.get('failure') is None,'Raw prefix persistence incomplete')

def review_stream(path,*,identity,sinks,expected_prefixes=(),require_seal=True):
    """Sinks receive every event exactly once; no raw list/cache is constructed."""
    path=Path(path);started=time.monotonic();process=psutil.Process()
    initial_rss=process.memory_info().rss;sampled_peak=initial_rss
    wanted={}
    for prefix in expected_prefixes:
        wanted.setdefault(prefix['last_sequence'],[]).append(prefix)
    offset=sequence=seal_count=0;digest=hashlib.sha256();counts={};checkpoints=[]
    max_line_bytes=0;errors=[]
    def check_external():
        for reference in wanted.pop(sequence,()):
            prefix_check(reference,sequence=sequence,byte_end=offset,digest=digest.hexdigest(),identity=identity,filename=path.name)
            checkpoints.append(dict(sequence=sequence,byte_end=offset,sha256=digest.hexdigest(),kind='EXTERNAL'))
    try:
        check_external()
        with path.open('rb') as stream:
            for line in stream:
                require(line.endswith(b'\n'),'Truncated final JSONL row')
                max_line_bytes=max(max_line_bytes,len(line))
                try:row=json.loads(line.decode('utf-8'),parse_constant=reject_constant)
                except (ValueError,UnicodeError) as exc:raise EvidenceIntegrityError('Malformed JSONL at '+str(sequence+1)) from exc
                require(type(row) is dict and type(row.get('journal_sequence')) is int and row['journal_sequence']==sequence+1,
                    'Journal sequence duplicate/gap/reorder')
                if sequence==0:require(row.get('journal_identity')==identity,'First writer identity differs')
                else:require('journal_identity' not in row,'Writer identity repeated')
                event=row.get('event');require(isinstance(event,str) and event,'Event name absent')
                # Validate references against the actual bytes preceding this
                # row, not a claimed digest of reconstructed JSON.
                reference=None
                if event=='probe_sealed':
                    require(seal_count==0,'Duplicate terminal probe seal')
                    reference=(row.get('probe') or {}).get('raw_evidence_ref');seal_count+=1
                elif event=='m2_evidence_checkpoint':reference=row.get('raw_evidence_ref')
                if reference is not None:
                    prefix_check(reference,sequence=sequence,byte_end=offset,digest=digest.hexdigest(),identity=identity,filename=path.name)
                    checkpoints.append(dict(sequence=sequence,byte_end=offset,sha256=digest.hexdigest(),kind=event))
                elif event=='probe_sealed':raise EvidenceIntegrityError('Probe seal has no durable raw prefix')
                begin=offset;offset+=len(line);sequence+=1;digest.update(line)
                ref=dict(journal_sequence=sequence,byte_begin=begin,byte_end=offset,event=event,
                    prefix_sha256=digest.hexdigest())
                for sink in sinks:sink.consume(row,ref)
                counts[event]=counts.get(event,0)+1
                check_external()
                if sequence%256==0:sampled_peak=max(sampled_peak,process.memory_info().rss)
                # Neither row nor line enters any transport-owned history.
        require(not wanted,'Expected seal checkpoint lies beyond the retained file')
        require(not require_seal or seal_count==1,'Missing terminal probe seal')
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__,message=str(exc),last_decoded_sequence=sequence,byte_end=offset))
    finally:
        sampled_peak=max(sampled_peak,process.memory_info().rss)
    # An incomplete tail or an independent sink failure must not suppress
    # already observed C/receipt prefixes or the other sinks' structured closeout.
    for sink in sinks:
        try:sink.finish()
        except BaseException as exc:
            errors.append(dict(type=type(exc).__name__,message=str(exc),stage='SINK_FINISH',
                sink=type(sink).__name__,last_decoded_sequence=sequence,byte_end=offset))
    stats=[sink.summary() for sink in sinks]
    semantic=bool(sinks) and all(s.get('verified') is True for s in stats)
    return dict(schema='cr12_m2n4_incremental_review_v1',status='PASS' if not errors and semantic else 'INCOMPLETE',
        integrity_verified=not errors,semantic_verified=not errors and semantic,
        errors=errors,rows=sequence,bytes_read=offset,file_sha256=digest.hexdigest(),decode_passes=1,
        event_counts=counts,checkpoints=checkpoints,sinks=stats,elapsed_s=time.monotonic()-started,
        memory=dict(method='psutil rss at start/end and every256 rows; OS peak_wset if available; same process',
            initial_rss_bytes=initial_rss,sampled_peak_rss_bytes=sampled_peak,
            sampled_rss_growth_bytes=max(0,sampled_peak-initial_rss),
            process_peak_wset_bytes=getattr(process.memory_info(),'peak_wset',None),
            transport_max_live_rows=1,max_encoded_row_bytes=max_line_bytes,
            retained_checkpoints=len(checkpoints),retained_event_names=len(counts),
            strict_constant_memory_claim=False),native_operations=0)
