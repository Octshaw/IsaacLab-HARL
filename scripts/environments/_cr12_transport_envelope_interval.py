"""Current-actual CPU geometry and conditional one-dt enclosures.

No zero-pose neighbourhood certificate is used. Bounds are conditional on the
existing actual-speed limit holding throughout dt; endpoint checks do not prove
that hypothesis. Source assets are read once by the original accepted loader.
"""
from __future__ import annotations

import copy
import itertools
import math

import numpy as np

import _cr12_pose_control as pc
import _cr12_transport_envelope as envelope
from _cr12_mobile_native import THRESHOLDS
from _cr12_runtime_support import DriveCheckError, _check_geometry

ACTUAL_SPEED_RAD_S = .25  # original CommandIntegrator.check_actual
CONTACT_OFFSET_M = .002


def _corners(lower, upper):
    return np.asarray(list(itertools.product(*zip(lower, upper))), dtype=np.float64)


def _transform(points, pose):
    return points @ pose[:3, :3].T + pose[:3, 3]


class CachedEnvelopeGeometry:
    """One validated immutable geometry snapshot; only FK changes per sample."""
    def __init__(self, model, *, geometry=None):
        if type(model) is not pc.KinematicModel:
            raise ValueError('Accepted original FK model required')
        self.geometry = envelope.load_cr12_geometry() if geometry is None else geometry
        # This calls the original source/path/digest checks once, before caching.
        verified = envelope.check_envelope(np.zeros(6), geometry=self.geometry)
        if verified['input_status'] != 'VALID':
            raise ValueError('Invalid source geometry snapshot: '+str(verified))
        self.model = model
        self.metadata = copy.deepcopy(self.geometry.metadata())
        self.signature = self.geometry.snapshot_sha256
        self.parts = self.geometry.parts
        self.colliders = tuple(dict(body=p.body, path=p.name,
            local_bbox_min=p.lower, local_bbox_max=p.upper)
            for p in self.geometry.collision_parts)
        self.part_corners = {p.name: _corners(p.lower, p.upper) for p in self.parts}
        self.collision_corners = tuple(_corners(c['local_bbox_min'], c['local_bbox_max'])
                                      for c in self.colliders)
        self.levers = {}
        for part in self.parts:
            count = pc.BODY_NAMES.index(part.body)
            radius = float(np.linalg.norm(self.part_corners[part.name], axis=1).max())
            self.levers[part.name] = tuple(
                sum(np.linalg.norm(v) for v in model.origins[j+1:count])+radius
                for j in range(count))
        self.uncertainty_basis = dict(
            fk_position_m=THRESHOLDS['fk_position_m'],
            fk_rotation_rad=THRESHOLDS['fk_rotation_rad'],
            root_body_position_m=THRESHOLDS['root_body_position_m'],
            root_body_rotation_rad=THRESHOLDS['root_body_rotation_rad'],
            native_position_resolution_m=THRESHOLDS['native_pose_resolution_m'],
            native_rotation_resolution_rad=THRESHOLDS['native_rotation_resolution_rad'],
            source='_cr12_mobile_native.THRESHOLDS; retained native/FK/root-body checks',
            interpretation='separate conservative source consistency allowance; not enlarged containment epsilon')

    def _source_allowance(self, local_points, points_B):
        local_radius = float(np.linalg.norm(local_points, axis=1).max())
        radius_B = float(np.linalg.norm(points_B, axis=1).max())
        u = self.uncertainty_basis
        # One body FK pose and one root/body pose source, plus the existing
        # float32 resolution allowance for both independently read endpoints.
        return (u['fk_position_m']+u['root_body_position_m']
            +2*u['native_position_resolution_m']
            +2*local_radius*math.sin((u['fk_rotation_rad']+u['native_rotation_resolution_rad'])/2)
            +2*radius_B*math.sin((u['root_body_rotation_rad']+u['native_rotation_resolution_rad'])/2))

    def check(self, q, root_pose):
        q = pc._array(q, (6,), 'actual geometry q')
        root = pc._transform(root_pose)
        if (self.geometry.snapshot_sha256 != self.signature or
                self.geometry._load_origin is not envelope._LOAD_ORIGIN or
                envelope._snapshot_digest(self.geometry.identity, self.geometry.frame,
                    self.geometry.parts, self.geometry.collision_parts,
                    self.geometry.source_sha256, self.geometry.derived_path) != self.signature):
            raise DriveCheckError('envelope_source', 'Cached geometry provenance changed')
        poses_B = self.model.forward(q, np.eye(4))
        poses_W = self.model.forward(q, root)
        rows = []
        for part in self.parts:
            points = _transform(self.part_corners[part.name], poses_B[part.body])
            rows.append(dict(part=part.name, body=part.body, fixed=part.fixed,
                lower=points.min(axis=0).tolist(), upper=points.max(axis=0).tolist()))
        result = envelope.check_part_bounds(rows)
        result['evidence_kind'] = 'validated_source_geometry_cached_runtime_fk'
        result['geometry_snapshot_sha256'] = self.signature
        result['q_rad'] = q.tolist()
        result['root_pose_matrix'] = root.tolist()
        result['source_allowance_m'] = {p.name: (0. if p.fixed else
            self._source_allowance(self.part_corners[p.name],
                _transform(self.part_corners[p.name], poses_B[p.body]))) for p in self.parts}
        if result['input_status'] != 'VALID' or not result['contained']:
            raise DriveCheckError('envelope_containment', 'Actual full geometry lacks the frozen spatial reserve',
                                 envelope=result)
        if np.any(q < pc.JOINT_LIMITS[:, 0]) or np.any(q > pc.JOINT_LIMITS[:, 1]):
            raise DriveCheckError('envelope_joint_limit', 'Actual q exceeds original joint hard limits', q=q.tolist())
        result['nominal_collision_minimum_arm_z_m'] = float(
            _check_geometry(self.colliders, poses_W, CONTACT_OFFSET_M))
        return result

    def interval(self, q, root_pose, current=None, *, root_command=None, native_motion=False):
        """Full current-centred q box, using common ancestors for self pairs."""
        q = pc._array(q, (6,), 'actual interval q')
        root = pc._transform(root_pose)
        if type(native_motion) is not bool or root_command is not None and not native_motion:
            raise DriveCheckError('envelope_source', 'Root command needs the explicit native motion contract')
        duration = pc.DT
        command_translation = command_angle = 0.
        command = None
        if native_motion:
            from _cr12_native_time import NATIVE_DT
            duration = NATIVE_DT
            if root_command is not None:
                command = pc._transform(root_command)
                command_translation, command_angle = pc.pose_error(command, root)
        if current is not None and (current.get('q_rad') != q.tolist() or
                current.get('root_pose_matrix') != root.tolist() or
                current.get('geometry_snapshot_sha256') != self.signature):
            raise DriveCheckError('envelope_freshness', 'Interval cannot use another actual geometry sample')
        # Cheap cached FK only, no asset I/O. Recompute so a mutable diagnostics
        # dictionary can never become authority for admission margins.
        current = self.check(q, root)
        halfwidth = ACTUAL_SPEED_RAD_S*duration
        poses_B = self.model.forward(q, np.eye(4))
        poses_W = self.model.forward(q, root)
        rows, minimum_space = [], math.inf
        for part, actual in zip(self.parts, current['parts_bounds_B']):
            if part.fixed:
                continue
            displacement = sum(2*lever*math.sin(halfwidth/2) for lever in self.levers[part.name])
            uncertainty = current['source_allowance_m'][part.name]
            remaining = min(*actual['remaining_lower_m'], *actual['remaining_upper_m'])-displacement-uncertainty
            row = dict(part=part.name, conditional_displacement_m=float(displacement),
                source_uncertainty_m=float(uncertainty), remaining_after_interval_m=float(remaining))
            rows.append(row); minimum_space = min(minimum_space, remaining)
            if remaining < 0:
                raise DriveCheckError('envelope_pre_step', 'Current actual lacks conditional one-step spatial reserve',
                    part=part.name, interval_part=row, envelope=current)
        checked = exempt = 0
        minimum_self, minimum_ground = math.inf, math.inf
        for left, right in itertools.combinations(range(len(self.colliders)), 2):
            a, b = self.colliders[left], self.colliders[right]
            ca, cb = pc.BODY_NAMES.index(a['body']), pc.BODY_NAMES.index(b['body'])
            if abs(ca-cb) <= 1:
                exempt += 1
                continue
            near, far = (left, right) if ca < cb else (right, left)
            near_count, far_count = sorted((ca, cb))
            near_item, far_item = self.colliders[near], self.colliders[far]
            inverse = pc.inverse_pose(poses_B[near_item['body']])
            near_points = self.collision_corners[near]
            far_points = _transform(self.collision_corners[far], inverse@poses_B[far_item['body']])
            local_radius = float(np.linalg.norm(self.collision_corners[far], axis=1).max())
            relative = sum(2*math.sin(halfwidth/2)*(
                sum(np.linalg.norm(v) for v in self.model.origins[k+1:far_count])+local_radius)
                for k in range(near_count, far_count))
            uncertainty = sum(self._source_allowance(self.collision_corners[index],
                _transform(self.collision_corners[index], poses_B[self.colliders[index]['body']]))
                for index in (near, far))
            gap = float(np.max(np.maximum(far_points.min(axis=0)-near_points.max(axis=0),
                                         near_points.min(axis=0)-far_points.max(axis=0))))
            gap -= relative+2*math.sqrt(3)*CONTACT_OFFSET_M+uncertainty
            checked += 1; minimum_self = min(minimum_self, gap)
            if gap <= 1e-6:
                raise DriveCheckError('envelope_self_interval', 'Actual-centred forbidden pair interval lacks separation',
                    left=near_item['path'], right=far_item['path'], remaining_separation_m=gap,
                    relative_motion_m=relative, source_uncertainty_m=uncertainty)
        root_budget_rows = []
        for item, corners in zip(self.colliders, self.collision_corners):
            count = pc.BODY_NAMES.index(item['body'])
            if count == 0:
                continue  # unchanged agv/support-ground exemption
            local_radius = float(np.linalg.norm(corners, axis=1).max())
            motion = sum(2*math.sin(halfwidth/2)*(
                sum(np.linalg.norm(v) for v in self.model.origins[j+1:count])+local_radius)
                for j in range(count))
            points_B = _transform(corners, poses_B[item['body']])
            points_W = _transform(corners, poses_W[item['body']])
            uncertainty = self._source_allowance(corners, points_B)
            # The old stationary default retains its original allowance.
            # NAV additionally covers the actual->command pose jump and the
            # frozen tracking tube. Never infer zero motion from zero twist.
            root_radius = float(np.linalg.norm(points_B, axis=1).max())+motion
            root_motion = (THRESHOLDS['base_linear_speed_mps']*duration
                +2*root_radius*math.sin(THRESHOLDS['base_angular_speed_rps']*duration/2))
            command_motion = tracking_motion = 0.
            if command is not None:
                command_motion = command_translation+2*root_radius*math.sin(command_angle/2)
                tracking_motion = (THRESHOLDS['position_tracking_m']
                    +2*root_radius*math.sin(THRESHOLDS['rotation_tracking_rad']/2))
                root_motion += command_motion+tracking_motion
            if native_motion:
                root_budget_rows.append(dict(part=item['path'], root_radius_m=root_radius,
                    declared_pose_jump_bound_m=command_motion, tracking_bound_m=tracking_motion,
                    conditional_root_motion_m=root_motion,
                    root_command_translation_m=command_translation, root_command_rotation_rad=command_angle))
            clearance = float(points_W[:, 2].min())-motion-root_motion-uncertainty-CONTACT_OFFSET_M
            minimum_ground = min(minimum_ground, clearance)
            if clearance < -1e-6:
                raise DriveCheckError('envelope_ground_interval', 'Actual-centred conditional arm interval crosses ground',
                    part=item['path'], minimum_ground_m=clearance)
        result = dict(status='CONDITIONAL_INTERVAL_PASS', centre_q_rad=q.tolist(),
            joint_halfwidth_rad=halfwidth, interval_seconds=duration, parts=rows,
            maximum_displacement_bound_m=max(r['conditional_displacement_m'] for r in rows),
            maximum_source_uncertainty_m=max(r['source_uncertainty_m'] for r in rows),
            minimum_remaining_space_m=float(minimum_space), forbidden_pairs=checked, exempt_pairs=exempt,
            minimum_self_separation_m=float(minimum_self), minimum_arm_ground_m=float(minimum_ground),
            contact_offset_each_m=CONTACT_OFFSET_M, common_ancestor_factored=True,
            source_uncertainty_basis=copy.deepcopy(self.uncertainty_basis),
            assumptions=['each actual joint speed remains <=0.25 rad/s throughout dt',
                         'native source consistency bounds continue to hold throughout dt',
                         'root linear/angular speed remain within retained native limits throughout dt'],
            intersample_dynamics_proved=False, old_zero_neighbourhood_certificate_used=False)
        if native_motion:
            result['root_motion_enclosure'] = dict(
                actual_root_pose_matrix=root.tolist(),
                commanded_root_pose_matrix=None if command is None else command.tolist(),
                commanded_pose_present=command is not None, root_command_translation_m=command_translation,
                root_command_rotation_rad=command_angle, parts=root_budget_rows,
                body_frame_containment_root_cancels=True, self_common_ancestor_root_cancels=True,
                ground_uses_actual_to_command_plus_tracking_and_conditional_drift=True,
                external_navigation_circle_margin_added_to_internal_bounds=False)
            result['assumptions'].append('actual root remains inside declared pose-jump/tracking/drift enclosure throughout dt')
        return result
