"""Counterexamples for independent copied Camera source/OFF/artifact review."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_arm_positioning_registration import NativeBarrier
import _cr12_hold_camera_supervision as review
from _cr12_camera_capture import save_rgba_png


def off_fixture():
    baseline=dict(stage_id=7,source_frame=100,source_time_numerator=1,source_time_denominator=1)
    off=dict(event='hold_camera_off_requested',journal_sequence=1,backend={'unique_product_event_count':3},
        evidence=dict(requested=True,updates_enabled=False,off_source_time_numerator=1,
            off_source_time_denominator=1,global_render_baseline=baseline))
    rows=[off]
    for i in range(1,31):
        token=dict(stage_id=7,source_frame=100+i,source_time_numerator=100+i,source_time_denominator=100)
        rows.append(dict(event='hold_camera_off_observation',journal_sequence=i+1,outer=i,
            evidence=dict(updates_enabled=False,independent_observer_active=True,
                opportunity_count=i,quiet_opportunities=i,confirmed=i>=30,
                render_opportunity=dict(outer=i,consumed=True,token=token,new_highest_tokens=1,
                    discarded_candidates=0,owned_unique_completions=3))))
    return rows,off


class HoldCameraSupervisionTests(unittest.TestCase):
    def test_phase_contexts_bind_dynamic_position_and_actual_off_final_boundaries(self):
        c0=1025;nP=3;clock=[c0+nP,(c0+nP)/120];feedback={'command_id':nP}
        context=lambda phase,p=None,o=None,f=None:dict(execution_phase=phase,positioned_at=p,
            hold_off_started_at=o,final_feedback_command_id=f)
        rows=[dict(event='execution_endpoint_state',clock={'post_count':c0}),
            dict(event='arm_positioning_sample',evidence=dict(phase='ARM_POSITIONING',
                phase_context=context('ARM_POSITIONING'),sample={'clock':clock},feedback=feedback)),
            dict(event='execution_endpoint_state',clock={'post_count':c0+nP}),
            dict(event='hold_camera_positioned',evidence=dict(arm_tick=nP,generation=nP,
                controller_id='CPU',clock=clock,feedback=feedback)),
            dict(event='arm_positioning_proposal',evidence={'phase_context':context('HOLD_CAPTURE',nP)}),
            dict(event='hold_camera_hold_off_started',clock={'post_count':c0+nP},
                evidence={'hold_off_started_at':nP}),
            dict(event='arm_positioning_sample',evidence=dict(phase='HOLD_OFF',
                phase_context=context('HOLD_OFF',nP,nP),sample={'clock':[c0+nP+1,(c0+nP+1)/120]})),
            dict(event='hold_camera_final_feedback_requested',pending={'command_id':nP+2}),
            dict(event='arm_positioning_sample',evidence=dict(phase='FINAL_FEEDBACK',
                phase_context=context('FINAL_FEEDBACK',nP,nP,nP+2),sample={'clock':[c0+nP+2,(c0+nP+2)/120]}))]
        rows=[dict(r,journal_sequence=i) for i,r in enumerate(rows,1)]
        tx=dict(positioned=True,positioned_at=nP,controller_id='CPU',transfer={'c0':c0})
        result=review.phase_checks(rows,tx);self.assertEqual(result['final_feedback_command_id'],5)
        for mode in ('old_phase','endpoint','controller','reanchor','off_clock','final'):
            with self.subTest(mode=mode):
                values=copy.deepcopy(rows)
                if mode=='old_phase':values[-1]['evidence']['phase']='ARM_POSITIONING'
                elif mode=='endpoint':values[2]['clock']['post_count']+=1
                elif mode=='controller':values[3]['evidence']['controller_id']='OTHER'
                elif mode=='reanchor':values[4]['evidence']['phase_context']['positioned_at']=2
                elif mode=='off_clock':values[5]['clock']['post_count']+=1
                else:values[-1]['evidence']['phase_context']['final_feedback_command_id']=6
                with self.assertRaises(ValueError):review.phase_checks(values,tx)

    def test_off_requires_unique_current_source_token_and_real_quiet(self):
        rows,off=off_fixture();result=review.off_checks(rows,off)
        self.assertTrue(result['confirmed']);self.assertEqual(result['opportunities'],30)
        for mode in ('stage','frame','time','clock_denominator','outer','counts','owned_completion','premature','discard'):
            with self.subTest(mode=mode):
                values=copy.deepcopy(rows);ev=values[-1]['evidence'];r=ev['render_opportunity']
                if mode=='stage':r['token']['stage_id']=8
                elif mode=='frame':r['token']['source_frame']=129
                elif mode=='time':r['token']['source_time_numerator']=0
                elif mode=='clock_denominator':r['token']['source_time_denominator']=0
                elif mode=='outer':r['outer']=29
                elif mode=='counts':ev['opportunity_count']=31
                elif mode=='owned_completion':r['owned_unique_completions']=4
                elif mode=='premature':values[2]['evidence']['confirmed']=True
                else:r['discarded_candidates']=1
                with self.assertRaises(ValueError):review.off_checks(values,off)

    def test_no_token_does_not_count_and_duplicate_outer_does_not_replay(self):
        rows,off=off_fixture();last=copy.deepcopy(rows[-1]);r=last['evidence']['render_opportunity']
        r.update(consumed=False,token=None,duplicate_outer=True)
        last['journal_sequence']+=1;rows.append(last)
        self.assertEqual(review.off_checks(rows,off)['opportunities'],30)
        rows[-1]['evidence']['quiet_opportunities']+=1
        with self.assertRaises(ValueError):review.off_checks(rows,off)
        rows,off=off_fixture();ev=rows[-1]['evidence'];r=ev['render_opportunity']
        r.update(consumed=False,token=None,new_highest_tokens=0)
        ev.update(opportunity_count=29,quiet_opportunities=29,confirmed=False)
        self.assertFalse(review.off_checks(rows,off)['confirmed'])

    def test_png_decoded_pixels_and_metadata_are_bound_to_current_attempt(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);capture=root/'capture';capture.mkdir()
            pixels=np.arange(480*640*4,dtype=np.uint8).reshape(480,640,4)
            artifact=save_rgba_png(capture/'rgba.png',pixels)
            digest=hashlib.sha256(pixels.tobytes()).hexdigest();m={'actual_source':'SYNTHETIC_CPU_ONLY'}
            metadata=dict(metadata=m,pixel_sha256=digest,host_receipt=None,host_C_R=0,qualified=True)
            path=capture/'metadata.json';path.write_text(json.dumps(metadata),encoding='utf-8')
            artifact.update(metadata_path=str(path.resolve()),metadata_sha256=review.planar.sha(path))
            event=dict(evidence=artifact,pixel_sha256=digest);data=dict(pixel_sha256=digest,metadata=m)
            self.assertTrue(review.artifact_checks(root,event,data)['verified'])
            for mode in ('pixels','metadata','path'):
                e,d=copy.deepcopy((event,data))
                if mode=='pixels':d['pixel_sha256']='0'*64
                elif mode=='metadata':d['metadata']={'other':True}
                else:e['evidence']['path']=str(root/'outside.png')
                with self.assertRaises(ValueError):review.artifact_checks(root,e,d)

if __name__=='__main__':unittest.main()
