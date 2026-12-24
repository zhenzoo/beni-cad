from pathlib import Path
import sys,math,time,json,argparse
import numpy as np
import bpy
from types import SimpleNamespace
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import body_studio as shell
import slate_studio as studio
import head_studio as head
import assembly_sources as src
from drive_cycles import body,make_scene,U,matrix,position
from kinematics import wheel_center
from rig_motion import move,rotate,cast
from shot_design import View
from assembly_sources import TAPE,WORK
def exterior(k,j,r):
    if r.get("is_outer_shell"):return True
    if k.startswith(("Stereo_Sensor_","Stereo_Bridge","Stereo_Flex","Stereo_Pad_","Stereo_BGA","Stereo_Pads","Stereo_Mask","Head_Eye_Cable")):return False
    return k.startswith(("Wheel_Standard_","Wheel_OffRoad_","Wheel_Quick_Plate","Wheel_Index_Dot","Wheel_Drive_Screws","Wheel_Hub_Rotor_Return","Wheel_Hub_Return_Screws","Wheel_Hub_Shaft","Wheel_Power_Boot","Thigh_Service_Screw","Knee_Hinge_Shaft","Knee_Recessed_Nut","Knee_Rocker","Thigh_Carrier","Knee_Shields","Hip_Crown","Hip_Entry_Wiper","Hip_Main_Bearing","Hip_Flange","Battery_Grip_Texture","Battery_QuickRelease_Latch","Dock_","Panel_","Stereo_","Head_Inlet","Head_Exhaust","Head_Prime","Head_Fin","Head_Eye","Head_Yaw_Band","Head_Yaw_Rim","Head_Yaw_Cup","Head_Accessory","Head_FanDuct","Head_FanInlet","Head_X5Fins","Head_ISPfins","Head_MicroSD","Head_Mic","Head_Vent","Head_Acoustic"))
def configure(o,r,v,cards=None):
    shell.accents(o,r,v)
    head.configure(o,r,v,cards or {})
    k=r["id"]
    if k.startswith("Stereo_L1_"):head.lenses(o)
def build(sc,tire="standard",filter=exterior,fine=False,cards=None,compact=False,provider=src.catalog):
    rows,docs,old=provider()
    objs=[]
    groups={}
    proxy={}
    if compact:
        stamp=src.get(TAPE/"studio.json")
        if stamp["source"]!=src.sha(TAPE/"pieces.json") or stamp["digest"]!=src.sha(TAPE/"studio.npz"):raise ValueError("tread")
        proxy=dict(np.load(TAPE/"studio.npz"))
    for job,r,v,i,b in src.meshes(rows,tire,low=not fine,keep=filter):
        k=r["id"]
        if k+"v" in proxy:v,i=proxy[k+"v"],proxy[k+"i"]
        o=body(v,i,r)
        o["cad_source"]=job
        group=r.get("parent_group") or r.get("subsystem") or job
        if group not in groups:
            groups[group]=bpy.data.collections.new(group)
            sc.collection.children.link(groups[group])
        groups[group].objects.link(o)
        configure(o,r,v,cards)
        objs.append((o,r,job))
    return objs
def setup(width=1920,n=16,az=-9.,radius=1.93,span=10.,power=1.04,ground=True):
    sc=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=n,studio=True))
    sc.name="BENI • Motion lab"
    sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples=n
    sc.eevee.use_raytracing=False
    studio.rig(sc,center=(0.,0.,1.18),radius=radius,az=az,watts=power)
    floor=studio.seamless(sc,span=span) if ground else None
    if floor:
        p=floor.active_material.node_tree.nodes["Principled BSDF"]
        p.inputs["Roughness"].default_value=.46
        p.inputs["Coat Weight"].default_value=.056
        p.inputs["Coat Roughness"].default_value=.46
        p.inputs["Specular IOR Level"].default_value=.221
        p.inputs["Base Color"].default_value=(.032,.040,.053,1.)
        p.inputs["Metallic"].default_value=.046
    for item in sc.objects:
        if item.name.startswith("Fill"):
            item.location.z=1.87
            position(item,item.location,(.53,.456,1.42))
            item.data.size_y=2.44
            item.data.energy*=.701
        if item.name.startswith("Rim"):
            item.data.energy*=1.17
            item.data.specular_factor=.78
    sc.view_settings.exposure=-.96
    sc.render.image_settings.compression=10
    sc.render.image_settings.color_mode="RGB"
    sc.render.fps=24
    return sc,floor
def lens(sc,v):
    cam=sc.camera
    p,x,y=v.camera()
    cam.data.lens=v.lens
    cam.data.shift_x=x
    cam.data.shift_y=y
    cam.matrix_world=Matrix.Translation(Vector(p)*U) @ Matrix(v.basis()).transposed().to_4x4()
def head_yaw(job,r):
    if r["motion"].startswith("yaw_"):
        return dict(yaw_rotor=1.,yaw_cage=.5*(1.+.794/11.75),yaw_spiral=.5,yaw_pigtail=.5).get(r["motion"],0.)
    return float(job in ("cap03","visor03","roof04","lens05","nest03","ears05","voice04","pocket01") or
                 job in src.FINAL_JOBS and r["parent_group"].startswith("Head_"))
def transforms(row):
    q=row["q"]
    _,_,theta,h,b,s=q
    spins=row.get("spin",(s,s))
    cx,cz=wheel_center(h,b)
    d=cast(rotate(theta),np.array([cx,0.,cz]))
    pivot=Matrix.Translation(Vector(row.get("wheel",(0.,0.,q[1]*1000.)))*U)
    yaw=Matrix.Rotation(float(row.get("yaw",0.)),4,"Z")
    base=pivot @ yaw @ matrix(move(*(-d))@rotate(theta))
    pairs={}
    for sign,phase in zip((1,-1),spins):
        a=src.motion_frames(h,b,spin=phase-theta,side=sign)
        pairs[sign]={tag:base@matrix(g) for tag,g in a.items()}
    return base,pairs
def pose(sc,objs,row):
    base,pairs=transforms(row)
    swivel=row.get("head",0.)
    v=View(**row["view"])
    lens(sc,v)
    z=Matrix.Rotation(swivel,4,"Z")
    for o,r,j in objs:
        k=r["id"]
        out=pairs[src.side(k)].get(r["motion"],base)
        if swivel:
            amount=head_yaw(j,r)
            if amount:out=out@(z if amount==1. else Matrix.Rotation(amount*swivel,4,"Z"))
        o.matrix_world=out
    return row
def bench(a):
    sc,floor=setup(a.width,a.samples,a.az)
    objs=build(sc)
    print("parts",len(objs),sum(len(o.data.polygons) for o,r,j in objs),flush=True)
    shots=[(-35.,14.,310.,58.),(-87.,6.,288.,88.),(-143.,19.,305.,83.),(-16.,9.,283.,96.),(35.,2.,312.,81.),(122.,27.,320.,68.),(3.,0.,293.,265.),(184.,0.,293.,265.),(-75.,12.,245.,73.),(-77.,16.,254.,72.)]
    directory=TAPE/a.out
    directory.mkdir(exist_ok=True,parents=True)
    for k in a.keys:
        az,el,h,f=shots[k]
        tape=np.load(TAPE/("contact03u.npz" if k!=9 else "contact03b.npz"))
        q=tape["q"][:,0 if k==8 else np.argmax(tape["q"][2]) if k==9 else -1]
        x,z=wheel_center(q[3],q[4])
        center=cast(rotate(q[2]),np.array([x,0.,z]))
        v=head.new(az,el,(-center[0] if k!=9 else 0.)-7.,0.,109. if k<8 else 72.,h,f)
        row=dict(q=q.tolist(),view=v.__dict__)
        pose(sc,objs,row)
        sc.view_settings.exposure=a.ev
        sc.render.filepath=str(directory/f"{k:04}.png")
        bpy.ops.render.render(write_still=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--width",type=int,default=1408)
    p.add_argument("--samples",type=int,default=8)
    p.add_argument("--az",type=float,default=-9.)
    p.add_argument("--ev",type=float,default=-.96)
    p.add_argument("--keys",type=int,nargs="+",default=[0,1,2,8,9])
    p.add_argument("--out",default="bench01")
    bench(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
