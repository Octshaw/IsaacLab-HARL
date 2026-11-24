"""Explicit representative R7 profile. Production authoring and the R4 writer are shared."""
import json
import math
from pathlib import Path
import subprocess

import numpy as np
import _cr12_r4_d1_representative as r4
from _cr12_m2_a_representative import ROOT, verify_inputs
from _cr12_multi_robot_fixture import paths

R7_GROUP = 'logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13'
R4_INPUT = r4.CONFIG.parent / 'pre/representative/r4_reference.json'
R4_SHA = '836d73e848c8f0bf8434227ea48d4b2bb3885fac0fdca35c11d3f7de92da4379'
CONFIG = r4.SCRIPTS/'configs/cr12_m3n50_r1_t13_r7_d1_k1_v1.json'
R6 = CONFIG.with_name('cr12_j4_stiffness_candidate_r6_v1.json')
UPDATED = {'scripts/environments/'+name+'.py' for name in ('_cr12_m2_a_representative','_cr12_multi_robot_runtime','_cr12_multi_robot_review','_cr12_r4_d1_representative')}
EXTRA = (CONFIG,R6,Path(__file__).resolve(),r4.SCRIPTS/'_cr12_r7_d1_k1_review.py',
         ROOT/'source/isaaclab_tasks/test/test_cr12_r7_d1_k1.py')
K0 = [200,4000,2000,200,1000,150]
K1 = [200,4000,2000,300,1000,150]
KD = [20,550,166,12,37,7]


def validate_record(record):
    old = json.loads(R4_INPUT.read_bytes())
    r4.require(r4.digest(R4_INPUT) == record['r4_prepared_sha256'] == R4_SHA, 'R4 preflight identity differs')
    spec = json.loads(CONFIG.read_bytes())
    reference = json.loads(R6.read_bytes())
    r4.require(record['stiffness_experiment'] == spec and spec['pair'] == [1,13] and spec['joint']=='joint_4'
               and spec['stiffness_nm_per_rad']==K1[3] and spec['classification']=='EXPERIMENTAL_D1_K1_CONFIGURATION'
               and reference['K0']==K0 and reference['K1']==K1 and reference['kd']==KD
               and reference['max_force']==r4.D1 and reference['max_velocity']==0.2,
               'R7 stiffness or drive source differs')
    for key, value in old.items():
        if key not in ('direct_input_sha256','run_group','source_scope','repository_head'):
            r4.require(record[key]==value,'R7 changed an R4 input: '+key)
    direct = record['direct_input_sha256']
    r4.require(set(direct) == set(old['direct_input_sha256']) | {p.relative_to(ROOT).as_posix() for p in EXTRA}
               and all(direct[key]==v for key,v in old['direct_input_sha256'].items() if key not in UPDATED),
               'Unexpected source change outside R7')


class D1K1Representative(r4.D1Representative):
    def apply_representative_stiffness(self, stage, team, runtime):
        from pxr import Usd, UsdPhysics
        from _cr12_mounted_transfer_scene import selected_configuration
        r4.require(not runtime._armed and runtime.sim_view is None and team['stage_object_id']==hex(id(stage)),
                   'R7 requires the original stopped Stage before tensor startup')
        original, _ = selected_configuration()
        r4.require(original['stiffness']==K0 and original['damping']==KD and original['effort_limits']==r4.BASE,
                   'Production PD identity differs')
        attrs, before = [], []
        for robot, ctx in enumerate(team['robots']):
            info = ctx['info']
            root = paths(robot,scenario=self.scenario)['robot']
            name = 'joint_4'
            prim = stage.GetPrimAtPath(info['joint_paths'][name])
            joint = UsdPhysics.RevoluteJoint(prim)
            r4.require(joint and str(prim.GetPath()).startswith(root+'/') and prim.GetName()==name
                       and list(map(str,joint.GetBody0Rel().GetTargets()))==[info['body_paths']['link_3']]
                       and list(map(str,joint.GetBody1Rel().GetTargets()))==[info['body_paths']['link_4']]
                       and ctx['selected_pd']==original,'Wrong mounted J4 or original PD')
            attr = UsdPhysics.DriveAPI(prim,'angular').GetStiffnessAttr()
            attrs.append(attr)
            before.append(float(attr.Get()))
        r4.require(len(attrs)==3 and np.allclose(before,math.radians(200),rtol=1e-6), 'Expected three baseline joints')
        session = stage.GetSessionLayer()
        r4.require(session.anonymous, 'Missing private anonymous Stage layer')
        with Usd.EditContext(stage,session):
            r4.require(attrs[1].Set(math.radians(K1[3])), 'Instance K1 authoring failed')
        after = [float(a.Get()) for a in attrs]
        owners = [a.GetPropertyStack(Usd.TimeCode.Default())[0].layer.identifier for a in attrs]
        r4.require(np.allclose(after, np.radians([200,300,200]),rtol=1e-6) and owners[1]==session.identifier
                   and after[0]==before[0] and after[2]==before[2], 'Unexpected composed team stiffness')
        team['robots'][1]['selected_pd'] = dict(original, name='R7_K1', changed_joints=['joint_4'],stiffness=K1.copy())
        return dict(phase='AFTER_BASELINE_SCENE_ADMISSION_BEFORE_PLAY',stage=stage.GetRootLayer().identifier,
                    session=session.identifier, property_paths=[str(a.GetPath()) for a in attrs], strongest_layers=owners,
                    before_Nm_per_degree=before,after_Nm_per_degree=after,write_count=1)


def prepare():
    from _cr12_m2_a_representative import contract_from_record
    frozen = json.loads(R4_INPUT.read_bytes())
    frozen.update(run_group=dict(output_relative_path=R7_GROUP), source_scope='R7 r1 scoped D1+K1',
                  r4_prepared_sha256=r4.digest(R4_INPUT),stiffness_experiment=json.loads(CONFIG.read_bytes()),
                  repository_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    for path in [*(ROOT/name for name in UPDATED),*EXTRA]:
        frozen['direct_input_sha256'][path.relative_to(ROOT).as_posix()] = r4.digest(path)
    verify_inputs(frozen)
    contract_from_record(frozen)
    target = ROOT/R7_GROUP/'preflight/prepared.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('x',encoding='utf8') as f:
        json.dump(frozen,f,indent=2,allow_nan=False)
    return target


if __name__ == '__main__':
    print(prepare())
