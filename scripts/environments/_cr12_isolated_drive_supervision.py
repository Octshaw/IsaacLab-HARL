"""N25 adapter for the existing owned-process supervisor; no process framework."""
import json
import hashlib
from pathlib import Path
import numpy as np
import _cr12_isolated_drive_probe as contract
ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_isolated_drive_probe.py'
REQUIRED={ENTRY,'scripts/environments/_cr12_isolated_drive_probe.py',
    'scripts/environments/_cr12_isolated_drive_supervision.py','scripts/environments/supervise_cr12_isolated_drive_probe.py',
    'scripts/environments/_cr12_fabric_off_execution_contract.py','scripts/environments/_cr12_role_aware_closeout.py',
    'scripts/environments/_cr12_fabric_intervention.py','scripts/environments/_cr12_fabric_initialization.py',
    'scripts/environments/_cr12_fabric_off_target_runtime.py'}
def validate_frozen(frozen,*,index=None,experiment=None):
    condition=frozen.get('experiment',contract.BASELINE)
    selected=contract.select_contract(condition)
    if experiment is not None:assert condition==experiment,'CLI condition differs from frozen experiment'
    if condition==contract.ZERO_GRAVITY:assert frozen['experiment_manifest']==contract.experiment_manifest(condition)
    assert frozen['candidate']==selected.CANDIDATE and frozen['case_id']==frozen['run_role']==contract.CASE
    assert frozen['attempt_index']==1 and index in (None,1) and frozen['limits']==contract.LIMITS
    assert frozen['cpu_checks_passed'] is True and frozen['protocol']==contract.protocol_manifest()
    assert frozen['scene_contract']==selected.scene_contract()
    assert len(frozen['v_ref'])==6 and frozen['v_ref'][2]==0.04175305366516113
    assert frozen['v_ref_origin']['commit_physics']==3949 and frozen['v_ref_origin']['robot_id']==1
    assert frozen['v_ref_origin']['effective_physics']==3950
    assert frozen['v_ref']==frozen['v_ref_origin']['readbacks']['velocity']['values'][0]
    for group in ('direct_input_sha256','installed_source_sha256','asset_sha256','cpu_evidence_sha256'):
        for name,digest in frozen[group].items():
            p=Path(name);p=p if p.is_absolute() else ROOT/p
            assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
    return True
def admit_case(index,frozen,state,*,shared):
    assert index==1 and not state,'Isolated experiment authorizes one App including constructor failure'
    validate_frozen(frozen,index=index)
def same_execution(left,right):return left['direct_input_sha256']==right['direct_input_sha256']
def outcome(entry,outer):
    passed=outer.get('advance_allowed') is True
    return dict(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',milestone_state='MILESTONE_STOP',
        milestone_stop_required=True,milestone_reason='isolated_unique_attempt_consumed',
        init_qualification=False,target_pose_protocol_qualification=False,
        original_r1_qualified=False,d1_qualified=False,original_r1_qualification=False,original_d1_qualification=False)

def numerical_review(attempt):
    """One short-record independent computation, never the source controller."""
    path=Path(attempt)/'independent_drive_review.json'
    if path.exists():return json.loads(path.read_text(encoding='utf-8'))
    result=dict(verified=False,complete=False,errors=[],scope='CURRENT_ISOLATED_ATTEMPT_ONLY',
        proxy_label='DIAGNOSTIC_PROXY_NOT_ACTUAL_DRIVE_TORQUE',saturation='UNKNOWN')
    try:
        frozen=json.loads((Path(attempt)/'preflight.json').read_text(encoding='utf-8'))
        rows=[json.loads(line) for line in (Path(attempt)/'probe_trace.jsonl').read_text(encoding='utf-8').splitlines()]
        pre=[r for r in rows if r['event']=='physics_pre'];post=[r for r in rows if r['event']=='physics_post']
        assert [r['clock']['post_count'] for r in post]==list(range(1,len(post)+1))
        assert len(pre)==len(post)<=722
        commits=[r for r in rows if r['event']=='isolated_target_commit']
        boundaries=[r for r in rows if r['event']=='isolated_boundary']
        assert boundaries
        byclock={tuple(r['transaction']['clock']):r['transaction'] for r in commits}
        assert len(byclock)==len(commits)
        last=None;derived=[];phases=dict(A=0,B=0,C=0)
        assert boundaries[0]['clock'][0]<=2
        q0=np.asarray(boundaries[0]['active']['position'],dtype=np.float32)
        v0=np.asarray(boundaries[0]['active']['velocity'],dtype=np.float32)
        # Independent scalar construction, not the runtime Sequence implementation.
        import math
        cumulative=0.;expected=[(q0,v0,'A') for _ in range(120)];previous=q0
        for n in range(1,481):
            w=(1-math.cos(math.pi*n/120))/2 if n<=120 else (1. if n<=360 else (1+math.cos(math.pi*(n-360)/120))/2)
            cumulative+=w
            q=(q0.astype(float)+np.asarray(frozen['v_ref'])*(cumulative/120)).astype(np.float32)
            v=((q.astype(float)-previous.astype(float))*120).astype(np.float32)
            expected.append((q,v,'B'));previous=q
        expected.extend([(previous,np.zeros(6,np.float32),'C') for _ in range(120)])
        for index,commit in enumerate(commits):
            tx=commit['transaction'];q,v,_=expected[index]
            assert tx['generation_before']==index and tx['generation_after']==index+1
            ids=tx['joint_ids']
            assert np.array_equal(np.asarray(tx['position'])[0,ids],q)
            assert np.array_equal(np.asarray(tx['velocity'])[0,ids],v)
        for row in boundaries:
            q=np.asarray(row['q']);dq=np.asarray(row['dq']);active=row['active']
            qt=np.asarray(active['position']);vt=np.asarray(active['velocity'])
            p=row['target_readbacks'];assert np.array_equal(p['position']['values'][0],qt) and np.array_equal(p['velocity']['values'][0],vt)
            fd=None
            if last:
                assert row['clock'][0]==last['clock'][0]+1
                tx=byclock[tuple(last['clock'])]
                assert active['commit_clock']==last['clock'] and tx['committed']
                assert np.array_equal(tx['position'][0],qt) and np.array_equal(tx['velocity'][0],vt)
                assert np.array_equal(tx['readbacks']['position']['values'][0],qt)
                assert np.array_equal(tx['readbacks']['velocity']['values'][0],vt)
                fd=((q-np.asarray(last['q']))/(row['clock'][1]-last['clock'][1])).tolist()
                phases[row['phase']]+=1
                assert row['phase']==expected[len(derived)-1][2]
            eq=qt-q;ev=vt-dq
            derived.append(dict(clock=row['clock'],phase=row['phase'],q3=float(q[2]),dq3=float(dq[2]),
                qt3=float(qt[2]),vt3=float(vt[2]),eq3=float(eq[2]),ev3=float(ev[2]),
                fd3=None if fd is None else fd[2],previous_dq3=None if last is None else last['dq'][2],
                proxy3=float(2000*eq[2]+166*ev[2]),source_sequence=row['journal_sequence']))
            last=row
        result.update(verified=True,complete=phases==dict(A=120,B=480,C=120),phases=phases,
            physics_completed=len(post),boundaries=len(boundaries),commits=len(commits),derived=derived,
            last_source=next((r for r in reversed(rows) if r['event']=='isolated_source'),None))
    except Exception as e:result['errors'].append(repr(e))
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def completion_checks(entry,outer,attempt,*,shared):
    from _cr12_role_aware_closeout import summarize_closeout
    attempt=Path(attempt);review=numerical_review(attempt)
    frozen=json.loads((attempt/'preflight.json').read_text(encoding='utf-8'))
    roles=[json.loads(x) for x in (attempt/'process_roles.jsonl').read_text(encoding='utf-8').splitlines()]
    checks=dict(numerical_review=review['verified'],sequence_complete=review['complete'],
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True,
        no_source_failure=(entry.get('runtime') or {}).get('first_failure') is None and not entry.get('failures'),
        diagnostic_closed=(entry.get('tracking_diagnostic_closeout') or {}).get('closed') is True)
    facts=summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()))
    return dict(checks=checks,protocol_records=review,native_capture_audit=dict(scope='NOT_REQUESTED'),role_aware_closeout=facts)
