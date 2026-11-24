"""One D1 max-force transaction on the representative task's bound articulation."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np

from _cr12_m2_a_representative import ROOT, RepresentativeContract, verify_inputs
from _cr12_multi_robot_fixture import paths

SCRIPTS = Path(__file__).resolve().parent
CONFIG = SCRIPTS / 'configs/cr12_m3n50_r1_t13_r4_drive_v1.json'
CANDIDATE = SCRIPTS / 'configs/cr12_physical_dynamics_candidate_r2_v1.json'
ORIGINAL = CONFIG.parent / 'pre/representative/m2_a_reference.json'
R4_GROUP = 'logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13'
UPDATED = {'scripts/environments/' + name + '.py' for name in
           ('_cr12_m2_a_representative', '_cr12_multi_robot_review', '_cr12_multi_robot_runtime')}
EXTRA = (CONFIG, CANDIDATE, Path(__file__).resolve(), SCRIPTS / '_cr12_r4_d1_review.py',
         SCRIPTS / '_cr12_arm_positioning_adapter.py', SCRIPTS / '_cr12_multi_robot_native.py',
         SCRIPTS / '_cr12_mounted_drive_capture.py', SCRIPTS / '_cr12_pose_control.py',
         SCRIPTS / '_cr12_demo_spec.py', SCRIPTS / '_cr12_mounted_transfer_scene.py',
         ROOT / 'source/isaaclab_tasks/test/test_cr12_r4_d1_representative.py',
         ROOT / 'source/isaaclab_tasks/test/test_cr12_multi_robot_native.py')
NAMES = [f'joint_{i}' for i in range(1, 7)]
BASE = [20, 60, 30, 10, 10, 5]
D1 = [20, 100, 48.5, 10, 10, 5]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_record(record):
    require(digest(ORIGINAL) == '64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b'
            and digest(CANDIDATE) == '5d76dd32852061fbf3b23ea8845dc559ef3b7d6d66bae84fa74ccbec1fd53f8e',
            'Original M2-A or R2 candidate identity changed')
    old = json.loads(ORIGINAL.read_bytes())
    spec = json.loads(CONFIG.read_bytes())
    candidate = json.loads(CANDIDATE.read_bytes())['candidates']
    require(record['original_preflight_sha256'] == digest(ORIGINAL)
            and record['drive_experiment'] == spec and spec['pair'] == [1, 13]
            and spec['baseline_nm'] == BASE == candidate['D0']['max_force_nm']
            and spec['requested_nm'] == D1 == candidate['D1']['max_force_nm']
            and spec['classification'] == candidate['D1']['classification'], 'D1 selection differs')
    require(all(record.get(k) == v for k, v in old.items() if k not in
                ('direct_input_sha256', 'run_group', 'source_scope', 'repository_head')),
            'Representative frozen input differs from original M2-A')
    direct = record['direct_input_sha256']
    require(set(direct) == set(old['direct_input_sha256']) | {p.relative_to(ROOT).as_posix() for p in EXTRA}
            and all(direct[k] == v for k, v in old['direct_input_sha256'].items() if k not in UPDATED),
            'Frozen source outside R4 adaptation changed')


def prepare():
    from _cr12_m2_a_representative import contract_from_record
    record = json.loads(ORIGINAL.read_bytes())
    record.update(drive_experiment=json.loads(CONFIG.read_bytes()), run_group=dict(output_relative_path=R4_GROUP),
                  original_preflight_sha256=digest(ORIGINAL), source_scope='R4 representative D1 preflight',
                  repository_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip())
    for path in [*(ROOT / key for key in UPDATED), *EXTRA]:
        record['direct_input_sha256'][path.relative_to(ROOT).as_posix()] = digest(path)
    verify_inputs(record)
    contract_from_record(record)
    output = ROOT / R4_GROUP / 'preflight/prepared.json'
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open('x', encoding='utf8') as stream:
        json.dump(record, stream, indent=2, ensure_ascii=False, allow_nan=False)
    return output


def team_forces(runtime):
    values = []
    for s in runtime.slots:
        a = s.adapter
        clock = a._guard()
        a._validate_sample(s.sample)
        view = a.articulation
        identity = a.identity['articulation']
        root = paths(s.robot, scenario=runtime.scenario)['articulation']
        roots = identity['prim_paths']
        ids = list(a.provider.joint_ids)
        names = list(view.shared_metatype.dof_names)
        require(a is runtime.team.adapters[s.robot] and a.robot_id == s.robot and a.sim is runtime.team.sim
                and view.count == len(roots) == 1 and roots == s.sample['identity']['root_paths']
                and roots.count(root) == 1 and sorted(ids) == list(range(6))
                and [names[j] for j in ids] == NAMES, 'Mounted force target identity differs')
        index = roots.index(root)
        result = a._call('articulation', 'get_dof_max_forces', view.get_dof_max_forces, array=True)
        require(result.shape == (view.count, 6) and a._guard() == clock, 'Force getter shape/clock differs')
        values.append(dict(robot=s.robot, path=root, instance=index, names=names, joint_indices=ids,
                           view=identity['native_view_id'], simulation_view=a.identity['simulation_view_id'],
                           native=result.copy().tolist(), nm=result[index, ids].tolist(), clock=list(clock)))
    require([v['robot'] for v in values] == [0, 1, 2] and len({v['view'] for v in values}) == 3,
            'Expected three separate bound articulations')
    return values


class D1Representative(RepresentativeContract):
    def __init__(self):
        super().__init__()
        self.force_attempted = False
        self.persistence_steps = set()

    def apply_representative_drive(self, runtime, s):
        arm = s.session
        require(not self.force_attempted and runtime.profile is self and runtime.slots[1] is s
                and s.robot == arm.robot_id == 1 and s.binding.task_id == arm.task_id == 13
                and s.phase == 'ARM' and arm.phase == 'ARM_POSITIONING'
                and arm.commits == s.adapter.arm_transactions == arm.controller.generation == 0
                and arm.pending is None and all(peer.binding is None for peer in (runtime.slots[0], runtime.slots[2])),
                'D1 requires original r1/t13 takeover before first submitted target')
        self.force_attempted = True
        clock = tuple(s.sample['clock'])
        runtime.bridge.require_task_write(1, s.binding, step=clock[0])
        calls = returns = 0
        stage = 'WRITE_REQUESTED'

        def record(**fields):
            runtime.event('r4_drive_transaction', stage=stage, clock=list(clock), robot_id=1, task_id=13,
                          generation=arm.controller.generation, setter_calls=calls, setter_returns=returns, **fields)

        try:
            record(requested_nm=D1, binding=s.binding.summary(), source_ref=s.source_ref,
                   q=s.sample['q'], dq=s.sample['dq'], root=s.sample['root_pose'])
            before = team_forces(runtime)
            record(before=before)
            require(all(row['nm'] == BASE and row['clock'] == list(clock) for row in before),
                    'Unexpected pre-write team forces or clocks')
            target = before[1]
            values = np.array(target['native'], dtype=np.float32)
            values[target['instance'], target['joint_indices']] = D1
            indices = np.array([target['instance']], dtype=np.uint32)
            setter = s.adapter.articulation.set_dof_max_forces
            require(s.adapter._guard() == clock, 'Source changed before D1 write')
            stage = 'BACKEND_SETTER_CALLED'
            record(values=values, indices=indices, values_dtype=str(values.dtype), indices_dtype=str(indices.dtype))
            calls += 1
            returned = setter(values, indices)
            returns += 1
            stage = 'BACKEND_SETTER_RETURNED'
            record(returned=returned)
            require(returned is not False and s.adapter._guard() == clock, 'D1 setter refused or crossed clock')
            after = team_forces(runtime)
            matched = all(row['nm'] == (D1 if i == 1 else BASE) and row['clock'] == list(clock)
                          and row['view'] == before[i]['view'] for i, row in enumerate(after))
            stage = 'POST_WRITE_READBACK_MATCHED' if matched else 'POST_WRITE_READBACK_MISMATCHED'
            record(after=after)
            require(matched, 'Team D1 readback mismatch')
            self.persistence_steps = {clock[0] + 1, 4029, clock[0] + arm.segment.arc_steps}
        except Exception as exc:
            record(error=f'{type(exc).__name__}: {exc}')
            raise

    def observe_representative_drive(self, runtime):
        step = runtime.slots[1].sample['clock'][0]
        if step in self.persistence_steps:
            self.persistence_steps.remove(step)
            runtime.event('r4_drive_persistence', source_step=step, team=team_forces(runtime))


if __name__ == '__main__':
    print(prepare())
