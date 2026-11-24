"""Freeze one R8 candidate application and use the existing Windows Job owner."""
import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import run_cr12_full_arm_tuning as t
import supervise_cr12_j4_stiffness_probe as r6
from _cr12_isolated_drive_probe import CASE, LIMITS, scene_contract
from _cr12_role_aware_closeout import HELPER_PATHS, HELPER_PURPOSES

ROOT=t.scene.ROOT
PAIR=ROOT/'scripts/environments/configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json'
PRE=PAIR.parent/'pre/tuning'
C1=PAIR.with_name('cr12_full_arm_drive_tuned_r8_v1.json')
HERE=Path(__file__).resolve()
read=lambda p:json.loads(p.read_bytes())


def write(p,data):
    p.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf8')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def budget(dest):
    previous=[]
    for d in sorted(t.GROUP.glob('*/attempt_01')):
        if d.parent==dest:
            continue
        result=d/'supervisor_result.json'
        if result.exists():
            s=read(result)
            if s['process_created']:
                previous.append(float(s['elapsed_seconds']))
        elif (d/'command.json').exists():
            raise RuntimeError('Unreconciled earlier owned tree '+str(d))
    assert len(previous)<5
    return previous


def freeze(dest,arm,mode,cfg):
    assert not (dest/'attempt_01').exists()
    prior=budget(dest)
    remain=math.floor(1800-sum(prior))-4
    assert remain>0
    existing={read(p)['arm']:read(p)['settings'] for p in t.GROUP.glob('*/frozen.json')}
    if arm in existing:
        assert existing[arm]==cfg
    assert len(set(existing)|{arm})<=3
    ref=read(PRE/'r7_station_reference_v1.json'); pair=read(PAIR)['pairs'][0]
    old=read(PRE/'common.json')
    common=dict(old,root=ref['root'],carrier=ref['carrier'],q=ref['q_start'],
                q_target=ref['q_start'],source_clock=ref['source_clock'])
    q0=np.array(ref['q_start']);end=np.array(ref['q_endpoint_ik']);steps=ref['arc_steps']
    with (PRE/'nominal_arc.csv').open() as fd:
        torque=list(csv.DictReader(fd))
    cases=[]
    for label,idx in [('start',0)]+[(f'peak_J{i}',int(max(torque,key=lambda row:abs(float(row[f'hold_Nm_J{i}'])))['command'])) for i in (2,3,4)]+[('endpoint',steps)]:
        q=(q0+t.a2.smooth(idx/steps)*(end-q0)).tolist()
        cases.append(dict(name=label,arc_command=idx,q=q,target=q,steps=480))
    cases.append(dict(name='R6_4849',q=old['q'],target=old['q_target'],steps=720))
    mid=cases[2]['q']
    cases.extend([dict(name='T2',q=mid,target=mid,steps=360),dict(name='T3',q=mid,target=mid,steps=600,
                  amplitude=[0,.012,.014,0.00005,0,0])])
    inputs=read(PRE/'isolated_inputs_v1.json')
    f=inputs['contracts']
    def resolve_sdk(names):
        return {str(Path(sys.prefix)/name[4:]) if name.startswith('sdk/') else name:digest for name,digest in names.items()}
    f.update(case_id=CASE,run_role=CASE,attempt_index=1,scene_contract=scene_contract(),
             installed_source_sha256=resolve_sdk(inputs['installed_sha256']),asset_sha256=resolve_sdk(inputs['asset_sha256']),
             helper_images={key:dict(path=HELPER_PATHS[key],purpose=HELPER_PURPOSES[key],sha256=digest)
                            for key,digest in inputs['helper_sha256'].items()})
    f.update(run=dest.name,mode=mode,arm=arm,candidate=t.SCHEMA,settings=cfg,common=common,cases=cases,
             goal=ref['fixed_world_goal'],seed=pair['endpoint_seed'],prior_owned_wall=prior,
             limits=dict(LIMITS,owned_tree_s=remain,cumulative_tree_s=remain,total_physics=15500,
                         measurement_intervals=15498,protocol_callbacks=15500,playing_updates=35000,playing_s=remain),
             protocol=dict(mode=mode,controlled_initial_state=True),profile=dict(schema=t.SCHEMA,robots=1),
             recovery_reason=dict(kind='fresh_authorized_r8'),execution_conditions=dict(f['execution_conditions'],qualification_scope='R8 isolated tuning'))
    assert pair['world_goal_sha256']==ref['world_goal_sha256']
    assert np.allclose(t.official_wave(q0,np.ones(6)*.01,2)[0](0),q0-.01)
    t.validate(f)
    f['cpu_checks_passed']=True
    files=[ROOT/t.ENTRY,HERE,PAIR,C1,t.scene.PD_REFERENCE,PRE/'nominal_arc.csv',PRE/'common.json',
           PRE/'r7_station_reference_v1.json',PRE/'isolated_inputs_v1.json']
    names=set(inputs['repository_sources']) | {p.relative_to(ROOT).as_posix() for p in files}
    f['direct_input_sha256']={k:sha(ROOT/k) for k in sorted(names)}
    f['installed_source_sha256'][str(t.GAIN_SOURCE)]=sha(t.GAIN_SOURCE)
    dest.mkdir(parents=True,exist_ok=True);(dest/'repro').mkdir(exist_ok=True)
    write(dest/'repro/conditions.json',dict(cases=cases,common=common,settings=cfg))
    f['cpu_evidence_sha256']={(dest/'repro/conditions.json').relative_to(ROOT).as_posix():sha(dest/'repro/conditions.json')}
    owner=configure(f)
    u=str(owner.owned.SOURCE_CONFIG);f['installed_source_sha256'][u]=sha(u)
    owner._validate_common(f,1)
    write(dest/'frozen.json',f)
    return f


def completion(result,outer,attempt,*,shared):
    from _cr12_role_aware_closeout import summarize_closeout
    attempt=Path(attempt);f=read(attempt/'preflight.json')
    roles=[json.loads(line) for line in (attempt/'process_roles.jsonl').read_text().splitlines()]
    checks=dict(complete=(result.get('runtime') or {}).get('status')=='COMPLETE',inputs=outer.get('frozen_inputs_unchanged') is True)
    close=summarize_closeout(result,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=f['closeout_policy'],helper_images=f['helper_images'],experiment_pass=all(checks.values()))
    return dict(checks=checks,protocol_records=checks,native_capture_audit=dict(scope='NOT_REQUESTED'),role_aware_closeout=close)


def configure(f):
    c=t.selected(f);shared=r6.isolated_owner.configure(c.OUTPUT)
    shared.CANDIDATE=t.SCHEMA;shared.LIMITS=f['limits']
    shared.cumulative_tree_limit=lambda:f['limits']['owned_tree_s']
    def admit(index,frozen,state,*,shared):
        assert not state and index==1
        t.validate(frozen,index)
    helper=SimpleNamespace(ENTRY=t.ENTRY,REQUIRED=r6.old.REQUIRED|{t.ENTRY,HERE.relative_to(ROOT).as_posix()},
        contract=c,validate_frozen=t.validate,admit_case=admit,same_execution=r6.old.same_execution,
        outcome=r6.old.outcome,completion_checks=completion)
    shared.transfer_helpers=lambda candidate=None:helper
    return shared


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('arm',choices=['C1','C2','C3'])
    parser.add_argument('mode',choices=['screen','a2'])
    parser.add_argument('--settings',type=Path)
    args=parser.parse_args()
    dest=t.GROUP/args.run
    document=read(args.settings or C1)
    if (args.settings or args.arm=='C1') and 'candidate' in document and document['candidate']!=args.arm:
        parser.error('Selected candidate differs from settings file')
    cfg={key:document[key] for key in ('kp','kd','max_force')}
    f=freeze(dest,args.arm,args.mode,cfg)
    shared=configure(f);shared.prepare_attempt(1,f)
    assert budget(dest)==f['prior_owned_wall']
    raise SystemExit(shared.supervise(1))

