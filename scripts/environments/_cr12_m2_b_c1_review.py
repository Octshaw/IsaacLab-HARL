"""C1 parameter and command observations during the representative raw review."""
import math

import numpy as np

from _cr12_m2_a_representative import RepresentativeEvidence
from _cr12_m2_b_c1 import selection
from _cr12_mounted_transfer_scene import selected_configuration


class C1Evidence(RepresentativeEvidence):
    def __init__(self, folder):
        super().__init__(folder)
        self.overlay = self.arm = self.sample = self.commit = self.feedback = self.pose = None
        self.first_intent = self.proposal = None
        self.children, self.initial, self.raw_parameters = {}, {}, {}
        self.checkpoints, self.d1_events = [], []
        self.boundaries = {step: {} for step in (4029, 4849, 5098)}
        self.maximum = np.zeros(6)
        self.maximum_at = [None] * 6
        self.count = 0

    def consume(self, row, ref):
        super().consume(row, ref)
        event, robot, seq = row['event'], row.get('robot_id'), ref['journal_sequence']
        if event.startswith('r4_drive_'):
            self.d1_events.append(seq)
        if event == 'm2_b_preplay_c1':
            self.overlay = row['evidence']
        elif event == 'mounted_adapter_identity':
            self.children[robot] = row['identity']['articulation']
        elif event == 'mounted_parameter_admission':
            self.initial[robot] = dict(seq=seq, clock=row['clock'], **row['evidence'])
        elif robot == 1:
            e = row.get('evidence', {})
            if event == 'mounted_native_getter' and row.get('scope') == 'articulation':
                api = row['api']
                if api in ('get_dof_max_forces','get_dof_stiffnesses','get_dof_dampings','get_dof_max_velocities'):
                    self.raw_parameters[api] = (seq, row['after_clock'], row['packet']['values'])
                point = self.boundaries.get(row['before_clock'][0])
                if point is not None and api in ('get_dof_position_targets','get_dof_velocity_targets'):
                    point.setdefault(api, dict(seq=seq, values=row['packet']['values']))
            elif event == 'm2_b_c1_readback':
                ids = row['joint_indices']
                child = self.children[robot]
                verified = (ids == [child['joint_names'].index(n) for n in selection()['parameters']['joint_order']]
                            and row['paths'] == child['prim_paths'] and row['view'] == child['native_view_id']
                            and all(self.raw_parameters[k][0] < seq and self.raw_parameters[k][1] == row['clock']
                                and [self.raw_parameters[k][2][0][j] for j in ids] == values
                                for k,values in row['values'].items()))
                self.checkpoints.append(dict(seq=seq, raw_verified=verified, **row))
            elif event == 'm2_arm_started':
                self.arm = row
            elif event == 'mounted_native_sample':
                s = row['sample']
                self.sample = dict(seq=seq, clock=s['clock'], q=s['q'], dq=s['dq'], link6=s['body_poses']['link_6'])
                point = self.boundaries.get(s['clock'][0])
                if point is not None:
                    point.update(sample=self.sample, previous_committed=self.commit)
            elif event == 'arm_positioning_proposal':
                self.proposal = dict(seq=seq, **e)
                point = self.boundaries.get(e['clock'][0])
                if point is not None:
                    point.update(candidate=self.proposal)
            elif event == 'arm_positioning_intent' and self.first_intent is None:
                self.first_intent = dict(seq=seq, clock=e['clock'], command=e['command_id'])
            elif event == 'arm_positioning_commit':
                self.commit = dict(seq=seq, clock=e['clock'], command=e['command_id'], q=e['model_q'], v=e['model_dq'])
                if self.sample['clock'] != e['clock']:
                    self.errors.append('Command source clock differs at '+str(seq))
                    return
                gap = np.abs(np.subtract(e['model_q'], self.sample['q']))
                for j in np.flatnonzero(gap > self.maximum):
                    self.maximum_at[j] = dict(seq=seq, clock=e['clock'], command=e['command_id'])
                self.maximum = np.maximum(gap, self.maximum)
                self.count += 1
            elif event == 'arm_positioning_feedback':
                self.feedback = dict(seq=seq, **e)
                if self.pose is None and (e.get('monitor') or {}).get('status') == 'POSE_REACHED':
                    self.pose = self.feedback
                point = self.boundaries.get(e['clock'][0])
                if point is not None:
                    point.update(feedback=self.feedback)

    def finish(self):
        super().finish()
        base, _ = selected_configuration()
        cfg = selection()['parameters']
        def matches(robot, joints):
            expected = dict(get_dof_max_forces=cfg['max_force'] if robot == 1 else base['effort_limits'],
                            get_dof_stiffnesses=cfg['kp'] if robot == 1 else base['stiffness'],
                            get_dof_dampings=base['damping'], get_dof_max_velocities=[base['velocity_limit']]*6)
            return all(k in joints and np.allclose(joints[k], v, atol=1e-6, rtol=1e-4) for k,v in expected.items())
        team_ok = set(self.initial) == {0,1,2} and all(matches(r,v['joints']) for r,v in self.initial.items())
        usd_ok = False
        if self.overlay and 1 in self.children:
            child = self.children[1]
            expected = {child['dof_paths'][child['joint_names'].index(n)]+'.drive:angular:physics:'+a: (b,c)
                        for n,a,b,c in [('joint_2','maxForce',60,cfg['max_force'][1]),
                                        ('joint_3','maxForce',30,cfg['max_force'][2]),
                                        ('joint_4','stiffness',math.radians(200),math.radians(cfg['kp'][3]))]}
            props = self.overlay['properties']
            usd_ok = len(props)==3 and set(expected)=={p['path'] for p in props} and all(
                p['strongest_layer']==self.overlay['session'] and
                np.allclose([p['before'],p['after']],expected[p['path']],rtol=1e-6) for p in props)
        phases = [c['phase'] for c in self.checkpoints]
        persistence = (self.first_intent is not None and phases[:2]==['park_takeover','before_first_submit']
                       and self.checkpoints[1]['seq'] < self.first_intent['seq']
                       and self.checkpoints[1]['clock'] == self.first_intent['clock']
                       and all(c['raw_verified'] and matches(1,c['values']) for c in self.checkpoints))
        if self.first_intent and not (team_ok and usd_ok and persistence and not self.d1_events):
            self.errors.append('C1 team or A2 entry identity mismatch')
        if self.pose and phases != ['park_takeover','before_first_submit','pose_reached']:
            self.errors.append('Missing positioned C1 parameter observation')
        self.result['c1'] = dict(overlay=self.overlay, usd_verified=bool(usd_ok), initial=self.initial,
            children=self.children, team_verified=team_ok, checkpoints=self.checkpoints, d1_events=self.d1_events,
            persistence_verified=persistence, arm=self.arm, first_intent=self.first_intent, boundaries=self.boundaries,
            committed=self.count, max_committed_gap_rad=self.maximum.tolist(), max_at=self.maximum_at,
            last_commit=self.commit, last_proposal=self.proposal, last_sample=self.sample, pose=self.pose,
            last_feedback=self.feedback)
