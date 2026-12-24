from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from prime_studio import coat
from neck_studio import *

AUDIO_SHOTS=[
 new(0.,77.,5.8,0.,91.,126.,205.),
 new(-34.,58.,5.81,0.,81.,114.41,156.),
 new(.1,.1,21.446,27.39,95.72,10.339,194.),
 new(0.,0.,21.451,27.065,92.026,2.36,156.),
 new(-19.,-37.,22.19,27.82,91.91,8.79,122.),
 new(-18.,-31.,21.46,27.25,91.812,4.28,111.),
 new(-11.,-44.,29.69,.02,55.83,19.36,118.),
 new(-26.,-36.,30.88,0.,58.36,22.,101.),
 new(0.,.5,30.708,0.,61.58,16.76,228.),
 new(133.,53.,-27.1,19.33,86.45,12.67,105.),
 new(-29.,32.,21.782,27.483,95.271,17.813,122.),
 new(23.,41.,21.692,27.332,95.37,12.311,128.),
 new(0.,.42,21.448,27.231,96.934,3.37,178.),
 new(-11.,54.,-7.,.2,86.72,76.7,123.),
 new(0.,87.1,5.32,0.,96.,118.5,193.),
 new(41.,68.,21.44,27.75,99.44,4.59,113.),
 new(-36.,-18.,31.488,0.,60.17,22.21,126.),
 new(-26.,-32.,30.32,.44,62.07,36.26,113.)]
MODULES=["ears03","voice04","cap02","nest02","visor01","roof03","lens05","swivel02"]
def include(k,r):
    return k.startswith("PCB_Mic") or "_Copper_" not in k and not k.endswith("_Vias")
def scene_set(sc,job):
    records=load_heads(sc,MODULES,WORK/job,include)
    for o,r,name,cut,alt in records:
        k=r["id"]
        if k.startswith("Head_Prime_Glass_") or k=="Head_Prime_IR":coat(o,r,alt)
        if k.startswith("PCB_") and not alt and ("_Mask_" in k or k.endswith("_Case")):grade_chip(o,r)
        if k=="Head_Speaker_Grille":tint(o,(.032,.038,.044),.59)
        if alt:
            col={"CU_ED":(.665,.244,.053),"COPPER_COIL":(.726,.233,.051),"PCB_GLASS":(.162,.233,.126),"SOLDER_GREEN":(.032,.112,.056),
              "MICRO_PU":(.121,.117,.099),"MAGNET_N52":(.279,.302,.349),"NI_STEEL":(.677,.692,.601),"BOND_FILM":(.554,.282,.088),
              "EPTFE":(.815,.792,.762),"JACKET_INK":(.088,.085,.069),"LCP_SOCKET":(.036,.067,.092),"SILICON_STEEL":(.347,.41,.474),
              "ENIG":(.743,.496,.126),"PPA_FRAME":(.091,.113,.154),"PC_ABS_CHARCOAL":(.203,.255,.326),"IC_PACKAGE":(.061,.151,.19)}
            bs=o.data.materials[-1].node_tree.nodes["Principled BSDF"]
            if r["material_key"] in col:bs.inputs["Base Color"].default_value=(*col[r["material_key"]],1.)
    return records

def service(k):
    return k.startswith(("Head_Mic1","PCB_Mic1"))
def stack(k):
    if k.startswith("Head_Mic1"):
        groups=dict(Inlet=3.6,VentPad=3.27,Screen=2.623,Web=2.045,ScreenPad=1.496,Sleeve=.795,Rim=.115,Bond=.0,TubeBond=.09,Seal=-.15,Seat=-.392,Prepreg=-1.22)
        return groups[k.rsplit("_",1)[-1]]
    if k.startswith("PCB_Mic1_U1"):return -2.853 if k.endswith("_Case") else -2.062
    return -1.22

def split_voice(k):
    return dict(Mount=-7.,Grille=-6.14,Foam=-5.38,Tray=-3.96,PSA=-2.43,Seal=-2.3,Frame=-1.,Cone=-1.64,Suspension=-1.73,Dome=-2.,
       Former=.751,Coil=.751,Magnet=3.51,Pole=3.31,Yoke=5.381,Rim=3.31,Rear=7.).get(k[13:],-1.)

def shot(sc,objs,f,view=None,u=1.):
    if view is None:view=AUDIO_SHOTS[f]
    expose(sc,[],SimpleNamespace(f=f,view=view,sub="stack"))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    position(fill,(1.43,-.52,1.33),(.035,.121,.851))
    fill.data.size=.771;fill.data.size_y=1.91;fill.data.energy=64.
    sc.view_settings.exposure=-.92
    if f in (2,3,8,12):
        position(fill,(1.69,.71,1.22),(.273,.221,.799))
        fill.data.energy=78.
        sc.view_settings.exposure=-.678
    if f in (4,5,6,7,16,17):
        position(fill,(1.311,-.166,-.13),(.287,.129,.687))
        fill.data.size=.609;fill.data.size_y=1.301;fill.data.energy=101.
        sc.view_settings.exposure=-.437
    if f in (10,11,13):sc.view_settings.exposure=-.536
    if f==9:
        position(fill,(-.995,.615,1.563),(-.265,.19,.867))
        sc.view_settings.exposure=-.775
    for o,r,name,cut,alt in objs:
        k=r["id"]
        state=not alt
        dz=0.
        if f in (0,14,15):state=state and (name in ("cap02","visor01","roof03","lens05","ears03"))
        elif f in (1,13):state=state and (name in ("ears03","nest02","lens05") and not k.startswith("Head_Fan") or k.startswith("Head_Bed"))
        elif f in (2,3,12):state=(cut=="whole" or alt) and (service(k) or k=="Head_Cowl_Dorsal")
        elif f in (4,5):state=state and service(k) and (f==4 or not k.endswith("U1_Case"))
        elif f==6:state=state and (k in ["Head_Cowl_Ventral","Head_Speaker_Grille"] or "Inlet" in k)
        elif f in (7,8,16,17):
            state=name=="voice04" and (not alt if f!=8 else (cut=="whole" or alt))
            if f in (7,16,17):state=state and not any(k.startswith("Head_Speaker_"+v) for v in ("Tube","Line","Plug"))
            if f==16:state=state and not k.endswith(("_Grille","_Mount","_Tray","_Foam","_PSA"))
            if f==17:
                state=state and not any(k.startswith("Head_Speaker_"+v) for v in ("Solder","Braid","Pot"))
                dz=split_voice(k)*u
        elif f==9:state=state and (k.startswith("PCB_CPU") or k.startswith("Head_Speaker"))
        elif f==10:
            state=state and service(k)
            dz=stack(k)*u
        elif f==11:state=state and service(k)
        else:raise ValueError(f)
        o.hide_render=o.hide_viewport=not state
        if state:o.matrix_world=Matrix.Translation((0.,0.,dz*U))
    return view

def render(a):
    sc=setup_head(a.width,a.samples)
    if a.trace:
        sc.render.engine="CYCLES"
        sc.cycles.denoiser="OPENIMAGEDENOISE"
        sc.cycles.use_denoising=True
        sc.cycles.denoising_use_gpu=False
        sc.cycles.max_bounces=18
        sc.cycles.transmission_bounces=17
        sc.cycles.caustics_refractive=False
        sc.cycles.caustics_reflective=False
    sc.name="Beni / acoustics"
    objects=scene_set(sc,a.job)
    path=WORK/a.job/a.folder
    path.mkdir(exist_ok=True)
    t=time.perf_counter()
    for f in a.keys or range(len(AUDIO_SHOTS)):
        shot(sc,objects,f)
        bpy.context.view_layer.update()
        from bpy_extras.object_utils import world_to_camera_view
        def anchor(v):
            a=world_to_camera_view(sc,sc.camera,Vector(v)*U)
            return a[0],1.-a[1]
        marks={v["board"]:anchor(v["outer_mm"]) for v in json.loads((WORK/a.job/"aperture.json").read_text("utf8"))["units"]}
        (path/f"{f:04}.json").write_text(json.dumps(marks),"utf8")
        sc.render.filepath=str(path/f"{f:04}.png")
        bpy.ops.render.render(write_still=True)
        print("done",f,round(time.perf_counter()-t,1),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",default="ears03")
    p.add_argument("--folder",default="views")
    p.add_argument("--width",type=int,default=1520)
    p.add_argument("--samples",type=int,default=13)
    p.add_argument("--trace",action="store_true")
    p.add_argument("--keys",type=int,nargs="*")
    render(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
