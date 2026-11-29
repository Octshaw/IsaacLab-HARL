"""Kit 106.5 single-product byte capture. The renderer owns each capsule until callback return."""
import ctypes
from threading import RLock

import numpy as np


_capsule_pointer = ctypes.PYFUNCTYPE(ctypes.c_void_p,ctypes.py_object,ctypes.c_char_p)(
    ('PyCapsule_GetPointer',ctypes.pythonapi))


class DrawableScan:
    def __init__(self, owner):
        import omni.hydratexture as ht
        import omni.renderer_capture as rc
        self.owner = owner
        self.clip_m=tuple(owner.camera.get_clipping_range())
        self.texture = owner._product.hydra_texture
        self.interface = rc.acquire_renderer_capture_interface()
        self.lock = RLock()
        self.pending = None
        self.events = {}
        self.diagnostics = {'drawables': 0, 'copies': {}, 'errors': []}
        self.subscription = self.texture.get_event_stream().create_subscription_to_push_by_type(
            ht.EVENT_TYPE_DRAWABLE_CHANGED, self.drawable, name='cr12.owned_rgbd_readback')

    def note_event(self, evidence, frame, envelope):
        if (evidence.get('render_product_path') != self.owner.product_path
                or int(frame['rendering_frame']) != evidence['source_frame']):
            return
        with self.lock:
            key = evidence['source_frame']
            depth=frame.get('distance_to_image_plane')
            self.diagnostics['sdk']=dict(swh=key,rgba=list(np.shape(frame.get('rgba'))),depth=list(np.shape(depth)))
            # A valid SDK Z belongs to this same NEW_FRAME. Keep one copy for
            # the in-flight drawable, including when only color needs transfer.
            sdk_z=None
            width,height=self.owner.resolution
            if (isinstance(depth,np.ndarray) and depth.dtype==np.float32
                    and depth.shape in ((height,width),(height,width,1))
                    and np.any(np.isfinite(depth) & (depth>0))):
                sdk_z=depth.copy()
            self.events[key] = (dict(evidence), float(frame['rendering_time']), envelope, sdk_z)
            if len(self.events) > 8:
                del self.events[min(self.events)]

    def drawable(self, event):
        o = self.owner
        if not o._accepting or o._snapshot is not None or o._active_generation is None:
            return
        with self.lock:
            self.diagnostics['drawables'] += 1
            if self.pending is not None:
                return
            handle = event.payload['result_handle']
            info = self.texture.get_frame_info(handle)
            frame = info.get('swh_frame_number')
            if frame is None or frame <= o._baseline_frame:
                return
            descriptions = self.texture.get_aov_info(handle, include_texture=True)
            aovs = {a['name']: a['texture'] for a in descriptions if a.get('texture')}
            names = ('LdrColor','LdrColorSD','DistanceToImagePlaneSD')
            self.diagnostics['formats'] = {name: str(a['format']) for name,a in aovs.items()}
            names=[name for name in names if name in aovs]
            if not names:
                return
            slot = dict(frame=int(frame), generation=o._active_generation, product=o.product_path,
                handle=int(handle), renderer_frame=int(info['frame_number']), buffers={},
                view=np.array(info['view']).reshape(4,4).copy(), projection=np.array(info['projection']).reshape(4,4).copy())
            if getattr(o,'frame_mount',None) is not None:
                # Copy the completed physical source available at this drawable notification.
                slot['physical_context']=o._context_provider()
            self.pending = slot
            self.diagnostics['submission']=dict(handle=int(handle),renderer_frame=slot['renderer_frame'],
                swh=slot['frame'],generation=slot['generation'],product=o.product_path,aovs=names)
        for name in names:
            def receive(buffer, size, width, height, fmt, *, name=name, slot=slot):
                try:
                    color = name in ('LdrColor','LdrColorSD')
                    expected = 'RGBA8_UNORM' if color else 'R32_SFLOAT'
                    actual = str(fmt).split('.')[-1]
                    with self.lock:
                        self.diagnostics.setdefault('callbacks',{})[name]=dict(format=actual,size=size,width=width,height=height)
                    if ((width,height)!=o.resolution or size%height or size//height<width*4
                            or actual not in ((expected,) if color else ('R32_FLOAT','R32_SFLOAT'))):
                        raise ValueError(f'{name}: {width} x {height}, {size} bytes, {actual}')
                    address = _capsule_pointer(buffer,None)
                    if not address:
                        raise ValueError('No Kit capture bytes')
                    # Copy before returning to Kit, strip any reported row padding.
                    raw = ctypes.string_at(address,size)
                    stride = size//height
                    rows = np.frombuffer(raw,dtype=np.uint8).reshape(height,stride)[:,:width*4].copy()
                    array = rows.reshape(height,width,4) if color else rows.view('<f4').reshape(height,width)
                    with self.lock:
                        if self.pending is slot:
                            slot['buffers'][name]=array
                            self.diagnostics['copies'][name]=dict(format=actual,size=size,stride=stride,
                                frame=slot['frame'],min=float(np.nanmin(array)) if np.isfinite(array).all() else None)
                            if name=='DistanceToImagePlaneSD':
                                near,far=getattr(self,'clip_m',(0.,np.inf))
                                valid=array[np.isfinite(array)&(array>0)&(array>=near)&(array<=far)]
                                self.diagnostics['copies'][name].update(valid=int(valid.size),invalid=int(array.size-valid.size),
                                    range_m=[float(valid.min()),float(valid.max())] if valid.size else None)
                except Exception as exc:
                    with self.lock:
                        if len(self.diagnostics['errors'])<4:self.diagnostics['errors'].append(str(exc))
            try:
                self.interface.capture_next_frame_rp_resource_callback(receive,aovs[name]['rp_resource'],
                    metadata=info.get('metadata'))
            except Exception as exc:
                with self.lock:
                    self.diagnostics['errors'].append(f'{name} submission: {exc}')

    def take(self):
        with self.lock:
            slot=self.pending
            if slot is None:
                return None
            if slot['generation']!=self.owner._active_generation or not self.owner._accepting:
                self.pending=None
                return None
            event=self.events.get(slot['frame'])
            if event is None or 'LdrColor' not in slot['buffers']:
                return None
            evidence,sim_time,envelope,sdk_z=event
            if sdk_z is not None:
                slot['buffers']['DistanceToImagePlaneSD']=sdk_z
                slot['depth_source']='SDK same-event distance_to_image_plane'
            elif 'DistanceToImagePlaneSD' in slot['buffers']:
                slot['depth_source']='owned drawable DistanceToImagePlaneSD'
            else:
                return None
            self.pending=None
            return slot,(evidence,sim_time,envelope)
