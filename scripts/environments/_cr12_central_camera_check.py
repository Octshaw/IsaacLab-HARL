"""Explicit accepted nominal mount and one-request observation selection.

No native imports on load. No controller, completion or optical threshold changes.
"""
import json
from pathlib import Path
import numpy as np

SELECTION = 'central-camera-check'
MOUNT = 'central_camera_obj_nominal_v1'
SCENARIO_ID = 'cr12_shared_task_m2n4_central_camera_check_v1'
CONFIG_PATH = Path(__file__).resolve().parent/'configs'/(SCENARIO_ID+'.json')
FILE_SHA256 = 'fd6dd52c5cc99037d10815e57b80927c5bb3dbc0ac4ab9b984118354e54c4cb7'
T_SC = np.array([[0.,1.,0.,0.],[-1.,0.,0.,-.29635580444],
                 [0.,0.,1.,.2455],[0.,0.,0.,1.]])


def selected_from_frozen(frozen):
    return frozen.get('observation_selection', frozen.get('candidate', 'baseline'))


class FirstRetiredCapture:
    """Tail only the existing small event projection; never read image pixels."""
    required = frozenset(('m2_artifact_saved','m2_receipt','m2_camera_retired','m2_adapter_retired'))
    def __init__(self):
        self.offset = 0
        self.captures = {}
        self.trigger = None

    def consume(self, row):
        event = row.get('event')
        if event not in self.required or self.trigger is not None:
            return None
        original = row['original_event']; receipt = original['receipt']
        if receipt.get('outcome')!='completed' or receipt.get('acquired') is not True:return None
        if event=='m2_artifact_saved' and original.get('verified') is not True:return None
        key = (receipt['robot_id'],receipt['task_id'],receipt['capture_id'])
        facts = self.captures.setdefault(key,{})
        facts[event] = dict(clock=row['clock'],receipt=receipt,
                            journal_receipt=row.get('journal_receipt'))
        if event=='m2_artifact_saved':
            facts[event].update(path=original['path'],verified=original['verified'])
        if self.required <= facts.keys():
            self.trigger = dict(reason='FIRST_SAVED_DELIVERED_CAMERA_AND_ADAPTER_RETIRED',
                                robot_id=key[0],task_id=key[1],capture_id=key[2],facts=facts)
            return self.trigger
        return None

    def poll(self, path):
        if self.trigger is not None or not Path(path).is_file():return None
        with Path(path).open('rb') as stream:
            stream.seek(self.offset)
            while True:
                line=stream.readline()
                if not line or not line.endswith(b'\n'):break
                self.offset=stream.tell()
                trigger=self.consume(json.loads(line))
                if trigger is not None:return trigger
        return None


def scene_readback(camera, task_id):
    """Optional Stage geometry and scan-product diagnostics at existing graphics service.

    USD camera attributes are not claimed to be the renderer's final projection.
    No update, physics, Camera or render-product creation.
    """
    result={'task_id':task_id,'timing':'Existing idle graphics query; not exposure synchronized',
            'renderer_projection_status':'NOT_AVAILABLE_FROM_CURRENT_CAMERA_API',
            'projection_note':'Camera K is derived from USD optical attributes, not independent renderer projection'}
    try:
        from pxr import Usd,UsdGeom
        import omni.usd
        stage=omni.usd.get_context().get_stage()
        path=f'/World/DemoTargets/t{task_id}'
        prim=stage.GetPrimAtPath(path)
        world=np.asarray(UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())).T
        points=np.asarray(UsdGeom.Mesh(stage.GetPrimAtPath(path+'/Pattern')).GetPointsAttr().Get())
        lo,hi=points.min(0),points.max(0)
        corners=np.array([[lo[0],y,z,1.] for y,z in ((lo[1],lo[2]),(hi[1],lo[2]),(hi[1],hi[2]),(lo[1],hi[2]))])
        result.update(panel_prim=path,panel_world_matrix=world.tolist(),
                      mesh_local_bounds=[lo.tolist(),hi.tolist()],
                      front_corners_world=(corners@world.T)[:,:3].tolist(),mesh_point_count=len(points))
        result['camera_resolution']=list(camera.get_resolution())
        result['scan_product_path']=str(camera.get_render_product_path())
        result['camera_api_view_matrix_ros']=np.asarray(camera.get_view_matrix_ros()).tolist()
        result['view_source']='Installed Camera.get_view_matrix_ros: USD ComputeLocalToWorldTransform float32 inverse; not final renderer projection or native feedback'
    except Exception as exc:
        result['optional_readback_error']=dict(type=type(exc).__name__,message=str(exc))
    return result
