"""Incremental independent fixed-M2 business/Camera semantic validator.

No authority/claim tokens are minted here. Replay state is only an expected-value
calculation, compared with every recorded decision, C and per-binding delivery.
Physics/control validity belongs to the companion all-event numeric sink.
"""
from __future__ import annotations

from fractions import Fraction
import importlib.util
import math
from pathlib import Path
import sys
import numpy as np
import torch

import _cr12_multi_robot_fixture as fixed
import _cr12_pose_control as pc
from _cr12_shared_evaluation_provider import EXTERNAL_INITIAL, ProposalProvider
from _cr12_compact_evidence import EvidenceIntegrityError

def _original_nearest_solver():
    """Execute the real two solver leaves without environment registration.

    The private package spec points at nearest_solver.py itself. Its unchanged
    relative base_solver import resolves in the same actual solver directory.
    No isaaclab_tasks namespace, substitute class, or rewritten source is used.
    """
    path=Path(__file__).resolve().parents[2]/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/solvers/nearest_solver.py'
    name='_cr12_offline_original_nearest'
    module=sys.modules.get(name)
    if module is None:
        spec=importlib.util.spec_from_file_location(name,path,submodule_search_locations=[str(path.parent)])
        if spec is None or spec.loader is None:raise ImportError('Original nearest leaf loader unavailable')
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module
        try:spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name,None);raise
    if Path(module.__file__).resolve()!=path:raise ImportError('Offline nearest leaf identity differs')
    return module.NearestAssignmentSolver


NearestAssignmentSolver=_original_nearest_solver()


def require(value, message):
    if not value: raise EvidenceIntegrityError('M2 business/Camera: '+message)


def rational(row, prefix='source_time'):
    return Fraction(int(row[prefix+'_numerator']), int(row[prefix+'_denominator']))


def ids_match(expected, actual):
    return all(actual.get(k) == expected.get(k) for k in
        ('robot_id', 'task_id', 'claim_token', 'goal_id', 'capture_id', 'attempt_id', 'episode_generation'))


def scalar(value):
    array = np.asarray(value)
    require(array.size == 1, 'E1 authority scalar shape differs')
    return int(array.reshape(-1)[0])


class BusinessCameraSink:
    def __init__(self, *, require_complete=True, require_source=True, scenario=None, method='nearest', solver_seed=None, initial_task_ids=None, followup_task_ids=None):
        self.require_complete, self.require_source = require_complete, require_source
        self.scenario = scenario
        self.M=2 if scenario is None else scenario.robot_count
        self.N=4 if scenario is None else scenario.task_count
        self.robots=range(self.M)
        self.probe=method=='bounded_probe'
        require(not self.probe or getattr(scenario,'probe_only',False), 'Bounded probe requires explicit scenario scope')
        self.collector_commits=[];self.pending_collector=None;self.horizon_acks=0;self.initialized_cameras={};self.probe_proposals=[]
        self.frame_pose_guard=None
        self.drawable_sources={}
        self.latest_mounted={}
        self.camera_installation=None
        self.probe_goal=None;self.probe_goal_sealed=False
        if getattr(scenario,'camera_mount_selection',None) is not None:
            from _cr12_camera_mount import resolve_scenario_mount
            from _cr12_transport_envelope import DEFAULT_URDF
            self.camera_installation=resolve_scenario_mount(DEFAULT_URDF,scenario)
        self.method = method
        self.initial_task_ids=initial_task_ids
        self.followup_task_ids=followup_task_ids
        self.provider = None if method in ('happo','frozen_W1','bounded_probe') else ProposalProvider('nearest' if method==EXTERNAL_INITIAL else method, solver_seed)
        self.frozen_actors = None
        self.feasible = fixed.FEASIBLE if scenario is None else [[t in scenario.legal_tasks(r) for t in range(self.N)] for r in self.robots]
        self.completed_by_robot = [set() for _ in self.robots]
        self.request_counts=[0]*self.M
        self.camera_counts=dict(graphics_queries=[0]*self.M,off_outer_readbacks=[0]*self.M,opportunity_consumptions=[0]*self.M)
        self.sources = {}
        self.active, self.new, self.cameras, self.proofs = {}, {}, {}, {}
        self.failed_pairs=set()
        self.deadlines={}
        self.cancel_holds={}
        self.cancelled_captures=set()
        self.completed, self.claim_ids, self.capture_ids = set(), set(), set()
        self.receipts, self.camera_retired, self.retired = {}, set(), set()
        self.block = None
        self.block_count = self.intervals = self.acks = self.rebuilds = 0
        self.last_step = self.last_time = self.origin = self.last_receipt_id = None
        self.domain_id = None
        self.last_window = self.last_ak = None
        self.guarded = None
        self.small_blocks = []
        self.errors, self.verified = [], False
        self.failed_runtime = False

    def observe_source(self, robot, sample, ref=None):
        require(type(robot) is int and robot in self.robots, 'source robot')
        expected = fixed.paths(robot,scenario=self.scenario)
        require(sample['identity']['root_paths'] == [expected['articulation']], 'source articulation identity')
        require(sample['carrier']['identity']['prim_paths'] == [expected['carrier']], 'source carrier identity')
        scanner = pc.scanner_from_ee(pc._transform(sample['body_poses']['link_6']))
        base = pc._transform(sample['body_poses']['agv'])
        self.sources[robot] = dict(clock=list(sample['clock']), scanner=scanner[:3, 3].copy(),
            base=base[:3, 3].copy(), ref=ref,link6_world=np.array(sample['body_poses']['link_6'],copy=True))

    def _selected_camera_graphics(self,row):
        """Replay existing install/pose tolerances for the explicit new installation."""
        if self.camera_installation is None:return
        from _cr12_camera_mount import usd_camera_transform
        r=row['robot_id'];ev=row['evidence'];q=ev['query'];pose=q['pose'];source=self.sources[r]
        expected=source['link6_world']@self.camera_installation.t_ec
        ep,er=pc.pose_error(np.asarray(pose['actual_world_style_matrix']),expected)
        require(ev['source_clock']==source['clock']==pose['physics_clock'],'Selected Camera source clock differs')
        require(pose['camera_prim_path']==f'/World/CR12_{r}/link_6/SingleViewCamera',
                'Selected Camera robot identity differs')
        require(np.allclose(pose['expected_native_link_composition'],expected,rtol=0,atol=1e-12)
            and math.isclose(pose['position_error_m'],ep,abs_tol=1e-12)
            and math.isclose(pose['orientation_error_rad'],er,abs_tol=1e-12)
            and pose['pass'] is (ep<=1e-4 and er<=1e-4),'Selected Camera pose evidence differs')
        require(np.allclose(q['local_mount']['actual_local_usd_matrix'],
            usd_camera_transform(self.camera_installation.t_ec),rtol=0,atol=1e-6),
            'Selected Camera local installation differs')

    def consume(self, row, ref):
        event = row['event']
        try:
            if 'robot_id' in row:
                require(type(row['robot_id']) is int and row['robot_id'] in self.robots, 'actual robot identity')
            if event == 'm2_source': self.observe_source(int(row['robot_id']), row['sample'], ref)
            elif event == 'm2_camera_prepared' and self.camera_installation is not None:
                self.frame_pose_guard=row.get('frame_pose_guard')
                config=row['configuration']
                require(config['name']==self.camera_installation.name
                    and np.array_equal(config['T_SC'],self.camera_installation.t_sc)
                    and np.allclose(config['T_EC'],self.camera_installation.t_ec,rtol=0,atol=1e-15),
                    'Selected Camera configuration differs from recorded scenario')
            elif event == 'm2_source_boundary':
                for robot in self.robots: self.observe_source(robot, row['samples'][robot], ref)
            elif event == 'm2_camera_initialized_one' and (self.probe or getattr(self.scenario,'layout_b_workpiece',False)):
                robot=row['robot_id'];evidence=row['evidence']
                require(robot not in self.initialized_cameras, 'Camera initialization repeated')
                require(evidence.get('phase')=='ready_off' and evidence.get('camera_initialized') is True
                    and evidence.get('updates_enabled') is False, 'Camera initialization is not ready_off')
                require(evidence.get('render_product_path') and all(evidence['render_product_path']!=v['render_product_path']
                    for v in self.initialized_cameras.values()), 'Camera product initialization aliases another robot')
                self.initialized_cameras[robot]=evidence
            elif event == 'm2_camera_preclaim':
                robot = row['robot_id']; proof = row['proof']
                require(robot not in self.active, 'new preclaim while active')
                self.proofs[robot] = proof
            elif event == 'm2_camera_bound':
                robot, binding = row['robot_id'], row['binding']
                require(robot == binding['robot_id'] and robot not in self.active, 'bound robot/active identity')
                proof = self.proofs[robot]
                require(row['record']['preclaim']['proof_object_id'] == proof['proof_object_id'], 'proof replaced across claim/bind')
                require(proof['candidate_task']['task_id'] == binding['task_id'], 'preclaim task differs')
                if self.scenario is not None:
                    require(binding.get('request_ordinal')==self.request_counts[robot]
                        and self.request_counts[robot]<self.scenario.request_limit(robot),'Request ordinal/quota differs')
                    self._scenario_ids(binding)
                self.request_counts[robot]+=1
                require(sum(self.request_counts)<=(4 if self.scenario is None else sum(self.scenario.request_limit(r) for r in self.robots)), 'Actual task request budget exceeded')
                self.cameras[robot] = dict(ids=binding, on=None, data=None, off=None, scan_contract=row.get('scan_contract'),
                    opportunities=0, quiet=0, last_outer=None, last_frame=None, last_unique=None, confirmed=False)
            elif event == 'm2_binding':
                robot, binding = row['robot_id'], row['binding']
                require(robot not in self.new and robot not in self.active, 'duplicate or active binding birth')
                require(ids_match(binding, self.cameras[robot]['ids']), 'Camera/adapter binding differs')
                require(row['proof']['proof_object_id'] == self.proofs[robot]['proof_object_id'], 'binding proof continuity')
                require(binding['claim_token'] not in self.claim_ids or
                    any(b['claim_token'] == binding['claim_token'] for b in self.new.values()), 'claim token reused across OPEN')
                require(binding['capture_id'] not in self.capture_ids, 'capture identity reused')
                self.claim_ids.add(binding['claim_token']); self.capture_ids.add(binding['capture_id'])
                self.new[robot] = binding
            elif event == 'm2_block_begin': self._begin(row)
            elif event == 'm2_business_origin':
                require(self.origin is None and self.block is not None, 'origin repeated or outside Ak')
                require(row['Ak_identity'] == self.block['Ak_identity'], 'origin Ak differs')
                self.origin = self.last_step = int(row['physics_step'])
                self.last_time = float(row['physics_time'])
                self.block['start'] = self.origin
            elif event == 'm2_interval': self._interval(row)
            elif event=='mounted_native_sample' and self.frame_pose_guard:
                robot=row['robot_id']
                sample=row['sample']
                shared=self.sources[robot]
                require(shared['clock']==sample['clock'] and np.array_equal(shared['link6_world'],sample['body_poses']['link_6']),
                    'Drawable review source differs from common mounted sample')
                sequence=ref['journal_sequence']
                value=(sample['clock'],shared['link6_world'],sample['dq'])
                self.latest_mounted[robot]=(sequence,value)
                if robot in self.drawable_sources:
                    self.drawable_sources[robot][sequence]=value
            elif event == 'm2_camera_graphics':
                self._camera_count('graphics_queries',row['robot_id'])
                self._selected_camera_graphics(row)
            elif event=='arm_positioning_feedback' and getattr(self.scenario,'execution_recovery',None):
                evidence=row['evidence']
                robot=row['robot_id']
                if evidence.get('arm_deadline_failure'):
                    proof=evidence['arm_deadline_failure']
                    require(proof['capture_id']==self.active[robot]['capture_id'] and proof['step']==evidence['clock'][0],
                            'Deadline belongs to another request or boundary')
                    self.deadlines[proof['capture_id']]=proof
                if evidence.get('cancel_hold'):
                    self.cancel_holds[self.active[robot]['capture_id']]=evidence['cancel_hold']
            elif event == 'm2_camera_cancel_before_on':
                robot=row['robot_id'];camera=self.cameras[robot];off=row['evidence']
                require(ids_match(camera['ids'],row['ids']) and camera['on'] is camera['data'] is camera['off'] is None
                        and off['boundary']['ids']=={k:row['ids'][k] for k in ('goal_id','capture_id','attempt_id')}
                        and off['boundary']['generation']==self.request_counts[robot]-1 and off['updates_enabled'] is False
                        and off['confirmed'] is False and off.get('off_policy') in (None,'never_on_no_data_v1'),'Invalid pre-ON cancellation')
                camera.update(off=off,cancelled=True,last_unique=row['unique_product_events'])
            elif event == 'm2_camera_on':
                robot = row['robot_id']; camera = self.cameras[robot]
                require(camera['on'] is None and camera['off'] is None and ids_match(camera['ids'], row['ids']), 'ON repeated/foreign request')
                require(row['evidence'].get('actual') is True, 'ON lacks actual true readback')
                camera['on'] = row['on_boundary']
                if self.frame_pose_guard:
                    camera['on_product']=row['evidence']['render_product_path']
                    self.drawable_sources[robot]=dict([self.latest_mounted[robot]])
            elif event == 'm2_camera_data': self._data(row)
            elif event == 'm2_camera_off_requested':
                camera = self.cameras[row['robot_id']]
                require(camera['data'] is not None and camera['off'] is None, 'OFF without data or repeated')
                require(row['evidence']['updates_enabled'] is False, 'OFF readback')
                camera['off'] = row['evidence']; camera['last_unique'] = row['unique_product_events']
            elif event == 'm2_camera_off_observation': self._off(row)
            elif event == 'm2_completion_guard_consumed':
                require(self.guarded is None, 'guard consumption repeated in one block')
                require(row['robots'] == sorted(set(row['robots'])), 'joint guard order/duplicates')
                for robot in row['robots']:
                    item = row['evidence'][str(robot)]
                    require(item['evidence_revision'] == row['expected_revisions'][str(robot)]
                        and item['active_callbacks'] == item['active_operations'] == 0
                        and item['guard_active'] is True, 'guard revision/activity changed')
                    require(all(item['request'][k] == self.active[robot][k] for k in ('goal_id','attempt_id','capture_id')),
                        'guard request identity')
                    if self.cameras[robot].get('cancelled'):
                        require(item['has_data'] is False and item['generation']==self.request_counts[robot]-1
                                and item['off']['confirmed'] and self.cameras[robot]['confirmed'],'Cancel guard differs')
                        continue
                    require(item['source_frame'] == self.cameras[robot]['data']['source_frame'], 'guard custody frame differs')
                self.guarded = set(row['robots'])
            elif event == 'm2_block_complete': self._complete(row)
            elif event == 'm2_receipt': self._receipt(row)
            elif event == 'm2_camera_retired':
                robot, receipt = row['robot_id'], row['receipt']
                require(receipt == self.receipts[robot] and self.cameras[robot]['confirmed'], 'Camera retirement lacks exact delivery/OFF')
                require(receipt['capture_id'] not in self.camera_retired,'Duplicate camera retirement')
                self.camera_retired.add(receipt['capture_id'])
            elif event == 'm2_adapter_retired':
                robot, receipt = row['robot_id'], row['receipt']
                require(receipt == self.receipts[robot] and receipt['capture_id'] in self.camera_retired,
                    'adapter retirement not after exact Camera retirement')
                require(receipt['capture_id'] not in self.retired, 'duplicate adapter retirement')
                self.retired.add(receipt['capture_id']); self.active.pop(robot)
            elif event == 'm2_probe_goal_complete': self._probe_goal(row)
            elif event == 'probe_sealed' and self.probe_goal is not None:
                self.probe_goal_sealed=True
            elif event == 'm2_logical_rebuild':
                require(len(self.completed) == self.N and not self.active and row['physics_added'] == 0, 'premature or physical rebuild')
                self.rebuilds += 1
            elif event == 'm2_terminal_ack':
                require(row['count'] == 1 and row['physics_added'] == 0 and self.rebuilds == 1, 'terminal ACK contract')
                self.acks += 1
            elif event == 'layout_b_probe_collector_commit': self._collector(row)
            elif event == 'm2_horizon_terminal_ack' and self.probe:
                require(self.pending_collector is None and self.collector_commits and self.collector_commits[-1]['terminal_count']==1
                    and row['count']==1 and row['physics_added']==0 and self.horizon_acks==0, 'Horizon ACK without exact terminal commit')
                self.horizon_acks+=1
            elif event in ('m2_failure','failure','first_failure','probe_failure'): self.failed_runtime = True
        except BaseException as error:
            self.errors.append(dict(event=event, ref=ref, type=type(error).__name__, message=str(error)))
            raise

    def _begin(self, row):
        require(self.probe_goal is None,'New admission after finite Probe goal')
        require(self.block is None, 'new Ak before previous block finished')
        if self.probe:
            require(not self.collector_commits or self.collector_commits[-1]['terminal_count']==0,
                'New probe admission after terminal')
        if self.domain_id is None: self.domain_id = row['domain_identity']
        require(row['domain_identity'] == self.domain_id, 'multiple business domains')
        # Released Python objects can reuse an id even in the adjacent block.
        # The block ordinal plus matching begin/end Ak and source/D12 sequence
        # establish the recorded lifetime; id inequality across lifetimes does not.
        require(type(row['window_identity']) is int and row['window_identity']>0
            and type(row['Ak_identity']) is int and row['Ak_identity']>0,'Invalid current window/Ak identity')
        self.last_window, self.last_ak = row['window_identity'], row['Ak_identity']
        require(row['block_index'] == self.block_count+1, 'block ordinal discontinuity')
        if self.last_time is not None:
            require(abs(row['source_time']-self.last_time) <= 1e-6, 'OPEN time differs from completed boundary')
        p = row['problem']; scanner = np.asarray(p['scanner_pos'], dtype=float)[0]
        goals = np.asarray([fixed.world_goal(t, scenario=self.scenario)[:3, 3] for t in range(self.N)])
        require(np.allclose(np.asarray(p['viewpoint_pos'])[0], goals, atol=3e-7, rtol=0), 'frozen task goals changed')
        feasible = np.asarray(p['feasible_mask'], dtype=bool)
        require(np.array_equal(feasible, np.asarray([self.feasible])), 'declared scenario pair mask changed')
        if self.scenario is not None:
            require(row.get('scenario') == self.scenario.identity(), 'decision scenario identity differs')
        if self.require_source:
            require(set(self.sources) == set(self.robots), 'missing independent source projection')
            for robot in self.robots:
                source = self.sources[robot]
                require(source['clock'][0] == row['source_step'], 'OPEN source clock stale')
                require(np.allclose(scanner[robot], source['scanner'], atol=3e-7, rtol=0), 'cost Scanner differs from source')
        cost = np.asarray(p['cost_matrix'], dtype=np.float32)
        # Source is copied to the physical schema as float32. Its small rounding
        # error is bounded here; exact original nearest is recomputed below.
        require(np.allclose(cost[0], np.linalg.norm(scanner[:, None]-goals[None], axis=-1), atol=8e-7, rtol=0), 'Euclidean Scanner cost changed')
        legal = np.zeros((1, self.M, self.N+1), dtype=bool); decision = np.zeros((1, self.M, 1), dtype=bool)
        available = np.zeros((1, self.M, self.N), dtype=bool)
        for robot in self.robots:
            if robot in self.active: legal[0, robot, self.active[robot]['task_id']] = True
            else:
                occupied={b['task_id'] for b in self.active.values()}
                available[0, robot] = [self.feasible[robot][t] and (robot,t) not in self.failed_pairs and t not in self.completed and t not in occupied for t in range(self.N)]
                legal[0, robot, :self.N] = available[0, robot]; legal[0, robot, self.N] = True
                decision[0, robot, 0] = bool(available[0, robot].any())
        if getattr(self.scenario,'execution_recovery',None):
            opened=row['open_lifecycle']
            owners=[next((r for r,b in self.active.items() if b['task_id']==t),-1) for t in range(self.N)]
            require(opened['ownership']==[owners] and opened['task_state']==[[4 if t in self.completed else
                    1 if owners[t]>=0 else 0 for t in range(self.N)]],'OPEN C/Owner differs')
            require(opened['cumulative_failed_pairs']==[[[(r,t) in self.failed_pairs for t in range(self.N)]
                    for r in self.robots]],'OPEN failed pairs differ')
            require(all(v==0 if r in self.active else v in (1,2) for r,v in enumerate(opened['robot_state'][0])),
                    'OPEN robot availability differs')
        require(np.array_equal(legal, row['legal_mask']) and np.array_equal(decision, row['decision_valid']), 'I1/I2 legal/forced rows differ')
        if self.method in ('happo','frozen_W1','bounded_probe'):
            raw = np.asarray(row['raw'])
            logprob = None if self.probe else np.asarray(row['behavior_logprob'])
            require(raw.shape == (1, self.M) and np.equal(raw, raw.astype(int)).all()
                and ((raw >= 0) & (raw <= self.N)).all(), 'learned raw action schema')
            if not self.probe:
                require(logprob.shape == (1, self.M, 1) and np.isfinite(logprob[decision]).all(), 'learned behavior logprob')
            if self.probe:
                self._bounded_raw(row,raw,decision)
            elif self.method == 'happo':
                require(row.get('method') == 'happo' and row.get('provider') == 'canonical_event_actor_collection'
                    and row.get('actor_selection') == 'stochastic' and row.get('policy_seed') == 20261114,
                    'learned proposal provenance differs')
            else:
                from _cr12_shared_frozen_policy import VERSION, SOURCE, snapshot_identity
                from _cr12_shared_actor_snapshot import load_snapshot, actor_outputs, state_digest
                require(row.get('method') == row.get('policy_source') == 'frozen_W1'
                    and row.get('provider') == VERSION and row.get('inference_mode') == row.get('actor_selection') == 'deterministic'
                    and row.get('training_updates') == 0,'frozen W1 provenance differs')
                if self.frozen_actors is None:
                    self.frozen_actors, self.frozen_manifest = load_snapshot(SOURCE,'W1',inference_only=True)
                    self.frozen_identity = snapshot_identity()
                info=row['frozen_inference']
                require(info['actor_state_sha256']==self.frozen_manifest['actor_state_sha256']
                    and info['snapshot_file_sha256']==self.frozen_identity['file_sha256']
                    and info['snapshot_manifest_sha256']==self.frozen_identity['manifest_sha256']
                    and info['no_grad'] and info['rng_unchanged'],'frozen W1 identity/forward mode differs')
                obs=torch.tensor(row['actor_observation'],dtype=torch.float32)
                require(info['observation_sha256']==state_digest({'actor_observations':obs}),'frozen observation digest differs')
                probes=[dict(slot=row['block_index']-1,actor_id=r,observation=row['actor_observation'][0][r],available=legal[0,r].tolist())
                    for r in self.robots if decision[0,r,0]]
                for output in actor_outputs(self.frozen_actors,probes):
                    r=output['actor_id']; action=int(raw[0,r]); probabilities=output['probabilities']
                    require(action==output['deterministic_action'] and np.allclose(probabilities,info['probabilities'][r],atol=1e-7,rtol=0)
                        and abs(math.exp(logprob[0,r,0])-probabilities[action])<=1e-7,'frozen W1 masked inference differs')
                require(all(decision[0,r,0] or (info['probabilities'][r] is None and logprob[0,r,0]==0) for r in self.robots),
                    'forced row represented as frozen Actor inference')
            require(all(legal[0, r, int(raw[0, r])] for r in self.robots), 'learned action violates historical mask')
            decoded = [[-1 if int(a) == self.N else int(a) for a in raw[0]]]
            require(decoded == row['decoded'], 'raw/decoded proposal differs')
            effective = [[self.active[r]['task_id'] if r in self.active else -1 for r in self.robots]]
            expected_new = set()
            # Original resolver: finite geometric cost, then robot id, per task.
            for task in range(self.N):
                contenders = [r for r in self.robots if decision[0, r, 0] and decoded[0][r] == task]
                if contenders:
                    winner = min(contenders, key=lambda r: (float(cost[0, r, task]), r))
                    expected_new.add(winner); effective[0][winner] = task
            require(row['effective'] == effective, 'learned resolver winner/effective differs')
        else:
            external=self.method==EXTERNAL_INITIAL
            if external and self.block_count==0:
                nearest=[list(self.initial_task_ids)]
                require(decision.all() and all(available[0,r,t] for r,t in enumerate(nearest[0])),
                        'Specified initial tasks unavailable in independent OPEN')
                source='external_task_ids'
            elif external and self.followup_task_ids is not None:
                nearest=[[t if t is not None and available[0,r,t] else -1 for r,t in enumerate(self.followup_task_ids)]]
                source='external_followup' if decision.any() else 'forced'
            else:
                nearest = (self.provider.solve(dict(num_envs=1,num_agents=self.M,num_viewpoints=self.N,
                    available_mask=torch.tensor(available),cost_matrix=torch.tensor(cost))).tolist() if decision.any() else [[-1]*self.M])
                source='nearest' if decision.any() else 'forced'
            require(nearest == row.get('solver_proposal',row.get('nearest')), 'original solver proposal differs')
            if self.scenario is not None:
                identity=self.provider.identity()
                if external:
                    identity.update(method=EXTERNAL_INITIAL,proposal_source=source,on_policy=False)
                    if source!='nearest':
                        identity.update(provider_version='external_task_ids_v1',solver_measurement=None)
                require(all(row.get(k)==v for k,v in identity.items()), 'method/provider/seed differs')
            decoded = [[self.active[r]['task_id'] if r in self.active else nearest[0][r] for r in self.robots]]
            require(decoded == row['decoded'] and [[self.N if t < 0 else t for t in decoded[0]]] == row['raw'], 'busy/NO_CLAIM routing differs')
            expected_new = {r for r in self.robots if r not in self.active and decoded[0][r] >= 0}
        require(set(self.new) == expected_new, 'claim/binding batch differs from legal proposal')
        for robot in expected_new:
            require(self.new[robot]['task_id'] == decoded[0][robot], 'resolver effective task differs')
            require(row['proofs'][str(robot)]['proof_object_id'] == self.proofs[robot]['proof_object_id'], 'OPEN proof differs')
        if self.method not in ('happo','frozen_W1','bounded_probe'):
            require(row['effective'] == decoded, 'original batch-deduplicated proposal/resolver effective assignment differs')
        resolution = row['resolution']
        if decision.any() or (self.method in ('happo','frozen_W1','bounded_probe') and resolution is not None):
            expected_winners = [[r in expected_new for r in self.robots]]
            require(resolution is not None and resolution['winner_mask'] == expected_winners, 'resolver winner mask differs')
        else: require(resolution is None, 'forced-only row invented resolution')
        self.active.update(self.new); self.new.clear()
        for r in self.robots:
            binding = row['bindings'][r]
            require((binding is None and r not in self.active) or
                (binding is not None and r in self.active and ids_match(self.active[r], binding)), 'Ak binding identity')
        self.block = dict(Ak_identity=row['Ak_identity'], start=row['source_step'], steps=0, complete=None)
        if self.probe:
            info=row['solver_measurement']
            self.probe_proposals.append(dict(block_index=row['block_index'],
                policy_raw_capacity=None if info is None else np.asarray(info['raw_capacity']).tolist(),
                capacity_observation='NOT_RECORDED_FORCED_ONLY' if info is None else 'RECORDED',
                actual_resolver_raw=np.asarray(row['raw']).tolist(),effective_assignment=np.asarray(row['effective']).tolist()))

    def _bounded_raw(self,row,raw,decision):
        """Read the recorded sample; never infer a replacement Actor action."""
        from _cr12_layout_b_profile import LayoutBExecutionContract
        spec=LayoutBExecutionContract(self.scenario).profile_manifest()['probe_only']
        mc,nc=spec['capacity']
        require(row.get('method')=='bounded_probe' and row.get('scope')=='PROBE_ONLY'
            and row.get('policy_seed')==spec['seed'] and row.get('update_count')==0,
            'Bounded probe provenance differs')
        info=row['solver_measurement']
        if info is None:
            # The original emitter omits the measurement on forced-only blocks.
            # Validate retained actual ownership without inventing capacity samples.
            require(not decision.any(), 'Missing sampled capacity proposal')
            require(np.array_equal(raw,[[self.active[r]['task_id'] if r in self.active else self.N for r in self.robots]])
                and np.array_equal(row['raw_action_ids'],raw), 'Forced-only actual action differs')
            return
        cap=np.asarray(info['raw_capacity']);dvm=np.asarray(info['decision_valid_mask'])
        require(info.get('scope')=='PROBE_ONLY' and cap.shape==dvm.shape==(1,mc,1)
            and cap.dtype.kind in 'iu' and dvm.dtype.kind=='b', 'Capacity raw/DVM schema differs')
        require(np.array_equal(dvm[:,:self.M],decision) and not dvm[:,self.M:].any()
            and (cap[~dvm]==-1).all(), 'Padding or forced row fabricated an Actor sample')
        for r in self.robots:
            if decision[0,r,0]:
                action=int(cap[0,r,0])
                require(0<=action<self.N or action==nc, 'Capacity task outside actual task identity')
                require(raw[0,r]==(self.N if action==nc else action), 'Capacity/actual NO_CLAIM mapping differs')
            else:
                forced=self.active[r]['task_id'] if r in self.active else self.N
                require(raw[0,r]==forced, 'Forced actual action differs from retained ownership')
        require(np.array_equal(info['raw_actual'],raw) and np.array_equal(row['raw_action_ids'],raw),
            'Recorded actual resolver raw differs')

    def _collector(self,row):
        require(self.probe and self.pending_collector is not None, 'Collector without unique complete D12')
        expected=self.pending_collector
        require(row['slot']==expected['slot'] and row['transition_key']==expected['transition_key']
            and row['actual_M']==self.M and row['actual_N']==self.N
            and row['capacity_M']==10 and row['capacity_N']==300 and row['update_count']==0
            and row['scope']=='PROBE_ONLY_NOT_FORMAL_TRAINING'
            and row['terminal_count']==expected['terminal_count'], 'Collector transition/actual/capacity identity differs')
        require(math.isfinite(row['reward']) and math.isclose(row['reward'],expected['reward'],abs_tol=1e-10,rel_tol=0),
            'Collector team reward differs from the original DeltaC/time formula')
        self.collector_commits.append(dict(expected));self.pending_collector=None

    def _probe_goal(self,row):
        require(self.probe and getattr(self.scenario,'probe_completion',None) is not None
            and row['version']==self.scenario.probe_completion and self.probe_goal is None,
            'Unselected or duplicate finite Probe completion')
        expected={tuple(v) for v in self.scenario._document['probe_requests']}
        observed={(r,t) for r in self.robots for t in self.completed_by_robot[r]}
        require(observed==expected and not self.active and not self.new
            and len(self.retired)==len(expected) and self.retired==self.camera_retired
            and {v['capture_id'] for v in self.receipts.values()}==self.retired
            and sorted(row['receipts'],key=lambda v:v['robot_id'])==sorted(self.receipts.values(),key=lambda v:v['robot_id']),
            'Finite Probe goal lacks exact Complete/custody/delivery/Camera/adapter retirement chain')
        require(not self.failed_runtime and self.block is None and self.pending_collector is None
            and self.block_count==len(self.collector_commits)==row['collector_committed']==row['block_index']
            and self.collector_commits and self.collector_commits[-1]['terminal_count']==0
            and row['source_step']==self.last_step and abs(row['source_time']-self.last_time)<=1e-6
            and row['episode_task_count']==self.N and row['episode_completed_tasks']==len(self.completed)
            and row['terminated'] is False and row['truncated'] is False
            and row['terminal_ack_count']==self.acks==self.horizon_acks==0 and row['reset_count']==self.rebuilds==0,
            'Finite Probe goal lacks nonterminal complete D12/reward/collector boundary')
        self.probe_goal=dict(row)

    def _interval(self, row):
        require(self.block is not None and self.origin is not None and self.block['steps'] < 12, 'unadmitted/extra business interval')
        step = row['physics_step']; require(step == self.last_step+1, 'business source discontinuity')
        require(math.isfinite(row['physics_time']) and abs(row['physics_time']-self.last_time-1/120) <= 1e-6,
            'business time discontinuity')
        refs = row['source_refs']
        require(set(refs) == {str(r) for r in self.robots}, 'both interval source references required')
        require(all(refs[str(r)]['physics_step'] == step for r in self.robots), 'mixed interval clocks')
        if self.probe:
            require(all(refs[str(r)].get('robot_id')==r for r in self.robots), 'interval source robot identity differs')
        self.last_step, self.last_time = step, row['physics_time']
        self.block['steps'] += 1; self.intervals += 1

    def _data(self, row):
        robot = row['robot_id']; camera = self.cameras[robot]; data = row['metadata']; on = camera['on']
        require(on is not None and camera['data'] is None, 'missing ON or duplicate data')
        require(ids_match(camera['ids'], data), 'data request/claim identity')
        if self.scenario is not None:self._scenario_ids(data)
        require(data['camera_prim_path'] == fixed.paths(robot,scenario=self.scenario)['camera'], 'cross Camera data')
        require(all(data['render_product_path'] != c['data']['render_product_path']
            for r,c in self.cameras.items() if r!=robot and c.get('data')), 'cross product data')
        require(data['source_frame'] == data['rendering_frame'] > on['source_frame_baseline'], 'frame not strictly after ON')
        require(rational(data) > rational(on, 'on_source_time'), 'source time not strictly after ON')
        require(data['resolution'] == [640, 480] and row['rgba_shape'] == [480, 640, 4]
            and data['dtype'] == row['rgba_dtype'] == 'uint8' and data['channels'] == 'RGBA', 'RGBA interface shape/type')
        require(isinstance(row['rgba_sha256'], str) and len(row['rgba_sha256']) == 64, 'missing immutable data digest')
        if camera.get('scan_contract') or 'scan' in data:
            scan = data.get('scan', {})
            require(scan.get('contract') == camera.get('scan_contract') == 'rgbd_pointcloud_v1'
                    and scan.get('depth_shape') == [480, 640] and scan.get('point_count', 0) > 0
                    and scan.get('rgba_sha256') == row['rgba_sha256']
                    and all(len(scan.get(k, '')) == 64 for k in ('depth_sha256','xyz_sha256')),
                    'Current RGB-D scan custody manifest missing or inconsistent')
            if self.frame_pose_guard:
                from _cr12_rgbd_scan import verify_mounted_frame
                check=data['frame_pose_check']
                source=check['source_ref']
                clock,link,dq=self.drawable_sources[robot][source['journal_sequence']]
                require(clock==source['clock'] and np.array_equal(link,check['link6_world']) and np.array_equal(dq,check['dq']),
                    'Frame qualification differs from actual source during ON')
                draw=scan['drawable']
                physical=dict(capture_id=camera['ids']['capture_id'],robot_id=robot,source_clock=clock,source_ref=source,
                    link6_world=link,dq=dq,fixed_world_goal=self.scenario.world_goal(data['task_id']).tolist())
                actual=verify_mounted_frame(dict(product=draw['product'],frame=draw['swh_frame'],view=draw['view'],physical_context=physical),
                    data,(robot,self.camera_installation.t_ec),camera['on_product'],
                    on_time=on['boundary']['simulation_time'],receive_clock=data['received_context']['source_clock'])
                require(actual==check,'Frame and native geometry replay differs')
                del self.drawable_sources[robot]
            camera['accepted_scan']={k:scan[k] for k in ('contract','point_count','depth_sha256','xyz_sha256','rgba_sha256')}
        camera['data'] = {k: data[k] for k in ('render_product_path', 'source_frame', 'source_time_numerator', 'source_time_denominator')}
        camera['data']['rgba_sha256'] = row['rgba_sha256']

    def _off(self, row):
        camera = self.cameras[row['robot_id']]; evidence = row['evidence']
        require(camera['off'] is not None and ids_match(camera['ids'], row['ids']), 'OFF observation request mismatch')
        opportunity = evidence['render_opportunity']; outer = opportunity['outer']
        if not opportunity.get('duplicate_outer',False):self._camera_count('off_outer_readbacks',row['robot_id'])
        if opportunity['consumed']:
            self._camera_count('opportunity_consumptions',row['robot_id'])
            token = opportunity['token']; baseline = camera['off']['global_render_baseline']
            require(camera['last_outer'] is None or outer > camera['last_outer'], 'duplicate consumed outer')
            require(token['source_frame'] > baseline['source_frame'] and rational(token) >= rational(baseline), 'old render opportunity')
            require(camera['last_frame'] is None or token['source_frame'] > camera['last_frame'], 'replayed global frame')
            unique = opportunity['owned_unique_completions']
            camera['quiet'] = camera['quiet']+1 if unique == camera['last_unique'] else 0
            camera['last_unique'] = unique; camera['last_frame'] = token['source_frame']; camera['opportunities'] += 1
        camera['last_outer'] = outer
        require(evidence['opportunity_count'] == camera['opportunities'] and evidence['quiet_opportunities'] == camera['quiet'], 'OFF opportunity/quiet arithmetic')
        require(evidence['updates_enabled'] is False, 'OFF enabled readback')
        confirmed = camera['opportunities'] >= 30 and camera['quiet'] >= 6
        if camera['off'].get('off_policy') == 'accepted_window_v1':
            require(evidence.get('off_policy') == 'accepted_window_v1' and evidence.get('diagnostic_quiet_confirmed') == confirmed,
                    'Business OFF quiet diagnostics differ')
            confirmed = bool(camera['data'] and evidence.get('receiver_stopped') is True
                             and evidence.get('independent_observer_active') is True)
        if camera['off'].get('off_policy')=='never_on_no_data_v1':
            facts=evidence['pre_on']
            require(camera.get('cancelled') and camera['on'] is camera['data'] is None
                and evidence['boundary']==camera['off']['boundary'] and evidence['off_policy']=='never_on_no_data_v1'
                and facts['generation']==evidence['boundary']['generation'] and facts['active_generation']!=facts['generation']
                and evidence['diagnostic_quiet_confirmed']==confirmed,'Never-ON identity or diagnostic counts differ')
            confirmed=(facts['never_opened'] and facts['no_data'] and not facts['drawable_pending'] and not facts['accepting']
                and facts['healthy'] and evidence['receiver_stopped'] and evidence['independent_observer_active'])
        require(evidence['confirmed'] == confirmed, 'OFF qualification differs')
        camera['confirmed'] = confirmed

    def _scenario_ids(self,ids):
        expected=dict(scenario_id=self.scenario.scenario_id,scenario_file_sha256=self.scenario.file_sha256,
            scenario_schema=self.scenario.schema_version,scenario_profile=self.scenario.profile,
            world_goal_sha256=self.scenario.identity()['task_goal_sha256'][ids['task_id']])
        require(all(ids.get(k)==v for k,v in expected.items()),'Device data scenario/goal identity differs')

    def _camera_count(self,kind,robot):
        values=self.camera_counts[kind];values[robot]+=1
        caps=[2400]*self.M if self.scenario is None else [1200*self.scenario.request_limit(r) for r in self.robots]
        require(values[robot]<=caps[robot] and sum(values)<=4800,'Per-robot/coupled Camera '+kind+' cap exceeded')

    def _complete(self, row):
        require(self.block is not None and self.block['steps'] == 12 and row['end_step'] == self.last_step,
            'partial or stale block finalize')
        require(row['Ak_identity'] == self.block['Ak_identity'] and row['start_step'] == self.block['start'], 'block Ak/start mismatch')
        complete = row['complete']; require(len(set(complete)) == len(complete), 'duplicate completion robot')
        cancelled={int(r):v for r,v in row.get('cancelled',{}).items()}
        delivered=set(complete)|set(cancelled)
        require(not set(complete).intersection(cancelled),'Overlapping outcomes')
        require((not delivered and self.guarded is None) or delivered == self.guarded,
            'completion collection lacks exact joint guard')
        self.guarded = None
        newly = set()
        for robot in complete:
            require(robot in self.active and self.cameras[robot]['confirmed'] and self.cameras[robot]['data'] is not None, 'C missing current OFF/data/binding')
            task = self.active[robot]['task_id']; require(task not in self.completed, 'duplicate task C'); newly.add(task)
            self.completed_by_robot[robot].add(task)
            boundary = row['boundaries'][str(robot)]
            require(all(boundary[k] is True for k in ('off_confirmed', 'holding', 'resource_healthy', 'native_valid', 'continuous_hold'))
                and boundary['no_pending_data'] is False, 'C boundary facts invalid')
        outcome = row['outcome']; mask = [[t in newly for t in range(self.N)]]
        require(outcome['completed_tasks'] == mask, 'authority completion vector differs')
        require(outcome['completion_signals'] == [[[r in complete and self.active[r]['task_id'] == t
            for t in range(self.N)] for r in self.robots]],
            'authority robot completion signals differ')
        released=set()
        failures=set()
        for r,proof in cancelled.items():
            b=self.active[r];cap=b['capture_id'];camera=self.cameras[r];boundary=row['boundaries'][str(r)]
            require(self.deadlines.get(cap)==proof and camera.get('cancelled') and camera['confirmed']
                    and camera['data'] is None and boundary['hold_basis']=='cancel_reference'
                    and all(boundary[k] is True for k in ('off_confirmed','no_pending_data','holding','continuous_hold','resource_healthy','native_valid'))
                    and boundary['joint_pending'] is False and self.cancel_holds[cap]['clock'][0]==row['end_step']
                    and self.cancel_holds[cap]['passed'] and self.cancel_holds[cap]['continuous'],'Release lacks exact deadline, hold or OFF')
            released.add(b['task_id'])
            if proof['fixed_feedbacks']==proof['deadline'] and proof['entry_q']!=proof['endpoint_q'] and proof['target_error_ratio']>1:
                failures.add((r,b['task_id']))
        require(outcome['released_tasks']==[[t in released for t in range(self.N)]],'Authority Release differs')
        self.failed_pairs.update(failures)
        for key,values in [('new_failed_pairs',failures),('updated_failed_pairs',self.failed_pairs)]:
            if key in outcome or getattr(self.scenario,'execution_recovery',None):
                require(outcome[key]==[[[(r,t) in values for t in range(self.N)] for r in self.robots]],'Authority failed-pair differs')
        receipt_id = scalar(outcome['authority_receipt_id'])
        require(self.last_receipt_id is None or receipt_id > self.last_receipt_id,
            'authority receipt result consumed more than once')
        self.last_receipt_id = receipt_id
        self.completed.update(newly)
        require(outcome['completion_count'] == [[len(v) for v in self.completed_by_robot]],
            'authority per-robot cumulative C differs')
        expected_state = [[4 if t in self.completed else (1 if t not in released and any(b['task_id'] == t for b in self.active.values()) else 0) for t in range(self.N)]]
        require(outcome['updated_task_state'] == expected_state, 'authority post-task state differs')
        expected_ownership = [[next((r for r, b in self.active.items() if b['task_id'] == t), -1)
            if t not in self.completed and t not in released else -1 for t in range(self.N)]]
        require(outcome['updated_ownership'] == expected_ownership, 'authority post-ownership differs')
        terminal = len(self.completed) == self.N
        horizon = self.scenario is not None and self.intervals == self.scenario.business_interval_limit and not terminal
        require(row['terminal'] == (terminal or horizon) and outcome['terminated'] == [terminal]
            and outcome['truncated'] == [horizon], 'team success/time-limit terminal differs')
        if self.probe:
            require(self.pending_collector is None, 'Previous D12 collector is missing')
            self.pending_collector=dict(slot=self.block_count,transition_key=[0,scalar(outcome['episode_generation']),scalar(outcome['transition_generation'])],
                reward=len(newly)-.004*(row['end_step']-row['start_step'])/120,terminal_count=int(terminal or horizon))
        self.block_count += 1
        self.small_blocks.append(dict(block_index=self.block_count, end_step=self.last_step, tasks=sorted(newly),
            authority_receipt_id=outcome['authority_receipt_id']))
        expected={item['robot_id']:item for item in row['receipts']}
        require(set(expected)==delivered and len(expected)==len(row['receipts']),'Block receipt set differs')
        self._last_completion = dict(robots=delivered, receipts=expected,cancelled=set(cancelled), outcome=outcome)
        self.block = None

    def _receipt(self, row):
        robot, receipt = row['robot_id'], row['receipt']
        require(robot in self._last_completion['robots'] and ids_match(self.active[robot], receipt), 'receipt wrong binding/completion')
        require(receipt==self._last_completion['receipts'].pop(robot,None),'Duplicate or substituted block receipt')
        outcome = self._last_completion['outcome']
        require(receipt['authority_receipt_id'] == scalar(outcome['authority_receipt_id']) and
            receipt['facts_consume_token'] == scalar(outcome['facts_consume_token']), 'receipt not exact authority outcome')
        require(receipt['capture_id'] not in self.retired,'Duplicate delivery')
        if robot in self._last_completion['cancelled']:
            require(receipt['outcome']=='cancelled' and receipt['acquired'] is False and row['metadata'] is None,
                    'No-data release receipt differs')
            self.cancelled_captures.add(receipt['capture_id'])
            self.receipts[robot]=receipt
            return
        require(receipt['outcome'] == 'completed' and receipt['acquired'] is True, 'receipt result differs')
        require(ids_match(receipt, row['metadata']), 'receipt custody identity differs')
        camera=self.cameras[robot]
        if camera.get('scan_contract'):
            scan=row['metadata'].get('scan',{})
            require(camera.get('accepted_scan') and all(scan.get(k)==v for k,v in camera['accepted_scan'].items())
                    and all(row['metadata'].get(k)==camera['data'][k] for k in
                        ('render_product_path','source_frame','source_time_numerator','source_time_denominator')),
                    'Delivered scan source or custody differs from accepted frame')
        self.receipts[robot] = receipt

    def finish(self):
        if self.probe and self.pending_collector is not None:
            self.errors.append(dict(message='Completed D12 lacks bounded collector commit'))
        if self.probe and self.collector_commits and self.collector_commits[-1]['terminal_count']==1 and self.horizon_acks+self.acks!=1:
            self.errors.append(dict(message='Terminal D12 lacks its exact ACK'))
        if self.require_complete and self.probe:
            require(not self.failed_runtime and self.block_count>0 and self.block is None
                and len(self.collector_commits)==self.block_count
                and ((self.probe_goal is not None and self.probe_goal_sealed)
                    if getattr(self.scenario,'probe_completion',None) is not None else self.horizon_acks+self.acks==1)
                and len(self.initialized_cameras)==self.M and len(self.retired)==len(self.completed),
                'bounded D12/collector/terminal chain not established')
        elif self.require_complete:
            require(not self.failed_runtime and len(self.completed) == self.N and len(self.retired) == self.N+len(self.cancelled_captures)
                and self.acks == self.rebuilds == 1 and self.block is None and not self.active,
                'complete task/data/retirement/terminal chain not established')
        self.verified = not self.errors

    def summary(self):
        return dict(name='fixed_m2_business_camera', verified=self.verified, errors=self.errors,
            scope='independent decision/distance/binding/D12/Camera/receipt semantics; companion sink verifies all physical mathematics',
            blocks=self.block_count, intervals=self.intervals, tasks=sorted(self.completed), retirements=len(self.retired),
            cancelled_requests=len(self.cancelled_captures),failed_pairs=sorted(self.failed_pairs),
            completed_tasks_by_robot=[sorted(v) for v in self.completed_by_robot],
            request_counts=self.request_counts,camera_operation_counts=self.camera_counts,
            actual_M=self.M,actual_N=self.N,probe_only=self.probe,
            probe_goal_complete=self.probe_goal is not None and self.probe_goal_sealed,
            probe_goal=self.probe_goal,
            bounded_proposals=self.probe_proposals,
            formal_static_feasibility='NOT_APPLICABLE_PROBE_AUTHORIZATION' if self.probe else 'SCENARIO_CONTRACT',
            collector_commits=len(self.collector_commits),horizon_acks=self.horizon_acks,camera_initialized=len(self.initialized_cameras),
            terminal_acks=self.acks, failed_runtime=self.failed_runtime, retained_source_projections=len(self.sources),
            retained_request_states=len(self.cameras), retained_small_block_rows=len(self.small_blocks),
            retained_full_source_payloads=0)
