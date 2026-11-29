"""Run one R3-R1 controlled scan with the existing isolated child and Job supervision."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import supervise_cr12_standard_servo as prior
from _cr12_standard_joint_servo import CONFIG,settings
from _cr12_surface_contract import frozen

GROUP=prior.GROUP.parent/'s2_b_r3_r1_camera_follow_second_trajectory'
HISTORY=prior.GROUP/'03_full/attempt_01'
START_K=5300


def read_source(sequence):
    with (HISTORY/'probe_trace.jsonl').open('rb') as stream:
        lo,hi=0,stream.seek(0,2)
        while hi-lo>300000:
            mid=(lo+hi)//2
            stream.seek(mid)
            stream.readline()
            pos=stream.tell()
            if json.loads(stream.readline())['journal_sequence']<sequence:
                lo=pos
            else:
                hi=mid
        stream.seek(lo)
        for line in stream:
            row=json.loads(line)
            if row['journal_sequence']>=sequence:
                break
    assert row['event']=='mounted_native_sample' and row['journal_sequence']==sequence and row['robot_id']==1
    return row['sample']


def prepare(phase,folder,wall):
    if phase=='B':
        result=prior.prepare('second',folder,wall)
        result['initial']['station']=list(prior.ServoFixture(0,wall).scenario.station(0,1))
    else:
        archive=json.loads((HISTORY/'preflight.json').read_bytes())
        ref=json.loads((HISTORY/'independent_servo_review.json').read_bytes())['reference']
        with (HISTORY/'servo.jsonl').open('rb') as stream:
            feedback=next(r for r in map(json.loads,stream) if r['kind']=='feedback' and r['step']==START_K+1)
        s=read_source(feedback['source_ref']['journal_sequence'])
        assert s['clock'][0]==START_K+1 and np.array_equal(s['q'],feedback['q'])
        data=dict(archive['initial'],q=s['q'],dq=s['dq'],root=s['root_pose'],carrier=s['carrier']['pose'],
            root_com_velocity=s['root_com_velocity_w'],source_clock=s['clock'],source_sequence=feedback['source_ref']['journal_sequence'],
            source=str(HISTORY.relative_to(prior.ROOT)),q_target=s['q'],start_k=START_K,resume_to_scan=True,original_reference=ref)
        horizon=12*((ref['positioning_steps']-START_K+600+240+11)//12)
        result=frozen(prior.ServoFixture(1,wall,horizon),folder.parent)
        result.update(initial=data,mode='tail',servo_config=settings(),classification='CONTROLLED_RESTART_OF_VERIFIED_FULL_TRAJECTORY')
    result['initial']['observe_motion_mount']=True
    sources=[Path(__file__),Path(prior.__file__),prior.ENTRY,prior.ENTRY.with_name('_cr12_standard_joint_servo.py'),Path(prior.camera.__file__),CONFIG]
    for p in sources:
        result['direct_input_sha256'][p.resolve().relative_to(prior.ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    result['disk_free_bytes']=shutil.disk_usage(prior.ROOT).free
    return result,sources


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=('A','B'))
    parser.add_argument('attempt',type=int)
    parser.add_argument('--wall',type=int,required=True)
    args=parser.parse_args()
    label=args.phase if args.attempt==1 else f'{args.phase}_repair_{args.attempt-1}'
    folder=GROUP/label/'attempt_01'
    result,sources=prepare(args.phase,folder,args.wall)
    # stage/attempt identity also distinguishes repeated runs in the child's request IDs
    snapshot=folder.parent/(folder.name+'_sources')
    snapshot.mkdir(parents=True,exist_ok=False)
    for p in sources:
        shutil.copyfile(p,snapshot/p.name)
    prior.camera.run_owned(result,folder,0.,prior.ENTRY,args.wall)
