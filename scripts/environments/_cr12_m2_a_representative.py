"""Single external-nearest Native verification. No App or learning imports at load time."""
from pathlib import Path
import hashlib
import json
import sys

from _cr12_layout_b_profile import LayoutBTrainingContract
from _cr12_layout_b_scenario import load_training_scenario

ROOT = Path(__file__).resolve().parents[2]
MAP = Path(__file__).parent / 'configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json'
SELECTION = 'm3n50_representative_r1_t13_v1'
GROUP = 'logs/scan_assignment/20261122_m3n50_m2_a'


class RepresentativeContract(LayoutBTrainingContract):
    METHOD = 'nearest'
    SOLVER_SEED = None

    def __init__(self):
        doc = json.loads(MAP.read_bytes())
        self.settings = doc['verification']
        scene = load_training_scenario(MAP,self.settings['business_intervals'])
        super().__init__(scene)
        for ordinal, seconds in enumerate(self.TASK_EXECUTION_SECONDS[:3]):
            self.LIMITS[f'task{ordinal}_execution_s'] = seconds

    def execution_conditions(self):
        return dict(super().execution_conditions(), qualification_scope='REPRESENTATIVE_NATIVE_ONLY')

    def profile_manifest(self):
        record = super().profile_manifest()
        record.update(training=False,strongest_pass='one externally proposed r1/t13 complete',
                      representative=self.settings,method=self.METHOD)
        return record

    def observe_capacity(self,runtime,bundle,boundary,step):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_actions import lift_bounded_policy_decision
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import (
            ActualPolicyIdentity, EntitySlot, PolicyCapacity, project_bounded_policy_observation)
        snapshot=bundle.evidence_snapshot
        scale=snapshot.scale_contract
        taskset=self.scenario.taskset_sha256
        actual=ActualPolicyIdentity(runtime.bridge.run_instance_id,taskset,
            tuple(EntitySlot(key,i,i) for i,key in enumerate(scale['ordered_agent_names'])),
            tuple(EntitySlot(f'{taskset}/{key}',i,i) for i,key in enumerate(scale['ordered_task_ids'])),snapshot.identity)
        vnext=getattr(self, 'observation_vnext', False)
        capacity=PolicyCapacity(*self.settings['capacity'], observation_vnext=vnext)
        obs=project_bounded_policy_observation(snapshot=snapshot,actual=actual,capacity=capacity,
            vnext_inputs=runtime.bridge.vnext_open if vnext else None)
        decision=lift_bounded_policy_decision(observation=obs,decision=bundle)
        legal=bundle.available_actions_bool[0,:,:self.scenario.task_count]
        task_evidence=(dict(task13_legal=legal[:,13].tolist()) if self.scenario.task_count>13
                       else dict(legal_tasks_by_robot=legal.tolist()))
        if vnext:
            task_evidence.update(observation_schema=obs.schema_identity, actor_width=capacity.actor_dimension,
                                 critic_width=capacity.critic_dimension)
        runtime.event('representative_open', boundary=boundary, actual=[self.scenario.robot_count,self.scenario.task_count],
                      capacity=self.settings['capacity'], mask_shape=list(decision.policy_action_mask.shape),
                      **task_evidence,
                      source_step=step,on_policy=False)

    def initial_open(self,runtime):
        from _cr12_nearest_reward import NearestRewardObservation
        bridge=runtime.bridge
        bundle=bridge.initial_learning_bundle([slot.sample for slot in runtime.slots])
        self.record_open(runtime,bundle,'initial',runtime.slots[0].sample['clock'][0])
        bridge.nearest_reward=NearestRewardObservation(bridge,runtime.nearest_reward_path)
        return bundle

    def record_open(self,runtime,bundle,boundary,step):
        try:
            self.observe_capacity(runtime,bundle,boundary,step)
        except Exception as error:
            runtime.event('representative_open_evidence_error',boundary=boundary,error=str(error))

    def park_after_delivery(self,runtime,row):
        pair=self.settings['stop_after_retired_pair']
        if row['terminal'] or not any([r['robot_id'],r['task_id']]==pair for r in row['receipts']):
            return False
        # finish_block already returned from exact delivery and both retirements.
        # Observe the published OPEN without opening a second physical transaction.
        bridge=runtime.bridge
        try:
            bundle=bridge.capture_learning_bundle()
            bridge.nearest_reward.observe_open(bundle,row['block_index']+1)
            self.record_open(runtime,bundle,'after_retirement',row['end_step'])
        except Exception as error:
            runtime.event('representative_open_evidence_error',boundary='after_retirement',error=str(error))
        runtime.event('representative_retired_d12',block_index=row['block_index'],source_step=row['end_step'],
                      receipts=row['receipts'],counts=dict(bridge.counts),ledger=bridge.nearest_reward.summary())
        return True


def contract_from_record(frozen, *, offline_review=False):
    if frozen.get('representative')=='cr12_layout_b_m3n4_surface_v1':
        from _cr12_surface_contract import INPUT,UNIFIED,REVIEWED,PREPARED,ROUTED,S2A,S2A_EXTERNAL,S2A_ASSIGNED,R4,R5B,POINT_INPUT,INTEGRATED_INPUT,FORCE_INPUT,STARTUP_INPUT,RECOVERY_INPUT,SurfaceContract,natural_record
        path={None:INPUT,UNIFIED.name:UNIFIED,REVIEWED.name:REVIEWED,PREPARED.name:PREPARED,ROUTED.name:ROUTED,S2A.name:S2A,S2A_EXTERNAL.name:S2A_EXTERNAL,S2A_ASSIGNED.name:S2A_ASSIGNED,R4.name:R4,R5B.name:R5B,POINT_INPUT.name:POINT_INPUT,INTEGRATED_INPUT.name:INTEGRATED_INPUT,FORCE_INPUT.name:FORCE_INPUT,STARTUP_INPUT.name:STARTUP_INPUT,RECOVERY_INPUT.name:RECOVERY_INPUT}[frozen.get('surface_input')]
        budget=frozen['surface_budget']
        folder=ROOT/frozen['run_group']['output_relative_path']
        expected=natural_record(path,folder,**budget)
        if 'recording_mode' in frozen:
            from _cr12_surface_contract import select_recording
            select_recording(expected, frozen['recording_mode'])
        if 's4_native_profile' in frozen:
            from _cr12_surface_contract import select_s4_p1_profile
            select_s4_p1_profile(expected)
        if offline_review:
            # The receipt binds the producer version. An offline consumer may be newer.
            for name in expected['direct_input_sha256']:
                if name.endswith('.py') and name in frozen['direct_input_sha256']:
                    expected['direct_input_sha256'][name]=frozen['direct_input_sha256'][name]
        if frozen!=json.loads(json.dumps(expected)):
            raise ValueError('Frozen surface input or runtime selection differs')
        contract=SurfaceContract(**budget,input_path=path)
        contract.recording_mode=frozen.get('recording_mode','full')
        return contract
    group = GROUP
    r2 = 'evidence_revision' in frozen
    if r2 and 'c1_experiment' not in frozen:
        raise ValueError('R2 requires C1')
    if 'c1_experiment' in frozen:
        from _cr12_m2_b_c1 import C1Representative, C1_GROUP, selection
        if (frozen['c1_experiment'] != selection() or 'drive_experiment' in frozen
                or 'stiffness_experiment' in frozen):
            raise ValueError('Ambiguous or changed M2-B C1 selection')
        contract, group = C1Representative(), C1_GROUP
        if r2:
            from _cr12_m2_b_c1 import r2_selection, R2_GROUP
            if frozen['evidence_revision'] != r2_selection():
                raise ValueError('Unknown R2 evidence selection')
            contract.geometry_evidence='compact_pass_v1'
            contract.owned_plain_rows=True
            group=R2_GROUP
    elif 'stiffness_experiment' in frozen:
        from _cr12_r7_d1_k1 import D1K1Representative, R7_GROUP, validate_record
        validate_record(frozen)
        contract, group = D1K1Representative(), R7_GROUP
    elif 'drive_experiment' in frozen:
        from _cr12_r4_d1_representative import D1Representative, R4_GROUP, validate_record
        validate_record(frozen)
        contract, group = D1Representative(), R4_GROUP
    else:
        contract = RepresentativeContract()
    expected = dict(representative=SELECTION, scenario=contract.scenario.identity(),candidate=contract.CANDIDATE,
                    profile=contract.profile_manifest(), scene_contract=contract.scene_contract(),
                    limits=contract.LIMITS, nearest_reward_ledger=True,run_group=dict(output_relative_path=group),
                    attempt_index=1,wait_policy='fixed_5s_active_scope_v1',normal_watchdog_s=5.,
                    closeout_contract='failed_closeout_v1')
    if r2:
        from _cr12_failure_closeout_contract import W8_POLICY
        expected.update(wait_policy=W8_POLICY, normal_watchdog_s=8.)
    if any(frozen.get(key) != value for key, value in json.loads(json.dumps(expected)).items()):
        raise ValueError('Representative frozen inputs differ from the selected working tree')
    return contract


def verify_inputs(frozen):
    for group in ('direct_input_sha256','asset_sha256'):
        for name,expected in frozen[group].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                raise ValueError('Representative frozen file changed: '+name)


def prepare(*, c1=False, r2=False):
    """CPU-only source and asset manifest. The future App directory is never created here."""
    import subprocess
    from importlib.metadata import version
    from _cr12_mounted_transfer_scene import selected_configuration, CONFIG, PD_REFERENCE

    c1=c1 or r2
    if c1:
        from _cr12_m2_b_c1 import C1Representative, C1_GROUP, CONFIG as C1_CONFIG, selection
        contract, group = C1Representative(), C1_GROUP
    else:
        contract, group = RepresentativeContract(), GROUP
    scene = contract.scenario
    profile = contract.profile_manifest()
    asset_reference = MAP.parent/'pre/representative/asset_reference_v1.json'
    asset_hashes = {str(Path(sys.prefix)/key[4:]) if key.startswith('sdk/') else key: value
                    for key, value in json.loads(asset_reference.read_bytes()).items()}
    scripts = MAP.parent.parent
    direct = {MAP, CONFIG, PD_REFERENCE, asset_reference, ROOT/'apps/isaaclab.python.headless.rendering.kit',
              ROOT/'source/isaaclab/isaaclab/app/app_launcher.py', scripts/'configs/cr12_layout_b_m3n50_probe_v1.json',
              scripts/'configs/cr12_layout_b_m3n50_a2_cpu_integration_v1.json'}
    direct.update(Path(m.__file__) for name,m in sys.modules.items() if name.startswith('_cr12') and hasattr(m,'__file__'))
    for stem in ('_cr12_m2_a_representative _cr12_native_bounded_training run_cr12_native_bounded_training '
                 'run_cr12_carrier_transfer run_cr12_carrier_poisson_reference supervise_cr12_carrier_poisson_reference '
                 '_windows_runtime_startup _cr12_owned_process _cr12_frozen_scenario_reuse _cr12_multi_robot_runtime '
                 '_cr12_multi_robot_scene _cr12_multi_robot_fixture _cr12_multi_robot_camera _cr12_multi_robot_control '
                 '_cr12_multi_robot_bridge _cr12_multi_robot_handoff _cr12_multi_robot_handoff_review _cr12_nearest_reward '
                 '_cr12_multi_robot_numeric_review _cr12_multi_robot_review _cr12_multi_robot_business_review '
                 '_cr12_multi_robot_provenance_review _cr12_failure_closeout_contract _cr12_compact_closeout_io '
                 '_cr12_arm_positioning_session _cr12_reselected_control _cr12_demo_reference _cr12_single_view_capture '
                 '_cr12_identifiable_translation_adapter _cr12_mounted_numpy_adapter _cr12_shared_evaluation_provider '
                 '_cr12_carrier_reference_runtime _cr12_carrier_transfer_runtime _cr12_sequential_legacy_runtime '
                 '_cr12_multi_robot_stream _cr12_compact_evidence _cr12_camera_capture _cr12_mobile_native').split():
        direct.add(scripts/(stem+'.py'))
    package = ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator'
    direct.update(p for p in package.glob('assignment_*.py') if any(key in p.stem for key in
        ('bounded_policy','lifecycle','resolver','authority','event_profile','cr12_learning','policy_evidence')))
    direct.add(package/'solvers/nearest_solver.py')
    if c1:
        direct.update([C1_CONFIG, scripts/'_cr12_m2_b_c1_review.py',
                       ROOT/'source/isaaclab_tasks/test/test_cr12_m2_b_c1.py'])
        direct.update(scripts/(name+'.py') for name in (
            '_cr12_arm_positioning_adapter', '_cr12_multi_robot_native', '_cr12_mounted_drive_capture',
            '_cr12_pose_control', '_cr12_demo_spec', '_cr12_mounted_transfer_scene'))
        direct.update((scripts/'configs/pre/scene').glob('*.json'))
        direct.update((scripts/'configs/pre/station').glob('*.json'))
        direct.add(scripts/'configs/pre/station/trajectory.csv')
    if r2:
        from _cr12_m2_b_c1 import r2_selection, R2_GROUP
        from _cr12_failure_closeout_contract import W8_POLICY
        group=R2_GROUP
        direct.update(scripts/(name+'.py') for name in ('_cr12_authored_collision_refinement','_cr12_collision_refinement'))
        direct.update(ROOT/'source/isaaclab_tasks/test'/name for name in
                      ('test_cr12_m2_b_r2.py','test_cr12_fixed5s_policy_entry.py'))
    paths = sorted({p.resolve().relative_to(ROOT).as_posix() for p in direct})
    frozen = dict(candidate=contract.CANDIDATE, case_id=contract.CASE, representative=SELECTION,
        scenario=scene.identity(), profile=profile, scene_contract=contract.scene_contract(), limits=contract.LIMITS,
        observation_selection='layout-b-training', attempt_index=1, run_group=dict(output_relative_path=group),
        nearest_reward_ledger=True, wait_policy='fixed_5s_active_scope_v1', normal_watchdog_s=5.,
        closeout_contract='failed_closeout_v1', repository_head=subprocess.check_output(
            ['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        direct_input_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
        asset_sha256=asset_hashes, asset_reference=asset_reference.relative_to(ROOT).as_posix(), pd=selected_configuration()[0],
        isaacsim_distribution_version=version('isaacsim'), python=sys.executable,
        pair=json.loads(MAP.read_bytes())['pairs'][0], imaging=scene._imaging['tasks'][13], mount=scene._imaging['mount'],
        execution_budget=scene.execution_contract(), source_scope='current working tree; offline preparation')
    if c1:
        frozen.update(c1_experiment=selection(), worktree_status=subprocess.check_output(
            ['git','status','--porcelain=v1','--untracked-files=all'],cwd=ROOT,text=True).splitlines())
    if r2:
        frozen.update(evidence_revision=r2_selection(),wait_policy=W8_POLICY,normal_watchdog_s=8.)
    frozen = json.loads(json.dumps(frozen, allow_nan=False))
    verify_inputs(frozen)
    contract_from_record(frozen)
    output = ROOT/group/'preflight/prepared.json'
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open('x' if c1 else 'w',encoding='utf8') as stream:
        stream.write(json.dumps(frozen,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    return output


class RepresentativeEvidence:
    """Join the authenticated delivery to the independent ledger file in a single raw pass."""

    def __init__(self, folder):
        self.folder = folder
        self.events = []
        self.errors = []
        self.result = {}

    def consume(self, row, ref):
        if row['event'] in ('representative_open','representative_retired_d12','bounded_business_paused',
                            'm2_receipt','m2_adapter_retired','m2_camera_retired','representative_open_evidence_error'):
            keys = ('event','boundary','block_index','source_step','task13_legal','mask_shape','on_policy','receipt','counts')
            self.events.append(dict(sequence=ref['journal_sequence'],**{k:row[k] for k in keys if k in row}))

    def finish(self):
        import math
        try:
            with (self.folder/'nearest_reward.jsonl').open(encoding='utf8') as stream:
                rows = [json.loads(line) for line in stream]
            rewards = [r for r in rows if r['event']=='reward']
            positive = [r for r in rewards if r['delta_completion']]
            opens = [r for r in rows if r['event']=='next_open']
            self.result.update(reward_rows=len(rewards),completion_rows=len(positive),next_open_rows=len(opens))
            if not positive:
                return
            receipt, = [r['receipt'] for r in self.events if r['event']=='m2_receipt']
            reward, = positive
            opened, = opens
            evidence = [r['event'] for r in self.events]
            checks = dict(order=evidence==['representative_open','m2_receipt','m2_camera_retired','m2_adapter_retired',
                'representative_open','representative_retired_d12','bounded_business_paused'],
                external=rows[0]['policy_source']=='EXTERNAL_NEAREST' and rows[0]['on_policy'] is False,
                identity=all(r['run_instance_id']==receipt['run_instance_id'] for r in rows)
                    and all(receipt[k]==reward[k]==opened[k] for k in ('authority_receipt_id','facts_consume_token'))
                    and [receipt['env_id'],receipt['episode_generation'],receipt['transition_generation']]
                        ==reward['transition_key']==opened['completed_transition_key'],
                pair=[receipt['robot_id'],receipt['task_id']]==[1,13] and reward['completed_task_owners']==[[13,1]],
                d12=all(r['physics_step_after']-r['physics_step_before']==12 and r['block_index']==i
                        for i,r in enumerate(rewards,1)),
                reward=reward['delta_completion']==1 and all(math.isclose(r['team_reward'],
                    r['delta_completion']-.004*r['delta_seconds'],abs_tol=1e-8) for r in rewards),
                next_open=opened['block_index']==reward['block_index']+1 and
                    all(not row[13] for row in opened['available_actions'][0]),
                nonterminal=not any(r['terminated'] or r['truncated'] for r in rewards),
                projection=[(r['task13_legal'],r['mask_shape'],r['on_policy']) for r in self.events
                    if r['event']=='representative_open']==[([False,True,False],[1,10,301],False),([False]*3,[1,10,301],False)])
            self.result.update(checks=checks,reward=reward,receipt=receipt,completed=all(checks.values()))
            self.errors.extend(k for k,v in checks.items() if not v)
        except (OSError,ValueError,TypeError,KeyError,IndexError) as error:
            self.errors.append(str(error))

    def summary(self):
        return dict(name='representative_delivery_next_open',verified=not self.errors,events=self.events,
                    errors=self.errors,**self.result)


def review(attempt):
    from _cr12_compact_closeout_io import atomic_compact_json
    from _cr12_multi_robot_review import review_attempt_raw
    folder = attempt/'episode_000'
    frozen = json.loads((attempt/'pilot.json').read_bytes())
    owner = json.loads((attempt/'owner.json').read_bytes())
    trace = folder/'probe_trace.jsonl'
    result = dict(owner=owner, raw='NOT_REACHED')
    if trace.is_file():
        entry_path = folder/'result.json'
        entry = json.loads(entry_path.read_bytes()) if entry_path.is_file() else {}
        result['child_parent_budget_match'] = entry.get('failed_closeout_administrative_budget') == owner['administrative_budget']
        budget = dict(administrative_budget=owner['administrative_budget'],
                      play_hard_deadline_s=entry.get('failed_closeout_play_hard_deadline_s'))
        result['raw'] = review_attempt_raw(trace, identity=dict(attempt=str(folder),attempt_index=1,
            profile=frozen['candidate'],case_id=frozen['case_id']),require_handoff=True,
            expected_administrative_budget=budget,
            expected_wait_policy={k:frozen[k] for k in ('wait_policy','normal_watchdog_s')})
        raw = result['raw']
        if raw.get('surface_delivery') is not None:
            result['natural_business_reviewed'] = bool(raw['complete'] and raw['surface_delivery']['complete'])
            output = attempt/'s2_natural_independent_review.json'
            atomic_compact_json(output,result)
            return output
        rep = raw['representative']
        captures = []
        for metadata in (folder/'capture').rglob('metadata.json'):
            from PIL import Image
            try:
                record = json.loads(metadata.read_bytes())
                png = folder/record['relative_path']
                with Image.open(png) as image:
                    pixels = image.convert('RGBA').tobytes()
                captures.append(dict(path=record['relative_path'],verified=(
                    record['receipt']==rep.get('receipt') and hashlib.sha256(png.read_bytes()).hexdigest()==record['file_sha256']
                    and hashlib.sha256(pixels).hexdigest()==record['rgba_sha256'])))
            except (OSError,KeyError,ValueError) as error:
                captures.append(dict(path=str(metadata),error=str(error),verified=False))
        result['captures'] = captures
        result['representative_business_reviewed'] = bool(rep.get('completed') and raw['business']['verified']
            and raw['business']['completed_tasks_by_robot']==[[],[13],[]] and raw['business']['retirements']==1
            and len(captures)==1 and captures[0]['verified'])
    output = attempt/('m2_b_independent_review.json' if 'c1_experiment' in frozen else 'm2_a_independent_review.json')
    atomic_compact_json(output,result)
    return output


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--review',type=Path)
    parser.add_argument('--c1',action='store_true',help='Prepare the M2-B r1-only C1 representative run')
    parser.add_argument('--r2',action='store_true',help='Prepare the W8 and compact C1 retest')
    args = parser.parse_args()
    print(review(args.review.resolve(strict=True)) if args.review else prepare(c1=args.c1,r2=args.r2))
