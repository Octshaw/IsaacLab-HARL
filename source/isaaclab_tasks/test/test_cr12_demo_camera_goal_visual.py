"""Pure offline display semantics. No Kit/Isaac import or App construction."""
import copy,json,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_demo_media as media

class Draw:
    def __init__(self):self.calls=[]
    def __getattr__(self,name):
        return lambda *args,**kwargs:self.calls.append((name,args,kwargs))

class CameraGoalVisualTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads((ROOT/'scripts/environments/configs/cr12_shared_task_m2n4_staggered_multidirection_v1.json').read_text())
        self.camera=dict(view=np.eye(4).tolist(),projection=(np.eye(4)*.1+np.diag([0,0,0,.9])).tolist(),uv_zero=[.5,.5],uv_one=[1,1])

    def test_world_camera_not_scanner_axes(self):
        original=copy.deepcopy(self.scene)
        triads=media.camera_goal_triads(self.scene)
        for t,triad in zip(self.scene['tasks'],triads):
            c=np.array(t['camera_world_goal']);s=np.array(t['world_goal'])
            np.testing.assert_allclose(triad['origin'],c[:3,3],atol=1e-12)
            for axis,end in enumerate(triad['endpoints']):
                np.testing.assert_allclose((end-triad['origin'])/.12,c[:3,axis],atol=1e-12)
            self.assertGreater(np.linalg.norm(c[:3,0]-s[:3,0]),1.)
        self.assertEqual(self.scene,original)

    def test_only_four_small_triads_and_camera_labels(self):
        draw=Draw();media.draw_goal_markers(draw,self.scene,self.camera,None)
        texts=[r[1][1] for r in draw.calls if r[0]=='text']
        self.assertEqual(texts,['t0 Cam','t1 Cam','t2 Cam','t3 Cam'])
        self.assertEqual(sum(r[0]=='line' for r in draw.calls),12)
        self.assertFalse(any(r[0]=='ellipse' for r in draw.calls))
        self.assertEqual([r[2]['fill'] for r in draw.calls if r[0]=='line'][:3],['#ff5555','#55dd88','#5599ff'])

    def test_explicit_selection_only_and_legacy_markers(self):
        for selection in (None,'baseline','integrated-demo','central-camera-check'):
            scene=copy.deepcopy(self.scene)
            scene.pop('layout_selection')
            if selection:scene['layout_selection']=selection
            self.assertIsNone(media.camera_goal_triads(scene))
            draw=Draw();media.draw_goal_markers(draw,scene,self.camera,None)
            texts=[r[1][1] for r in draw.calls if r[0]=='text']
            self.assertEqual(texts,[v for t in range(4) for v in (f't{t} Scanner',f't{t} surface',f't{t} Camera goal / F')])
            self.assertEqual(sum(r[0]=='ellipse' for r in draw.calls),4)
            self.assertEqual(sum(r[0]=='line' for r in draw.calls),8)

    def test_timing_and_authority_counts_remain_event_based(self):
        rows=[dict(request=dict(clock=dict(completed_time_s=t)),encoded_index=i) for i,t in enumerate((0,0,.1,.2))]
        selected,stats=media.timeline(rows)
        self.assertEqual([r['encoded_index'] for r in selected],[1,2,3])
        self.assertEqual(stats['equal_clock_frames_folded'],1)
        events=[dict(event='m2_receipt',original_event=dict(receipt=dict(task_id=t,outcome='completed'))) for t in (2,1,3)]
        self.assertEqual(media.completed_tasks(events),[1,2,3])

if __name__=='__main__':unittest.main()
