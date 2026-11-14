"""Small event projection and real-frame simulation-clock display copy. No simulator imports."""
import copy,json,threading,time
from pathlib import Path
import numpy as np
EVENTS=frozenset(('m2_binding','m2_route_begin','m2_route_complete','m2_arm_started','m2_camera_on','m2_camera_data',
 'm2_artifact_saved','m2_receipt','m2_camera_retired','m2_adapter_retired','m2_terminal_ack','m2_failure','failure','m2_business_origin'))

class EventProjection:
    def __init__(self,output):
        self.path=Path(output)/'demo_events.jsonl';self.lock=threading.Lock()
        with self.path.open('x',encoding='utf-8'):pass
    def record(self,packet,receipt,runtime):
        if packet.get('event') not in EVENTS:return
        from _cr12_multi_robot_runtime import plain
        row=dict(event=packet['event'],clock=runtime.failed_closeout_clock_copy(),wall_unix_s=time.time(),
            original_event=plain(packet),journal_receipt=copy.deepcopy(receipt),
            actual_slots=[dict(robot=s.robot,task=None if s.binding is None else s.binding.task_id,phase=s.phase,
                q=None if s.sample is None else plain(s.sample['q'])) for s in runtime.slots])
        with self.lock,self.path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(row,ensure_ascii=False)+'\n')

def simulation_time(row):return float(row['request']['clock']['completed_time_s'])

def timeline(rows):
    """Keep the last real frame at equal request clocks; retain every increasing clock."""
    selected=[];duplicates=0;backward=0
    for row in rows:
        t=simulation_time(row)
        if selected and t<simulation_time(selected[-1]):backward+=1;continue
        if selected and t==simulation_time(selected[-1]):selected[-1]=row;duplicates+=1
        else:selected.append(row)
    return selected,dict(equal_clock_frames_folded=duplicates,backward_clock_frames_not_mapped=backward,
        timing='Approximate 1x request simulation clock; not exact exposure. Wall waits at equal clocks folded; source movie retained.',
        max_request_gap_s=max((simulation_time(b)-simulation_time(a) for a,b in zip(selected,selected[1:])),default=0.))

def project(point,camera,width=1280,height=720):
    clip=np.r_[point,1.]@np.array(camera['view'])@np.array(camera['projection'])
    if clip[3]<=0:return None
    ndc=clip[:2]/clip[3];zero=np.array(camera['uv_zero']);one=np.array(camera['uv_one'])
    uv=zero+ndc*(one-zero)
    if not ((uv>=0)&(uv<=1)).all():return None
    return float(uv[0]*width),float((1-uv[1])*height)

def result_event_lines(event):
    """Display the recorded nested callback failure without inventing a new verdict."""
    value=event['original_event'];failure=value.get('failure') or value
    identity=value.get('receipt') or value
    slots=(failure.get('failure_context') or {}).get('slots') or []
    if len(slots)==1:identity=slots[0].get('binding') or slots[0]
    rows=[f"sim {event['clock']['completed_time_s']:.3f}s: {event['event']} "
        f"r{identity.get('robot_id','-')} t{identity.get('task_id','-')} "+str(failure.get('message',''))[:90]]
    details=failure.get('details') or {}
    if 'metric' in details:
        rows.append(f"  {details['metric']}: actual={details.get('actual')} | recorded threshold={details.get('threshold')}")
    return rows

def completed_tasks(events):
    """Final result page uses actual authority receipts, including after last frame."""
    return sorted({e['original_event']['receipt']['task_id'] for e in events
        if e['event']=='m2_receipt' and e['original_event']['receipt']['outcome']=='completed'})


def camera_goal_triads(scene):
    """Display-only WORLD-style X/front, Y/left, Z/up; never USD camera axes."""
    if scene.get('layout_selection')!='staggered-multidirection-demo':return None
    mount=np.asarray(scene['camera']['T_SC'],dtype=float)
    result=[]
    for task in scene['tasks']:
        optical=np.asarray(task['world_goal'],dtype=float)@mount
        origin=optical[:3,3].copy()
        result.append(dict(task=task['task_id'],origin=origin,
            endpoints=[origin+.12*optical[:3,axis] for axis in range(3)]))
    return result


def draw_goal_markers(draw,scene,camera,font):
    """One local style branch; legacy display remains unchanged."""
    colors=['#ff5555','#5599ff','#55dd88','#ffcc44']
    triads=camera_goal_triads(scene)
    if triads is not None:
        for triad in triads:
            p=project(triad['origin'],camera)
            if p is None:continue
            for endpoint,color in zip(triad['endpoints'],('#ff5555','#55dd88','#5599ff')):
                q=project(endpoint,camera)
                if q is not None:draw.line([p,q],fill=color,width=2)
            draw.text((p[0]+6,p[1]-22),f"t{triad['task']} Cam",font=font,fill=colors[triad['task']])
        return
    for task in scene['tasks']:
        n=task['task_id'];g=np.array(task['world_goal']);p=project(g[:3,3],camera);q=project(g[:3,3]+.23*g[:3,0],camera)
        if p:
            draw.ellipse((p[0]-4,p[1]-4,p[0]+4,p[1]+4),outline=colors[n],width=2);draw.text((p[0]+7,p[1]),f't{n} Scanner',font=font,fill=colors[n])
            if q:draw.line([p,q],fill=colors[n],width=2)
        board=np.array(scene['surfaces'][n]['world_transform']);p=project(board[:3,3],camera)
        if p:draw.text(p,f't{n} surface',font=font,fill=colors[n])
        if scene.get('camera_mount_selection'):
            optical=g@np.array(scene['camera']['T_SC'])
            p=project(optical[:3,3],camera);q=project(optical[:3,3]+.3*optical[:3,0],camera)
            if p:
                draw.text((p[0]+7,p[1]+20),f't{n} Camera goal / F',font=font,fill=colors[n])
                if q:draw.line([p,q],fill=colors[n],width=3)

def render_copy(attempt,revision=''):
    """Offline only. Original movie, indices, events and PNG bytes remain unchanged."""
    import subprocess,tempfile
    from PIL import Image,ImageDraw,ImageFont
    from _cr12_gui_media import FFMPEG
    suffix=('_'+revision) if revision else ''
    if revision and not revision.isidentifier():raise ValueError('Revision must be a simple identifier')
    attempt=Path(attempt).resolve();media=attempt/'observation_media'
    rows=[json.loads(x) for x in (media/'frames.jsonl').read_text().splitlines()];chosen,stats=timeline(rows)
    if not chosen:raise ValueError('No actual frames to display')
    events=[json.loads(x) for x in (attempt/'demo_events.jsonl').read_text().splitlines()]
    frozen=json.loads((attempt.parent/'repro/preflight_input.json').read_text())
    from _cr12_demo_spec import selected_contract
    from _cr12_central_camera_check import selected_from_frozen
    scene=json.loads(selected_contract(selected_from_frozen(frozen)).load_scenario().raw)
    simplified=camera_goal_triads(scene) is not None
    stem='staggered_demo_camera_goal_only_1x' if simplified else 'integrated_demo_display'
    out=media/(stem+suffix+'.mp4')
    record_stem=(stem if simplified else 'display')+suffix
    if out.exists():raise FileExistsError(out)
    keep={r['encoded_index']:i for i,r in enumerate(chosen)};font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
    event_cursor=0;latest=None;timeline_rows=[]
    with tempfile.TemporaryDirectory(prefix='cr12_display_',dir=media) as tmp:
        tmp=Path(tmp);decoder=subprocess.Popen([str(FFMPEG),'-v','error','-i',str(media/'viewport_sampled.mp4'),
            '-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for index,row in enumerate(rows):
            size=1280*720*3;data=bytearray()
            while len(data)<size:
                part=decoder.stdout.read(size-len(data))
                if not part:break
                data.extend(part)
            if len(data)!=size:raise RuntimeError('Source movie decoded fewer frames than index')
            if index not in keep:continue
            image=Image.frombytes('RGB',(1280,720),bytes(data));draw=ImageDraw.Draw(image);t=simulation_time(row)
            while event_cursor<len(events) and float(events[event_cursor]['clock']['completed_time_s'])<=t:
                event=events[event_cursor];event_cursor+=1
                if event['event']=='m2_artifact_saved':latest=event['original_event']
            draw.rectangle((0,0,1280,68),fill='#101018')
            draw.text((12,5),f'CR12 integrated task demo | request sim {t:.3f}s | approx 1x | exposure asynchronous',font=font,fill='white')
            state=' | '.join(f"r{v['robot']}: t{v['task']} {v['phase']}" for v in row['request']['robots'])
            count=row['request'].get('counts',{}).get('completion_count',0)
            draw.text((12,34),state+f' | authority Complete {count}/4',font=font,fill='white')
            camera=row.get('drawable_projection',{})
            if 'view' in camera:
                draw_goal_markers(draw,scene,camera,font)
            if latest:
                capture=Image.open(latest['path']).convert('RGB');capture.thumbnail((256,192));image.paste(capture,(1008,493))
                received=latest['metadata'].get('received_context',{}).get('source_clock')
                stamp='' if not received else f' {received[1]:.3f}s'
                draw.text((930,469),f"Latest saved r{latest['robot_id']} t{latest['task_id']} image{stamp}",font=font,fill='white')
            image.save(tmp/f'{keep[index]:06d}.jpg',quality=90)
            timeline_rows.append(dict(display_index=keep[index],source_encoded_index=index,request_simulation_s=t,
                event_count_at_frame=event_cursor,capture_path=None if latest is None else latest['path']))
        decoder.stdout.close();err=decoder.stderr.read();code=decoder.wait()
        if code:raise RuntimeError(err.decode(errors='replace'))
        final=Image.new('RGB',(1280,720),'#101018');d=ImageDraw.Draw(final)
        text=['Actual event results (result page; these events may be outside recorded frames)']
        for e in events:
            if e['event'] in ('m2_receipt','m2_terminal_ack','m2_failure','failure'):
                text.extend(result_event_lines(e))
        outer_path=attempt/'supervisor_result.json'
        if outer_path.is_file():
            outer=json.loads(outer_path.read_text())
            text.append(f"Supervisor exit: {outer.get('supervisor_exit_code')} | original result and errors retained")
            text.append(f"Owned processes all exited: {outer.get('all_owned_processes_exited')} | forced termination: {outer.get('forced_termination_any')}")
            text.append('Authority Complete from recorded receipts: '+str(len(completed_tasks(events)))+'/4; only recorded stages are shown')
            text.append(f"Resource closeout: {outer.get('resource_closeout_pass')} | simulation stop evidence: {outer.get('simulation_stop_status')}")
        derived=attempt/'derived_resource_closeout.json'
        if derived.is_file():
            close=json.loads(derived.read_text())['result']
            text.append(f"Supplemental offline resource closeout: {close['resource_closeout_pass']} (does not mean task success)")
        for i,line in enumerate(text):d.text((30,35+i*32),line,font=font,fill='white')
        # Captures after the last movie frame belong on the explicit result page,
        # never inserted into earlier motion or substituted for recorded frames.
        captures=[e['original_event'] for e in events if e['event']=='m2_artifact_saved']
        for i,value in enumerate(captures[:4]):
            capture=Image.open(value['path']).convert('RGB');capture.thumbnail((280,210))
            x=30+i*310;final.paste(capture,(x,470))
            d.text((x,442),f"Actual r{value['robot_id']} t{value['task_id']} capture",font=font,fill='white')
        final.save(tmp/'results.jpg',quality=95)
        lines=['ffconcat version 1.0']
        for i,r in enumerate(chosen):
            duration=simulation_time(chosen[i+1])-simulation_time(r) if i+1<len(chosen) else 1/120
            lines += [f"file '{i:06d}.jpg'",'option framerate 120',f'duration {duration:.9f}']
        lines += ["file 'results.jpg'",'option framerate 120','duration 6',"file 'results.jpg'",'option framerate 120']
        (tmp/'input.ffconcat').write_text('\n'.join(lines)+'\n')
        result=subprocess.run([str(FFMPEG),'-v','warning','-f','concat','-safe','0','-i',str(tmp/'input.ffconcat'),
            '-fps_mode','vfr','-c:v','libx264','-preset','fast','-crf','20',
            *(['-bf','0'] if simplified else []),'-pix_fmt','yuv420p','-video_track_timescale','120000',str(out)],capture_output=True)
        (media/(record_stem+'_encode.log')).write_bytes(result.stderr)
        if result.returncode:raise RuntimeError(result.stderr.decode(errors='replace'))
    stats.update(source_frames=len(rows),display_real_frames=len(chosen),source_wall_span_s=rows[-1]['request']['wall_unix_s']-rows[0]['request']['wall_unix_s'],
        request_simulation_span_s=simulation_time(chosen[-1])-simulation_time(chosen[0]),result_page_seconds=6,
        interpolation=False,source_preserved=True,output=str(out),projection='Actual drawable callback API view/projection and texture conform, not design-camera projection')
    (media/(record_stem+'_timing.json')).write_text(json.dumps(stats,indent=2))
    (media/(record_stem+'_frames.jsonl')).write_text(''.join(json.dumps(x)+'\n' for x in timeline_rows))
    return stats

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('attempt');a=p.parse_args();print(json.dumps(render_copy(a.attempt),indent=2))
