"""R6 experiment-only fixed hold, sharing mounted composition, clock and shutdown."""
import copy
import json
import math
from pathlib import Path
import sys

import numpy as np
import _cr12_isolated_drive_probe as isolated
import _cr12_mounted_transfer_scene as scene
import _cr12_pose_control as pc
from _cr12_asset_math import JOINT_NAMES
from _cr12_mounted_numpy_adapter import PARAMETERS
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
import run_cr12_carrier_transfer as minimal
import run_cr12_mounted_transfer as mounted

CONFIG = Path(__file__).parent / 'configs/cr12_j4_stiffness_candidate_r6_v1.json'
GROUP = scene.ROOT / 'logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness'
ENTRY = 'scripts/environments/run_cr12_j4_stiffness_probe.py'
SCHEMA = 'cr12_j4_fixed_target_r6_v1'


def contract(arm):
    if arm not in ('K0', 'K1'):
        raise ValueError('Explicit R6 arm required')
    selected = isolated.select_contract()
    selected.CANDIDATE = SCHEMA
    selected.OUTPUT = GROUP / arm
    return selected


def validate(f, index=None):
    cfg = json.loads(CONFIG.read_bytes())
    assert index in (None, 1) and f['attempt_index'] == 1
    assert f['candidate'] == SCHEMA and f['settings'] == cfg
    assert f['case_id'] == f['run_role'] == isolated.CASE
    assert f['limits'] == isolated.LIMITS and f['cpu_checks_passed']
    assert f['arm'] in ('K0', 'K1') and f['scene_contract'] == isolated.scene_contract()
    assert f['common'] == json.loads((CONFIG.parent/'pre/tuning/common.json').read_bytes())
    assert f['common']['q_target'][:3] == f['common']['q'][:3]
    assert f['common']['q_target'][4:] == f['common']['q'][4:]


def root_vector(root):
    xyz, wxyz = pc.pose_to_wxyz(root)
    return np.r_[xyz, wxyz[1:], wxyz[0]].astype(np.float32)


def apply_condition(stage, ctx, frozen):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
    from _cr12_carrier_transfer_scene import _attr
    cfg, arm, common = frozen['settings'], frozen['arm'], frozen['common']
    info = ctx['info']
    layer = stage.GetSessionLayer()
    assert layer.anonymous
    attrs = {}
    with Usd.EditContext(stage, layer):
        # Original joint and excluded mount frames stay as authored. Put all link
        # transforms in the common measured-root configuration before attachment.
        poses = ctx['model'].forward(common['q'], np.asarray(common['root']))
        for name, path in info['body_paths'].items():
            prim = stage.GetPrimAtPath(path)
            parent = scene._matrix(prim.GetParent())
            local = np.linalg.solve(parent, poses[name])
            UsdGeom.Xformable(prim).MakeMatrixXform().Set(Gf.Matrix4d(*local.T.flatten().tolist()))
        for i, name in enumerate(JOINT_NAMES):
            prim = stage.GetPrimAtPath(info['joint_paths'][name])
            drive = UsdPhysics.DriveAPI(prim, 'angular')
            assert drive.GetTypeAttr().Get() == 'force'
            drive.CreateStiffnessAttr().Set(math.radians(cfg[arm][i]))
            drive.CreateMaxForceAttr().Set(cfg['max_force'][i])
            drive.CreateTargetPositionAttr().Set(math.degrees(common['q'][i]))
            drive.CreateTargetVelocityAttr().Set(0.)
            prim.AddAppliedSchema('PhysicsJointStateAPI:angular')
            _attr(prim, 'state:angular:physics:position', Sdf.ValueTypeNames.Float, math.degrees(common['q'][i]))
            _attr(prim, 'state:angular:physics:velocity', Sdf.ValueTypeNames.Float, 0.)
            attrs[name] = dict(kp_deg=drive.GetStiffnessAttr().Get(), kd_deg=drive.GetDampingAttr().Get(),
                               max_force=drive.GetMaxForceAttr().Get(), velocity_deg=prim.GetAttribute('physxJoint:maxJointVelocity').Get())
    return dict(arm=arm, session=layer.identifier, authored=attrs, root=scene._matrix(
        stage.GetPrimAtPath(info['body_paths']['agv'])).tolist(), carrier=scene._matrix(
        stage.GetPrimAtPath(ctx['carrier_path'])).tolist())


class HoldAdapter(isolated.ProbeAdapter):
    def _read_parameters(self, view):
        self._emit(dict(event='r6_native_parameters', values={key: getattr(view, key)().tolist() for key in PARAMETERS},
                        identity=self._current_identity()))
        return super()._read_parameters(view)

    def set_initial(self, common):
        view = self.articulation
        idx = np.array([0], np.uint32)
        ids = self.provider.joint_ids
        q = np.empty((1, 6), np.float32)
        q[0, ids] = common['q']
        target = q.copy()
        target[0, ids] = common['q_target']
        zero = np.zeros_like(q)
        view.set_root_transforms(root_vector(common['root'])[None, :], idx)
        view.set_root_velocities(zero, idx)
        view.set_dof_positions(q, idx)
        view.set_dof_velocities(zero, idx)
        view.set_dof_position_targets(target, idx)
        view.set_dof_velocity_targets(zero, idx)

    def hold_sample(self):
        self.sim.update_articulations_kinematic()
        v = self.articulation
        ids = self.provider.joint_ids
        q, dq, qt, vt = [getattr(v, method)()[0, ids].copy() for method in
                         ('get_dof_positions', 'get_dof_velocities', 'get_dof_position_targets', 'get_dof_velocity_targets')]
        return dict(q=q.tolist(), dq=dq.tolist(), q_target=qt.tolist(), v_target=vt.tolist(),
                    error=(q.astype(float)-qt).tolist(), root=v.get_root_transforms()[0].tolist(),
                    root_velocity=v.get_root_velocities()[0].tolist(), carrier=self.raw_carrier.get_transforms()[0].tolist(),
                    carrier_velocity=self.raw_carrier.get_velocities()[0].tolist())


def check_row(row, common, initial):
    for value in row.values():
        if not np.isfinite(value).all():
            raise ValueError('Non-finite native sample')
    assert np.array_equal(row['q_target'], np.asarray(common['q_target'], np.float32))
    assert np.array_equal(row['v_target'], np.zeros(6))
    if initial:
        assert np.allclose(row['root'], root_vector(common['root']), rtol=0, atol=5e-7)
        assert np.allclose(row['carrier'], root_vector(common['carrier']), rtol=0, atol=5e-7)
        assert np.array_equal(row['q'], np.asarray(common['q'], np.float32))
        for key in ('dq', 'root_velocity', 'carrier_velocity'):
            assert np.max(np.abs(row[key])) <= 1e-7, key


class HoldRuntime(isolated.ProbeRuntime):
    def __init__(self, *, frozen, **kwargs):
        self.frozen = frozen
        super().__init__(vref=[], diagnostic_path=None, prediction_check=None, geometry_check=None, **kwargs)

    def callback(self, demo, dt, original_target):
        self._guard()
        self.protocol_callback_attempts += 1
        self._current = self._read('fixed_hold')
        self._phase = self._current['clock']['phase']
        start = self.native_clock()
        initial = self.backend is None
        if initial:
            self.backend = self.backend_factory(self)
            self.backend.initialize()
            before = self.backend.hold_sample()
            self.emit(dict(event='r6_before_controlled_reset', clock=start, sample=before))
            self.backend.set_initial(self.frozen['common'])
            self._initial_post = start[0]
        sample = self.backend.hold_sample()
        self.completed = start[0] - self._initial_post
        self.emit(dict(event='r6_hold', interval=self.completed, clock=start, sample=sample))
        check_row(sample, self.frozen['common'], initial)
        if initial:
            self.initialization_boundary_reached = True
        else:
            contacts = self.backend.read_contacts()
            self.emit(dict(event='r6_contacts', clock=start, bodies={n: dict(
                peak_forbidden_N=b['max_forbidden_pair_force_n'], net_N=b['net_forces'][0])
                for n, b in contacts['bodies'].items()}))
        assert self.native_clock() == start
        self.protocol_callbacks += 1
        if self.completed == self.frozen['settings']['observation_steps']:
            self.seal()

    def summary(self):
        result = SequentialLegacyRuntime.summary(self)
        result.update(profile=SCHEMA, arm=self.frozen['arm'], experiment_completed=self.completed,
                      status='FIXED_HOLD_COMPLETE' if self.completed == 720 and self.first_failure is None
                      else ('RUNNING' if self.first_failure is None else self.first_failure['category']))
        return result


def run_hold(args, frozen, recorder, app, resources):
    from _cr12_sleep_off_override import apply_sleep_off, capture_timing
    selected = contract(frozen['arm'])

    def source_factory(base, runtime):
        class MountedHold(mounted.make_source_class(base, runtime)):
            def create(self, stage):
                self._stage = stage
                scene.author_mounted_world(stage)
                carrier = np.asarray(frozen['common']['carrier'])
                self.context = scene.author_mounted_instance(stage, initial_position=carrier[:3, 3].tolist(),
                    initial_yaw=math.atan2(carrier[1, 0], carrier[0, 0]), collision_refinement_config=frozen['collision_refinement'])
                self.context['sleep_off_override'] = apply_sleep_off(stage, self.context['info'], profile=scene.DEMO_PROFILE,
                    timing=capture_timing(runtime, self, phase='SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION'))
                runtime.emit(dict(event='r6_sleep', record=self.context['sleep_off_override']))
        return MountedHold

    def backend(runtime):
        ctx = resources['demo'].context
        pd = dict(ctx['selected_pd'], stiffness=frozen['settings'][frozen['arm']])
        configuration = copy.copy(ctx['configuration'])
        configuration.EFFORT_LIMITS = frozen['settings']['max_force']
        return HoldAdapter(runtime.sim_view, runtime.native, info=ctx['info'], model=ctx['model'],
            expected_bodies=ctx['expected']['bodies'], usd_bodies=ctx['info']['bodies'], configuration=configuration,
            selected_pd=pd, ground_path=ctx['ground_path'], clock=runtime.native_clock, guard=runtime._guard,
            record=runtime.emit, carrier_path=ctx['carrier_path'])

    minimal.run_candidate(args, frozen, recorder, app, resources, candidate_contract=selected, candidate_scene=scene,
        runtime_class=lambda **kwargs: HoldRuntime(**kwargs, frozen=frozen, selected_contract=selected, backend_factory=backend),
        source_class_factory=source_factory, preplay_hook=lambda stage, demo, rt: apply_condition(stage, demo.context, frozen))


if __name__ == '__main__':
    dest = Path(sys.argv[sys.argv.index('--output-dir')+1]).resolve()
    f = json.loads((dest/'preflight.json').read_bytes())
    raise SystemExit(mounted.main(candidate_contract=contract(f['arm']), validator=validate, runner=run_hold))
