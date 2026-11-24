"""Isolated R8 on the R6 mounted owner. Targets are applied only between physics steps."""
import ast
import copy
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import run_cr12_j4_stiffness_probe as r6
import _cr12_reselected_control as a2
import _cr12_identifiable_translation_contract as source_checks
from _cr12_acceleration_diagnostic_contract import ACCELERATION_GATES
from _cr12_demo_fd_diagnostic import TWIST_REVISION
from _cr12_mobile_native import _pose_xyzw
from _cr12_asset_math import BODY_NAMES, JOINT_NAMES
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_kinematic_carrier import CarrierMotionWriter

pc, scene = r6.pc, r6.scene
GROUP = scene.ROOT / 'logs/scan_assignment/20261124_cr12_phys_r8_full_arm'
ENTRY = 'scripts/environments/run_cr12_full_arm_tuning.py'
SCHEMA = 'cr12_bounded_full_arm_tuning_r8_v1'
GAIN_SOURCE = Path(sys.prefix) / 'Lib/site-packages/isaacsim/exts/isaacsim.robot_setup.gain_tuner/isaacsim/robot_setup/gain_tuner/gains_tuner.py'
BASE_KP = np.array([200,4000,2000,300,1000,150])
BASE_KD = np.array([20,550,166,12,37,7])


def selected(f):
    c = r6.isolated.select_contract()
    c.CANDIDATE, c.OUTPUT, c.LIMITS = SCHEMA, GROUP/f['run'], f['limits']
    c.limits = lambda case: f['limits']
    return c


def validate(f, index=None):
    assert f['candidate'] == SCHEMA and index in (None, 1) and f['attempt_index'] == 1
    assert f['scene_contract'] == r6.isolated.scene_contract()
    assert f['mode'] in ('screen','a2') and f['arm'] in ('C1','C2','C3')
    cfg = f['settings']
    for values, lo, hi in ((cfg['kp'], .75*BASE_KP, 1.5*BASE_KP), (cfg['kd'], .75*BASE_KD, 1.5*BASE_KD),
                           (cfg['max_force'], [20,150,60,10,10,5], [20,200,80,15,10,5])):
        assert np.all(np.asarray(values)>=lo) and np.all(np.asarray(values)<=hi)
    if f['arm']=='C1':
        assert cfg == dict(kp=BASE_KP.tolist(), kd=BASE_KD.tolist(), max_force=[20,150,60,10,10,5])
    assert 0 < f['limits']['owned_tree_s'] <= 1800


def official_wave(center, amplitude, period):
    # Only the installed trajectory factory is needed. Avoid a second articulation
    # owner and GUI/Kit import side effects. Preserve its original AST and signature.
    source = ast.parse(GAIN_SOURCE.read_text(encoding='utf8'))
    cls = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name=='GainTuner')
    method = next(node for node in cls.body if getattr(node,'name','')=='get_sinusoidal_joint_commands')
    ns = dict(np=np)
    exec(compile(ast.Module(body=[method],type_ignores=[]),str(GAIN_SOURCE),'exec'), ns)
    bounds = SimpleNamespace(get_clipped_joint_ranges=lambda:(center-abs(amplitude),center+abs(amplitude)))
    return ns[method.name](bounds, amplitude*2*np.pi/period, period)


def apply(stage, ctx, f):
    from pxr import Usd, UsdPhysics
    cfg = f['settings']
    with Usd.EditContext(stage,stage.GetSessionLayer()):
        for j, name in enumerate(JOINT_NAMES):
            drive=UsdPhysics.DriveAPI(stage.GetPrimAtPath(ctx['info']['joint_paths'][name]),'angular')
            drive.CreateDampingAttr().Set(math.radians(cfg['kd'][j]))
    return r6.apply_condition(stage,ctx,dict(f,settings=dict(cfg,**{f['arm']:cfg['kp']})))


class Runtime(r6.HoldRuntime):
    def _physics_limits(self):
        return self.frozen['limits']

    def emit(self, row):
        if row.get('event') in ('isolated_target_attempt','isolated_target_commit','native_getter_partial',
                                'physics_pre','legacy_enter','legacy_exit','sequential_legacy_entry','sequential_legacy_exit'):
            return
        return super().emit(row)

    def callback(self,demo,dt,original_target):
        self._guard()
        self.protocol_callback_attempts += 1
        self._current = self._read('r8_boundary')
        self._phase = self._current['clock']['phase']
        clock = self.native_clock()
        if self.backend is None:
            self.backend = self.backend_factory(self)
            self.backend.initialize()
            self.initialization_boundary_reached = True
            self.writer = CarrierMotionWriter(self.backend.provider,clock_contract=None)
            self.backend.set_initial(self.frozen['common'])
            self._initial_post = clock[0]
            self.case_index = self.case_step = 0
            self.reference = None
            self.mon = None
            self.done = False
            self.active = None
        self.completed = clock[0]-self._initial_post
        self.protocol_callbacks += 1
        if self.frozen['mode']=='screen':
            self.screen(clock)
        else:
            self.position(clock,demo.context)
        assert self.native_clock()==clock

    def screen(self, clock):
        b = self.backend
        case = self.frozen['cases'][self.case_index]
        n = self.case_step
        q0 = np.array(case['q'])
        if n==0:
            b.set_initial(dict(self.frozen['common'],q=q0,q_target=case['target']))
            if case['name']=='T3':
                amp=np.array(case['amplitude'])
                self.wave=official_wave(q0+amp,amp,2.)
        s = b.hold_sample()
        link=b.articulation.get_link_transforms()[0,b.provider.body_ids[BODY_NAMES.index('link_6')]]
        scan=pc.scanner_from_ee(_pose_xyzw(link))
        peak=None
        if self.completed:
            contacts=b.read_contacts()
            peak=max(v['max_forbidden_pair_force_n'] for v in contacts['bodies'].values())
        self.emit(dict(event='r8_sample',case=case['name'],n=n,clock=clock,**s,
                       scanner=pc.pose_to_wxyz(scan),forbidden_N=peak))
        if n==case['steps']:
            self.case_index += 1
            self.case_step=0
            if self.case_index==len(self.frozen['cases']):
                self.done=True
                SequentialLegacyRuntime.seal(self)
            return
        q=np.array(case['target']); v=np.zeros(6)
        t=(n+1)/120.
        if case['name']=='T2':
            u=min(1.,t/1.5)
            q[1]+=.04*a2.smooth(u)
            v[1]=.04*30*u**2*(1-u)**2/1.5
        if case['name']=='T3':
            q=self.wave[0](min(t,4.));v=self.wave[1](min(t,4.))
        assert max(abs(v))<=.15 and np.all(np.isfinite(q))
        ids=b.provider.joint_ids
        for val, setter in ((q,b.articulation.set_dof_position_targets),(v,b.articulation.set_dof_velocity_targets)):
            native=np.zeros((1,6),np.float32);native[0,ids]=val
            setter(native,np.array([0],np.uint32))
        self.case_step+=1

    def position(self,clock,ctx):
        b=self.backend
        b.sim.update_articulations_kinematic()
        s=b.provider.read()
        qt,vt,_=b.targets()
        scanner=pc.scanner_from_ee(s['body_poses']['link_6'])
        n=self.completed
        self.emit(dict(event='r8_sample',case='A2',n=n,clock=clock,q=s['q'],dq=s['dq'],q_target=qt,
                       v_target=vt,root=s['root_pose'],carrier=s['carrier']['pose'],scanner=pc.pose_to_wxyz(scanner)))
        if self.active is not None:
            assert np.array_equal(self.active[0],qt) and np.array_equal(self.active[1],vt)
        b._validate_sample(s)
        self.writer._check_spatial(s)
        failures=list(source_checks.source_pose_metrics(s)['failures'])
        if n:
            pair=source_checks.pair_metrics(self.last_sample,s,root_linear_fd_revision=TWIST_REVISION)
            for failure in pair['failures']:
                if failure['gate'] in ACCELERATION_GATES and math.isfinite(failure['value']):
                    self.emit(dict(event='r8_model_acceleration',n=n,value=failure))
                else:
                    failures.append(failure)
        for pose in (s['carrier']['pose'],s['root_pose'],s['body_poses']['agv']):
            pe,ae=pc.pose_error(pose,self.frozen['common']['carrier'])
            if pe>.0005 or ae>.001:
                failures.append(dict(station_m=pe,station_rad=ae))
        if failures:
            raise ValueError(str(failures))
        self.last_sample=s
        b.read_contacts()
        geom=scene.validate_current_geometry(ctx,s,execution_phase='ARM_POSITIONING',profile=scene.DEMO_PROFILE)
        if geom['status']!='PASS':
            raise ValueError(str(geom['problems']))
        if self.reference is None:
            self.controller=pc.CommandIntegrator(s['q'],limits=b.parameter_admission['joints']['get_dof_limits'],
                profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))
            self.controller._previous=qt.copy()
            self.reference=a2.ActualStartReference(s,self.frozen['goal'],ctx['model'],self.controller.limits,self.frozen['seed'])
            self.mon=a2.monitor(self.reference,self.controller)
            self.t0=clock[1]
            self.emit(dict(event='r8_reference',value=self.reference.record()))
        self.controller.check_actual(s['q'],s['dq'])
        if n:
            mon=self.mon.observe(n,clock[1]-self.t0,scanner,self.reference.reference(n*pc.DT),
                                 self.reference.goal,s['dq'],guards_passed=True)
            self.emit(dict(event='r8_monitor',n=n,monitor=mon))
            if self.mon.reached:
                self.done=True
                SequentialLegacyRuntime.seal(self)
                return
        try:
            proposal,_,_=a2.propose(self.controller,s,self.reference,n+1)
        except Exception as exc:
            qc,_=a2.numpy_dls_actual(s,self.reference.pose(n),ctx['model'])
            raw=qc-np.asarray(s['q'])
            candidate=self.controller.previous.astype(float)+self.reference.increment(n+1,s)+a2.GAIN*self.controller.dt*raw
            self.emit(dict(event='r8_rejected',n=n+1,error=str(exc),details=getattr(exc,'details',{}),
                           previous=self.controller.previous,q=s['q'],nominal=self.reference.joint(n+1),
                           raw_dls=raw,reconstructed_unsubmitted_error=candidate-np.asarray(s['q'])))
            raise
        pred=scene.validate_positioning_prediction(ctx,s,proposal.q,profile=scene.DEMO_PROFILE)
        if pred['status']!='PASS':
            raise ValueError(str(pred))
        b.submit_proposal(s,self.controller,proposal)
        self.active=(proposal.q.copy(),proposal.dq.copy())

    def summary(self):
        result=SequentialLegacyRuntime.summary(self)
        result.update(status='COMPLETE' if getattr(self,'done',False) else 'INCOMPLETE',
                      completed=self.completed,monitor=getattr(getattr(self,'mon',None),'last_sample',None))
        return result


def run(args,f,recorder,app,resources):
    from _cr12_sleep_off_override import apply_sleep_off,capture_timing
    c=selected(f)
    def source(base,rt):
        class Mounted(r6.mounted.make_source_class(base,rt)):
            def create(self,stage):
                self._stage=stage
                scene.author_mounted_world(stage)
                carrier=np.array(f['common']['carrier'])
                self.context=scene.author_mounted_instance(stage,initial_position=carrier[:3,3].tolist(),
                    initial_yaw=math.atan2(carrier[1,0],carrier[0,0]),collision_refinement_config=f['collision_refinement'])
                self.context['sleep_off_override']=apply_sleep_off(stage,self.context['info'],profile=scene.DEMO_PROFILE,
                    timing=capture_timing(rt,self,phase='SOURCE_CREATE_AFTER_MOUNTED_COMPOSITION'))
        return Mounted
    def backend(rt):
        ctx=resources['demo'].context
        cfg=f['settings']
        config=copy.copy(ctx['configuration']);config.EFFORT_LIMITS=cfg['max_force']
        return r6.HoldAdapter(rt.sim_view,rt.native,info=ctx['info'],model=ctx['model'],expected_bodies=ctx['expected']['bodies'],
            usd_bodies=ctx['info']['bodies'],configuration=config,selected_pd=dict(ctx['selected_pd'],stiffness=cfg['kp'],damping=cfg['kd']),
            ground_path=ctx['ground_path'],clock=rt.native_clock,guard=rt._guard,record=rt.emit,carrier_path=ctx['carrier_path'])
    r6.minimal.run_candidate(args,f,recorder,app,resources,candidate_contract=c,candidate_scene=scene,
        runtime_class=lambda **kw:Runtime(**kw,frozen=f,selected_contract=c,backend_factory=backend),
        source_class_factory=source,preplay_hook=lambda stage,demo,rt:apply(stage,demo.context,f))


if __name__=='__main__':
    dest=Path(sys.argv[sys.argv.index('--output-dir')+1]).resolve()
    f=json.loads((dest/'preflight.json').read_bytes())
    raise SystemExit(r6.mounted.main(candidate_contract=selected(f),validator=validate,runner=run))

