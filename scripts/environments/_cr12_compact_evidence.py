"""Opt-in durable prefix references and pure-data mounted evidence reconstruction.

No simulator imports or native reads belong here. Prefixes describe only bytes
whose write/flush/fsync returned; a later append never changes a sealed prefix.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import threading

PREFIX_SCHEMA = 'cr12_raw_prefix_reference_v1'
SUMMARY_SCHEMA = 'cr12_compact_runtime_summary_v1'
PROJECTION_SCHEMA = 'cr12_lossless_projection_v1'


class EvidenceIntegrityError(ValueError):
    pass


def _require(value, message):
    if not value:
        raise EvidenceIntegrityError(message)


def _plain(value):
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))


class _OwnedPlainRuntimeRow(dict):
    """Detached ordinary packet from MultiRobotRuntime.emit only."""


class TrackedDurableJournal:
    """Synchronous writer with an incremental, acknowledged-byte digest.

    The first fact carries immutable journal identity once. Files must be new;
    resuming a prior journal would require a separate explicitly audited path.
    A failed append poisons the writer even if some bytes reached the file.
    """
    def __init__(self, path, *, identity):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.stat().st_size:
            raise EvidenceIntegrityError('Journal must be a fresh empty file')
        self.identity = _plain(identity)
        _require(isinstance(self.identity, dict) and self.identity, 'Journal identity is required')
        self._lock = threading.Lock()
        self._sequence = self._bytes = 0
        self._digest = hashlib.sha256()
        self._closed = False
        self._failure = None
        self._sealed = False

    def _append_bytes(self, payload):
        with self.path.open('ab') as stream:
            _require(stream.tell() == self._bytes, 'Journal size changed outside its writer')
            written = stream.write(payload)
            if written != len(payload):
                raise OSError('Short journal write')
            stream.flush()
            os.fsync(stream.fileno())

    def write(self, row, *, return_prefix=False):
        # Detach and serialize synchronously under the writer lock; no caller-
        # owned mutable values cross a deferred/background ownership edge.
        with self._lock:
            return self._write_unlocked(row, return_prefix=return_prefix)

    def _write_unlocked(self, row, *, return_prefix):
        _require(not self._closed, 'Journal is closed')
        _require(self._failure is None, 'Journal is poisoned after an unacknowledged write')
        try:
            packet = dict(row) if type(row) is _OwnedPlainRuntimeRow else _plain(row)
            _require(isinstance(packet, dict), 'Journal row must be an object')
            _require('journal_identity' not in packet, 'Journal identity is writer-owned')
            _require(not (packet.get('event') == 'probe_sealed' and self._sealed), 'Duplicate probe seal')
            packet['journal_sequence'] = self._sequence + 1
            if not self._sequence:
                packet['journal_identity'] = self.identity
            payload = (json.dumps(packet, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
            self._append_bytes(payload)
        except BaseException as exc:
            self._failure = dict(type=type(exc).__name__, message=str(exc),
                attempted_sequence=self._sequence + 1, last_durable_sequence=self._sequence,
                last_durable_byte_end=self._bytes, status='EVIDENCE_SEAL_INCOMPLETE')
            raise
        self._digest.update(payload)
        self._bytes += len(payload)
        self._sequence += 1
        self._sealed = self._sealed or packet.get('event') == 'probe_sealed'
        return self._snapshot_prefix_unlocked() if return_prefix else self._sequence

    def write_probe_seal(self, row):
        """Atomically bind the actual preceding prefix and append one seal.

        Only this explicit API owns the seal prefix. No caller callback runs
        under the writer lock, and no runtime/recorder lock is acquired here.
        The returned probe is the exact one serialized into the journal; its
        caller uses it for both the compact file and the in-memory seal.
        """
        with self._lock:
            packet = _plain(row)
            _require(isinstance(packet, dict) and packet.get('event') == 'probe_sealed',
                'Atomic probe seal requires a probe_sealed row')
            probe = packet.get('probe')
            _require(isinstance(probe, dict), 'Atomic probe seal requires a probe object')
            previous = probe.get('raw_evidence_ref')
            _require(isinstance(previous, dict) and previous.get('schema') == PREFIX_SCHEMA
                and previous.get('identity') == self.identity
                and previous.get('relative_path') == self.path.name,
                'Atomic probe seal prefix identity differs')
            probe['raw_evidence_ref'] = self._snapshot_prefix_unlocked()
            receipt = self._write_unlocked(packet, return_prefix=True)
            return dict(schema='cr12_atomic_probe_seal_receipt_v1',
                durable_prefix=receipt, sealed_probe=copy.deepcopy(probe))

    def _snapshot_prefix_unlocked(self):
        return dict(schema=PREFIX_SCHEMA, identity=copy.deepcopy(self.identity),
            relative_path=self.path.name, first_sequence=1 if self._sequence else None,
            last_sequence=self._sequence, byte_end=self._bytes,
            prefix_sha256=self._digest.hexdigest(), write_count=self._sequence,
            persistence='write+flush+os.fsync', failure=copy.deepcopy(self._failure))

    def snapshot_prefix(self):
        with self._lock:
            return self._snapshot_prefix_unlocked()

    def close(self):
        # Every append already closes its handle; this prevents future appends.
        with self._lock:
            self._closed = True


def _rows(data):
    _require(not data or data.endswith(b'\n'), 'Partial last JSONL record')
    result = []
    for index, line in enumerate(data.splitlines(), 1):
        try:
            row = json.loads(line.decode('utf-8'), parse_constant=lambda value:
                (_ for _ in ()).throw(EvidenceIntegrityError('Nonfinite JSON value: ' + value)))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise EvidenceIntegrityError('Malformed raw JSONL record ' + str(index)) from exc
        _require(isinstance(row, dict) and type(row.get('journal_sequence')) is int
            and row['journal_sequence'] == index, 'Raw sequence gap, duplicate or reorder')
        result.append(row)
    return result


def _stream_rows(path, checkpoint_sequences):
    """One JSONL read/decode with byte/hash checkpoints; no raw byte mirror."""
    rows, ends, checkpoints = [], [], {0: hashlib.sha256(b'').hexdigest()}
    requested = set(checkpoint_sequences)
    digest = hashlib.sha256()
    offset = 0
    with Path(path).open('rb') as stream:
        for index, line in enumerate(stream, 1):
            _require(line.endswith(b'\n'), 'Partial last JSONL record')
            digest.update(line)
            offset += len(line)
            try:
                row = json.loads(line.decode('utf-8'), parse_constant=lambda value:
                    (_ for _ in ()).throw(EvidenceIntegrityError('Nonfinite JSON value: ' + value)))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise EvidenceIntegrityError('Malformed raw JSONL record ' + str(index)) from exc
            _require(isinstance(row, dict) and type(row.get('journal_sequence')) is int
                and row['journal_sequence'] == index, 'Raw sequence gap, duplicate or reorder')
            rows.append(row)
            ends.append(offset)
            if index in requested:
                checkpoints[index] = digest.hexdigest()
    return dict(rows=rows, ends=ends, checkpoints=checkpoints,
        bytes_read=offset, file_sha256=digest.hexdigest())


def verify_prefix(path, reference, expected_identity=None, *, allow_incomplete=False, _decoded=None, _streamed=None):
    """Offline verification of the named prefix; appended drain is permitted.

    This intentionally reads the prefix and must never run inside a callback.
    Returned rows are solely the verified prefix, not an unverified later tail.
    """
    path = Path(path)
    _require(isinstance(reference, dict) and reference.get('schema') == PREFIX_SCHEMA,
        'Unknown raw prefix schema')
    _require(reference.get('relative_path') == path.name, 'Raw path reference differs')
    _require(reference.get('persistence') == 'write+flush+os.fsync', 'Durability contract differs')
    _require(allow_incomplete or reference.get('failure') is None, 'Evidence seal is incomplete')
    identity = reference.get('identity')
    _require(isinstance(identity, dict) and identity, 'Prefix identity missing')
    if expected_identity is not None:
        _require(all(identity.get(key) == value for key, value in expected_identity.items()),
            'Wrong attempt/profile identity')
    size, count = reference.get('byte_end'), reference.get('last_sequence')
    _require(type(size) is int and size >= 0 and type(count) is int and count >= 0,
        'Invalid prefix boundary')
    _require(reference.get('write_count') == count
        and reference.get('first_sequence') == (1 if count else None), 'Prefix sequence metadata differs')
    _require(_decoded is None or _streamed is None, 'Two competing decode caches')
    if _streamed is not None:
        _require(count <= len(_streamed['rows']), 'Raw prefix is truncated')
        _require((_streamed['ends'][count-1] if count else 0) == size,
            'Prefix byte and sequence boundary differ')
        _require(_streamed['checkpoints'].get(count) == reference.get('prefix_sha256'), 'Raw prefix hash differs')
        rows = _streamed['rows'][:count]
    elif _decoded is None:
        with path.open('rb') as stream:data = stream.read(size)
    else:data = memoryview(_decoded[0])[:size]
    if _streamed is None:
        _require(len(data) == size, 'Raw prefix is truncated')
        _require(hashlib.sha256(data).hexdigest() == reference.get('prefix_sha256'), 'Raw prefix hash differs')
        rows = _rows(data) if _decoded is None else _decoded[1][:count]
    if _decoded is not None:
        _require(size==0 or _decoded[0][size-1:size]==b'\n','Prefix does not end at a full journal record')
        _require(_decoded[2][count-1] == size if count else size==0,'Prefix byte and sequence boundary differ')
    _require(len(rows) == count, 'Prefix row count differs')
    if rows:
        _require(rows[0].get('journal_identity') == identity, 'Raw identity is not hash-bound')
        _require(not any('journal_identity' in row for row in rows[1:]), 'Repeated journal identity')
    return dict(valid=True, schema=PREFIX_SCHEMA, identity=copy.deepcopy(identity), byte_end=size,
        last_sequence=count, prefix_sha256=reference['prefix_sha256'], rows=rows,
        appended_bytes=path.stat().st_size-size, complete=reference.get('failure') is None)


def project_runtime_summary(full, prefix, *, static_event_refs=None):
    """Project an existing full summary without copying its growing histories.

    Live callers should construct bounded state directly. This function is also
    used for the authorized historical full-load equivalence measurement.
    """
    _require(isinstance(full, dict), 'Runtime summary missing')
    removed = ['drive_evidence_samples', 'readiness_samples', 'preplay_composed_snapshot']
    value = {key: copy.deepcopy(item) for key, item in full.items()
        if key not in removed + ['mounted_backend']}
    value.update(schema=SUMMARY_SCHEMA, raw_evidence_ref=copy.deepcopy(prefix),
        static_event_refs=copy.deepcopy(static_event_refs or {}),
        projection=dict(schema=PROJECTION_SCHEMA, original_schema=full.get('schema'),
            original_schema_present='schema' in full, removed_fields=[key for key in removed if key in full],
            drive_sample_count=len(full.get('drive_evidence_samples', [])),
            readiness_history_count=len(full.get('readiness_samples', []))))
    backend = full.get('mounted_backend')
    if backend is None:
        value['mounted_backend'] = None
    else:
        dropped = ['contacts', 'getter_packets', 'parameter_admission']
        compact = {key: copy.deepcopy(item) for key, item in backend.items()
            if key not in dropped + ['drive_target_capture']}
        contacts = backend.get('contacts', [])
        compact.update(contacts_sample_count=len(contacts),
            contacts_tail=copy.deepcopy(contacts[-1]) if contacts else None,
            getter_packet_keys=list(backend.get('getter_packets', {})),
            projection_removed_fields=[key for key in dropped if key in backend])
        capture = backend.get('drive_target_capture')
        if capture is not None:
            compact['drive_target_capture'] = {key: copy.deepcopy(item) for key, item in capture.items()
                if key not in ('samples', 'source_snapshot', 'comparison_policy')}
            compact['drive_target_capture'].update(sample_count=len(capture.get('samples', [])),
                projection_removed_fields=[key for key in ('samples', 'source_snapshot', 'comparison_policy')
                    if key in capture])
        value['mounted_backend'] = compact
    return value


def build_seal(runtime_state, prefix, *, static_event_refs=None):
    _require(prefix.get('failure') is None, 'Cannot seal an unacknowledged raw prefix')
    if runtime_state.get('schema') == SUMMARY_SCHEMA:
        value = copy.deepcopy(runtime_state)
        value['raw_evidence_ref'] = copy.deepcopy(prefix)
        return value
    return project_runtime_summary(runtime_state, prefix, static_event_refs=static_event_refs)


def _only(rows, event, field):
    selected = [row for row in rows if row.get('event') == event]
    _require(len(selected) == 1, 'Exactly one referenced event required: ' + event)
    _require(field in selected[0], 'Referenced event field missing: ' + event + '.' + field)
    return copy.deepcopy(selected[0][field])


def resolve_static_reference(compact, rows, event, reference):
    """Resolve one explicit sequence, including the two approved arm endpoints.

    The arm prefix keeps its original execution endpoint. Its later positioning
    endpoint has the same event name and a different durable sequence. Both
    records remain independently bound; other static facts remain singletons.
    """
    _require(reference.get('event') == event, 'Static reference event differs')
    selected = [row for row in rows if row.get('event') == event]
    if compact.get('profile') == 'cr12_task_station_lifecycle_m1n2_v1' and event in (
            'execution_endpoint_state', 'hold_camera_final_endpoint_state'):
        _require(selected and len(selected) <= (3 if event == 'execution_endpoint_state' else 2),
            'Two-task endpoint count exceeds prefix and two task scopes')
        _require(selected[-1]['journal_sequence'] == reference['journal_sequence'],
            'Two-task endpoint must select its current exact raw sequence')
        clocks = [row['clock']['post_count'] for row in selected]
        _require(clocks == sorted(set(clocks)), 'Two-task endpoint clocks repeated or regressed')
        if event == 'execution_endpoint_state' and len(selected)>1:
            prefixes=[row for row in rows if row.get('event')=='arm_positioning_prefix_complete']
            _require(len(prefixes)==1,'N2 execution endpoints lack their unique original prefix')
            first=selected[0];prefix=prefixes[0]
            _require(first['journal_sequence']<prefix['journal_sequence']<selected[1]['journal_sequence']
                and prefix['runtime']['static_event_refs'][event]==dict(event=event,journal_sequence=first['journal_sequence'])
                and prefix['runtime']['execution_endpoint_state_evidence']==first['evidence']
                and first['clock']['post_count']==prefix['boundary'][0],
                'N2 original execution endpoint changed across task endpoints')
        return selected[-1]
    repeated_arm_endpoint = (compact.get('profile') in ('cr12_task_station_arm_positioning_v1','cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1')
        and event == 'execution_endpoint_state' and len(selected) == 2)
    if repeated_arm_endpoint:
        prefixes = [row for row in rows if row.get('event') == 'arm_positioning_prefix_complete']
        _require(len(prefixes) == 1, 'Two arm endpoints lack one durable prefix boundary')
        prefix = prefixes[0]
        first, final = selected
        original = prefix['runtime']
        _require(first['journal_sequence'] < prefix['journal_sequence'] < final['journal_sequence']
            and original['static_event_refs'][event] == dict(event=event,journal_sequence=first['journal_sequence'])
            and original['execution_endpoint_state_evidence'] == first['evidence']
            and first['clock']['post_count'] == prefix['boundary'][0]
            and first['clock']['completed_time_s'] == prefix['boundary'][1]
            and final['clock']['post_count'] > prefix['boundary'][0],
            'Original prefix and later arm endpoint identities differ')
    else:
        _require(len(selected) == 1, 'Static event reference is broken: ' + event)
    _require(selected[-1]['journal_sequence'] == reference['journal_sequence'],
        'Static event reference is not its current explicit sequence: ' + event)
    return selected[-1]


def hydrate_runtime_summary(compact, rows):
    """Expand only explicit references, after byte-prefix verification upstream."""
    _require(compact.get('schema') == SUMMARY_SCHEMA, 'Unsupported compact runtime schema')
    prefix = compact['raw_evidence_ref']
    bounded = [row for row in rows if row['journal_sequence'] <= prefix['last_sequence']]
    _require(len(bounded) == prefix['last_sequence'], 'Referenced prefix sequence unavailable')
    projection = compact.get('projection')
    value = copy.deepcopy(compact)
    if projection is None:
        expected_history_refs = dict(drive_evidence_samples='mounted_drive_evidence_sample',
            readiness_samples='mounted_drive_evidence_sample',
            preplay_composed_snapshot='mounted_preplay_composed_evidence',
            readiness_persistence='external_readiness_statistics_from_durable_samples')
        _require(compact.get('history_refs') == expected_history_refs, 'History reference contract differs')
    for event, reference in compact.get('static_event_refs', {}).items():
        resolve_static_reference(compact,bounded,event,reference)
    # Only the explicitly selected arm profile has a second source-decision
    # event. These are original durable records, not synthetic passive rows.
    arm_profile = compact.get('profile') in ('cr12_task_station_arm_positioning_v1','cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1')
    decision_events = ('mounted_drive_evidence_sample', 'arm_positioning_sample') if arm_profile else (
        'mounted_drive_evidence_sample',)
    decisions = [copy.deepcopy(row['evidence']) for row in bounded
        if row.get('event') in decision_events]
    count = (projection['drive_sample_count'] if projection else
        compact.get('drive_evidence_sample_count', compact.get('readiness_sample_count')))
    _require(type(count) is int and len(decisions) == count, 'Drive evidence sample reference count differs')
    if projection:
        _require(projection.get('schema') == PROJECTION_SCHEMA, 'Unknown projection schema')
        _require(projection['readiness_history_count'] == count, 'Readiness history reference count differs')
    else:
        _require(compact.get('readiness_sample_count') == count, 'Readiness count differs')
    source_rows = [row for row in bounded if row.get('event') == 'mounted_preplay_composed_evidence']
    source = _only(bounded, 'mounted_preplay_composed_evidence', 'evidence') if source_rows else None
    if projection is None or 'drive_evidence_samples' in projection['removed_fields']:
        value['drive_evidence_samples'] = decisions
    if projection is None or 'readiness_samples' in projection['removed_fields']:
        value['readiness_samples'] = copy.deepcopy(decisions)
    if projection is None or 'preplay_composed_snapshot' in projection['removed_fields']:
        value['preplay_composed_snapshot'] = source
    if 'readiness_persistence' not in value and 'readiness_persistence' in compact.get('history_refs', {}):
        from _cr12_mounted_settling_statistics import readiness_statistics
        observations = []
        passive_decisions = [row for row in decisions if row.get('phase') not in
            ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','FINAL_FEEDBACK','COMPLETION_BLOCK_HOLD','TRANSPORT_JOINT_HOLD')] if arm_profile else decisions
        for row in passive_decisions:
            observed = copy.deepcopy(row['decision'])
            if row['status'] != 'COMPLETE':
                observed['other_admission_pass'] = None
            observations.append(observed)
        value['readiness_persistence'] = readiness_statistics(observations,
            expected_samples=len(passive_decisions) if arm_profile else compact['actual_legacy_callback_expected'],
            h=compact['transfer_contract']['native_dt_s'],
            window_complete=compact['acquisition_window_complete'],
            truncation_reason=copy.deepcopy(compact['first_failure']))
        if arm_profile:
            value['readiness_persistence_scope']='ORIGINAL_PASSIVE_PREFIX_ONLY; NOT_ARM_POSITIONING_AUTHORITY'
    backend = value.get('mounted_backend')
    if backend is not None:
        for key, expected in dict(parameter_admission_ref='mounted_parameter_admission',
                contacts_ref='mounted_contact_sample', getter_packets_ref='mounted_native_getter').items():
            if key in backend:
                _require(backend[key] == expected, 'Backend reference differs: ' + key)
        contacts = [copy.deepcopy(row['checks']['contacts']) for row in decisions
            if isinstance(row.get('checks'), dict) and 'contacts' in row['checks']]
        tail = backend.get('contacts_tail')
        if tail is not None:
            matching = [item for item in contacts if item['clock'] == tail['clock']]
            if matching:
                _require(len(matching) == 1 and matching[0] == tail, 'Contact tail differs from raw decision')
            else:
                contacts.append(copy.deepcopy(tail))
        _require(len(contacts) == backend.get('contacts_sample_count'), 'Contact group reference count differs')
        backend['contacts'] = contacts
        admission_rows = [row for row in bounded if row.get('event') == 'mounted_parameter_admission']
        backend['parameter_admission'] = (_only(bounded, 'mounted_parameter_admission', 'evidence')
            if admission_rows else None)
        packets = {}
        for row in bounded:
            if row.get('event') == 'mounted_native_getter':
                packets[row['scope'] + '.' + row['api']] = copy.deepcopy(row['packet'])
        keys = backend.get('getter_packet_keys')
        if keys is not None:
            _require(all(key in packets for key in keys), 'Getter packet reference missing')
            packets = {key: packets[key] for key in keys}
        backend['getter_packets'] = packets
        capture = backend.get('drive_target_capture')
        if capture is not None:
            for key, expected in dict(source_snapshot_ref='mounted_preplay_composed_evidence',
                    samples_ref='mounted_drive_target_sample', partial_samples_ref='mounted_drive_target_partial').items():
                if key in capture:
                    _require(capture[key] == expected, 'Target reference differs: ' + key)
            if source is not None and 'comparison_policy_ref' in capture:
                _require(capture['comparison_policy_ref'] == source['comparison_policy']['schema'],
                    'Target comparison policy reference differs')
            targets = [copy.deepcopy(row['evidence']) for row in bounded
                if row.get('event') in ('mounted_drive_target_sample', 'mounted_drive_target_partial')]
            _require(len(targets) == capture.get('sample_count'), 'Target sample reference count differs')
            _require(source is not None or not targets, 'Target source reference is missing')
            capture.update(samples=targets, source_snapshot=copy.deepcopy(source),
                comparison_policy=None if source is None else copy.deepcopy(source['comparison_policy']))
            for key in ('sample_count', 'projection_removed_fields'):
                capture.pop(key, None)
        for key in ('contacts_sample_count', 'contacts_tail', 'getter_packet_keys', 'projection_removed_fields'):
            backend.pop(key, None)
    if projection:
        for key in ('raw_evidence_ref', 'static_event_refs', 'projection', 'schema'):
            value.pop(key, None)
        if projection['original_schema_present']:
            value['schema'] = projection['original_schema']
    return value


def hydrate_entry(entry, attempt, expected_attempt, expected_profile):
    """Validate durable compact files, then adapt only in memory for old checks."""
    attempt = Path(attempt)
    expected = dict(attempt=str(expected_attempt), profile=expected_profile)
    compact_runtime, compact_sealed = entry['runtime'], entry['sealed_probe']
    _require(compact_runtime.get('schema') == compact_sealed.get('schema') == SUMMARY_SCHEMA,
        'Entry does not contain versioned compact runtime and seal')
    path = attempt / 'probe_trace.jsonl'
    streamed = _stream_rows(path, (compact_runtime['raw_evidence_ref']['last_sequence'],
        compact_sealed['raw_evidence_ref']['last_sequence']))
    rows = streamed['rows']
    final = verify_prefix(path, compact_runtime['raw_evidence_ref'], expected, _streamed=streamed)
    sealed = verify_prefix(path, compact_sealed['raw_evidence_ref'], expected, _streamed=streamed)
    # Remaining rows are shutdown events, independently sequence-checked. The
    # reference never misrepresents those appended bytes as part of the seal.
    _require(rows and rows[0].get('journal_identity') == final['identity'], 'Full journal identity differs')
    seals = [row for row in rows if row.get('event') == 'probe_sealed']
    _require(len(seals) == 1 and seals[0]['probe'] == compact_sealed, 'Duplicate or differing raw seal')
    _require(seals[0]['journal_sequence'] == sealed['last_sequence'] + 1, 'Seal does not bind its immediate predecessor')
    disk = json.loads((attempt / 'probe_result.json').read_text(encoding='utf-8'))
    _require(disk.get('probe', disk) == compact_sealed, 'Disk seal differs from entry/raw')
    hydrated_seal = hydrate_runtime_summary(compact_sealed, rows)
    hydrated_runtime = hydrate_runtime_summary(compact_runtime, rows)
    adapted_rows = [dict(row, probe=copy.deepcopy(hydrated_seal))
        if row.get('event') == 'probe_sealed' else row for row in rows]
    adapted = copy.deepcopy(entry)
    adapted.update(runtime=hydrated_runtime, sealed_probe=hydrated_seal)
    verification = {key: value for key, value in final.items() if key != 'rows'}
    verification['sealed_prefix'] = {key: value for key, value in sealed.items() if key != 'rows'}
    return dict(entry=adapted, raw_rows=adapted_rows, sealed_probe=hydrated_seal,
        prefix_verification=verification)
