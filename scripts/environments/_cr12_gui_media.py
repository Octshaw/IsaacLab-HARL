"""Optional existing-viewport capture. Never advances App/physics or gates business.

At most two requests per wall second, only on existing Kit updates. The movie is
10 fps of actual received frames, with explicit wall/physics context per frame;
it is a sampled, accelerated observation, not a real-time simulation clock.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
import queue
import subprocess
import threading
import time

from _cr12_visual_recording import WIDTH, HEIGHT, _kit_scheduler, copy_rgba, save_preview, encoder_command

FFMPEG = Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe')


def movie_command(output):
    command=encoder_command(FFMPEG, output)
    command[command.index('-framerate')+1]='10'
    command[command.index('-crf')+1]='24'
    return command


class ViewportMedia:
    def __init__(self, output, demo=False):
        self.demo=demo
        self.output=Path(output)/'observation_media';self.output.mkdir(exist_ok=False)
        self.state=dict(schema='cr12_gui_media_v1',width=WIDTH,height=HEIGHT,output_fps=10,
            max_requests_per_wall_second=2,requested=0,encoded=0,dropped=0,errors=[],
            timing='PTS=encoded_index/10; actual wall/physics contexts in frames.jsonl; no duplicated/interpolated frames',
            exact_source_simulation_timestamp_available=False,finished=False)
        self.queue=queue.Queue(maxsize=3);self.ending=threading.Event()
        self.subscription=self.viewport=self.runtime=self.handle=None
        self.pending=False;self.last_request=0.;self.closed=False
        self.process=self.worker=self.stderr=None

    def error(self, exc):
        message=type(exc).__name__+': '+str(exc)
        if message not in self.state['errors'] and len(self.state['errors'])<12:
            self.state['errors'].append(message)

    def save(self):
        temporary=self.output/'media_summary.tmp'
        temporary.write_text(json.dumps(self.state,ensure_ascii=False,indent=2),encoding='utf-8')
        temporary.replace(self.output/'media_summary.json')

    def start_encoder(self):
        command=movie_command(self.output/'viewport_sampled.mp4')
        self.state['encoder_command']=command
        self.stderr=(self.output/'encoder_stderr.log').open('xb')
        self.process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
            stderr=self.stderr,bufsize=0)
        self.worker=threading.Thread(target=self._encode,name='cr12-gui-media-cpu',daemon=True)
        self.worker.start()

    def start(self, runtime):
        try:
            import omni.kit.app
            from omni.kit.viewport.utility import get_active_viewport
            self.viewport=get_active_viewport();self.runtime=runtime
            if self.viewport is None: raise RuntimeError('No existing viewport; media unavailable')
            self.viewport.resolution=(WIDTH,HEIGHT)
            self.start_encoder()
            self.subscription=omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(
                self.tick,name='CR12 optional observation capture')
            self.state['started_wall_unix_s']=time.time();self.save()
        except Exception as exc:
            self.error(exc);self.finish()

    def context(self):
        runtime=self.runtime
        return dict(wall_unix_s=time.time(),monotonic_s=time.monotonic(),
            clock=copy.deepcopy(runtime.clock()),
            business_started=bool(runtime._business_started),
            counts={} if runtime.bridge is None else dict(runtime.bridge.counts),
            robots=[dict(robot=s.robot,phase=s.phase,task=None if s.binding is None else s.binding.task_id,
                         route_submitted=s.route_submitted) for s in runtime.slots],
            camera_path=str(self.viewport.camera_path))

    def projection(self):
        try:
            return dict(view=[list(row) for row in self.viewport.view],
                projection=[list(row) for row in self.viewport.projection],
                uv_zero=list(self.viewport.map_ndc_to_texture((0.,0.))[0]),
                uv_one=list(self.viewport.map_ndc_to_texture((1.,1.))[0]),
                convention="Gf row vectors; API UI projection plus actual texture conform mapping at drawable callback",camera_path=str(self.viewport.camera_path))
        except Exception as exc:return dict(error=str(exc))

    def tick(self, event=None):
        now=time.monotonic()
        if self.closed or self.pending or now-self.last_request<.5: return
        if self.worker is None or not self.worker.is_alive(): return
        self.last_request=now;self.pending=True
        try:
            row=dict(request=self.context(),request_index=self.state['requested'])
            self.state['requested']+=1
            def source(value):
                row['drawable']=copy.deepcopy(value)
                if self.demo: row['drawable_projection']=self.projection()
            def failed(exc):
                self.error(exc);self.pending=False;self.state['dropped']+=1
            def completed(buffer,size,width,height,fmt):
                try:
                    if self.closed: return
                    data,stats=copy_rgba(buffer,size,width,height,fmt)
                    row.update(callback_wall_unix_s=time.time(),pixel_stats=stats)
                    self.queue.put_nowait((data,row))
                except Exception as exc:
                    self.error(exc);self.state['dropped']+=1
                finally: self.pending=False
            self.handle=_kit_scheduler(self.viewport,source,completed,failed)
        except Exception as exc:
            self.error(exc);self.pending=False;self.state['dropped']+=1

    def _encode(self):
        try:
            with (self.output/'frames.jsonl').open('x',encoding='utf-8',buffering=1) as log:
                while not self.ending.is_set() or not self.queue.empty():
                    try: data,row=self.queue.get(timeout=.2)
                    except queue.Empty: continue
                    index=self.state['encoded']
                    if index==0: save_preview(self.output/'startup.png',data)
                    # FileIO writes can be short on pipes; retain every actual byte.
                    view=memoryview(data)
                    while view:
                        written=self.process.stdin.write(view)
                        if not written: raise BrokenPipeError('Encoder pipe closed')
                        view=view[written:]
                    row.update(encoded_index=index,video_pts_s=index/10)
                    log.write(json.dumps(row,ensure_ascii=False)+'\n')
                    self.state['encoded']=index+1
                    self.state['last_context']=row['request']
                    if index==0: self.state['first_context']=row['request']
                    if index%10==0:self.save()
        except Exception as exc: self.error(exc)
        finally:
            if self.process is not None and self.process.stdin is not None:
                try:self.process.stdin.close()
                except OSError:pass

    def finish(self):
        if self.closed:return self.state
        self.closed=True;self.subscription=None
        self.state['pending_at_finish']=self.pending
        self.ending.set()
        deadline=time.monotonic()+10. # Existing recorder's bounded encoder drain, not a robot threshold.
        if self.worker is not None:self.worker.join(max(0.,deadline-time.monotonic()))
        if self.process is not None:
            try:self.state['encoder_exit_code']=self.process.wait(timeout=max(.01,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                self.state['encoder_forced_stop']=True
                self.process.kill();self.process.wait(timeout=1.) # Only this owned CPU encoder.
            if self.worker is not None:self.worker.join(.5)
        if self.stderr is not None:self.stderr.close()
        self.state.update(finished=True,ended_wall_unix_s=time.time(),
            duration_s=self.state['encoded']/10)
        self.save();return self.state
