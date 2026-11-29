"""Freeze one authorized isolated trial and launch it in the existing Windows Job."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from _cr12_mobile_base import se2_pose
from _cr12_reselected_control import arc_steps, BRIDGE_STEPS, SETTLE_STEPS
from _cr12_standard_joint_servo import CONFIG,settings
from _cr12_surface_contract import frozen
from run_cr12_standard_servo import ServoFixture,camera

ROOT=camera.ROOT
GROUP=ROOT/'logs/scan_assignment/s2_b_r3_standard_servo'
R1=GROUP.parent/'s2_b_r1_tracking'
ENTRY=Path(__file__).with_name('run_cr12_standard_servo.py')


def measured(step):
    with np.load(R1/'r1_aligned.npz') as z:
        index=int(np.where(z['physics']==step)[0].item())
        sequence=int(z['source_seq'][index])
        q=z['q'][index]
    # The compact arrays omit the carrier pose and COM velocity. Seek only the
    # authenticated sample by its monotonic sequence in the original journal.
    journal=GROUP.parent/'s2_b_assigned/attempt_01/episode_000/probe_trace.jsonl'
    with journal.open('rb') as stream:
        lo,hi=0,journal.stat().st_size
        while hi-lo>300000:
            middle=(lo+hi)//2
            stream.seek(middle)
            stream.readline()
            pos=stream.tell()
            if json.loads(stream.readline())['journal_sequence']<sequence:
                lo=pos
            else:
                hi=middle
        stream.seek(lo)
        for line in stream:
            row=json.loads(line)
            if row['journal_sequence']>=sequence:
                break
    s=row['sample']
    assert row['journal_sequence']==sequence and row['event']=='mounted_native_sample' and row['robot_id']==1
    assert s['clock'][0]==step and np.array_equal(s['q'],q)
    return dict(q=s['q'],dq=s['dq'],root=s['root_pose'],root_com_velocity=s['root_com_velocity_w'],
                carrier=s['carrier']['pose'],source_clock=s['clock'],source_sequence=sequence)


def prepare(mode,folder,wall):
    r,t=(0,1) if mode=='second' else (1,2)
    c=ServoFixture(r,wall)
    k=3000 if mode=='local' else 0
    if r==1:
        data=measured(6616+k)
    else:
        transform=se2_pose(*c.scenario.station(r,t)).tolist()
        data=dict(q=[0.]*6,dq=[0.]*6,root=transform,carrier=transform,
                  root_com_velocity=[0.]*6,source='controlled frozen transport posture')
    data.update(standard_servo=True,robot_id=r,task_id=t,start_k=k,seed=c.scenario.endpoint_seeds[r,t].tolist()
                if isinstance(c.scenario.endpoint_seeds[r,t],np.ndarray) else c.scenario.endpoint_seeds[r,t],
                q_target=data['q'],v_target=[0.]*6)
    if k:
        data.update(window_steps=600,original_reference=json.loads((R1/'source.json').read_bytes())['arms']['1']['reference'])
    else:
        arc=arc_steps(np.array(data['q']),np.array(data['seed']))
        # Include the existing capture and OFF windows after full positioning.
        horizon=12*((arc+BRIDGE_STEPS+SETTLE_STEPS+600+240+11)//12)
        c=ServoFixture(r,wall,horizon)
    data['scanner']=c.scenario.world_goal(t).tolist()
    f=frozen(c,folder.parent)
    f.update(initial=data,mode=mode,servo_config=settings(),classification='CONTROLLED_INITIAL_STATE')
    paths=[Path(__file__),ENTRY,ENTRY.with_name('_cr12_standard_joint_servo.py'),Path(camera.__file__),CONFIG]
    f['direct_input_sha256'].update({p.resolve().relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    return f


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['local','full','second'])
    parser.add_argument('label')
    parser.add_argument('--wall',type=int,required=True)
    args=parser.parse_args()
    if Path(args.label).name!=args.label or args.label in ('.','..'):
        parser.error('Expected a unique attempt label')
    prior=list(GROUP.glob('*/attempt_01/preflight.json'))
    if len(prior)>=4 or any(not p.with_name('owner.json').exists() for p in prior):
        raise RuntimeError('Prior App still owned or isolated budget exhausted')
    dest=GROUP/args.label/'attempt_01'
    f=prepare(args.mode,dest,args.wall)
    f['disk_free_bytes']=shutil.disk_usage(ROOT).free
    camera.run_owned(f,dest,0.,ENTRY,args.wall)


if __name__=='__main__':
    main()
