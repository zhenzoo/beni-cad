from pathlib import Path
import sys,os,time,hashlib,shutil,json,argparse
import bpy
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from card_camera import *
from drive_cycles import make_scene,body,position,WORK,U,matrix,Matrix,Vector
from slate_studio import rig,signcheck
from board_art import art
from surface_finishes import CMF,Finish
D=ROOT/"cad/mfg_parts/head"
ART=D/"art"
DOCS=["die04","die05","carrier05","socket01"]
CMF.update(SOLDER_GREEN=Finish("296448",.307,.12,.046,.002,.151,.254),SOLDER_BLACK=Finish("292a28",.322,.10,.037,.002,.143,.22),
  SAC305=Finish("aaafad",.247,.916,.042,.002,.086,.196),ENIG=Finish("d6a858",.233,.96,.026,.002,.092,.261),
  CU_ED=Finish("c37d45",.284,.943,.025,.002,.123,.232),TIN_PLATE=Finish("babbb8",.274,.91,.02,.002,.11,.24))

def read_cards():
    return {p.stem:json.loads(p.read_text("utf8")) for p in D.glob("*.json")}

def ink(ob,r,v,cards):
    name=ob.name
    if not name.startswith("PCB_"):return
    _,key,tag=name.split("_",2)
    if tag.startswith("Mask_"):
        b=cards[key]
        u,vv,vz=(v-np.asarray(b["loc"])).T
        path=ART/(key+"_"+tag[-1]+".png")
        x=vv/b["width"]+.5
        y=(-u if b["orient"]=="Z" else vz)/b["height"]+.5
        m=art(ob,x,y,path,intensity=.42)
        m.name=key+"  •  "+tag[-1]+"   /   Cu + mask"
        p=m.node_tree.nodes["Principled BSDF"]
        p.inputs["Specular IOR Level"].default_value=.126
        p.inputs["Roughness"].default_value=.419
        p.inputs["Coat Weight"].default_value=.046
        ob.data.polygons.foreach_set("use_smooth",np.zeros(len(ob.data.polygons),np.bool_))
        return
    if key.startswith("Eye") and tag=="Set_F_D_Lid":
        m=ob.active_material.copy()
        ob.data.materials[0]=m
        p=m.node_tree.nodes["Principled BSDF"]
        p.inputs["Emission Color"].default_value=(.91,.87,.76,1)
        p.inputs["Emission Strength"].default_value=.762
        return
    if key=="Sensor" and tag=="U1_Pixel":
        m=ob.active_material.copy()
        ob.data.materials[0]=m
        p=m.node_tree.nodes["Principled BSDF"]
        out=m.node_tree
        uv=out.nodes.new("ShaderNodeLayerWeight")
        ramp=out.nodes.new("ShaderNodeValToRGB")
        cr=ramp.color_ramp
        cr.elements[0].color=(.056,.084,.132,1)
        cr.elements[1].color=(.137,.161,.192,1.)
        for x,rgb in [(.124,(.036,.13,.133)),(.29,(.087,.094,.188)),(.45,(.129,.054,.132)),(.67,(.046,.079,.161))]:
            el=cr.elements.new(x);el.color=(*rgb,1.)
        out.links.new(uv.outputs["Facing"],ramp.inputs[0])
        out.links.new(ramp.outputs["Color"],p.inputs["Base Color"])
        p.inputs["Metallic"].default_value=.719
        p.inputs["Coat Weight"].default_value=.532
        p.inputs["Roughness"].default_value=.228
        return
    if not tag.endswith("_Case"):return
    ref=tag.removesuffix("_Case")
    path=ART/(key+"_"+ref+".png")
    if not path.is_file():return
    def scale(f):return (f-f.min())/np.ptp(f)
    x=scale(v[:,1])
    y=scale(-v[:,0] if cards[key]["orient"]=="Z" else v[:,2])
    m=art(ob,x,y,path,intensity=.167)
    m.name=key+"  •  "+ref+"   /   Laser"
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Specular IOR Level"].default_value=.264

def setup(width,samples,full=False,sensor=False):
    sc=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=samples,studio=True))
    sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples=samples
    sc.eevee.use_raytracing=False
    sc.name="Beni   /   Signal"
    rig(sc,center=(-.069,0.,.743),radius=.954,az=132.,watts=1.07)
    sc.render.image_settings.compression=12
    sc.render.image_settings.color_mode="RGB"
    sc.render.fps=FPS
    buckets={}
    objs=[]
    def collect(k):
        if k not in buckets:
            c=bpy.data.collections.new(k)
            buckets[k]=c
            sc.collection.children.link(c)
        return buckets[k]
    data=read_cards()
    doc={j:signcheck(WORK/j) for j in DOCS}
    latest={r["id"]:j for j,q in doc.items() for r in q["parts"]}
    for j,d in doc.items():
        sc["CAD "+j]=d["sha256"]
        with np.load(WORK/j/"assembly.npz") as bank:
            for r in d["parts"]:
                name=r["id"]
                if latest[name]!=j or sensor and not name.startswith('PCB_Sensor_'):continue
                if not full and ("_Copper_" in name or name.endswith("_Vias")) and not name.startswith("PCB_ISP_Copper_01"):continue
                p=r["prefix"]
                v=bank[p+"v"]
                i=bank[p+"i"]
                o=body(v,i,r)
                collect(r["parent_group"]).objects.link(o)
                ink(o,r,v,data)
                objs.append((o,r))
            print(j,len(objs),flush=True)
    return sc,objs

def expose(sc,objs,q):
    view=q.view
    coord,x,y=view.camera()
    cam=sc.camera
    cam.data.lens=view.lens
    cam.data.shift_x=x
    cam.data.shift_y=y
    cam.matrix_world=Matrix.Translation(U*Vector(coord)) @ Matrix(view.basis()).transposed().to_4x4()
    for obj,r in objs:
        transform=where(r,q)
        obj.hide_render=obj.hide_viewport=transform is None
        if transform is not None:obj.matrix_world=matrix(transform)
    back=view.elevation<-5 or q.sub=="sensor" and view.az>100
    light=next(o for o in sc.objects if o.name.startswith("Fill"))
    front=q.sub in ("sensor","stack") and not back
    light.data.energy=89. if back else 36. if front else 27.
    position(light,(-.84,-.43,-.74) if back else (.991,-.87,.937) if q.sub=="sensor" else (1.37,-.21,.864) if front else (-1.03,-1.12,.523),(-.07,0.,.74))
    if q.sub=="stack" and 30<=q.f<=41:
        a=ease(q.f,30,41)
        position(light,Vector((1.37,-.21,.864)).lerp(Vector((.991,-.87,.937)),a),(-.07,0.,.74))
        sc.view_settings.exposure=-.65+.27*a
        return
    sc.view_settings.exposure=-.65 if q.sub!="sensor" else -.39 if back else -.38

def main(a):
    start=time.time()
    sc,objs=setup(a.width,a.samples,sensor=a.folder=="optics")
    dst=WORK/"head01"/a.folder
    dst.mkdir(exist_ok=True)
    prev=None
    for i in a.keys or list(range(N,N+len(POST)))+list(range(a.start,a.end)):
        if not a.keys and i in (N,a.start):
            sc.render.resolution_x=1920 if i==N else a.width
            sc.render.resolution_y=sc.render.resolution_x*9//16
            sc.eevee.taa_render_samples=17 if i==N else a.samples
        q=at(i)
        path=dst/f"{i:04}.png"
        key=q.view,q.sub,q.sink,q.spread
        if key==prev:shutil.copyfile(last,path)
        else:
            expose(sc,objs,q)
            sc.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
        prev=key
        last=path
        print("Completed",i,round(time.time()-start,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--folder",default="draft")
    p.add_argument("--width",default=1440,type=int)
    p.add_argument("--samples",type=int,default=8)
    p.add_argument("--keys",nargs="+",type=int)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--end",type=int,default=N)
    main(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
