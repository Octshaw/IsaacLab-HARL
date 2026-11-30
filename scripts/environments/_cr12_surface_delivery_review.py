"""Join natural N4 deliveries to reopened RGB-D artifacts and the original reward ledger."""
import json
import math
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image
from _cr12_m2_b_c1 import selection
from _cr12_rgbd_scan import validate_payload


def require(value, message):
    if not value:
        raise ValueError(message)


class SurfaceDeliveryReview:
    def __init__(self, folder, contract):
        self.folder = Path(folder)
        self.contract = contract
        self.blocks = []
        self.deliveries = {}
        self.c1 = set()
        self.camera_prepared = False
        self.captures = set()
        self.released = {}
        self.errors = []
        self.complete = False

    def consume(self, row, ref):
        if self.errors:
            return
        try:
            event = row['event']
            if event == 'm2_camera_prepared':
                require(row.get('frame_pose_guard')==self.contract.frame_pose_guard,'Frame pose guard differs')
                self.camera_prepared = True
            elif event == 'mounted_parameter_admission':
                robot = row['robot_id']
                if getattr(self.contract,'formal_force',False):
                    servo=self.contract.servo_settings
                    cfg=dict(kp=servo['kp'],kd=servo['kd'],max_force=servo['effort_limit'])
                elif getattr(self.contract,'standard_servo',False):
                    from _cr12_standard_joint_servo import settings
                    cfg=dict(kp=[0.]*6,kd=[0.]*6,max_force=settings()['effort_limit'])
                else:
                    cfg=selection()['parameters']
                joints = row['evidence']['joints']
                for api, key in [('get_dof_stiffnesses','kp'), ('get_dof_dampings','kd'), ('get_dof_max_forces','max_force')]:
                    np.testing.assert_allclose(joints[api], cfg[key], rtol=1e-4, atol=1e-6)
                self.c1.add(robot)
            elif event == 'm2_block_complete':
                self.blocks.append((row['start_step'], row['end_step'], row['receipts'], row['outcome'], row['terminal']))
            elif event == 'm2_receipt':
                receipt = row['receipt']
                task = receipt['task_id']
                if receipt.get('outcome')=='cancelled':
                    cap=receipt['capture_id']
                    require(cap not in self.released and receipt['acquired'] is False and row['metadata'] is None,
                            'Invalid no-data delivery')
                    self.released[cap]=receipt
                    return
                if getattr(getattr(self.contract,'scenario',None),'execution_recovery',None):
                    require(receipt.get('outcome')=='completed' and receipt.get('acquired') is True, 'Invalid scan receipt')
                require(task not in self.deliveries, 'Duplicate task receipt')
                self.deliveries[task] = (receipt, row['metadata'])
            elif event == 'm2_artifact_saved':
                self.check_capture(row)
        except (OSError, ValueError, KeyError, TypeError, AssertionError) as error:
            self.errors.append(dict(sequence=ref['journal_sequence'], error=str(error)))

    def check_capture(self, row):
        receipt, metadata = self.deliveries[row['task_id']]
        require((row['receipt'],row['metadata']) == (receipt,metadata), 'Foreign delivery artifact')
        path = self.folder/row['relative_path']
        root = path.parent
        stored = json.loads((root/'metadata.json').read_bytes())
        require(all(stored[k]==row[k] for k in ('relative_path','receipt','metadata','file_sha256','rgba_sha256')),
                'Artifact manifest differs from raw delivery')
        require(json.loads((root/'capture_metadata.json').read_bytes())==metadata, 'RGB-D metadata differs')
        with Image.open(path) as image:
            rgba = np.array(image.convert('RGBA'))
        with Image.open(root/'capture.png') as image:
            np.testing.assert_array_equal(image, rgba)
        require(hashlib.sha256(path.read_bytes()).hexdigest()==row['file_sha256']
                and hashlib.sha256(rgba.tobytes()).hexdigest()==row['rgba_sha256'], 'Delivery PNG differs')
        header, body = (root/'pointcloud_world.ply').read_bytes().split(b'end_header\n',1)
        xyz = np.frombuffer(body,dtype='<f4').reshape(-1,3)
        require(f'element vertex {len(xyz)}\n'.encode() in header, 'PLY count differs')
        z=np.load(root/'depth.npy',allow_pickle=False)
        validate_payload(dict(rgba=rgba,depth=z,xyz_world=xyz),metadata)
        if getattr(self.contract,'standard_servo',False):
            projection=np.asarray(metadata['scan']['drawable']['projection'])
            camera_world=np.linalg.inv(np.asarray(metadata['scan']['drawable']['view']).T)
            v,u=np.nonzero(np.isfinite(z)&(z>=.1)&(z<=.5))
            h,w=z.shape
            x=(2*(u+.5)/w-1+projection[2,0])/projection[0,0]
            y=(1-2*(v+.5)/h+projection[2,1])/projection[1,1]
            optical=np.stack([x*z[v,u],y*z[v,u],-z[v,u]],axis=1)
            np.testing.assert_array_equal((optical@camera_world[:3,:3].T+camera_world[:3,3]).astype(np.float32),xyz)
        task = row['task_id']
        require(task not in self.captures, 'Repeated scan artifact')
        self.captures.add(task)

    def finish(self):
        if self.errors:
            return
        try:
            with (self.folder/'nearest_reward.jsonl').open(encoding='utf8') as stream:
                records = [json.loads(line) for line in stream]
            source = records[0]
            policy = 'EXTERNAL_NEAREST' if self.contract.METHOD=='nearest' else self.contract.METHOD
            require(source['event']=='source' and source['policy_source']==policy and source['on_policy'] is False
                    and source['scenario']==self.contract.scenario.identity(), 'Wrong reward source')
            require(sum(row['event']=='source' for row in records)==1 and not any(
                row['event']=='observation_error' for row in records),'Ledger source or settlement error')
            require(all(row['run_instance_id']==source['run_instance_id'] for row in records), 'Mixed ledger runs')
            rewards = [row for row in records if row['event']=='reward']
            opens = [row for row in records if row['event']=='next_open']
            require(len(rewards)==len(self.blocks), 'Missing D12 reward')
            expected_opens = []
            for i,(row,block) in enumerate(zip(rewards,self.blocks),1):
                start,end,receipts,outcome,terminal = block
                owners = sorted([r['task_id'],r['robot_id']] for r in receipts if r['outcome']=='completed')
                require(end-start==12 and row['block_index']==i and row['physics_step_before']==start
                        and row['physics_step_after']==end and sorted(row['completed_task_owners'])==owners
                        and row['delta_completion']==len(owners) and math.isclose(row['delta_seconds'],.1)
                        and math.isclose(row['team_reward'],len(owners)-.0004,abs_tol=1e-8), 'D12 reward or task identity differs')
                for k in ('authority_receipt_id','facts_consume_token'):
                    require(row[k]==np.asarray(outcome[k]).item() and all(r[k]==row[k] for r in receipts),'Wrong reward receipt')
                for r in receipts:
                    require(r['run_instance_id']==source['run_instance_id'] and
                            row['transition_key']==[r[k] for k in ('env_id','episode_generation','transition_generation')],
                            'Reward transition differs from delivery')
                require(bool(row['terminated'] or row['truncated'])==terminal,'Terminal reward differs')
                if owners and not terminal:
                    expected_opens.append(row)
            require(len(opens)==len(expected_opens), 'Missing or duplicated post-completion OPEN')
            for op,reward in zip(opens,expected_opens):
                require(op['block_index']==reward['block_index']+1 and op['completed_transition_key']==reward['transition_key']
                        and all(op[k]==reward[k] for k in ('authority_receipt_id','facts_consume_token','completed_task_owners'))
                        and all(not legal[t] for t,_ in reward['completed_task_owners'] for legal in op['available_actions'][0]),
                        'Next OPEN does not follow exact completion')
            acks = [r for r in records if r['event']=='terminal_ack']
            self.complete = (bool(rewards) and rewards[-1]['terminated'] and not rewards[-1]['truncated']
                and len(acks)==1 and all(acks[0][k]==rewards[-1][k] for k in ('transition_key','authority_receipt_id','facts_consume_token'))
                and self.camera_prepared and self.c1=={0,1,2} and set(self.deliveries)==self.captures=={0,1,2,3})
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            self.errors.append(dict(error=str(error)))

    def summary(self):
        return dict(name='surface_delivery_reward',verified=not self.errors,complete=bool(self.complete),errors=self.errors,
                    receipts=[v[0] for v in self.deliveries.values()],captures=sorted(self.captures),release_receipts=list(self.released.values()),
                    **({'standard_servo_robots':sorted(self.c1)} if getattr(self.contract,'standard_servo',False) else {'c1':sorted(self.c1)}),
                    reward_blocks=len(self.blocks))
