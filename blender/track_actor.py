import sys,math,json,hashlib
from pathlib import Path
import bpy,numpy as np
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parents[1]
CLIPS=ROOT/"reference/media/athletics"
OUT=ROOT/"deliveries/video1_frames/engineering/ears03/story"
def read(sc,tag="man-in-t-shirt"):
    model=CLIPS/(tag+".glb")
    report=json.loads(model.with_suffix(".json").read_text())
    if hashlib.sha256(model.read_bytes()).hexdigest()!=report["sha256"]:raise IOError(tag)
    pre=set(bpy.data.objects)
    ops=bpy.ops.import_scene.gltf(filepath=str(model),import_pack_images=True,import_shading="NORMALS",bone_heuristic="BLENDER")
    actors=[o for o in bpy.data.objects if o not in pre]
    rig,=[o for o in actors if o.type=="ARMATURE"]
    print([(o.name,len(o.data.vertices),o.find_armature().name if o.find_armature() else "") for o in actors if o.type=="MESH"])
    body,=[o for o in actors if o.type=="MESH" and o.find_armature()==rig]
    if not body.find_armature() or body.find_armature()!=rig:raise AssertionError("bind")
    rig["source"]=report["source"]
    rig["license"]=report["license"]
    rig["hash"]=report["sha256"]
    return rig,body
def active(rig,name):
    print([(q.name,q.frame_range[:]) for q in bpy.data.actions if q.name.lower().startswith(name)])
    print([(i.name,i.mute,[(s.name,s.action.name) for s in i.strips]) for i in rig.animation_data.nla_tracks])
    for i in rig.animation_data.nla_tracks:i.mute=True
    action=next(q for q in bpy.data.actions if q.name.lower().startswith(name))
    rig.animation_data.action=action
    return tuple(action.frame_range)
def surface(o):
    obj=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    verts=np.empty((len(obj.data.vertices),3),np.float32)
    obj.data.vertices.foreach_get("co",verts.ravel())
    m=np.asarray(obj.matrix_world)
    return verts@m[:3,:3].T+m[:3,3]
def study(sc):
    sc.render.fps=24
    rig,man=read(sc)
    a,b=active(rig,"run")
    ticks=60
    data=[]
    for j in range(ticks+1):
        tick=a+(b-a)*j/ticks
        sc.frame_set(int(tick),subframe=tick%1.)
        feet={}
        pts=surface(man)
        for name in ["LeftFoot","RightFoot","LeftToeBase","RightToeBase","Hips"]:
            bone=rig.pose.bones[name]
            feet[name]=list(rig.matrix_world@bone.head)
        feet["height"]=float(pts[:,2].max())
        feet["ground"]=float(pts[:,2].min())
        feet["edges"]=pts[pts[:,2]<pts[:,2].min()+.004].mean(axis=0).tolist()
        data.append(feet)
    for j,s in enumerate(data[::10]):print("tick",j*10, np.round([s["LeftFoot"],s["RightFoot"],s["edges"]],4).tolist(),round(s['ground'],4))
    print("run",a,b,len(man.data.vertices),tuple(man.dimensions))
    (OUT/"motion_raw.json").write_text(json.dumps(dict(fps=sc.render.fps,first=a,last=b,samples=data)),"utf8")
if __name__=="__main__":study(bpy.context.scene)
