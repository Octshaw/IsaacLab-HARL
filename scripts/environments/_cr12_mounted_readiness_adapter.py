"""Readiness-only adapter extension; original joint proposal/submit/commit reused."""
import copy
import hashlib
import numpy as np
import _cr12_pose_control as pc
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter

class ReadinessNumpyAdapter(MountedNumpyAdapter):
    def controller_state(self):
        c=self.controller
        return None if c is None else dict(object_id=hex(id(c)),initial_q=c.initial_q.tolist(),
            previous=c.previous.tolist(),trust_radians=c.trust_radians.tolist(),generation=c.generation)

    def start_controller(self,sample):
        self._validate_sample(sample)
        if self.controller is not None:self._reject('Readiness controller can be created only once')
        self.controller=pc.CommandIntegrator(sample['q'],limits=self.parameter_admission['joints']['get_dof_limits'])
        self._controller_id=id(self.controller)
        self._initial_anchor,self._trust=self.controller.initial_q.copy(),self.controller.trust_radians.copy()
        self._readiness_state=self.controller_state()
        self._ready_clock=None
        self.controller.check_actual(sample['q'],sample['dq'])
        self._emit(dict(event='mounted_readiness_controller_created',clock=list(sample['clock']),state=self.controller_state()))

    def check_passive(self,sample):
        self._validate_sample(sample)
        if (self.controller_state()!=self._readiness_state or self.q_ref is not None or self.hold_submissions
                or any('.set_' in key for key in self.calls)):
            self._reject('Passive readiness controller or zero-write contract changed')
        self.controller.check_actual(sample['q'],sample['dq'])
        return self.controller_state()

    def grant_readiness(self,sample):
        self.check_passive(sample)
        if self._ready_clock is not None:self._reject('Readiness granted twice')
        self._ready_clock=tuple(sample['clock'])

    def freeze_q_ref(self,sample):
        self.check_passive(sample)
        if self._ready_clock!=tuple(sample['clock']):self._reject('Cannot freeze q_ref before current readiness')
        before=self.controller_state()
        preview=self.controller.propose(sample['q'],sample['dq'],sample['q'])
        if self.controller_state()!=before:self._reject('Original preview changed controller state')
        self._reference_bytes=np.asarray(sample['q'],dtype='<f8').tobytes()
        self.q_ref=np.frombuffer(self._reference_bytes,dtype='<f8')
        evidence=dict(clock=list(sample['clock']),source=sample['source'],actual_q=sample['q'].tolist(),
            actual_dq=sample['dq'].tolist(),reference_sha256=hashlib.sha256(self._reference_bytes).hexdigest(),
            controller='original_CommandIntegrator',generation=self.controller.generation,
            preview_q=preview.q.tolist(),preview_dq=preview.dq.tolist(),submitted=False,
            controller_before=before,controller_after=self.controller_state())
        self._emit(dict(event='mounted_q_ref_frozen',evidence=evidence))
        return evidence

    def submit_hold(self,sample):
        if self.q_ref is None or getattr(self,'_ready_clock',None) is None:
            self._reject('No joint target before readiness and q_ref freeze')
        return super().submit_hold(sample)

    def summary(self):
        return dict(super().summary(),readiness_controller=self.controller_state(),
            readiness_initial_controller=copy.deepcopy(getattr(self,'_readiness_state',None)),
            readiness_granted_clock=getattr(self,'_ready_clock',None))
