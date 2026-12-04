"""D12-scoped experiment records from the same executed Physics and authority events."""
from collections.abc import Mapping
import hashlib
import json
import os
from pathlib import Path
import threading
import time
import zlib

import numpy as np


def selected(frozen, contract):
    from_config=getattr(contract,'recording_mode','full')
    return mode(frozen.get('recording_mode',from_config))


def mode(value):
    if value not in ('full', 'lightweight'):
        raise ValueError(f'Unknown recording mode {value!r}')
    return value


def business_summary(business):
    """Keep the current OPEN and settled boundary in a Lightweight runtime snapshot.

    Earlier projected events are stored in experiment/ by the D12 journal.
    These events have the field selection defined by project(), unlike Full records.
    """
    decisions, blocks = business['decisions'], business['blocks']
    result = {key: value for key, value in business.items() if key not in ('decisions', 'blocks')}
    result['business_history'] = dict(schema='cr12_lightweight_business_history_v1',
        journal_directory='experiment', prefix_field='experiment_prefix',
        decision_event='m2_block_begin', block_event='m2_block_complete',
        decision_count=len(decisions), block_count=len(blocks),
        last_decision=decisions[-1] if decisions else None, last_block=blocks[-1] if blocks else None)
    return result


def _json(value):
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if hasattr(value, 'detach'):
        return value.detach().cpu().tolist()
    raise TypeError(f'Unsupported experiment field {type(value)}')


def encode(value):
    return json.dumps(value, default=_json, separators=(',', ':'), allow_nan=False).encode()


def trajectory(samples):
    # Original transforms, world metres, row major first 3x4; no new SDK calls.
    robots = []
    for robot, sample in enumerate(samples):
        def pose(transform):
            return np.asarray(transform).reshape(4, 4)[:3].reshape(-1).tolist()
        robots.append([robot, pose(sample['body_poses']['agv']), pose(sample['carrier']['pose']),
                       sample['q'], sample['dq'], sample['carrier']['link_velocity_w']])
    return robots


EVENTS = frozenset((
    'spatial_clearance_unavailable', 'spatial_first_route_wait', 'spatial_continuation_route_wait',
    'team_route_check', 'route_preview_deferred', 'route_egress_candidate', 'route_egress_validation',
    'm2_business_origin', 'm2_block_begin', 'm2_block_complete', 'm2_claim_committed',
    'm2_binding', 'm2_receipt', 'm2_camera_retired', 'm2_adapter_retired', 'm2_scan_delivery',
    'm2_terminal_ack', 'm2_horizon_terminal_ack', 'm2_administrative_horizon',
    'm2_route_complete', 'm2_arm_started', 'm3n4_departure_start', 'm2_camera_on',
    'vnext_retraction_start', 'vnext_robot_ready', 'representative_open', 'representative_open_evidence_error',
    'm2_camera_off', 'm2_cancel_tail', 'm2_completion_tail', 'm2_interval_phase',
    'm2_camera_data','m2_camera_off_requested','m2_camera_bound','bounded_initial_state',
    'm2_logical_rebuild', 'm2_evidence_checkpoint', 'm2_bounded_learning_slot',
))


def project(row):
    event = row['event']
    if event == 'm2_source_boundary':
        return dict(event='trajectory', clock=row['clock'], robots=trajectory(row['samples']))
    if event=='m2_native_context':
        robots = []
        for item in row['robots']:
            retained = {k:item[k] for k in ('expected','carrier_path','selected_pd','restored_collision_refiner') if k in item}
            snapshot = item.get('geometry', {}).get('collision_refinement')
            if snapshot is not None:
                retained['collision_refinement'] = dict(identity=snapshot['identity'], config=snapshot['config'],
                                                        shape_ids=[s['identity'] for s in snapshot['snapshots']])
            robots.append(retained)
        return dict(event=event,scenario=row['scenario'],robots=robots)
    if event == 'm2_camera_off_observation':
        if not row.get('evidence',{}).get('confirmed'):
            return None
        return dict(event=event,robot_id=row['robot_id'],evidence=row['evidence'])
    if event == 'm2_interval_phase':
        return dict(event=event, clock=[row['source_step'], row['source_time']],
                    phases={str(r):v['phase'] for r,v in row['robots'].items()},
                    slots={str(r):v['slot_phase'] for r,v in row['robots'].items() if 'slot_phase' in v})
    if event == 'm2_block_begin':
        selected={k:v for k,v in row.items() if k not in
                  ('actor_observation','proofs','scenario','frozen_inference','policy_state','problem')}
        problem=row['problem']
        selected['problem']={k:problem[k] for k in ('cost_matrix','cost_units','cost_source','feasible_mask',
                            'num_agents','num_viewpoints','source_clock') if k in problem}
        return selected
    if event == 'm2_block_complete':
        return {k:v for k,v in row.items() if k not in ('intervals','boundaries','camera_boundary_facts')}
    if event == 'arm_positioning_feedback':
        facts=row.get('evidence',{})
        if not facts.get('arm_deadline_failure'):
            return None
        return dict(event='execution_failure',robot_id=row['robot_id'],evidence=facts['arm_deadline_failure'])
    if event == 'm2_route_begin':
        result = {k:row[k] for k in ('event','robot_id','task_id','clock','source_ref','metrics') if k in row}
        plan = row.get('plan', {})
        metrics = plan.get('metrics', {})
        if 'carrier_input' in metrics:
            result['motion'] = {k: metrics[k] for k in ('target_sha256','carrier_input','float32_metrics','submissions')}
            result['motion']['profile'] = plan['scenario']['carrier_profile']
            # Small route inputs let review regenerate reference poses without storing every target.
            result['motion']['source'] = {k: plan[k] for k in
                ('B0_xyzw', 'A0_pose', 'M0', 'station') if k in plan}
            path = plan.get('point_to_point', {})
            result['motion']['path'] = {k: path[k] for k in
                ('waypoints', 'peer_disks', 'segment_intervals', 'length_m', 'selection') if k in path}
            result.update({k:row[k] for k in ('first_route','transport_admission','candidate_source','isolated_start_peer') if k in row})
        return result
    if event == 'm2_evidence_checkpoint':
        return dict(event=event, block_index=row['block_index'])
    if event == 'probe_sealed':
        probe=row['probe']
        return dict(event=event,status=probe.get('status'),first_failure=probe.get('first_failure'),
                    stop=probe.get('stop_intent'))
    if event in EVENTS or any(word in event for word in ('failure','exception','deadline','cancel')):
        return dict(row)
    return None


def publish(temp, path):
    # Both names are in the same fresh episode directory.
    if os.name == 'nt':
        import ctypes
        if not ctypes.windll.kernel32.MoveFileExW(str(temp), str(path), 8):  # MOVEFILE_WRITE_THROUGH
            raise ctypes.WinError()
    else:
        temp.rename(path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class LightweightJournal:
    def __init__(self, folder, *, identity):
        self.folder = Path(folder)
        self.folder.mkdir(exist_ok=False)
        self.identity = identity
        self.lock = threading.Lock()
        self.records = []
        self.sequence = self.durable = self.block = self.chunk = self.byte_end = 0
        self.previous = None
        self.failure = None
        self.sealed = False
        self.started = time.perf_counter()
        self.latest_control = {}
        self.direct_carrier = False
        self.clock = None

    def _prefix(self):
        return dict(schema='cr12_lightweight_d12_v1', last_sequence=self.durable,
                    committed_block=self.block, byte_end=self.byte_end, write_count=self.chunk,
                    chunk_sha256=self.previous, failure=self.failure, sealed=self.sealed)

    def snapshot_prefix(self):
        with self.lock:
            return self._prefix()

    def _publish(self, kind, block):
        if kind == 'd12' and block != self.block + 1:
            raise ValueError('Nonconsecutive recording boundary')
        number = self.chunk + 1
        header = dict(chunk=number, previous=self.previous, through=self.sequence, block=block,
                      kind=kind, wall_s=time.perf_counter()-self.started)
        if number == 1:
            header['identity'] = self.identity
        if kind == 'seal':
            header['last_control'] = self.latest_control
        raw = b'\n'.join([encode(header), *self.records])
        data = zlib.compress(raw, 1)
        digest = hashlib.sha256(data).hexdigest()
        target = self.folder / f'{number:08d}-{digest}.z'
        temp = self.folder / f'{number:08d}.partial'
        with temp.open('xb') as stream:
            if stream.write(data) != len(data):
                raise OSError('Short experiment batch write')
            stream.flush()
            os.fsync(stream.fileno())
        publish(temp, target)
        self.records.clear()
        self.chunk, self.previous, self.durable, self.block = number, digest, self.sequence, block
        self.byte_end += len(data)
        self.sealed = kind == 'seal'

    def write(self, row, *, return_prefix=False):
        with self.lock:
            self.sequence += 1
            if not self.failure and not self.sealed:
                try:
                    event = row['event']
                    if event == 'm2_source_boundary':
                        self.clock=list(row['clock'])
                    if event in ('native_position_commit','native_position_feedback','r4_servo_commit','r4_servo_feedback'):
                        self.latest_control[f"{row.get('robot_id')}/{event}"] = {
                            k:row[k] for k in ('step','prior_step','command_id','q_ref','dq_ref','clock',
                                                'source_ref','target_calls','robot_id') if k in row}
                    if event == 'm2_native_context':
                        self.direct_carrier = bool(row['scenario'].get('carrier_profile'))
                    payload = project(row)
                    if self.direct_carrier and event == 'm2_source_boundary':
                        # Paired with the stored poses and Carrier twist at the same clock.
                        payload['root_poses'] = [np.asarray(s['root_pose'])[:3].reshape(-1).tolist()
                                                 for s in row['samples']]
                        payload['root_agv_twists'] = [[s['root_link_velocity_w'], s['body_link_velocity_w'][0]]
                                                      for s in row['samples']]
                    if self.direct_carrier and event == 'task_station_planar_admission':
                        payload = dict(event=event, robot_id=row['robot_id'], clock=row['clock'],
                                       budgets=row['evidence']['budgets'])
                    if self.direct_carrier and event == 'task_station_planar_acceleration_interval':
                        exceeded = row['observation']['events']
                        if exceeded:
                            payload = dict(event=event, robot_id=row['robot_id'],
                                           deviations=[{k: item[k] for k in ('clock','metric','value','limit')}
                                                       for item in exceeded])
                    if payload is not None:
                        if 'failure' in payload['event'] or 'exception' in payload['event']:
                            payload=dict(payload, last_control=self.latest_control)
                        self.records.append(encode(dict(payload, sequence=self.sequence, source_clock=self.clock)))
                    if event == 'm2_evidence_checkpoint':
                        self._publish('d12', row['block_index'])
                    elif event == 'probe_sealed':
                        self._publish('seal', self.block)
                except Exception as exc:
                    self.failure = dict(sequence=self.sequence, event=row.get('event'), error=repr(exc), last_durable=self.durable)
                    self.records.clear()
            # This sequence names an observed runtime event only.
            return dict(schema='cr12_memory_event_v1', last_sequence=self.sequence) if return_prefix else self.sequence

    def write_probe_seal(self, row):
        self.write(row)
        probe=dict(row['probe'], recording_mode='lightweight', experiment_prefix=self.snapshot_prefix(),
                   probe_evidence_complete=False)
        probe.pop('raw_evidence_ref', None)
        return dict(schema='cr12_lightweight_seal_v1',sealed_probe=probe)

    def close(self):
        # An unsealed episode is an interrupted experiment, even with durable D12s.
        pass


def read_batches(folder):
    """Read only consecutive, published, hash-checked records. Missing seal means incomplete."""
    folder=Path(folder)
    previous = None
    block = through = 0
    sealed = False
    for index, path in enumerate(sorted(folder.glob('*.z')), 1):
        data=path.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        if sealed or path.name != f'{index:08d}-{digest}.z':
            raise ValueError('Missing, damaged or unexpected experiment batch')
        header,*records=map(json.loads,zlib.decompress(data).splitlines())
        kind=header['kind']
        if (header['previous'] != previous or header['chunk'] != index or header['through'] <= through
                or kind not in ('d12','seal') or header['block'] != block + int(kind=='d12')):
            raise ValueError('Experiment batch lineage differs')
        cursor=through
        for row in records:
            if not cursor < row['sequence'] <= header['through']:
                raise ValueError('Experiment sequence out of order')
            cursor=row['sequence']
        previous,block,through,sealed=digest,header['block'],header['through'],kind=='seal'
        yield header,records


def experiment_status(folder):
    """Classify the verified prefix without promoting a sealed failure to a success."""
    result=dict(last_complete_d12=0,sealed=False,outcome='interrupted',recording_error=None,
                observed_end_step=None)
    terminal=None
    try:
        for header,records in read_batches(folder):
            if header['kind']=='d12':
                ends=[r for r in records if r['event']=='m2_block_complete']
                if (len(ends)!=1 or ends[0]['block_index']!=header['block']
                        or ends[0]['end_step']-ends[0]['start_step']!=12):
                    raise ValueError('Missing matching settled D12')
                end=ends[0]
                result.update(last_complete_d12=header['block'],observed_end_step=end['end_step'])
                outcome=end['outcome']
                if any(outcome['terminated']):terminal='terminated'
                elif any(outcome['truncated']):terminal='truncated'
            else:
                seals=[r for r in records if r['event']=='probe_sealed']
                if len(seals)!=1:raise ValueError('Missing final closeout')
                result.update(sealed=True,outcome='execution_failure' if seals[0].get('first_failure')
                              else terminal or 'collection_stopped')
        if any(Path(folder).glob('*.partial')):
            result['recording_error']='unpublished partial batch'
    except (OSError,ValueError,KeyError,zlib.error) as exc:
        result['recording_error']=str(exc)
    return result
