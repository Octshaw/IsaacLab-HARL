"""Task-local process roles and closeout facts; pure Python, no process launch."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import ntpath
import re

CORE='CORE'
AUXILIARY='AUXILIARY'
UNKNOWN='UNKNOWN'
CORE_OBSERVATION_SCHEMA='cr12_core_exit_observation_v2'
CORE_SNAPSHOT_KEYS=('pid','creation_filetime','ownership','actual_exit_code','role',
    'image_path','image_sha256','parent_pid','command_line')
HELPER_PATHS={
    'ngx_update':'C:/Windows/System32/DriverStore/FileRepository/nvle.inf_amd64_e558d6817454b223/nvngx_update.exe',
    'conhost':'C:/Windows/System32/conhost.exe'}
HELPER_PURPOSES={'ngx_update':'nvidia_ngx_driver_updater','conhost':'console_host_of_verified_ngx_updater'}


def closeout_policy():
    return dict(schema='cr12_role_aware_closeout_v1',core_wait_s=55,helper_grace_s=10,closing_s=60,
        core_exit='natural_zero_only',unknown_exit='natural_zero_only',
        auxiliary_reclaim='owned_identity_verified_after_core_zero_and_sealed_stop',
        classifier='exact_helper_image_hash_command_and_owned_parent_identity_v1',
        first_discovery_record=True,preserve_all_identities=True,old_all_natural_gate_unchanged=True)


def core_snapshot_records(records,identities):
    """Copied held-handle facts with the already established role, never PID lookup."""
    return [dict({key:row.get(key) for key in CORE_SNAPSHOT_KEYS},
        role=identities.get(row['pid'],{}).get('role',UNKNOWN))
        for row in sorted(records,key=lambda value:value['pid'])]


def core_snapshot_sha256(records):
    return hashlib.sha256(json.dumps(records,sort_keys=True,separators=(',',':'),
        allow_nan=False).encode('utf-8')).hexdigest()


def normalize_path(value):
    value=str(value or '').replace('/','\\')
    for prefix in ('\\??\\','\\\\?\\'):
        if value.startswith(prefix):value=value[len(prefix):]
    return ntpath.normcase(ntpath.normpath(value))


def validate_policy(policy,helper_images):
    if policy!=closeout_policy():raise ValueError('Unknown role-aware closeout policy')
    if type(helper_images) is not dict or set(helper_images)!=set(HELPER_PATHS):
        raise ValueError('Exactly two directly audited helper images are required')
    for key,row in helper_images.items():
        if (type(row) is not dict or set(row)!={'path','sha256','purpose'}
                or normalize_path(row['path'])!=normalize_path(HELPER_PATHS[key])
                or row['purpose']!=HELPER_PURPOSES[key]
                or not re.fullmatch('[0-9a-f]{64}',str(row['sha256']))):
            raise ValueError('Helper path, purpose or immutable image hash differs: '+key)


def _command_image_matches(row):
    command=row.get('command_line')
    if not isinstance(command,str) or not command.strip() or command=='UNKNOWN':return False
    command=command.strip()
    token=command.split('"',2)[1] if command.startswith('"') and '"' in command[1:] else command.split()[0]
    image=normalize_path(row.get('image_path'))
    return normalize_path(token)==image or normalize_path(token)==ntpath.basename(image)


def classify(row,identities,*,launch_pid,target_pid,helper_images):
    """An unknown role is conservative; liveness is never a classification input."""
    evidence=dict(image_path=row.get('image_path'),image_sha256=row.get('image_sha256'),
        command_line=row.get('command_line'),parent_pid=row.get('parent_pid'))
    pid=row.get('pid');born=row.get('creation_filetime')
    if (type(pid) is not int or type(born) is not int or born<=0
            or row.get('ownership')!='verified_same_attempt_job'):
        return UNKNOWN,'unverified_owned_identity',evidence
    if pid==launch_pid:return CORE,'created_launch_control',evidence
    if pid==target_pid:return CORE,'runtime_target_identity',evidence
    parent=identities.get(row.get('parent_pid'))
    if parent and type(parent.get('creation_filetime')) is int and parent['creation_filetime']<born:
        evidence['parent_identity']=dict(pid=parent['pid'],creation_filetime=parent['creation_filetime'],role=parent['role'])
    else:
        return UNKNOWN,'parent_identity_not_established',evidence
    image=normalize_path(row.get('image_path'))
    known_controls={'d:\\miniconda3\\scripts\\conda.exe','d:\\miniconda3\\python.exe',
        'c:\\windows\\system32\\cmd.exe','c:\\windows\\system32\\windowspowershell\\v1.0\\powershell.exe',
        'c:\\windows\\system32\\chcp.com','c:\\isaacenvs\\isaac45_harl\\python.exe'}
    if parent['role']==CORE and image in known_controls:
        return CORE,'owned_launch_or_execution_control_chain',evidence
    if not _command_image_matches(row):return UNKNOWN,'helper_command_identity_unavailable_or_different',evidence
    for key,spec in helper_images.items():
        if image!=normalize_path(spec['path']) or row.get('image_sha256')!=spec['sha256']:continue
        if key=='ngx_update' and parent['pid']==target_pid and parent['role']==CORE:
            return AUXILIARY,HELPER_PURPOSES[key],evidence
        if key=='conhost' and parent['role']==AUXILIARY and parent.get('purpose')==HELPER_PURPOSES['ngx_update']:
            return AUXILIARY,HELPER_PURPOSES[key],evidence
    return UNKNOWN,'no_frozen_noncore_purpose',evidence


class RoleTracker:
    """Record discovery and only evidence-backed role revisions, never exit-based demotion."""
    def __init__(self,*,policy,helper_images,launch_pid=None,target_pid=None,record=lambda row:None,
            require_core_observation=False):
        validate_policy(policy,helper_images)
        self.policy=copy.deepcopy(policy);self.helper_images=copy.deepcopy(helper_images)
        self.launch_pid=launch_pid;self.target_pid=target_pid;self.record=record
        self.identities={};self.errors=[];self.sequence=0;self.core_zero_at=None
        self.require_core_observation=require_core_observation
        self.core_observation_signature=None
        self.helper_eligible_since=None;self.helper_grace_start=None

    def _emit(self,row):
        self.sequence+=1;self.record(dict(row,role_sequence=self.sequence))

    def observe(self,row,now):
        row=copy.deepcopy(row);pid=row['pid'];old=self.identities.get(pid)
        identity_keys=('pid','creation_filetime','image_path','image_sha256','parent_pid','command_line')
        if old is not None:
            if any(old.get(k)!=row.get(k) for k in identity_keys):
                self.errors.append('PID or captured identity changed: '+str(pid))
                self._emit(dict(event='role_identity_rejected',pid=pid,observed_at=now,identity=row))
                raise ValueError(self.errors[-1])
            return
        role,purpose,evidence=classify(row,self.identities,launch_pid=self.launch_pid,target_pid=self.target_pid,helper_images=self.helper_images)
        row.update(role=role,purpose=purpose,role_evidence=evidence,first_discovered_at=now)
        self.identities[pid]=row
        self._emit(dict(event='role_discovered',observed_at=now,identity=copy.deepcopy(row)))
        self.refresh(now)

    def refresh(self,now,*,target_pid=None):
        if target_pid is not None:
            if self.target_pid not in (None,target_pid):raise ValueError('Second target identity')
            self.target_pid=target_pid
        for _ in range(len(self.identities)+1):
            changes=0
            for pid,row in self.identities.items():
                role,purpose,evidence=classify(row,self.identities,launch_pid=self.launch_pid,target_pid=self.target_pid,helper_images=self.helper_images)
                if (role,purpose)==(row['role'],row['purpose']):continue
                if row['role']!=UNKNOWN and role!=row['role']:
                    raise ValueError('Established process role cannot be demoted')
                previous=dict(role=row['role'],purpose=row['purpose'])
                row.update(role=role,purpose=purpose,role_evidence=evidence)
                self._emit(dict(event='role_evidence_update',observed_at=now,previous=previous,
                    reason='new_owned_parent_or_runtime_target_identity',identity=copy.deepcopy(row)))
                changes+=1
            if not changes:break

    def observe_core_exit(self,records,*,now,closing_at,run_identity,snapshot_identity,forced_pids=()):
        """Record actual aggregate observation independently of simulation cleanup.

        The caller must sample now after its real held-handle snapshot returns.
        A late observation is retained as late; it never backdates a process exit.
        """
        if closing_at is None:return dict(observed=False,reason='CLOSING_ORIGIN_UNKNOWN')
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in (now,closing_at)) or now<closing_at:
            return dict(observed=False,reason='INVALID_OBSERVATION_CLOCK')
        bypid={row['pid']:row for row in records}
        if len(bypid)!=len(records) or set(bypid)!=set(self.identities) or self.errors:
            return dict(observed=False,reason='IDENTITY_SET_INCOMPLETE')
        snapshot=core_snapshot_records(records,self.identities)
        core=[row for row in snapshot if row['role']==CORE]
        signature=tuple((row['pid'],row['creation_filetime']) for row in core)
        if self.core_observation_signature!=signature:self.core_zero_at=None
        if not core or not {self.launch_pid,self.target_pid}<={row['pid'] for row in core}:
            return dict(observed=False,reason='CORE_SET_INCOMPLETE')
        for row in snapshot:
            saved=self.identities[row['pid']]
            if (row['ownership']!='verified_same_attempt_job' or any(row.get(key)!=saved.get(key)
                    for key in CORE_SNAPSHOT_KEYS if key not in ('actual_exit_code','role'))):
                return dict(observed=False,reason='HELD_IDENTITY_MISMATCH')
        if any(type(row['actual_exit_code']) is not int or row['actual_exit_code']!=0
                or row['pid'] in forced_pids for row in core):
            return dict(observed=False,reason='CORE_NOT_NATURAL_ZERO')
        if (type(run_identity) is not dict or set(run_identity)!=
                {'run_group','attempt_path','attempt_index','candidate'} or
                type(run_identity['attempt_index']) is not int or run_identity['attempt_index']<1 or
                any(type(run_identity[key]) is not str or not run_identity[key]
                    for key in ('run_group','attempt_path','candidate'))):
            return dict(observed=False,reason='RUN_IDENTITY_MISSING')
        if (type(snapshot_identity) is not dict or snapshot_identity.get('source')!='held_process_handles'
                or type(snapshot_identity.get('sequence')) is not int or snapshot_identity['sequence']<1
                or type(snapshot_identity.get('returned_at')) not in (int,float)
                or snapshot_identity.get('returned_at')!=now
                or snapshot_identity.get('sha256')!=core_snapshot_sha256(snapshot)):
            return dict(observed=False,reason='SNAPSHOT_IDENTITY_MISMATCH')
        if self.core_zero_at is not None and signature==self.core_observation_signature:
            return dict(observed=False,reason='UNCHANGED_CORE_SET_ALREADY_OBSERVED',observed_at=self.core_zero_at)
        self.core_zero_at=now;self.core_observation_signature=signature
        self._emit(dict(event='core_normal_exit_observed',schema=CORE_OBSERVATION_SCHEMA,
            observed_at=now,observation_time_kind='after_held_snapshot_return',
            run_identity=copy.deepcopy(run_identity),snapshot_identity=copy.deepcopy(snapshot_identity),
            snapshot_records=snapshot,core_exit_records=copy.deepcopy(core),pids=[row['pid'] for row in core],
            closing_at=closing_at,core_window_end=closing_at+self.policy['core_wait_s'],
            observed_in_window=now<=closing_at+self.policy['core_wait_s']))
        return dict(observed=True,observed_at=now,observed_in_window=now<=closing_at+self.policy['core_wait_s'])

    def reclaim_decision(self,records,*,now,closing_at,sealed_stop,helper_grace_source=None):
        if closing_at is None or not sealed_stop or self.errors:return dict(eligible=False,pids=[])
        bypid={r['pid']:r for r in records}
        if self.target_pid not in bypid or self.launch_pid not in bypid:return dict(eligible=False,pids=[])
        blockers=[pid for pid,r in self.identities.items() if r['role']!=AUXILIARY and bypid.get(pid,{}).get('actual_exit_code')!=0]
        if blockers:
            self.helper_eligible_since=None;self.helper_grace_start=None
            if not self.require_core_observation:self.core_zero_at=None
            return dict(eligible=False,pids=[],blockers=blockers)
        if self.core_zero_at is None:
            if self.require_core_observation:return dict(eligible=False,pids=[],reason='CORE_OBSERVATION_REQUIRED')
            self.core_zero_at=now
            self._emit(dict(event='core_normal_exit_observed',observed_at=now,pids=sorted(pid for pid,r in self.identities.items() if r['role']==CORE)))
        active=[pid for pid,r in self.identities.items() if r['role']==AUXILIARY and bypid.get(pid,{}).get('actual_exit_code')==259]
        extra={};origin=self.core_zero_at
        if self.require_core_observation:
            # The independent CORE observation is not the old helper grace
            # origin. Start only here, after the same sealed/all-nonAUX gates.
            # Keep the original early returns above, including their no-reset
            # behavior; only the original blockers branch resets this timer.
            if self.helper_eligible_since is None:
                source=(helper_grace_source() if helper_grace_source is not None
                    else dict(observed_at=now,entry_result_sha256=None))
                observed=source['observed_at']
                if type(observed) not in (int,float) or not math.isfinite(observed) or observed<now:
                    raise ValueError('Helper grace source clock must follow its source read')
                now=observed;self.helper_eligible_since=observed
                self.helper_grace_start=dict(event='helper_grace_started',schema='cr12_helper_grace_origin_v1',
                    role_sequence=self.sequence+1,observed_at=observed,helper_eligible_since=observed,
                    closing_at=closing_at,sealed_stop_evidence=sealed_stop,
                    entry_result_sha256=source.get('entry_result_sha256'),
                    nonaux_exit_records=[row for row in core_snapshot_records(records,self.identities)
                        if row['role']!=AUXILIARY])
                self._emit(copy.deepcopy(self.helper_grace_start))
            origin=self.helper_eligible_since
            extra=dict(helper_eligible_since=origin,
                helper_grace_start_role_sequence=self.helper_grace_start['role_sequence'],
                helper_grace_entry_result_sha256=self.helper_grace_start['entry_result_sha256'],
                nonaux_exit_records=[row for row in core_snapshot_records(records,self.identities)
                    if row['role']!=AUXILIARY])
        deadline=min(origin+self.policy['helper_grace_s'],closing_at+self.policy['core_wait_s'])
        return dict(eligible=bool(active) and now>=deadline,pids=active,core_zero_observed_at=self.core_zero_at,
            helper_deadline=deadline,**extra)


def source_cleanup_returned(entry):
    """Accept only the explicit private exit contract, never impersonate source return."""
    if entry.get('candidate') not in ('cr12_mounted_compact_closeout_v1',
            'cr12_mounted_identifiable_translation_v1', 'cr12_task_station_planar_motion_v1',
            'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
        return entry.get('source_on_shutdown_returned') is True
    value=entry.get('source_exit_cleanup') or {}
    preconditions=value.get('preconditions') or {}
    return bool(entry.get('source_on_shutdown_returned') == 'NOT_CALLED_PRIVATE_EXIT'
        and value.get('schema') == 'cr12_private_source_exit_v1'
        and value.get('mode') == 'IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF'
        and value.get('status') == 'RETURNED'
        and value.get('original_on_shutdown_called') is False
        and value.get('fabric_restore') == 'NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT'
        and all(value.get(key) is True for key in ('subscriptions_released', 'source_views_released',
            'tensor_restore_returned', 'tensor_api_released'))
        and preconditions.get('fabric_enabled') is False
        and all(preconditions.get(key) is True for key in ('simulation_stopped', 'owner_absent',
            'target_gate_closed', 'immediate_app_exit')))


def sealed_stop_evidence(entry):
    runtime=entry.get('runtime') or {};sealed=entry.get('sealed_probe') or {}
    return bool(sealed and isinstance(sealed.get('last_observed'),dict)
        and entry.get('simulation_stop_requested') is True and entry.get('simulation_stop_returned') is True
        and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
        and source_cleanup_returned(entry))


def validate_core_observation(event,*,outer,records,identities,policy,forced_pids):
    """Replay the new aggregate against final held identities, never an exit-time estimate."""
    if event.get('schema')!=CORE_OBSERVATION_SCHEMA:raise ValueError('Bound CORE observation schema missing')
    expected=outer.get('core_observation_run_identity')
    if not expected or event.get('run_identity')!=expected:raise ValueError('CORE observation run or attempt differs')
    if type(event['run_identity'].get('attempt_index')) is not int:
        raise ValueError('CORE observation attempt index type differs')
    snapshot=event.get('snapshot_records');identity=event.get('snapshot_identity') or {}
    if (type(snapshot) is not list or len({r['pid'] for r in snapshot})!=len(snapshot)
            or {r['pid'] for r in snapshot}!=set(identities)
            or identity.get('source')!='held_process_handles'
            or type(identity.get('sequence')) is not int or identity['sequence']<1
            or type(identity.get('returned_at')) not in (int,float)
            or identity.get('sha256')!=core_snapshot_sha256(snapshot)):
        raise ValueError('CORE held snapshot identity is incomplete or changed')
    final={row['pid']:row for row in records}
    for row in snapshot:
        for key in CORE_SNAPSHOT_KEYS:
            if key=='actual_exit_code':continue
            expected_value=identities[row['pid']].get('role') if key=='role' else final[row['pid']].get(key)
            if row.get(key)!=expected_value:raise ValueError('CORE held snapshot differs from final identity: '+key)
    core=[row for row in snapshot if row['role']==CORE]
    if (not core or event.get('core_exit_records')!=core or event.get('pids')!=[row['pid'] for row in core]
            or any(type(row['actual_exit_code']) is not int or row['actual_exit_code']!=0
                or row['pid'] in forced_pids for row in core)):
        raise ValueError('CORE aggregate lacks the exact natural-zero set')
    closing=outer.get('closeout_started_elapsed_s');observed=event.get('observed_at')
    if (any(type(v) not in (int,float) or not math.isfinite(v) for v in (closing,observed))
            or observed<closing or identity.get('returned_at')!=observed
            or event.get('observation_time_kind')!='after_held_snapshot_return'
            or event.get('closing_at')!=closing
            or event.get('core_window_end')!=closing+policy['core_wait_s']
            or event.get('observed_in_window') is not (observed<=closing+policy['core_wait_s'])):
        raise ValueError('CORE observation time or original closing window differs')


def summarize_closeout(entry,outer,records,role_events,*,policy,helper_images,experiment_pass,
        expected_run_identity=None):
    """Offline replay keeps source roles, force requests and actual exit facts separate."""
    errors=[];identities={};core_observed=[];core_observation_roles=[];decisions=[]
    grace_starts={};decision_roles={}
    try:
        validate_policy(policy,helper_images)
        if [r['role_sequence'] for r in role_events]!=list(range(1,len(role_events)+1)):
            raise ValueError('Incomplete first-discovery role journal')
        for event in role_events:
            if event['event']=='core_normal_exit_observed':
                core_observed.append(event);core_observation_roles.append(copy.deepcopy(identities));continue
            if event['event']=='helper_grace_started':
                grace_starts[event['role_sequence']]=(event,copy.deepcopy(identities));continue
            if event['event']=='helper_reclaim_decision':
                decisions.append(event);decision_roles[event['role_sequence']]=copy.deepcopy(identities);continue
            if event['event'] not in ('role_discovered','role_evidence_update'):raise ValueError('Rejected role identity exists')
            row=event['identity'];pid=row['pid'];prior=identities.get(pid)
            if event['event']=='role_discovered' and prior is not None:raise ValueError('Identity was rediscovered')
            if prior is not None and (prior['creation_filetime']!=row['creation_filetime'] or
                    (prior['role']!=UNKNOWN and prior['role']!=row['role'])):raise ValueError('Role demotion or PID reuse')
            identities[pid]=row
        if set(identities)!={r['pid'] for r in records}:raise ValueError('Registry identities and role journal differ')
        for record in records:
            row=identities[record['pid']]
            for key in ('creation_filetime','image_path','image_sha256','parent_pid','command_line','ownership'):
                if row.get(key)!=record.get(key):raise ValueError('Role and held-handle identity differ: '+key)
            role,purpose,_=classify(row,identities,launch_pid=outer.get('conda_pid'),target_pid=outer.get('target_pid'),helper_images=helper_images)
            if (row['role'],row['purpose'])!=(role,purpose):raise ValueError('Role is unsupported by frozen identity rules')
    except (ValueError,KeyError,TypeError) as exc:errors.append(str(exc))
    bypid={r['pid']:r for r in records};forces=outer.get('force_events') or []
    requests=[r for r in forces if r.get('event')=='request']
    forced_pids={r['pid'] for r in requests}
    if outer.get('wait_policy')=='fixed_5s_active_scope_v1' or any(
            event.get('schema')==CORE_OBSERVATION_SCHEMA for event in core_observed):
        try:
            if not core_observed:raise ValueError('Required independent CORE observation missing')
            if (outer.get('wait_policy')=='fixed_5s_active_scope_v1' and expected_run_identity is None
                    or expected_run_identity is not None and
                    outer.get('core_observation_run_identity')!=expected_run_identity):
                raise ValueError('CORE observation lacks external run and attempt binding')
            previous_stamp=None;previous_sequence=0
            for event,contemporaneous in zip(core_observed,core_observation_roles):
                if event.get('schema')!=CORE_OBSERVATION_SCHEMA:
                    if outer.get('wait_policy')=='fixed_5s_active_scope_v1':
                        raise ValueError('W5 cannot inherit an unbound historical CORE observation')
                    continue
                validate_core_observation(event,outer=outer,records=records,
                    identities=contemporaneous,policy=policy,forced_pids=forced_pids)
                stamp=event['observed_at'];sequence=event['snapshot_identity']['sequence']
                if previous_stamp is not None and stamp<previous_stamp or sequence<=previous_sequence:
                    raise ValueError('CORE observation source order differs')
                previous_stamp,previous_sequence=stamp,sequence
            latest=core_observed[-1]
            final_core={(row['pid'],row['creation_filetime']) for row in identities.values() if row['role']==CORE}
            if {(row['pid'],row['creation_filetime']) for row in latest.get('core_exit_records',[])}!=final_core:
                raise ValueError('Current CORE set has no independent observation')
        except (ValueError,KeyError,TypeError) as exc:errors.append(str(exc))
    core=[r for r in records if identities.get(r['pid'],{}).get('role')==CORE]
    unknown=[r for r in records if identities.get(r['pid'],{}).get('role')==UNKNOWN]
    auxiliaries=[r for r in records if identities.get(r['pid'],{}).get('role')==AUXILIARY]
    core_pass=bool(core) and {outer.get('target_pid'),outer.get('conda_pid')}<={r['pid'] for r in core} \
        and all(type(r.get('actual_exit_code')) is int and r['actual_exit_code']==0 and r['pid'] not in forced_pids for r in core)
    closing=outer.get('closeout_started_elapsed_s')
    observed=core_observed[-1].get('observed_at') if core_observed else None
    core_timing=(type(closing) in (int,float) and type(observed) in (int,float)
        and math.isfinite(closing) and math.isfinite(observed)
        and closing<=observed<=closing+policy['core_wait_s'])
    core_pass=core_pass and core_timing
    unknown_pass=all(r.get('actual_exit_code')==0 and r['pid'] not in forced_pids for r in unknown)
    helper_forces=[r for r in requests if r['pid'] in {v['pid'] for v in auxiliaries}]
    helper_force_ok=all(r.get('reason')=='role_aware_auxiliary_reclaim' for r in helper_forces)
    def nonaux_zero_binds(saved,context):
        try:
            expected={pid:row for pid,row in context.items() if row['role']!=AUXILIARY}
            if len(saved)!=len(expected) or {row['pid'] for row in saved}!=set(expected):return False
            for row in saved:
                identity=expected[row['pid']]
                if (type(row.get('actual_exit_code')) is not int or row['actual_exit_code']!=0
                        or row.get('ownership')!='verified_same_attempt_job'
                        or any(row.get(key)!=identity.get(key) for key in CORE_SNAPSHOT_KEYS
                            if key!='actual_exit_code')):return False
            return True
        except (KeyError,TypeError):return False
    def helper_origin(decision):
        """Modern CORE time and original joint-qualified helper time are distinct."""
        if core_observed[-1].get('schema')!=CORE_OBSERVATION_SCHEMA:
            return decision.get('core_zero_observed_at')
        sequence=decision.get('helper_grace_start_role_sequence')
        if type(sequence) is not int or sequence not in grace_starts:return None
        start,context=grace_starts[sequence];origin=start.get('helper_eligible_since')
        prior=[key for key in grace_starts if key<decision['role_sequence']]
        if (not prior or sequence!=max(prior) or start.get('schema')!='cr12_helper_grace_origin_v1'
                or type(origin) not in (int,float) or not math.isfinite(origin)
                or type(closing) not in (int,float) or not math.isfinite(closing)
                or type(start.get('observed_at')) not in (int,float)
                or start.get('observed_at')!=origin or start.get('sealed_stop_evidence') is not True
                or start.get('closing_at')!=closing or origin<closing
                or decision.get('helper_eligible_since')!=origin
                or not start.get('entry_result_sha256')
                or start['entry_result_sha256']!=decision.get('entry_result_sha256')
                or start['entry_result_sha256']!=decision.get('helper_grace_entry_result_sha256')
                or not nonaux_zero_binds(start.get('nonaux_exit_records') or [],context)
                or not nonaux_zero_binds(decision.get('nonaux_exit_records') or [],
                    decision_roles[decision['role_sequence']])):return None
        preceding_core=[event for event in core_observed if event['role_sequence']<sequence]
        if not preceding_core or origin<preceding_core[-1]['observed_at']:return None
        return origin
    def decision_binds(request):
        for decision in decisions:
            if request['pid'] not in decision.get('pids',[]):continue
            if not core_observed:continue
            if any(type(value) not in (int,float) or not math.isfinite(value) for value in (
                    decision.get('observed_at'),decision.get('closing_at'),decision.get('core_zero_observed_at'),
                    decision.get('helper_deadline'),request.get('elapsed_seconds'))):continue
            try:origin=helper_origin(decision)
            except (KeyError,TypeError,ValueError):continue
            if origin is None:continue
            if (decision.get('sealed_stop_evidence') is not True or not core_observed
                    or not decision.get('entry_result_sha256')
                    or decision['entry_result_sha256']!=outer.get('entry_result_sha256')
                    or decision.get('core_zero_observed_at')!=core_observed[-1]['observed_at']
                    or decision.get('helper_deadline')!=min(origin+policy['helper_grace_s'],
                        decision['closing_at']+policy['core_wait_s'])
                    or decision.get('closing_at')!=outer.get('closeout_started_elapsed_s')
                    or not (max(origin,decision['core_zero_observed_at'],decision['helper_deadline'])<=decision['observed_at']<=request['elapsed_seconds'])
                    or request['elapsed_seconds']>decision['closing_at']+policy['closing_s']):continue
            saved=decision.get('core_exit_records') or []
            if ({r['pid'] for r in saved}!={r['pid'] for r in core}
                    or any(r.get('actual_exit_code')!=0 for r in saved)
                    or any(bypid.get(r['pid'],{}).get('creation_filetime')!=r.get('creation_filetime') for r in saved)):
                continue
            return True
        return False
    helper_force_ok=helper_force_ok and all(decision_binds(r) for r in helper_forces)
    remainder_zero=bool(records) and outer.get('all_owned_processes_exited') is True \
        and outer.get('remaining_owned_pids')==[] and all(type(r.get('actual_exit_code')) is int and r['actual_exit_code']!=259 for r in records)
    helper_done=all(r.get('actual_exit_code')==0 or (r['pid'] in forced_pids and r.get('actual_exit_code')!=259) for r in auxiliaries)
    reliable=not errors and outer.get('force_record_complete') is True and outer.get('owned_process_identities_complete') is True \
        and not outer.get('unidentified_job_close') and outer.get('supervisor_errors')==[] and outer.get('timed_out') is False
    stop=sealed_stop_evidence(entry)
    resource_ok=reliable and core_pass and unknown_pass and helper_force_ok and helper_done and remainder_zero
    natural=resource_ok and not forced_pids and outer.get('forced_termination_any') is False \
        and all(r.get('actual_exit_code')==0 for r in records)
    return dict(policy=policy['schema'],experiment_evidence_status='PASS' if experiment_pass else 'FAIL_OR_INCONCLUSIVE',
        simulation_stop_status='PASS' if stop else 'FAIL',core_exit_status='CORE_NATURAL_EXIT_PASS' if core_pass and reliable else 'FAIL',
        auxiliary_reclaim_status=('AUXILIARY_RECLAIMED_CONTROLLED' if helper_forces and helper_done and helper_force_ok else
            'AUXILIARY_NATURAL_EXIT' if helper_done and not helper_forces else 'UNRESOLVED'),
        owned_remainder_status='OWNED_REMAINDER_ZERO' if remainder_zero else 'NOT_ZERO',
        all_processes_natural_exit=natural,forced_termination_any=outer.get('forced_termination_any'),
        unknown_processes_natural_exit=unknown_pass,role_counts={CORE:len(core),AUXILIARY:len(auxiliaries),UNKNOWN:len(unknown)},
        errors=errors,resource_closeout_pass=resource_ok,advance_allowed=bool(experiment_pass and stop and resource_ok))
