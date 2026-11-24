"""R4 evidence joined to the existing single-pass M2-A reviewer."""
from _cr12_m2_a_representative import RepresentativeEvidence
from _cr12_r4_d1_representative import BASE, D1, NAMES


class D1Evidence(RepresentativeEvidence):
    def __init__(self, folder):
        super().__init__(folder)
        self.drive = []
        self.getters = {}
        self.children = {}
        self.arm_start = self.first_intent = self.last_feedback = self.positioned = None
        self.at_4029 = {}
        self.final_sample = self.previous_command = self.final_proposal = None
        self.force_checks = []
        self.stages = []

    def consume(self, row, ref):
        super().consume(row, ref)
        event, robot, seq = row['event'], row.get('robot_id'), ref['journal_sequence']
        if event == 'mounted_adapter_identity':
            self.children[robot] = row['identity']['articulation']
        elif event == 'mounted_native_getter' and row.get('scope') == 'articulation':
            api = row['api']
            if api == 'get_dof_max_forces':
                self.getters[robot] = (seq, row['after_clock'], row['packet']['values'])
            elif robot == 1 and row['before_clock'][0] == 4029 and api in (
                    'get_dof_position_targets', 'get_dof_velocity_targets'):
                self.at_4029.setdefault(api, dict(seq=seq, values=row['packet']['values']))
        elif event in ('r4_drive_transaction', 'r4_drive_persistence'):
            self.drive.append(row)
            if event == 'r4_drive_transaction':
                self.stages.append(row['stage'])
            for kind in ('before', 'after', 'team'):
                if kind not in row:
                    continue
                checks = []
                for child in row[kind]:
                    r = child['robot']
                    native = self.children[r]
                    named = [native['joint_names'].index(n) for n in NAMES]
                    index = native['prim_paths'].index(f'/World/CR12_{r}/agv')
                    getter_seq, clock, values = self.getters[r]
                    expected = D1 if r == 1 and kind != 'before' else BASE
                    checks.append(getter_seq < seq and clock == child['clock'] and child['view'] == native['native_view_id']
                                  and child['path'] == native['prim_paths'][index] and index == child['instance']
                                  and named == child['joint_indices'] and values == child['native']
                                  and [values[index][j] for j in named] == child['nm'] == expected)
                self.force_checks.append(dict(kind=kind, seq=seq, verified=checks == [True]*3))
        elif robot == 1:
            e = row.get('evidence', {})
            if event == 'm2_arm_started':
                self.arm_start = row
            elif event == 'arm_positioning_intent' and self.first_intent is None:
                self.first_intent = dict(seq=seq, clock=e['clock'], command=e['command_id'])
            elif event == 'mounted_native_sample':
                self.final_sample = dict(seq=seq, sample=row['sample'])
            elif event == 'arm_positioning_feedback':
                self.last_feedback = dict(seq=seq, **e)
                if e.get('historical_positioned') and self.positioned is None:
                    self.positioned = self.last_feedback
                if e['clock'][0] == 4029:
                    self.at_4029['feedback'] = self.last_feedback
            elif event == 'arm_positioning_proposal':
                self.final_proposal = dict(seq=seq, **e)
                if e['clock'][0] == 4029:
                    self.at_4029['candidate'] = self.final_proposal

    def finish(self):
        super().finish()
        success = (self.stages == ['WRITE_REQUESTED', 'WRITE_REQUESTED', 'BACKEND_SETTER_CALLED',
                                   'BACKEND_SETTER_RETURNED', 'POST_WRITE_READBACK_MATCHED']
                   and self.first_intent is not None and self.arm_start is not None
                   and self.drive[0]['generation'] == 0 and self.drive[4]['setter_calls'] == self.drive[4]['setter_returns'] == 1
                   and self.arm_start['journal_sequence'] < self.drive[0]['journal_sequence']
                   and self.drive[4]['journal_sequence'] < self.first_intent['seq']
                   and self.drive[0]['clock'] == self.drive[4]['clock'] == self.first_intent['clock']
                   and self.first_intent['command'] == 1 and all(check['verified'] for check in self.force_checks))
        if self.first_intent is not None and not success:
            self.errors.append('First target submitted without verified r1-only D1 transaction')
        self.result['r4'] = dict(transaction_verified=success, stages=self.stages, getter_checks=self.force_checks,
                                 drive=self.drive, arm_start=self.arm_start, first_intent=self.first_intent,
                                 at_4029=self.at_4029, positioned=self.positioned, last_feedback=self.last_feedback,
                                 final_sample=self.final_sample, final_proposal=self.final_proposal)
