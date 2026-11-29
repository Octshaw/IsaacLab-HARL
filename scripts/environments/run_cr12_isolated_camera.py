"""R3 controlled scan hold. Only the isolated child uses this runtime."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
import time
import traceback

import numpy as np
from _cr12_multi_robot_runtime import MultiRobotRuntime, plain, pc, scene, make_source_class, preplay_hook
from _cr12_m2_b_c1 import C1Representative
from _cr12_compact_closeout_io import atomic_compact_json, CompactRecorder
from _cr12_multi_robot_control import validate_slot_source
from _cr12_reselected_control import ActualStartReference, Timing
from _cr12_single_view_capture import check_arrived_hold
from _cr12_asset_math import JOINT_NAMES


class Binding(SimpleNamespace):
    def summary(self):
        return vars(self).copy()


def controlled_preplay(stage,demo,runtime):
    for robot, parked in enumerate(runtime.initial.get('parked_peers', [])):
        if parked is not None:
            author_controlled_pose(stage,demo,runtime,parked,robot)
    author_controlled_pose(stage,demo,runtime,runtime.initial,runtime.scan_robot)
    return preplay_hook(stage,demo,runtime)


def author_controlled_pose(stage,demo,runtime,data,robot):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
    from _cr12_carrier_transfer_scene import _attr
    ctx=demo.context['robots'][robot]
    poses=ctx['model'].forward(data['q'],np.asarray(data['root']))
    transforms={ctx['info']['body_paths'][name]:pose for name,pose in poses.items()}
    transforms[ctx['carrier_path']]=np.asarray(data['carrier'])
    # PhysX publishes translate/orient and their op order to the active stage
    # edit target. A stronger session-layer matrix order would keep Hydra at
    # the controlled initial pose throughout a full servo trajectory.
    pose_target=stage.GetEditTarget()
    for path,pose in transforms.items():
        # The fixture holds the Carrier at its original station. Its own
        # session-layer xform order must stay writable at initialization.
        moving_body=data.get('standard_servo') and path!=ctx['carrier_path']
        with Usd.EditContext(stage,pose_target if moving_body else stage.GetSessionLayer()):
            prim=stage.GetPrimAtPath(path)
            local=np.linalg.solve(scene.mounted._matrix(prim.GetParent()),pose)
            op=UsdGeom.Xformable(prim).MakeMatrixXform()
            if not op or not op.Set(Gf.Matrix4d(*local.T.flatten().tolist())):
                raise RuntimeError(f'Could not initialize {path} in {stage.GetEditTarget().GetLayer().identifier}')
    if data.get('standard_servo'):
        runtime.record(dict(kind='preplay_pose_layer',layer=pose_target.GetLayer().identifier,
                            session=stage.GetSessionLayer().identifier,root=stage.GetRootLayer().identifier,
                            moving_body_paths=[p for p in transforms if p!=ctx['carrier_path']],
                            stationary_carrier_path=ctx['carrier_path']))
    with Usd.EditContext(stage,stage.GetSessionLayer()):
        if 'root_com_twist' in data:
            root=stage.GetPrimAtPath(ctx['info']['body_paths']['agv'])
            twist=np.asarray(data['root_com_twist'],dtype=float)
            rigid=UsdPhysics.RigidBodyAPI(root)
            rigid.CreateVelocityAttr().Set(Gf.Vec3f(*twist[:3]))
            rigid.CreateAngularVelocityAttr().Set(Gf.Vec3f(*np.degrees(twist[3:])))
        for i,name in enumerate(JOINT_NAMES):
            prim=stage.GetPrimAtPath(ctx['info']['joint_paths'][name])
            prim.AddAppliedSchema('PhysicsJointStateAPI:angular')
            _attr(prim,'state:angular:physics:position',Sdf.ValueTypeNames.Float,math.degrees(data['q'][i]))
            speed=data['dq'][i] if data.get('standard_servo') else 0.
            _attr(prim,'state:angular:physics:velocity',Sdf.ValueTypeNames.Float,math.degrees(speed))
            drive=UsdPhysics.DriveAPI(prim,'angular')
            drive.CreateTargetPositionAttr().Set(math.degrees(data['q_target'][i]))
            drive.CreateTargetVelocityAttr().Set(math.degrees(data['v_target'][i]))


class CameraRuntime(MultiRobotRuntime):
    """Keep the original owner, released-boundary gate, native sources and cameras."""
    def __init__(self,*,initial,folder,**kwargs):
        super().__init__(**kwargs)
        self.initial=initial
        self.feedback_a2=initial.get('feedback_a2',False)
        self.driven_reference=self.feedback_a2 or initial.get('standard_servo',False)
        self.scan_robot=initial.get('robot_id',1)
        self.active_q=np.array(initial.get('q_target',[]))
        self.active_v=np.array(initial.get('v_target',[]))
        self.folder=folder
        self.run_instance_id=folder.parent.parent.name+'_'+folder.parent.name+'_controlled_scan'
        self.observations=[]
        self.arrival=self.frame_record=self.monitor=self.view_slot=None
        self.scan_export_pending=None
        self.partial_scan={}
        self.finished_camera=False
        self.phase_history=[]
        self.rgb_reads=dict(instrumented=False,count=0,last=None)
        self.depth_reads=dict(instrumented=False,count=0,last=None)
        self.scan_task=initial.get('task_id',13)
        self.goal=self.scenario.world_goal(self.scan_task)

    def _initialize_team(self,demo):
        super()._initialize_team(demo)
        # USD target attributes use degrees. Install the exact R2 float32
        # native targets once after view creation, preserving the gravity bias.
        a=self.slots[self.scan_robot].adapter
        for key,setter in [('q_target',a.articulation.set_dof_position_targets),
                           ('v_target',a.articulation.set_dof_velocity_targets)]:
            value=np.empty((1,6),np.float32)
            value[0,a.provider.joint_ids]=self.initial[key]
            setter(value,np.array([0],np.uint32))

    def _source_checks(self,s,contacts):
        if s.robot!=self.scan_robot:
            return super()._source_checks(s,contacts)
        a=s.adapter
        if s.writer is None:
            from _cr12_identifiable_translation_runtime import TranslationGuardWriter
            s.writer=TranslationGuardWriter(a.provider)
            a.start_controller(s.sample)
            s.last_target=np.asarray(self.initial['carrier'])
        else:
            assert a.provider.read() is s.sample
            s.writer.check_next(s.sample,s.last_target,no_submission=True,root_linear_fd_revision=self.root_linear_fd_revision)
        a._validate_sample(s.sample)
        a.controller.check_actual(s.sample['q'],s.sample['dq'])
        for name,key in [('get_dof_position_targets','q_target'),('get_dof_velocity_targets','v_target')]:
            actual=getattr(a.articulation,name)()[0,a.provider.joint_ids]
            if not np.array_equal(actual,np.float32(self.active_q if key=='q_target' else self.active_v)):
                raise ValueError('Controlled active target differs: '+name)
        if np.max(np.abs(self.active_q-s.sample['q']))>.035:
            raise ValueError('Controlled target exceeds original command gap')
        for pose in (s.sample['root_pose'],s.sample['carrier']['pose']):
            pe,ae=pc.pose_error(pose,self.initial['carrier'])
            if pe>.0005 or ae>.001:
                raise ValueError('Controlled station/mount tracking differs')
        checks=validate_slot_source(s.sample,s.previous,robot_id=self.scan_robot,phase='HOLD_CAPTURE',scenario=self.scenario)
        if not checks['passed']:raise ValueError(str(checks['failures']))
        s.source_evidence=dict(clock=list(s.sample['clock']),source_ref=s.source_ref,phase='HOLD_CAPTURE',checks=checks,
                               active_q=self.active_q,active_v=self.active_v)

    def _common_geometry(self,commands=None,carriers=None):
        # The scan configuration uses the original active arm envelope.
        phases=['PASSIVE']*3
        phases[self.scan_robot]='HOLD_CAPTURE'
        predicted=[None]*3
        predicted[self.scan_robot]=self.active_q if commands is None else commands[self.scan_robot]
        for q in ([None]*3,predicted):
            result=scene.validate_team_candidates(self.context,[s.sample for s in self.slots],q_commands=q,phases=phases)
            clock=list(self.native_clock())
            self.event('m2_common_geometry',clock=clock,phases=phases,q_commands=q,carrier_poses=[None]*3,
                       **scene.geometry_record(result,phases,clock))
            if result['status']!='PASS':raise ValueError(str(result))
            self.common_candidates+=1

    def _complete_source_receipt(self,s):
        if s.robot!=self.scan_robot:return super()._complete_source_receipt(s)
        # No learned transaction, arm-session commit or Authority receipt exists.
        s.source_valid=True

    def callback(self,demo,dt,original_target):
        super().callback(demo,dt,original_target)
        s=self.slots[self.scan_robot]
        if self.view_slot is None:return
        view=self.view_slot
        view.sample=s.sample;view.source_ref=s.source_ref
        scanner=pc.scanner_from_ee(s.sample['body_poses']['link_6'])
        n=self.native_clock()[0]-self.start_clock[0]
        t=self.native_clock()[1]-self.start_clock[1]
        if n==1:
            self.profile.observe_c1(self,s,'controlled_hold_start')
        if self.arrival is None:
            reference=self.reference_pose(n) if self.driven_reference else self.goal
            mon=self.monitor.observe(n,t,scanner,reference,self.goal,s.sample['dq'],guards_passed=True)
        else:
            p,a=pc.pose_error(scanner,self.goal)
            mon=dict(position_error_m=p,orientation_error_rad=a,stable_count=self.monitor.stable_count,
                     stable_span_s=self.arrival['monitor']['stable_span_s'])
        reached=self.arrival is None and self.monitor.reached
        if reached:
            self.arrival=dict(clock=list(s.sample['clock']),scanner=plain(scanner),monitor=plain(mon))
            self._scope(s,'position',False)
            self._scope(s,'capture',True)
            self.persist()
        if self.arrival is not None:
            check_arrived_hold(mon['position_error_m'],mon['orientation_error_rad'],s.sample['dq'])
        tick=dict(step=n,controlled_time_s=n*pc.DT,physics_time_s=s.sample['clock'][1],
                  dq=plain(s.sample['dq']),pose_reached=reached,sample=dict(target_position_error_m=mon['position_error_m'],
                  target_orientation_error_rad=mon['orientation_error_rad'],stable_samples=mon['stable_count'],
                  stable_span_s=mon['stable_span_s']))
        self.camera_team.observe_tick(self.scan_robot,tick,updates_enabled=view.camera_on and not view.camera_off,now=self._now())
        if self.driven_reference and not self.finished_camera:
            self.submit_correction(s,n+1)

    def reference_pose(self,n):
        return self.view_slot.session.segment.pose(n)

    def make_segment(self,s,ctl):
        return ActualStartReference(s.sample,self.goal,self.context['robots'][self.scan_robot]['model'],ctl.limits,self.initial['q'])

    def submit_correction(self,s,n):
        from _cr12_reselected_control import propose
        from _cr12_mounted_numpy_adapter import guarded_native_call
        self._guard()
        session=self.view_slot.session
        ctrl=session.controller
        if ctrl.generation!=n-1 or s.sample['clock'][0]!=self.start_clock[0]+n-1:
            raise ValueError('A2 proposal is not bound to the next measured interval')
        command,_,_=propose(ctrl,s.sample,session.segment,n)
        from _cr12_mounted_transfer_scene import validate_positioning_prediction
        predicted=validate_positioning_prediction(self.context['robots'][s.robot],s.sample,command.q,
            profile=self.profile.CANDIDATE,execution_phase='ARM_POSITIONING' if self.arrival is None else 'HOLD_CAPTURE')
        if predicted['status']!='PASS':
            raise ValueError(str(predicted))
        candidates=[None]*3
        candidates[self.scan_robot]=command.q
        self._common_geometry(candidates)
        adapter=s.adapter
        ids=adapter.provider.joint_ids
        copied=[]
        indices=np.array([0],dtype=np.uint32)
        for kind,target in [('position',command.q),('velocity',command.dq)]:
            values=np.empty((1,6),dtype=np.float32)
            values[0,ids]=target
            api='set_dof_'+kind+'_targets'
            self._guard()
            guarded_native_call(adapter,'articulation',api,lambda:getattr(adapter.articulation,api)(values,indices),array=False)
        for kind in ('position','velocity'):
            api='get_dof_'+kind+'_targets'
            actual=adapter._call('articulation',api,getattr(adapter.articulation,api),array=True)
            copied.append(actual[0,ids].copy())
        ctrl.commit(command,*copied)
        self.active_q,self.active_v=copied
        self.event('isolated_a2_commit',robot_id=s.robot,task_id=self.scan_task,source_ref=s.source_ref,
            clock=s.sample['clock'],generation=ctrl.generation,q=s.sample['q'],dq=s.sample['dq'],
            q_cmd=self.active_q,dq_cmd=self.active_v,reference=session.segment.pose(n))

    def bind(self,s,stamp):
        s.binding=Binding(robot_id=self.scan_robot,agent_id=self.scan_robot,task_id=self.scan_task,claim_token=0,claim_id='fixture_only',
            env_id=0,episode_generation=0,run_instance_id=self.run_instance_id,attempt_id=self.run_instance_id,
            goal_id=f'{self.run_instance_id}_t{self.scan_task}_goal',capture_id=f'{self.run_instance_id}_t{self.scan_task}_capture')
        s.request_started=self._now();s.requests_started=1
        proof=self.camera_team.preclaim(self.scan_robot,self.scan_task,boundary=dict(physics_step=s.sample['clock'][0],clock=stamp),
                                      hold_verified=s.source_valid)
        self.camera_team.bind(self.scan_robot,s.binding,proof)
        camera=self.camera_team.owners[self.scan_robot].camera
        def instrument(annotator,record,depth=False):
            original=getattr(annotator,'get_data',None)
            if original is None:return
            def observed(*args,**kwargs):
                record['count']+=1
                value=original(*args,**kwargs)
                sample=dict(shape=list(np.shape(value)),dtype=str(getattr(value,'dtype',None)))
                if depth and isinstance(value,np.ndarray):
                    lo,hi=self.camera_config.near_m,self.camera_config.far_m
                    good=np.isfinite(value)&(value>0)&(value>=lo)&(value<=hi)
                    z=value[good]
                    sample.update(valid=int(z.size),invalid=int(value.size-z.size),range_m=[float(z.min()),float(z.max())] if z.size else None)
                else:
                    sample['valid_rgba']=sample['shape']==[480,640,4] and sample['dtype']=='uint8'
                record['last']=sample
                return value
            try:
                annotator.get_data=observed
                record['instrumented']=True
            except (AttributeError,TypeError):
                pass
        instrument(camera._rgb_annotator,self.rgb_reads)
        if getattr(self.profile,'scan_contract',None):
            instrument(camera._custom_annotators['distance_to_image_plane'],self.depth_reads,True)
        ctl=s.adapter.controller
        if self.feedback_a2:
            ctl=pc.CommandIntegrator(self.active_q,limits=ctl.limits,profile=ctl.profile)
        segment=self.make_segment(s,ctl)
        session=SimpleNamespace(robot_id=self.scan_robot,task_id=self.scan_task,controller=ctl,goal=self.goal,phase='HOLD_CAPTURE',
            segment=segment,request=dict(scenario=dict(execution_sha256=self.scenario.execution_sha256),
            attempt_id=self.run_instance_id,task=dict(world_goal_sha256=self.camera_team.ids[self.scan_robot]['world_goal_sha256'])))
        self.camera_team.start_positioning(self.scan_robot,self._now(),session=session)
        if getattr(self.profile,'scan_contract',None):
            import omni.hydratexture as ht
            owner=self.camera_team.owners[self.scan_robot]
            texture=owner._product.hydra_texture
            def drawable(ev):
                if not owner.read_updates_enabled():return
                handle=ev.payload['result_handle']
                frame=texture.get_frame_info(handle)
                row=dict(frame=frame.get('frame_number'),swh_frame=frame.get('swh_frame_number'),
                    product=owner.product_path,view=np.asarray(frame['view']).reshape(4,4).tolist(),
                    projection=np.asarray(frame['projection']).reshape(4,4).tolist(),
                    aovs=[a['name'] for a in texture.get_aov_info(handle)])
                if len(self.drawable_frames)<8:self.drawable_frames.append(row)
            self.drawable_frames=[]
            self.drawable_subscription=texture.get_event_stream().create_subscription_to_push_by_type(
                ht.EVENT_TYPE_DRAWABLE_CHANGED,drawable,name='cr12.scan.projection')
        self.start_clock=list(s.sample['clock'])
        self.monitor=pc.PoseMonitor(Timing(ctl.profile,segment.reference_steps if self.driven_reference else 0,segment.total_steps))
        self.view_slot=SimpleNamespace(robot=self.scan_robot,phase='CONTROLLED_HOLD',binding=s.binding,session=session,
            graphics_queries=0,graphics=None,last_feedback=None,sample=s.sample,source_ref=s.source_ref,
            camera_context=None,camera_on=False,camera_off=False)
        self._scope(s,'request',True)
        self._scope(s,'position',True)
        self.event('controlled_initial_readback',clock=self.start_clock,q=s.sample['q'],dq=s.sample['dq'],
                   root=s.sample['root_pose'],carrier=s.sample['carrier']['pose'],goal=self.goal,
                   q_target=self.initial['q_target'],v_target=self.initial['v_target'],all_joint_parameters=s.adapter.parameter_admission['joints'])

    def persist(self):
        diagnostic_export_errors=[]
        for name,(array,source) in self.partial_scan.items():
            path=self.folder/f'diagnostic_{name}_swh{source["source_frame"]}.npy'
            if not path.exists():
                try:
                    np.save(path,array,allow_pickle=False)
                except OSError as error:
                    diagnostic_export_errors.append(str(error))
        reader=getattr(self.camera_team.owners[self.scan_robot], '_drawable_scan', None) if self.camera_team else None
        if reader is not None:
            with reader.lock:
                slot=reader.pending
                buffers=dict(slot['buffers']) if slot is not None and not self.finished_camera else {}
                diagnostics=copy.deepcopy(reader.diagnostics)
            try:
                atomic_compact_json(self.folder/'drawable_readback.json',plain(diagnostics))
                for name,array in buffers.items():
                    np.save(self.folder/f'diagnostic_{name}_swh{slot["frame"]}.npy',array,allow_pickle=False)
            except OSError as error:
                diagnostic_export_errors.append(str(error))
        atomic_compact_json(self.folder/'camera_result.json',plain(dict(arrival=self.arrival,
            frame=self.frame_record,finished_camera=self.finished_camera,observations=self.observations,
            drawable_frames=getattr(self,'drawable_frames',[]),
            partial_scan={k:v[1] for k,v in self.partial_scan.items()},
            diagnostic_export_errors=diagnostic_export_errors,
            phase_history=self.phase_history,clock=self.clock(),run_instance_id=self.run_instance_id,
            rgb_reads=self.rgb_reads,depth_reads=self.depth_reads)))

    def begin_hold_measurement(self,stamp):
        """Use the released initialization boundary for physical interval accounting."""
        step=stamp['post_count']
        if (self._initial_post is not None or not self.initialization_boundary_reached
                or self.start_clock[0]!=step or stamp['pre_count']!=step or stamp['pending']
                or not 1<=step<=self._physics_limits()['init_physics']):
            raise ValueError('Controlled hold must start at its released initialization boundary')
        self._initial_post=step

    def archive_closed_scan(self,request):
        from _cr12_rgbd_scan import export
        try:
            export(self.folder,self.scan_export_pending)
            request.record_artifact(str(self.folder/'capture.png'))
            self.frame_record['export_status']='SAVED'
        except Exception as error:
            self.frame_record.update(export_status='FAILED',export_error=str(error))
            request.record_artifact(error=error)
        finally:
            self.scan_export_pending=None

    def warmup_before_binding(self, owner=None):
        import carb
        import omni.kit.app
        from _cr12_drawable_scan import DrawableScan
        if owner is None:
            owner=self.camera_team.owners[self.scan_robot]
        camera=owner.camera
        assert not owner._request_windows and owner._snapshot is None and not owner._accepting
        before=self.clock()
        records=[]
        def observe(source,frame):
            rgba=np.asarray(frame['rgba'])
            depth=np.asarray(frame.get('distance_to_image_plane'))
            near,far=camera.get_clipping_range()
            valid=depth[np.isfinite(depth)&(depth>0)&(depth>=near)&(depth<=far)] if depth.dtype==np.float32 else np.empty(0)
            records.append(dict(**source,reference=int(frame['rendering_frame']),sdk_time=float(frame['rendering_time']),
                rgba_shape=list(rgba.shape),rgba_dtype=str(rgba.dtype),depth_shape=list(depth.shape),depth_dtype=str(depth.dtype),
                depth_range_m=[float(valid.min()),float(valid.max())] if valid.size else None,
                depth_valid=int(valid.size),depth_invalid=int(depth.size-valid.size)))
        owner._initial_scan_warmup=observe
        owner._warmup_before_first_request=True
        settings=carb.settings.get_settings()
        key='/app/player/playSimulations'
        previous=settings.get(key)
        steps=0
        try:
            settings.set_bool(key,False)
            camera.resume()
            owner._set_updates(True,'initial_diagnostic_warmup')
            for a in (camera._rgb_annotator,camera._custom_annotators['distance_to_image_plane']):
                a.detach([owner.product_path])
                a.attach([owner.product_path])
            for _ in range(8):
                omni.kit.app.get_app().update()
                steps+=1
                if self.clock()!=before:raise RuntimeError('Warmup advanced the Physics clock')
                if records and records[-1]['rgba_shape']==[480,640,4] and records[-1]['depth_valid']:break
        finally:
            camera.pause()
            owner._set_updates(False,'initial_warmup_off')
            owner._initial_scan_warmup=None
            if previous is None:settings.destroy_item(key)
            else:settings.set_bool(key,previous)
            atomic_compact_json(self.folder/'initial_warmup.json',plain(dict(before=before,after=self.clock(),
                steps=steps,records=records,off=owner.assert_off('after_warmup'),snapshot=owner._snapshot is not None,
                request_count=len(owner._request_windows))))
        # Observe the same product's byte delivery independently of SDK acceptance.
        if getattr(owner,'_drawable_scan',None) is None:
            owner._drawable_scan=DrawableScan(owner)
        owner.readback_observation_only=self.folder.parent.name=='T2'

    def after_outer_update(self,outer):
        stamp=self._idle_stamp()
        if stamp is None or self._main_service_done_outer==outer:return
        self._wait_for_original_owner()
        if not self.current_boundary_handoff.ready(stamp):return
        self._last_outer=outer
        s=self.slots[self.scan_robot]
        if not self.camera_initialized:
            self.camera_initial_started=self._now()
            off=self.camera_team.initialize_off(self.sim_view,now=self._now,per_camera_seconds=30.)
            self.camera_initialized=True;self.camera_init_returns=1
            self.event('m2_camera_initialized_off',evidence=off,isolation=self.camera_team.isolation)
            if (self.folder.parent.name in ('T2','T3') and self.folder.parent.parent==READBACK_GROUP
                    or self.initial.get('standard_servo') or self.folder.parent.parent in (SURFACE_GROUP,UNIFIED_GROUP,REVIEW_GROUP,PREP_GROUP,ROUTE_GROUP,S2A_GROUP)):
                self.warmup_before_binding()
        if self.view_slot is None:
            self.bind(s,stamp)
            self.begin_hold_measurement(stamp)
            if self.driven_reference:
                with self.same_boundary_owner():
                    self.submit_correction(s,1)
        elif self.arrival:
            view=self.view_slot
            request=self.camera_team.requests[self.scan_robot]
            owner=self.camera_team.owners[self.scan_robot]
            if not view.camera_off:
                if not self._graphics(view,stamp):return
                s.camera_context=view.camera_context;s.graphics_queries=view.graphics_queries
                if not view.camera_on:
                    self.camera_team.begin_capture(self.scan_robot,self._now());view.camera_on=True
                custody=self.camera_team.accept_snapshot(self.scan_robot,now=self._now())
                if custody is not None:
                    from PIL import Image
                    pixels=custody['rgba']
                    path=self.folder/'capture.png'
                    self.frame_record=dict(file=path.name,metadata=plain(custody['metadata']),
                        rgba_sha256=hashlib.sha256(pixels.tobytes()).hexdigest(),shape=list(pixels.shape))
                    if getattr(self.profile,'scan_contract',None):
                        self.scan_export_pending=custody
                        self.frame_record['export_status']='PENDING'
                    else:
                        Image.fromarray(pixels).save(path)
                        request.record_artifact(str(path))
                    self.camera_team.request_off(self.scan_robot,self._now(),business_off=True);view.camera_off=True
                    self._scope(s,'capture',False)
                    self._scope(s,'off',True)
            self.camera_team.observe_outer(outer,self._now())
            summary=owner.summary()
            frame=owner.camera.get_current_frame(clone=False)
            source=summary.get('last_product_event') or {}
            if (getattr(self.profile,'scan_contract',None) and request.state=='WAITING_DATA'
                    and source.get('render_product_path')==owner.product_path
                    and source.get('source_frame')==frame.get('rendering_frame')):
                for name in ('rgba','distance_to_image_plane'):
                    array=frame.get(name)
                    if name in self.partial_scan or not isinstance(array,np.ndarray):
                        continue
                    width,height=owner.resolution
                    if name=='rgba':
                        valid=array.dtype==np.uint8 and array.shape==(height,width,4)
                    else:
                        valid=(array.dtype==np.float32 and array.shape in ((height,width),(height,width,1))
                            and np.any(np.isfinite(array) & (array>0)))
                    if valid:
                        self.partial_scan[name]=(array.copy(),{**request.ids,**source,'rendering_time':frame.get('rendering_time')})
            self.observations.append(dict(outer=outer,clock=list(s.sample['clock']),state=request.state,
                wall=self._now(),owner_absent=self._seq_owner is None,product=owner.product_path,
                rgb_reads=copy.deepcopy(self.rgb_reads),depth_reads=copy.deepcopy(self.depth_reads),
                updates_enabled=owner.read_updates_enabled(),camera_frame=frame.get('rendering_frame'),
                camera_time=frame.get('rendering_time'),**{k:summary[k] for k in ('product_event_count',
                'camera_update_count','global_render','frame_rejections','last_product_event','request','off')}))
            self.phase_history=request.transitions
            self.finished_camera=request.state=='SUCCEEDED_OFF'
            if self.finished_camera and self.scan_export_pending is not None:
                self.archive_closed_scan(request)
            if len(self.observations)==1 or self.finished_camera:
                self.persist()
            if self.finished_camera:
                self._scope(s,'off',False)
                self.seal()
        self._main_service_done_outer=outer

    def _cache_camera_context(self,s):
        if s is self.slots[self.scan_robot] and self.view_slot is not None:
            view=self.view_slot
            view.sample=s.sample;view.source_ref=s.source_ref
            super()._cache_camera_context(view)
            s.camera_context=view.camera_context
        else:
            super()._cache_camera_context(s)


ROOT=Path(__file__).resolve().parents[2]
GROUP=ROOT/'logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation'
RECOVERY_GROUP=ROOT/'logs/scan_assignment/20261125_m3n50_headless_rgb_recovery'
SCAN_GROUP=ROOT/'logs/scan_assignment/20261125_m3n50_r3_r3_rgbd'
READBACK_GROUP=ROOT/'logs/scan_assignment/20261125_m3n50_r3_r4_readback'
MEASUREMENT_GROUP=ROOT/'logs/scan_assignment/20261125_m3n50_r5_measurement'
MEASUREMENT_MODES=('M1','M2','MR')
SURFACE_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_r6'
SURFACE_MODES=('S1','S2','SR')
UNIFIED_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_r6_r1'
REVIEW_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_r6_r2'
PREP_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_r6_r3'
ROUTE_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_s1_r1'
S2A_GROUP=ROOT/'logs/scan_assignment/20261125_m3n4_s2_a'
S2A_PAIRS={'S2A0':(0,3),'S2A0R':(0,3)}
ROUTE_PAIRS={'Q2':(2,3),'Q0':(0,3)}
PREP_PAIRS={'P0':(0,0),'P2':(2,3),'P2B':(2,2),'P1':(1,1),'P0B':(0,0),'P2R':(2,3)}
REVIEW_PAIRS={'V1':(1,2),'V1R':(1,2)}
UNIFIED_PAIRS={'U1':(1,2),'U0':(0,0),'U2':(2,3),'U1R':(1,2)}
INITIAL=ROOT/'logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/controlled_initial.json'
R2=ROOT/'logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/preflight/prepared.json'


def contract(mode=None):
    if GROUP in (UNIFIED_GROUP,REVIEW_GROUP,PREP_GROUP,ROUTE_GROUP,S2A_GROUP):
        from _cr12_surface_contract import SurfaceContract,UNIFIED,REVIEWED,PREPARED,S2A
        c=SurfaceContract(900,input_path={S2A_GROUP:S2A,REVIEW_GROUP:REVIEWED,ROUTE_GROUP:PREPARED,PREP_GROUP:PREPARED,UNIFIED_GROUP:UNIFIED}[GROUP])
        c.publish_current_physics_to_usd=mode in ('U2','U1R')
        c.LIMITS.update(owned_tree_s=600,cumulative_tree_s=1200 if GROUP in (ROUTE_GROUP,S2A_GROUP) else 1800,playing_s=480)
        return c
    if GROUP==SURFACE_GROUP:
        from _cr12_surface_contract import SurfaceContract
        c=SurfaceContract(240)
        c.LIMITS.update(owned_tree_s=600,cumulative_tree_s=1200,playing_s=480)
        return c
    c=C1Representative()
    c.owned_plain_rows=True;c.geometry_evidence='compact_pass_v1'
    c.LIMITS=dict(c.LIMITS,owned_tree_s=600,cumulative_tree_s=1800 if GROUP in (RECOVERY_GROUP,SCAN_GROUP,READBACK_GROUP) else 1200,playing_s=480)
    if GROUP in (SCAN_GROUP,READBACK_GROUP,MEASUREMENT_GROUP):
        c.scan_contract='rgbd_pointcloud_v1'
        c.off_policy='accepted_window_v1'
        if mode in ('I2','T1','T3') + MEASUREMENT_MODES:
            c.rgb_output='owned_drawable_rgbd_v1'
        if GROUP==MEASUREMENT_GROUP:
            from _cr12_scanner_measurement import NAME
            c.measurement_profile=NAME
    if GROUP==RECOVERY_GROUP:
        c.rgb_output={'B1':'rgb_device_buffer_v1','B2':'ldr_color_v1','B3':'sdk_render_only_v1'}[mode]
        c.off_policy='accepted_window_v1'
    return c


def launch_args(mode,config):
    if mode not in ('H','G','H2','B1','B2','B3','I1','I2','T1','T2','T3') + MEASUREMENT_MODES + SURFACE_MODES + tuple(UNIFIED_PAIRS) + tuple(REVIEW_PAIRS) + tuple(PREP_PAIRS) + tuple(ROUTE_PAIRS) + tuple(S2A_PAIRS):raise ValueError('Unknown comparison condition')
    return ([] if mode=='G' else ['--headless'])+['--enable_cameras','--device','cpu',
        '--kit_args=--/app/userConfigPath='+config.as_posix()+' --enable isaacsim.sensors.camera'
        +(' --enable omni.kit.renderer.capture' if mode in ('I2','T1') else '')]


def freeze(mode):
    from _cr12_m2_b_c1 import selection
    from _cr12_failure_closeout_contract import W8_POLICY
    from _cr12_m2_a_representative import verify_inputs
    c=contract(mode)
    if GROUP in (UNIFIED_GROUP,REVIEW_GROUP,PREP_GROUP,ROUTE_GROUP,S2A_GROUP):
        from _cr12_surface_contract import frozen,controlled_initial
        robot,task={S2A_GROUP:S2A_PAIRS,REVIEW_GROUP:REVIEW_PAIRS,ROUTE_GROUP:ROUTE_PAIRS,PREP_GROUP:PREP_PAIRS,UNIFIED_GROUP:UNIFIED_PAIRS}[GROUP][mode]
        initial=controlled_initial(task,robot,c.settings['execution'])
        record=frozen(c,GROUP/mode)
        record.update(mode=mode,classification='CONTROLLED_ACTUAL_START_A2',initial=dict(initial,feedback_a2=True))
        verify_inputs(record)
        return record
    if GROUP==SURFACE_GROUP:
        from _cr12_surface_contract import frozen,controlled_initial
        record=frozen(c,GROUP/mode)
        record.update(mode=mode,classification='CONTROLLED_INITIAL_STATE',initial=controlled_initial(2 if mode=='S2' else 1))
        verify_inputs(record)
        return record
    ref=json.loads(R2.read_bytes())
    direct=dict(ref['direct_input_sha256'])
    for path in (Path(__file__),INITIAL,ROOT/'apps/isaaclab.python.rendering.kit',
                 *(Path(__file__).with_name(name) for name in ('_cr12_camera_mount.py','_cr12_camera_capture.py',
                    '_cr12_single_view_capture.py','_cr12_multi_robot_camera.py','_cr12_multi_robot_business_review.py','_cr12_multi_robot_runtime.py'))):
        direct[path.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    if GROUP in (SCAN_GROUP,READBACK_GROUP,MEASUREMENT_GROUP):
        for path in (Path(__file__).with_name('_cr12_rgbd_scan.py'), Path(__file__).with_name('_cr12_multi_robot_bridge.py'),
                     ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py'):
            direct[path.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
        if GROUP in (READBACK_GROUP,MEASUREMENT_GROUP):
            path=Path(__file__).with_name('_cr12_compact_closeout_io.py')
            direct[path.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
        if mode in ('I2','T1','T2','T3') + MEASUREMENT_MODES:
            path=Path(__file__).with_name('_cr12_drawable_scan.py')
            direct[path.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    if GROUP==MEASUREMENT_GROUP:
        for path in [GROUP/'geometry.json',*(Path(__file__).parent/name for name in
                ('analyze_cr12_measurement_geometry.py','_cr12_measurement_reference.py','_cr12_scanner_measurement.py','configs/trackscan_sharp49_ideal_v1.json'))]:
            direct[path.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    verify_inputs(dict(direct_input_sha256=direct,asset_sha256=ref['asset_sha256']))
    return dict(classification='SCANNER_MEASUREMENT_MODEL_DIAGNOSTIC' if GROUP==MEASUREMENT_GROUP else 'CONTROLLED_INITIAL_STATE',rgb_output=getattr(c,'rgb_output','sdk_default'),off_policy='accepted_window_v1',candidate=c.CANDIDATE,case_id=c.CASE,attempt_index=1,
        scenario=c.scenario.identity(),scene_contract=c.scene_contract(),limits=c.LIMITS,execution_conditions=c.execution_conditions(),
        run_group=dict(output_relative_path=(GROUP/mode).relative_to(ROOT).as_posix()),observation_selection='layout-b-training',
        representative=ref['representative'],evidence_revision=ref['evidence_revision'],c1_experiment=selection(),wait_policy=W8_POLICY,normal_watchdog_s=8.,
        closeout_contract='failed_closeout_v1',mode=mode,asset_sha256=ref['asset_sha256'],direct_input_sha256=direct,
        **({'scan_contract':c.scan_contract} if GROUP in (SCAN_GROUP,READBACK_GROUP,MEASUREMENT_GROUP) else {}))


def single_stage_launcher(launcher_class):
    # The 4.5 launcher sets create_new_stage=False but drops it from the SDK dictionary.
    # This fixture opens its own Stage. Avoid creating and immediately tearing down World0.
    class SingleStageLauncher(launcher_class):
        def _config_resolution(self, launcher_args):
            super()._config_resolution(launcher_args)
            self._sim_app_config['create_new_stage'] = False
    return SingleStageLauncher


def child(folder, *, selected_contract=None, isolated_runtime=None):
    from isaaclab.app import AppLauncher
    from _windows_runtime_startup import prepare_windows_runtime_args
    from _cr12_m2_a_representative import verify_inputs
    from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
    from run_cr12_carrier_transfer import candidate_outer_steps,read_wait_policy_entry,read_failed_closeout_entry_budget
    from run_cr12_carrier_poisson_reference import close_reference
    f=json.loads((folder/'preflight.json').read_bytes());verify_inputs(f)
    read_wait_policy_entry(f);read_failed_closeout_entry_budget(f)
    initial=f['initial'] if isolated_runtime or GROUP in (SURFACE_GROUP,UNIFIED_GROUP,REVIEW_GROUP,PREP_GROUP,ROUTE_GROUP,S2A_GROUP) else json.loads(INITIAL.read_bytes())
    c=selected_contract or contract(f['mode'])
    rec=CompactRecorder(folder,c.CASE)
    rec.result.update(no_cr12=False,no_mount=False,candidate=c.CANDIDATE)
    resources={};app=None;status=dict(mode=f['mode'],phase='constructor')
    write=lambda:atomic_compact_json(folder/'native.json',plain(status))
    config=folder/'private_config/user.config.json'
    config.parent.mkdir();config.write_text('{}',encoding='utf8')
    parser=argparse.ArgumentParser()
    AppLauncher.add_app_launcher_args(parser)
    args=parser.parse_args(launch_args('S2A0' if isolated_runtime else f['mode'],config))
    prepare_windows_runtime_args(args)
    status['kit_args']=args.kit_args;write()
    try:
        launcher_type=single_stage_launcher(AppLauncher) if isolated_runtime or GROUP in (PREP_GROUP,ROUTE_GROUP,S2A_GROUP) else AppLauncher
        launcher=launcher_type(args,fast_shutdown=True)
        app=launcher.app
        import carb
        import omni.kit.app
        settings=carb.settings.get_settings()
        status.update(phase='ready',headless=launcher._headless,experience=launcher._sim_experience_file,
            cameras=launcher._enable_cameras,camera_extension=omni.kit.app.get_app().get_extension_manager().get_enabled_extension_id('isaacsim.sensors.camera'),
            settings={k:settings.get(k) for k in ('/app/useFabricSceneDelegate','/app/window/enabled','/app/vulkan','/isaaclab/render/active_viewport',
            '/isaaclab/render/offscreen','/app/renderer/skipWhileMinimized','/app/renderer/waitIdle',
            '/app/hydraEngine/waitIdle','/omni/replicator/asyncRendering')})
        write()
        assert status['headless']==(f['mode']!='G') and status['cameras'] and status['settings']['/app/vulkan'] is False
        def factory(**kw):
            runtime_type=isolated_runtime or CameraRuntime
            if GROUP==MEASUREMENT_GROUP:
                from _cr12_measurement_reference import ReferenceRuntime
                runtime_type=ReferenceRuntime
            rt=runtime_type(**kw,initial=initial,folder=folder,output_dir=folder,
                evidence_prefix=resources['journal'].snapshot_prefix,stop_intent=rec.note_stop_intent,
                lifecycle_mark=rec.mark,candidate_contract=c)
            rt.scenario_reuse=FrozenScenarioReuse.from_frozen(f,run_id=rt.run_instance_id,role='NATIVE')
            return rt
        entry_app=app
        if f['mode']=='B3':
            class RenderOnlyApp:
                """Use the Kit render-only switch on an existing, gated outer update."""
                last_render_step=None
                subscription=None
                def __getattr__(self,name):
                    return getattr(app,name)
                def update(self):
                    rt=resources.get('runtime')
                    view=getattr(rt,'view_slot',None)
                    if not (view and view.camera_on and not view.camera_off and rt.current_boundary_handoff.active):
                        return app.update()
                    step=rt.clock()['post_count']
                    if step==self.last_render_step:
                        return app.update()
                    self.last_render_step=step
                    owner=rt.camera_team.owners[1]
                    if self.subscription is None:
                        import omni.hydratexture as ht
                        from omni.syntheticdata.scripts.SyntheticData import SyntheticData
                        product=owner._product.hydra_texture
                        sd=SyntheticData.Get()
                        diagnostic=dict(product=owner.product_path,engine=product.get_hydra_engine(),
                            vars={v:bool(sd.is_rendervar_enabled(owner.product_path,v)) for v in ('LdrColor','LdrColorSD')},
                            drawables=0,render_only_updates=0)
                        status['render_probe']=diagnostic
                        def drawable(ev):
                            handle=ev.payload['result_handle']
                            frame=product.get_frame_info(handle)
                            diagnostic.update(drawables=diagnostic['drawables']+1,frame=frame.get('frame_number'),
                                swh_frame=frame.get('swh_frame_number'),aovs=[dict(name=a['name'],
                                resolution=list(a['texture']['resolution']),format=str(a['texture']['format']))
                                for a in product.get_aov_info(handle,include_texture=True) if a.get('texture')])
                        self.subscription=product.get_event_stream().create_subscription_to_push_by_type(
                            ht.EVENT_TYPE_DRAWABLE_CHANGED,drawable,name='isolated_product_output_probe')
                    key='/app/player/playSimulations'
                    previous=settings.get(key)
                    before=rt.clock()
                    try:
                        settings.set_bool(key,False)
                        app.update()
                    finally:
                        if previous is None:
                            settings.destroy_item(key)
                        else:
                            settings.set_bool(key,previous)
                    status['render_probe']['render_only_updates']+=1
                    if before!=rt.clock():
                        raise RuntimeError('Render-only update advanced the Physics clock')
                    write()
            entry_app=RenderOnlyApp()
        params=SimpleNamespace(case_id=c.CASE,run_role=c.CASE,output_dir=folder)
        for rt in candidate_outer_steps(params,f,rec,entry_app,resources,candidate_contract=c,candidate_scene=scene,
                runtime_class=factory,source_class_factory=make_source_class,preplay_hook=controlled_preplay):
            pass
        rt=resources['runtime']
        status.update(phase='camera_verified' if rt.finished_camera else 'stopped',first_failure=rt.first_failure,
                      physics=rt.clock(),arrived=rt.arrival is not None)
        if rt.camera_initialized:
            status['owner_summary']=rt.camera_team.owners[rt.scan_robot].summary()
            rt.persist()
        write()
    except BaseException:
        status.update(phase='error',error=traceback.format_exc());write()
        raise
    finally:
        if app is not None:
            rt=resources.get('runtime')
            if rt is not None:
                try:
                    status.update(physics=rt.clock(),first_failure=rt.first_failure,arrived=rt.arrival is not None)
                    rt.persist()
                    if rt.camera_initialized:
                        status['owner_summary']=rt.camera_team.owners[rt.scan_robot].summary()
                except Exception as exc:
                    status['diagnostic_error']=str(exc)
            status.update(close_started=True);write()
            close_reference(rec,resources,app,lambda *args:None)
            status.update(close_returned=rec.result.get('app_close_returned'));write()


def supervise(mode):
    dest=GROUP/mode/'attempt_01'
    if GROUP in (READBACK_GROUP,MEASUREMENT_GROUP,SURFACE_GROUP,UNIFIED_GROUP,REVIEW_GROUP,PREP_GROUP,ROUTE_GROUP,S2A_GROUP):
        prior=sum(json.loads(path.read_bytes())['elapsed_s'] for path in GROUP.glob('*/attempt_01/owner.json'))
    elif GROUP==SCAN_GROUP:
        earlier=[GROUP/'A1/owner.json', GROUP/'A2/owner.json']
        if mode=='I2':earlier.append(GROUP/'I1/attempt_01/owner.json')
        prior=sum(json.loads(path.read_bytes())['elapsed_s'] for path in earlier)
    elif GROUP==RECOVERY_GROUP:
        earlier=[GROUP/'A1/owner.json',*(GROUP/name/'attempt_01/owner.json' for name in ('B1','B2')[:int(mode[1])-1])]
        prior=sum(json.loads(path.read_bytes())['elapsed_s'] for path in earlier)
    else:
        if any((GROUP/name/'attempt_01').exists() for name in ('G','H2')) or (mode!='H' and not (GROUP/'H/attempt_01/owner.json').exists()):
            raise ValueError('Invalid order for authorized comparison')
        prior=0. if mode=='H' else json.loads((GROUP/'H/attempt_01/owner.json').read_bytes())['elapsed_s']
    f=freeze(mode)
    return run_owned(f,dest,prior,Path(__file__).resolve(),600.)


def run_owned(f,dest,prior,entry,owned_limit):
    import subprocess,sys
    from _cr12_owned_process import WindowsJob
    from _cr12_failure_closeout_contract import validate_administrative_budget
    from supervise_cr12_carrier_poisson_reference import build_child_environment
    mode=f['mode']
    cumulative=f['limits']['cumulative_tree_s']
    dest.mkdir(parents=True)
    atomic_compact_json(dest/'preflight.json',f)
    job=WindowsJob()
    start=time.monotonic()
    budget=dict(schema='cr12_failed_closeout_administrative_budget_v1',candidate=f['candidate'],
        closeout_contract=f['closeout_contract'],clock_domain='python.time.monotonic.system_wide',
        source='owned_supervisor_before_resume',clock_implementation=time.get_clock_info('monotonic').implementation,
        supervisor_started_s=start,issued_at_s=time.monotonic(),run_group=str(dest.parent),attempt_path=str(dest),attempt_index=1,
        owned_limit_s=owned_limit,cumulative_limit_s=cumulative,prior_cumulative_s=prior,owned_hard_deadline_s=start+owned_limit,
        cumulative_hard_deadline_s=start+cumulative-prior,closing_seconds=60.,closing_reserve_s=5.,owned_reserve_s=10.,
        cumulative_reserve_s=10.,earlier_closing_started_s=None,play_hard_deadline_s=None,deadline_kind='RAW_HARD_NOT_RESERVE_SUBTRACTED')
    from _cr12_failure_closeout_contract import apply_resource_plan
    apply_resource_plan(budget,f['limits'])
    validate_administrative_budget(budget)
    env,_,_=build_child_environment(f,attempt=dest,administrative_budget=budget)
    env['HEADLESS']='0' if mode=='G' else '1'
    argv=[sys.executable,'-B','-X','utf8','-u',str(entry),'--child',str(dest)]
    result=dict(budget=budget,argv=argv,forced=False)
    try:
        with (dest/'console.txt').open('xb') as log:
            proc=subprocess.Popen(argv,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT,
                                  creationflags=subprocess.CREATE_NO_WINDOW|4)
            job.assign(proc);job.resume(proc);result.update(pid=proc.pid,app_commands=1)
            deadline=None if f['limits'].get('soft_resource_wall') else min(budget['owned_hard_deadline_s'],budget['cumulative_hard_deadline_s'])-1.
            from _cr12_failure_closeout_contract import poll_stop_origin
            trace_offset=0
            constructor_deadline=None
            while job.pids():
                status_path=dest/'native.json'
                status=json.loads(status_path.read_bytes()) if status_path.exists() else {}
                now=time.monotonic()
                if f['limits'].get('soft_resource_wall'):
                    trace_offset,stop=poll_stop_origin(dest/'entry_trace.jsonl',trace_offset)
                    if stop is not None:
                        deadline=stop+60. if deadline is None else min(deadline,stop+60.)
                if f['limits'].get('soft_resource_wall') and status.get('phase')=='constructor':
                    if constructor_deadline is None:constructor_deadline=now+f['limits']['constructor_s']
                else:constructor_deadline=None
                if status.get('close_started') or (f['limits'].get('soft_resource_wall') and proc.poll() is not None):
                    if deadline is None:deadline=time.monotonic()+60.
                    else:deadline=min(deadline,time.monotonic()+60.)
                if any(end is not None and now>=end for end in (deadline,constructor_deadline)):
                    result.update(forced=True,pids_before=job.pids());job.terminate();break
                time.sleep(.2)
            result.update(exit_code=proc.wait(),remaining=job.pids())
    finally:
        job.close();result.update(elapsed_s=time.monotonic()-start)
        atomic_compact_json(dest/'owner.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    which=parser.add_mutually_exclusive_group(required=True)
    which.add_argument('--child',type=Path);which.add_argument('--mode',choices=('H','G','H2','B1','B2','B3','I1','I2','T1','T2','T3') + MEASUREMENT_MODES + SURFACE_MODES + tuple(UNIFIED_PAIRS) + tuple(REVIEW_PAIRS) + tuple(PREP_PAIRS) + tuple(ROUTE_PAIRS) + tuple(S2A_PAIRS))
    args=parser.parse_args()
    if args.mode in S2A_PAIRS or (args.child and args.child.parent.parent==S2A_GROUP):
        GROUP=S2A_GROUP
    if args.mode in ROUTE_PAIRS or (args.child and args.child.parent.parent==ROUTE_GROUP):
        GROUP=ROUTE_GROUP
    if args.mode in PREP_PAIRS or (args.child and args.child.parent.parent==PREP_GROUP):
        GROUP=PREP_GROUP
    if args.mode in REVIEW_PAIRS or (args.child and args.child.parent.parent==REVIEW_GROUP):
        GROUP=REVIEW_GROUP
    if args.mode in UNIFIED_PAIRS or (args.child and args.child.parent.parent==UNIFIED_GROUP):
        GROUP=UNIFIED_GROUP
    if args.mode in SURFACE_MODES or (args.child and args.child.parent.parent==SURFACE_GROUP):
        GROUP=SURFACE_GROUP
    if args.mode in MEASUREMENT_MODES or (args.child and args.child.parent.parent==MEASUREMENT_GROUP):
        GROUP=MEASUREMENT_GROUP
    if (args.mode or '').startswith('B') or (args.child and args.child.parent.parent==RECOVERY_GROUP):
        GROUP=RECOVERY_GROUP
    if (args.mode or '').startswith('I') or (args.child and args.child.parent.parent==SCAN_GROUP):
        GROUP=SCAN_GROUP
    if (args.mode or '').startswith('T') or (args.child and args.child.parent.parent==READBACK_GROUP):
        GROUP=READBACK_GROUP
    child(args.child) if args.child else supervise(args.mode)


