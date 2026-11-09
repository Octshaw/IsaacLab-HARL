"""Body-fixed full modeled geometry containment, with no simulation side effects.

Part-local visual/collision AABBs are conservative proxies, not exact collision
geometry. A proxy outside the box is withheld admission, not collision proof.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

import _cr12_asset_math as am
import _cr12_pose_control as pc
from _cr12_transport_envelope_contract import IDENTITY, FRAME, candidate_manifest, validate_candidate

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URDF = am.DEFAULT_SOURCE_URDF.parent/'derived/fixed_lift0_v1/cr12_fixed_lift0.urdf'
PART_NAMES = ('agv','elevate','base_link',*(f'link_{i}' for i in range(1,7)),'scanner')
GUARD_NAMES = ('self_collision','ground_collision','native_fk_frame','freshness','command_velocity_torque')
_LOAD_ORIGIN = object()


@dataclass(frozen=True)
class GeometryPart:
    name: str
    body: str
    fixed: bool
    lower: tuple
    upper: tuple
    geometry_sources: tuple


@dataclass(frozen=True)
class GeometryModel:
    identity: str
    frame: str
    parts: tuple
    collision_parts: tuple
    source_sha256: tuple
    derived_path: str
    snapshot_sha256: str
    _load_origin: object

    def metadata(self):
        return dict(identity=self.identity,frame=self.frame,units='m',
            part_count=len(self.parts),parts=[p.name for p in self.parts],
            source_sha256=dict(self.source_sha256),derived_path=self.derived_path,
            snapshot_sha256=self.snapshot_sha256,
            representation='union of transformed visual and collision vertex AABBs per modeled component',
            evidence_kind='source_asset_geometry',camera_is_extra_solid=False,
            source_freshness='validated at read-only geometry load; immutable CPU snapshot, not live sensor freshness',
            unmodeled=candidate_manifest()['unmodeled'])


def _snapshot_digest(identity,frame,parts,collision,hashes,path):
    def payload(values):
        return [(p.name,p.body,p.fixed,list(map(float,p.lower)),list(map(float,p.upper)),p.geometry_sources) for p in values]
    return hashlib.sha256(json.dumps((identity,frame,payload(parts),payload(collision),hashes,path),
        allow_nan=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def load_cr12_geometry(derived_urdf=DEFAULT_URDF):
    """Read only the accepted URDF and its validated direct OBJ dependencies."""
    path=Path(derived_urdf).resolve(strict=True)
    if path != DEFAULT_URDF.resolve(strict=True):
        raise ValueError('Unknown geometry: only the existing accepted fixed-lift0 asset is supported')
    accepted=am.validate_derived(path)
    grouped={name:[] for name in PART_NAMES}; collision=[]
    for body,shapes in accepted['geometries'].items():
        for shape in shapes:
            lower,upper=am.geometry_body_bounds(shape)
            name=shape['source_link']
            grouped[name].append((body,lower,upper,shape['kind'],shape['filename']))
            if shape['kind']=='collision':
                collision.append(GeometryPart(name,body,body=='agv',tuple(lower),tuple(upper),
                    (('collision',shape['filename']),)))
    parts=[]
    for name,shapes in grouped.items():
        if len(shapes)!=2 or {s[3] for s in shapes}!={'visual','collision'} or len({s[0] for s in shapes})!=1:
            raise ValueError('Missing/ambiguous visual and collision geometry: '+name)
        body=shapes[0][0]
        parts.append(GeometryPart(name,body,body=='agv',tuple(np.min([s[1] for s in shapes],axis=0)),
            tuple(np.max([s[2] for s in shapes],axis=0)),tuple((s[3],s[4]) for s in shapes)))
    hashes={str(am.DEFAULT_SOURCE_URDF.parent/k):v for k,v in accepted['source_hashes'].items()}
    hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
    parts,collision,hashes=tuple(parts),tuple(collision),tuple(sorted(hashes.items()))
    signature=_snapshot_digest(IDENTITY,FRAME,parts,collision,hashes,str(path))
    return GeometryModel(IDENTITY,FRAME,parts,collision,hashes,str(path),signature,_LOAD_ORIGIN)


def _array(value,shape,label):
    result=np.asarray(value,dtype=np.float64)
    if result.shape!=shape or not np.isfinite(result).all():
        raise ValueError(label+' must be finite with shape '+str(shape))
    return result


def pose_matrix(position,quaternion,*,order):
    """Explicit order is mandatory; never guess XYZW versus WXYZ."""
    pose=np.eye(4);pose[:3,:3]=am.quaternion_matrix(quaternion,order=order)
    pose[:3,3]=_array(position,(3,),'root position')
    return pose


def _guard_evidence(guards):
    if guards is None:guards={}
    if not isinstance(guards,dict) or set(guards)-set(GUARD_NAMES):
        raise ValueError('Unknown independent guard evidence')
    if any(type(v) is not str or v not in ('PASS','FAIL','UNKNOWN') for v in guards.values()):
        raise ValueError('Independent guards require explicit PASS/FAIL/UNKNOWN')
    return {key:guards.get(key,'UNKNOWN') for key in GUARD_NAMES}


def check_part_bounds(parts_bounds_B,*,candidate=None,evidence_kind='synthetic_geometry',guards=None):
    """Generic box checker; callers must label synthetic versus source geometry."""
    candidate=candidate_manifest() if candidate is None else candidate
    try:
        validate_candidate(candidate)
        if evidence_kind != 'synthetic_geometry':
            raise ValueError('Generic supplied bounds cannot claim full source-asset geometry provenance')
        guards=_guard_evidence(guards)
        if not isinstance(parts_bounds_B,(list,tuple)) or not parts_bounds_B:
            raise ValueError('Nonempty part bounds are required')
        lo=_array(candidate['bounds_B_m']['lower'],(3,),'envelope lower')
        hi=_array(candidate['bounds_B_m']['upper'],(3,),'envelope upper')
        rows=[];violations=[];margins=[];names=set()
        for item in parts_bounds_B:
            if not isinstance(item,dict) or not isinstance(item.get('part'),str) or not item['part'] or item['part'] in names:
                raise ValueError('Unique identified geometry parts are required')
            names.add(item['part'])
            if type(item.get('fixed')) is not bool:raise ValueError('Each part must classify fixed versus moving')
            lower=_array(item.get('lower'),(3,),'part lower');upper=_array(item.get('upper'),(3,),'part upper')
            if np.any(upper<=lower):raise ValueError('Part bounds must have positive extent')
            margin=candidate['fixed_internal_margin_m'] if item['fixed'] else candidate['moving_internal_margin_m']
            remaining=np.stack((lower-lo-margin,hi-upper-margin))
            for side_index,axis in zip(*np.nonzero(remaining < -candidate['numerical_tolerance_m'])):
                violations.append(dict(part=item['part'],axis='xyz'[axis],side=('lower','upper')[side_index],
                    remaining_margin_m=float(remaining[side_index,axis]),proxy_outside_not_collision_proof=True))
            margins.append(float(remaining.min()))
            rows.append(dict(part=item['part'],body=item.get('body'),fixed=item['fixed'],
                lower=lower.tolist(),upper=upper.tolist(),internal_margin_m=margin,
                minimum_margin_m=float(remaining.min()),remaining_lower_m=remaining[0].tolist(),remaining_upper_m=remaining[1].tolist()))
        contained=not violations
        known_failure=any(v=='FAIL' for v in guards.values())
        return dict(input_status='VALID',containment_status='CONSERVATIVE_CONTAINMENT_PASS' if contained else 'PROXY_OUTSIDE_NOT_ADMITTED',
            contained=contained,valid_containment_evidence=contained,minimum_margin_m=min(margins),
            minimum_fixed_margin_m=min((r['minimum_margin_m'] for r in rows if r['fixed']),default=None),
            minimum_moving_margin_m=min((r['minimum_margin_m'] for r in rows if not r['fixed']),default=None),
            violations=violations,parts_bounds_B=rows,frame=FRAME,units='m',evidence_kind=evidence_kind,
            candidate=copy.deepcopy(candidate),independent_guards=guards,
            known_guard_failure=known_failure,
            static_eligibility='BLOCKED' if not contained or known_failure else 'CONDITIONAL_ON_UNVERIFIED_DYNAMIC_GUARDS',
            dynamic_transport_status='NOT_ESTABLISHED',production_admission=False)
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        return dict(input_status='INVALID',containment_status='UNKNOWN',contained=None,
            valid_containment_evidence=False,error_type=type(exc).__name__,error=str(exc),
            evidence_kind=evidence_kind,dynamic_transport_status='NOT_ESTABLISHED',production_admission=False)


def check_envelope(q,*,geometry,candidate=None,root_pose_wxyz=None,frame=FRAME,units='m',
                   identity=IDENTITY,source=None,guards=None):
    """Containment uses actual/supplied q, never a reference or adaptive envelope."""
    try:
        if type(geometry) is not GeometryModel or geometry.identity!=IDENTITY or geometry.frame!=FRAME:
            raise ValueError('Unknown or mismatched geometry identity/frame')
        if geometry._load_origin is not _LOAD_ORIGIN or Path(geometry.derived_path).resolve()!=DEFAULT_URDF.resolve():
            raise ValueError('Geometry was not loaded from the known accepted source')
        if geometry.snapshot_sha256!=_snapshot_digest(geometry.identity,geometry.frame,geometry.parts,
                geometry.collision_parts,geometry.source_sha256,geometry.derived_path):
            raise ValueError('Geometry snapshot bounds/source provenance changed')
        if identity!=IDENTITY or frame!=FRAME or units!='m':raise ValueError('Identity/frame/units mismatch')
        if tuple(p.name for p in geometry.parts)!=PART_NAMES:raise ValueError('Full modeled geometry is required')
        if source is not None:
            if not isinstance(source,dict):raise ValueError('Pose provenance must be a JSON object')
            json.dumps(source,allow_nan=False)
        q=_array(q,(6,),'q')
        root_pose_wxyz=[0.,0.,.053,1.,0.,0.,0.] if root_pose_wxyz is None else root_pose_wxyz
        pose=_array(root_pose_wxyz,(7,),'root pose WXYZ')
        root=pose_matrix(pose[:3],pose[3:],order='wxyz')
        if hashlib.sha256(Path(geometry.derived_path).read_bytes()).hexdigest()!=dict(geometry.source_sha256).get(geometry.derived_path):
            raise ValueError('Derived FK source changed since geometry snapshot')
        model=pc.KinematicModel.from_derived_urdf(geometry.derived_path)
        world=model.forward(q,root);inverse=pc.inverse_pose(root)
        bounds=[]
        for part in geometry.parts:
            corners=np.asarray(list(itertools.product(*zip(part.lower,part.upper))))
            local=inverse@world[part.body]
            points=corners@local[:3,:3].T+local[:3,3]
            bounds.append(dict(part=part.name,body=part.body,fixed=part.fixed,
                lower=points.min(axis=0).tolist(),upper=points.max(axis=0).tolist()))
        output=check_part_bounds(bounds,candidate=candidate,guards=guards)
        if output['input_status']!='VALID':return output
        output['evidence_kind']='source_asset_geometry'
        outside=np.nonzero((q<pc.JOINT_LIMITS[:,0])|(q>pc.JOINT_LIMITS[:,1]))[0]
        output['joint_hard_limits']=dict(status='PASS' if not len(outside) else 'FAIL',
            violated_joints=[pc.JOINT_NAMES[i] for i in outside],limits_rad=pc.JOINT_LIMITS.tolist())
        from _cr12_runtime_support import _check_geometry,DriveCheckError
        colliders=[dict(body=p.body,path=p.name,local_bbox_min=p.lower,local_bbox_max=p.upper) for p in geometry.collision_parts]
        try:
            minimum=_check_geometry(colliders,world,.002)
            collision=dict(status='PASS',minimum_arm_z_world_m=float(minimum))
        except DriveCheckError as exc:
            collision=dict(status='NOT_ADMITTED',category=exc.category,message=str(exc),details=exc.details)
        collision['scope']='original collision-only conservative ground/self guard at supplied FK pose; no contact/native proof'
        output.update(q_rad=q.tolist(),root_pose_wxyz=pose.tolist(),geometry=geometry.metadata(),
            pose_source=copy.deepcopy(source) if source is not None else {'kind':'unattributed_supplied_q'},
            nominal_collision_guard=collision,zero_point_one_degree_guard_applied=False,
            static_eligibility='BLOCKED' if not output['contained'] or len(outside) or collision['status']!='PASS'
                or output['known_guard_failure'] else 'CONDITIONAL_ON_UNVERIFIED_DYNAMIC_GUARDS')
        return output
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,pc.PoseCheckError) as exc:
        return dict(input_status='INVALID',containment_status='UNKNOWN',contained=None,
            valid_containment_evidence=False,error_type=type(exc).__name__,error=str(exc),
            dynamic_transport_status='NOT_ESTABLISHED',production_admission=False)
