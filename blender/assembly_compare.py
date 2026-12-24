from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_studio import *

COMPARE={
    "grass":(-13.2,8.7,(0.,0.,118.),295.,96.),
    "profile":(90.,.5,(0.,0.,115.),284.,145.),
    "tail":(180.,5.1,(0.,0.,112.6),286.,107.),
    "key":(-30.5,11.5,(2.,0.,110.),302.,58.),
    "front":(0.,1.1,(0.,0.,114.),278.,133.)
}
def oriented(sc,angle):
    for o in sc.objects:
        if o.type!="LIGHT":continue
        if o.name.startswith("Rim"):o.data.specular_factor=.081
        pos=o.location.copy()
        at=o.matrix_world.to_quaternion()@Vector((0.,0.,-1.))
        m=Matrix.Rotation(math.radians(angle),3,"Z")
        position(o,m@pos,m@(pos+at))
    p=bpy.data.objects["Studio • floor"].active_material.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value=.451
    p.inputs["Coat Weight"].default_value=.051
    p.inputs["Coat Roughness"].default_value=.448

def sheet(tire,target):
    out=AS_BUILT/target
    out.mkdir(parents=True,exist_ok=True)
    sc,floor=setup(2048,24,"screen",-22.,exposure=-.78)
    assets,parts,rig=populate(sc,tire,False)
    ref={o:o.matrix_world.copy() for o in sc.objects if o.type=="LIGHT"}
    status={}
    for name in (["grass","profile"] if tire=="offroad" else ["tail","front","key"]):
        for o,m in ref.items():o.matrix_world=m
        bpy.context.view_layer.update()
        cam=COMPARE[name]
        oriented(sc,cam[0]+22.)
        poseview(sc,cam)
        bpy.context.view_layer.update()
        pts=[]
        for k,o in assets.items():
            vp=np.empty((len(o.data.vertices),3),"f4")
            o.data.vertices.foreach_get("co",vp.ravel())
            mat=np.array(sc.camera.matrix_world.inverted()@o.matrix_world)
            p=vp@mat[:3,:3].T+mat[:3,3]
            q=p[:,:2]/-p[:,2:]*cam[-1]/36*2048.
            pts.append(np.r_[q.min(0),q.max(0)])
        z=np.asarray(pts)
        box=[1024.+z[:,0].min(),576.-z[:,3].max(),1024.+z[:,2].max(),576.-z[:,1].min()]
        if min(box[:2])<0 or box[2]>=2048. or box[3]>=1152.:raise ValueError((name,box))
        print(name,box,flush=True)
        render(sc,out/(name+".png"))
        status[name]=dict(variant=tire,box=box,view=cam,ground=ground(assets,tire),hash=sha(out/(name+".png")),manifest=sha(DOC))
        dump(out/(tire+".json"),status)
if __name__=="__main__":sheet(*sys.argv[sys.argv.index("--")+1:])
