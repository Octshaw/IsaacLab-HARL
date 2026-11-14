"""Four fixed nonphysical matte patterned targets; no camera/physics operations."""
import json
import numpy as np
from _cr12_demo_spec import PROFILE

def pattern_color(task,i,j):
    colors=((.8,.04,.04),(.04,.15,.8),(.04,.55,.12),(.9,.58,.03))
    colored=((i+j)//2)%2==0 if task==0 else (i//2)%2==0 if task==1 else (j//2)%2==0 if task==2 else (i//2+j//2)%2==0
    return colors[task] if colored else (.85,.85,.85)

def author(stage,scenario):
    if scenario is None or scenario.profile!=PROFILE:return []
    from pxr import Gf,Sdf,UsdGeom,UsdShade
    from _cr12_camera_mount import _author_transform
    rows=[]
    for surface in json.loads(scenario.raw)['surfaces']:
        t=surface['task_id'];path=f'/World/DemoTargets/t{t}'
        xform=UsdGeom.Xform.Define(stage,path);_author_transform(xform.GetPrim(),surface['world_transform'])
        # Two patterned faces and four edge faces form the declared thin box.
        width,height,thickness=surface['width_m'],surface['height_m'],surface['thickness_m']
        points=[];indices=[];colors=[]
        def face(vertices,color):
            start=len(points);points.extend(vertices);indices.extend(range(start,start+4));colors.append(color)
        for side in (-1,1):
            for i in range(30):
                for j in range(21):
                    y0=-width/2+width*i/30;y1=y0+width/30;z0=-height/2+height*j/21;z1=z0+height/21
                    vertices=[(side*thickness/2,y0,z0),(side*thickness/2,y1,z0),
                              (side*thickness/2,y1,z1),(side*thickness/2,y0,z1)]
                    face(vertices if side>0 else vertices[::-1],pattern_color(t,i,j))
        for axis,extent,other in ((1,width/2,height/2),(2,height/2,width/2)):
            for side in (-1,1):
                verts=[]
                for x,v in ((-thickness/2,-other),(thickness/2,-other),(thickness/2,other),(-thickness/2,other)):
                    p=[x,0,0];p[axis]=side*extent;p[3-axis]=v;verts.append(tuple(p))
                face(verts,(.4,.4,.4))
        mesh=UsdGeom.Mesh.Define(stage,path+'/Pattern');mesh.CreatePointsAttr(points)
        mesh.CreateFaceVertexCountsAttr([4]*len(colors));mesh.CreateFaceVertexIndicesAttr(indices)
        mesh.CreateSubdivisionSchemeAttr('none');mesh.CreateDoubleSidedAttr(True)
        mesh.CreateDisplayColorPrimvar(UsdGeom.Tokens.uniform).Set(colors)
        material=UsdShade.Material.Define(stage,path+'/Matte')
        reader=UsdShade.Shader.Define(stage,path+'/Matte/Color');reader.CreateIdAttr('UsdPrimvarReader_float3')
        reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('displayColor');reader.CreateOutput('result',Sdf.ValueTypeNames.Float3)
        shader=UsdShade.Shader.Define(stage,path+'/Matte/Surface');shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(reader.ConnectableAPI(),'result')
        shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.8)
        shader.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(0.)
        shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0))
        shader.CreateOutput('surface',Sdf.ValueTypeNames.Token)
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(),'surface')
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
        rows.append(dict(surface,prim=path,authored_world_matrix=np.asarray(UsdGeom.Xformable(xform).GetLocalTransformation()).T.tolist(),
            collision=False,rigid_body=False,emission=[0,0,0],material='UsdPreviewSurface/displayColor/.8 roughness',
            authored_once_before_play=True))
    return rows
