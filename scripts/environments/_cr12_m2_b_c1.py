"""M2-B natural r1/t13 execution with the versioned R8 C1 on one mounted instance."""
import copy
import json
import math

from _cr12_m2_a_representative import MAP, ROOT, RepresentativeContract
from _cr12_mounted_transfer_scene import selected_configuration
from _cr12_multi_robot_fixture import paths


C1_GROUP = 'logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13'
R2_GROUP = 'logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact'


def r2_selection():
    return dict(geometry_evidence='compact_pass_v1', journal_encoding='owned_plain_v1')


CONFIG = MAP.with_name('cr12_full_arm_drive_tuned_r8_v1.json')


def selection():
    return dict(identity='C1_R8_ISOLATED_A2_VERIFIED', robot_id=1,
                source=CONFIG.relative_to(ROOT).as_posix(), parameters=json.loads(CONFIG.read_bytes()))


class C1Representative(RepresentativeContract):
    c1_robots = (1,)

    def apply_c1(self, stage, team, runtime):
        from pxr import Usd, UsdPhysics

        session = stage.GetSessionLayer()
        if (runtime._armed or runtime.sim_view is not None or not session.anonymous
                or team['stage_object_id'] != hex(id(stage)) or len(team['robots']) != 3):
            raise ValueError('C1 requires the original stopped three-robot Stage')
        baseline, _ = selected_configuration()
        cfg = selection()['parameters']
        writes = []
        for robot, ctx in enumerate(team['robots']):
            if ctx['selected_pd'] != baseline:
                raise ValueError('Expected the production PD before C1 authoring')
            for joint, getter, parameter, base_key, scale in (
                    (1, 'GetMaxForceAttr', 'max_force', 'effort_limits', 1.0),
                    (2, 'GetMaxForceAttr', 'max_force', 'effort_limits', 1.0),
                    (3, 'GetStiffnessAttr', 'kp', 'stiffness', math.pi / 180)):
                name = cfg['joint_order'][joint]
                prim = stage.GetPrimAtPath(ctx['info']['joint_paths'][name])
                if not prim.IsA(UsdPhysics.RevoluteJoint) or not str(prim.GetPath()).startswith(
                        paths(robot, scenario=self.scenario)['robot'] + '/') or prim.GetName() != name:
                    raise ValueError('Unexpected composed joint for C1')
                attr = getattr(UsdPhysics.DriveAPI(prim, 'angular'), getter)()
                before = attr.Get()
                if not math.isclose(before, baseline[base_key][joint] * scale, rel_tol=1e-6):
                    raise ValueError('Composed drive differs from the original PD at ' + str(attr.GetPath()))
                if robot in self.c1_robots:
                    writes.append((attr, before, cfg[parameter][joint] * scale))
        with Usd.EditContext(stage, session):
            for attr, _, value in writes:
                if not attr.Set(value):
                    raise ValueError('Session authoring failed at ' + str(attr.GetPath()))
        for robot in self.c1_robots:
            ctx = team['robots'][robot]
            ctx['selected_pd'] = dict(baseline, name=selection()['identity'], changed_joints=['joint_2','joint_3','joint_4'],
                                      effort_limits=cfg['max_force'], stiffness=cfg['kp'], damping=cfg['kd'])
            ctx['configuration'] = copy.copy(ctx['configuration'])
            ctx['configuration'].EFFORT_LIMITS = cfg['max_force']
        return dict(session=session.identifier, properties=[
            dict(path=str(attr.GetPath()), before=before, after=attr.Get(),
                 strongest_layer=attr.GetPropertyStack(Usd.TimeCode.Default())[0].layer.identifier)
            for attr, before, _ in writes])

    def observe_c1(self, runtime, slot, phase):
        adapter = slot.adapter
        identity = adapter.identity['articulation']
        indices = list(map(int, adapter.provider.joint_ids))
        values = {}
        for api in ('get_dof_max_forces', 'get_dof_stiffnesses', 'get_dof_dampings', 'get_dof_max_velocities'):
            raw = adapter._call('articulation', api, getattr(adapter.articulation, api), array=True)
            values[api] = raw[0, indices].tolist()
        runtime.event('m2_b_c1_readback', phase=phase, robot_id=slot.robot, task_id=slot.binding.task_id,
                      clock=list(slot.sample['clock']), view=identity['native_view_id'], paths=identity['prim_paths'],
                      joint_indices=indices, values=values)
