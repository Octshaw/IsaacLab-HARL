"""One explicitly bound demo revision; no sampling, thresholds or control writes."""
import copy
import math
import numpy as np
from _cr12_demo_spec import PROFILE

REVISION = 'integrated_demo_root_agv_linear_fd_diagnostic_v1'
TWIST_REVISION = 'integrated_demo_root_twist_fd_diagnostic_v2'

def validate_revision(revision):
    if revision not in (None, REVISION, TWIST_REVISION):
        raise ValueError('Unknown root/AGV FD disposition revision')
    return revision

def for_scenario(scenario):
    revision=validate_revision(getattr(scenario,'root_linear_fd_revision',None))
    if revision is not None and getattr(scenario,'profile',None)!=PROFILE:
        raise ValueError('Linear FD diagnostic revision belongs only to integrated demo')
    return revision

def angular_enabled(revision):
    return validate_revision(revision)==TWIST_REVISION

def observation(native, fd, reference_line, *, revision=REVISION, angular=False):
    # Existing finite source contract still applies; a nonfinite metric is not a deviation.
    native=np.asarray(native,dtype=float);fd=np.asarray(fd,dtype=float)
    if native.shape!=(3,) or fd.shape!=(3,) or not np.isfinite(native).all() or not np.isfinite(fd).all():
        raise ValueError('Invalid finite root/AGV linear FD vectors')
    difference=native-fd;value=float(np.linalg.norm(difference))
    if not math.isfinite(value):raise ValueError('Nonfinite linear FD residual')
    suffix='rps' if angular else 'mps'
    return dict(revision=validate_revision(revision),disposition='DIAGNOSTIC_ONLY',units='rad/s' if angular else 'm/s',
        **{'native_world_'+suffix:native.tolist(),'interval_fd_world_'+suffix:fd.tolist(),
           'difference_world_'+suffix:difference.tolist(),'residual_'+suffix:value,
           'reference_line_'+suffix:float(reference_line),'exceeded':value>reference_line})

def verify_record(checked, recorded, revision):
    """The reviewer calls this AFTER independent sample computation, never trusts flags."""
    if revision is None:return
    expected=None if checked.get('pair') is None else checked['pair'].get('root_linear_fd_diagnostic')
    actual=None if recorded.get('pair') is None else recorded['pair'].get('root_linear_fd_diagnostic')
    if expected!=actual:raise ValueError('Recorded root/AGV linear FD diagnosis differs from independent samples')
    if angular_enabled(revision):
        expected=None if checked.get('pair') is None else checked['pair'].get('root_angular_fd_diagnostic')
        actual=None if recorded.get('pair') is None else recorded['pair'].get('root_angular_fd_diagnostic')
        if expected!=actual:raise ValueError('Recorded root/AGV angular FD diagnosis differs from independent samples')

def verify_summary(expected, recorded):
    """Compare final-receipt aggregates. Runtime/native and reviewer raw refs differ;
    retain both in outputs, compare their physical source clocks here."""
    def canonical(value):
        if isinstance(value,list):return [canonical(v) for v in value]
        if not isinstance(value,dict):return value
        return {k:({'clock':v['clock']} if k in ('source','max_source') and v is not None else canonical(v))
                for k,v in value.items()}
    if canonical(expected)!=canonical(recorded):
        raise ValueError('Recorded root twist FD final-receipt statistics differ from independent samples')

class Summary:
    """Bounded task/phase aggregates, root and AGV are aliases, not two failures."""
    def __init__(self,revision):
        self.revision=validate_revision(revision);self.rows={}
    def consume(self,pair,*,robot,task,phase,source):
        if self.revision is None or pair is None:return
        diagnostic=pair['root_linear_fd_diagnostic'];root=diagnostic['root'];agv=diagnostic['agv']
        key=(robot,task,phase)
        if key not in self.rows:self.rows[key]=dict(robot_id=robot,task_id=task,phase=phase,
            comparisons=0,exceeded_count=0,max_residual_mps=None,max_source=None,first_deviation=None)
        row=self.rows[key];row['comparisons']+=1
        value=max(root['residual_mps'],agv['residual_mps'])
        if row['max_residual_mps'] is None or value>row['max_residual_mps']:
            row.update(max_residual_mps=value,max_source=copy.deepcopy(source))
        if root['exceeded'] or agv['exceeded']:
            row['exceeded_count']+=1
            if row['first_deviation'] is None:row['first_deviation']=dict(source=copy.deepcopy(source),values=copy.deepcopy(diagnostic))
        if angular_enabled(self.revision):
            diagnostic=pair['root_angular_fd_diagnostic'];root=diagnostic['root'];agv=diagnostic['agv']
            angle=row.setdefault('angular',dict(units='rad/s',comparisons=0,exceeded_count=0,
                max_residual_rps=None,max_source=None,first_deviation=None))
            angle['comparisons']+=1;value=max(root['residual_rps'],agv['residual_rps'])
            if angle['max_residual_rps'] is None or value>angle['max_residual_rps']:
                angle.update(max_residual_rps=value,max_source=copy.deepcopy(source))
            if root['exceeded'] or agv['exceeded']:
                angle['exceeded_count']+=1
                if angle['first_deviation'] is None:angle['first_deviation']=dict(source=copy.deepcopy(source),values=copy.deepcopy(diagnostic))
    def result(self):
        return dict(revision=self.revision,enabled=self.revision is not None,
            meaning='Accepted source comparisons; root/AGV aliases counted once per robot boundary; not speed safety proof',
            rows=copy.deepcopy(list(self.rows.values())))
