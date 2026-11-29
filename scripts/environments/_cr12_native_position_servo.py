"""Single owned native angular target pair. No external effort writer."""
import numpy as np
from _cr12_asset_math import JOINT_NAMES

IDENTITY = 'cr12_pure_native_acceleration_v1'

class NativePositionServo:
    def __init__(self, view, cfg, owner):
        self.view,self.owner = view,owner
        names=list(view.shared_metatype.dof_names)
        if cfg['joint_names']!=list(JOINT_NAMES) or sorted(names)!=sorted(JOINT_NAMES) or view.count!=1:
            raise ValueError('Native position owner requires one identified six-axis view')
        self.ids=[names.index(n) for n in JOINT_NAMES]
        self.closed=False
        self.last=None

    def handoff(self,previous,successor):
        if self.closed or previous!=self.owner or successor is None:
            raise ValueError('Invalid position-target ownership transfer')
        self.owner=successor

    def prepare(self,owner,step,q,dq,qref,vref,unused):
        if self.closed or owner!=self.owner or (self.last is not None and step!=self.last+1):
            raise ValueError('Invalid position-target proposal clock or owner')
        qr,vr=[np.asarray(v,dtype=np.float32).copy() for v in (qref,vref)]
        if any(v.shape!=(6,) or not np.isfinite(v).all() for v in (qr,vr)):
            raise ValueError('Invalid joint reference')
        return dict(owner=owner,step=step,command_id=step+1,q_ref=qr,dq_ref=vr)

    def commit(self,owner,cmd,clock,record):
        if self.closed or owner!=self.owner or cmd['owner']!=owner or cmd['step']!=clock()[0]:
            raise ValueError('Position commit lost owner or clock')
        stamp=tuple(clock())
        completed=[]
        try:
            for key,suffix in [('q_ref','position_targets'),('dq_ref','velocity_targets')]:
                buf=np.empty((1,6),np.float32)
                buf[0,self.ids]=cmd[key]
                if getattr(self.view,'set_dof_'+suffix)(buf,np.array([0],np.uint32)) is False:
                    raise ValueError('Native setter returned False: '+suffix)
                completed.append(dict(suffix=suffix,setter=buf[0,self.ids].copy()))
                back=getattr(self.view,'get_dof_'+suffix)().copy()
                completed[-1]['getter']=back[0,self.ids]
                np.testing.assert_array_equal(back,buf)
                if tuple(clock())!=stamp:
                    raise ValueError('Target pair crossed a physical boundary')
            record(dict(kind='commit',owner=owner,step=cmd['step'],command_id=cmd['command_id'],target_calls=completed))
        except BaseException as error:
            self.closed=True
            record(dict(kind='failed_write',owner=owner,step=cmd['step'],command_id=cmd['command_id'],target_calls=completed,
                        error_type=type(error).__name__,error=str(error)))
            raise
        self.last=cmd['step']
