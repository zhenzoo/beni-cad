from pathlib import Path
import sys,time,json,math,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
import voice_studio as audio
import neck_studio as neck
import prime_studio as prime
from head_studio import *
from shot_design import camera_path,ease,mix

FOLDER=WORK/"ears03"/"story"
RATE=24
FACE=[(0,new(-34.,13.7,1.,0.,77.,133.,114.,1139.,562.)),(56,new(-25.,9.3,4.,0.,77.,118.,113.,1171.,551.)),(71,new(-24.,8.1,4.,0.,77.,115.,117.,1172.,553.))]
CARD=[(72,new(158.,-7.2,-8.,1.,75.,113.,148.,1023.,557.)),(85,new(156.,-9.,-10.,2.,74.,108.,148.,1012.,572.)),
      (105,new(144.,-26.,-48.,1.,71.,40.91,126.,961.,535.)),(155,new(139.,-22.,-55.4,5.,72.,37.4,128.,919.,568.))]
INTO=[(185,new(-5.7,5.8,23.,0.,72.5,73.,121.,994.,551.)),(191,new(-5.3,5.1,26.,0.,70.8,69.,121.,994.,549.)),
      (217,new(-8.6,2.,54.,0.,68.75,19.11,134.))]
EXIT=[(791,new(22.,8.,9.,0.,75.,95.,118.,978.,546.)),(863,new(16.,11.3,10.,0.,75.,106.,106.,960.,546.))]
def faceview(f):
    return camera_path(f,FACE if f<72 else CARD if f<156 else INTO if f<219 else EXIT)
def yaw(f):
    if f<72:return 8.-38.*ease(f,7,36)+6.9*ease(f,40,58)
    if f>=791:return -14.2+28.1*ease(f,792,818)-3.6*ease(f,819,834)
    return 0.
def card_move(r,f):
    if f<72 or f>=156:return Matrix.Identity(4)
    if r["motion"]=="sd_cap":
        a=ease(f,98,113)
        b=ease(f,103,121)
        return Matrix.Translation(Vector((-11.2*a,18.7*b,-19.38*b))*U)
    if r["motion"]=="sd_card":
        x=ease(f,117,143)
        t=ease(f,131,155)
        origin=Vector((-36.7,0.,72.28))*U
        return Matrix.Translation(origin+Vector((-16.2*x-5.2*t,-.3*t,.09*t))*U) @ Matrix.Rotation(math.radians(-16.*t),4,"Y") @ Matrix.Translation(-origin)
    return Matrix.Identity(4)
def exterior(sc):
    def keep(k,r):
        return not k.startswith("Head_Bed") and ("_Copper_" not in k and not k.endswith("_Vias")) and (not k.startswith("PCB_") or k.startswith(("PCB_Micro","PCB_SD","PCB_Eye","PCB_Sensor"))) and not k.startswith(("Head_Flex_","Head_Fan"))
    return load_heads(sc,["cap02","visor01","roof03","lens05","nest02","ears03","voice04","swivel02"],None,keep)
def exterior_pose(sc,objs,f):
    v=faceview(f)
    expose(sc,[],SimpleNamespace(f=-10,view=v,sub="stack"))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    back=v.az>=110.
    position(fill,(-1.292,-.61,1.45) if back else (1.61,.86,.978),(-.12,0.,.74) if back else (.52,.0,.69))
    fill.data.energy=63. if back else 42.
    fill.data.size=.56 if back else .32
    fill.data.size_y=1.72 if back else .57
    sc.view_settings.exposure=-1.02 if back else -1.01
    turn=yaw(f)
    for o,r,j,cut,alt in objs:
        t=r["motion"]
        angle=turn if j!="swivel02" or t=="yaw_rotor" else turn*.5*(1.+.794/11.75) if t=="yaw_cage" else 0.
        o.matrix_world=Matrix.Rotation(math.radians(angle),4,"Z") @ card_move(r,f)
    return dict(view=v.__dict__,yaw=turn)
LENS_OUT=[(219,new(-39.,9.,49.6,0.,68.1,30.43,111.,1132.,581.)),(251,new(-49.,12.8,60.25,0.,67.79,40.58,115.,1166.,582.)),(264,new(-49.,12.8,60.25,0.,67.79,40.58,115.,1166.,582.)),(281,new(-77.,2.,48.47,0.,68.,26.,132.,1162.,550.))]
MIC_OUT=[(591,new(-15.,41.,21.44,27.54,95.37,13.691,116.,1162.,581.)),(623,new(-32.,4.6,21.46,27.52,95.12,18.782,132.,1168.,566.)),(645,new(-37.,-26.,21.541,27.43,94.331,19.711,136.,1177.,556.)),(647,new(-37.1,-26.4,21.541,27.43,94.32,19.7,136.,1177.,556.))]
VOICE_OUT=[(683,new(-14.,-28.,30.63,0.,62.41,24.27,112.,1142.,579.)),(708,new(-21.,-7.5,30.32,.44,62.07,27.88,113.,1158.,543.)),(720,new(-22.,-7.1,30.23,.32,62.13,28.16,116.,1157.,543.))]
def lenses_open(sc):
    def keep(k,r):
        return k.startswith("PCB_Sensor") and "_Copper_" not in k and not k.endswith("_Vias") or prime.lens_offset(k,r)>0.
    objs=load_heads(sc,["lens05","nest02"],None,keep)
    for o,r,name,cut,alt in objs:
        if r["id"].startswith("Head_Prime_Glass") or r["id"]=="Head_Prime_IR":prime.coat(o,r,alt)
        if "_Mask_" in r["id"]:neck.grade_chip(o,r)
    return objs
def lens_pose(sc,objs,f):
    t=ease(f,224,251)-ease(f,264,281)
    v=camera_path(f,LENS_OUT)
    expose(sc,[],SimpleNamespace(f=-11,view=v,sub="stack"))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    position(fill,(-.04,.91,.815),(.611,0.,.582))
    fill.data.energy=76.
    fill.data.size=.316
    sc.view_settings.exposure=-.442
    for o,r,name,cut,alt in objs:
        k=r["id"]
        off=prime.lens_offset(k,r)
        o.matrix_world=Matrix.Translation((U*off*t,0.,0.))
    return dict(view=v.__dict__,slide=t)
def ears_open(sc):
    objs=load_heads(sc,["ears03","voice04","nest02"],None,lambda k,r:audio.service(k) or k.startswith("Head_Speaker_"))
    if not any(r["id"]=="PCB_Mic1_U1_Sensor" for o,r,j,c,a in objs):raise ValueError("sensor")
    for o,r,j,c,a in objs:
        if "_Mask_" in r["id"]:neck.grade_chip(o,r)
    return objs
def ear_pose(sc,objs,f):
    if f<648:
        v=camera_path(f,MIC_OUT)
        d=ease(f,597,628)
        audio.shot(sc,objs,10,v,d)
        fill=next(o for o in sc.objects if o.name.startswith("Fill"))
        u=ease(f,614,645)
        position(fill,(1.43,-.52,1.33-1.64*u),(.035,.121,.851))
        fill.data.energy=64.+28.*u
        sc.view_settings.exposure=-.536+.085*u
    else:
        v=camera_path(f,VOICE_OUT)
        d=ease(f,686,710)
        audio.shot(sc,objs,17,v,d)
        for o,r,j,cut,alt in objs:
            if o.hide_render:continue
            if r["id"]=="Head_Speaker_Coil":o.matrix_world=Matrix.Translation((0.,0.,2.23*d*U))
            if r["id"]=="Head_Speaker_Former":o.matrix_world=Matrix.Translation((0.,0.,2.23*d*U))
    return dict(view=v.__dict__,slide=d)
AXIS=[(721,new(-9.,70.,-.2,-.41,53.8,62.,116.,1191.,609.)),(752,new(-15.,64.,0.,0.,52.6,56.,116.,1200.,576.)),(765,new(-17.,61.,0.,0.,52.6,55.5,116.,1200.,576.)),(790,new(-22.,46.,0.,0.,53.4,64.5,127.,1182.,552.))]
def turntable(sc):
    def keep(k,r):
        return k.startswith("PCB_") or k in ("Head_Yaw_Stator","Head_Yaw_Magnets","Head_Yaw_MagnetFilm","Head_Yaw_Insulation") or r["material_key"]=="WINDING" or k.startswith("Head_Hall")
    objs=load_heads(sc,["swind01","swivel02","hall02"],None,keep)
    doc=signcheck(WORK/"swivel02")
    with np.load(FOLDER/"yawcap.npz") as pack:
        if str(pack["cad"])!=doc["sha256"]:raise ValueError("turntable")
        for r in doc["parts"]:
            k=r["id"]
            if k not in ("Head_Yaw_Cup","Head_Yaw_Shaft"):continue
            v=pack[k+"v"]
            o=body(v,pack[k+"i"],r)
            sc.collection.objects.link(o)
            configure(o,r,v,read_cards())
            objs.append((o,r,"swivel02",None,False))
    return objs
def motor_pose(sc,objs,f):
    tilt=-10.+78.*ease(f,722,754)-82.2*ease(f,755,790)
    v=camera_path(f,AXIS)
    expose(sc,[],SimpleNamespace(f=-11,view=v,sub="stack"))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    position(fill,(.57,-1.28,1.04),(-.063,0.,.499))
    fill.data.energy=61.
    sc.view_settings.exposure=-.648
    for o,r,name,cut,alt in objs:
        t=r["motion"]
        angle=tilt if t=="yaw_rotor" else tilt*.5*(1.+.794/11.75) if t=="yaw_cage" else 0.
        o.matrix_world=Matrix.Rotation(math.radians(angle),4,"Z")
    return dict(view=v.__dict__,yaw=tilt)

def group(sc,key):
    if key=="form":return exterior(sc),exterior_pose
    if key=="optics":return lenses_open(sc),lens_pose
    if key=="listen":return ears_open(sc),ear_pose
    if key=="pan":return turntable(sc),motor_pose
    raise ValueError(key)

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
    path=FOLDER/a.folder
    path.mkdir(exist_ok=True,parents=True)
    sc.render.resolution_y=a.width*9//16
    sc.render.use_persistent_data=True
    sc.render.fps=RATE
    sc.render.image_settings.compression=17
    begin=time.perf_counter()
    obj,fn=group(sc,a.unit)
    print("setup",a.unit,round(time.perf_counter()-begin,3),flush=True)
    if a.span:
        seq={}
        def set_frame(scene,deps=None):
            f=scene.frame_current
            seq[f]=fn(scene,obj,f)
        def after(scene,deps=None):
            f=scene.frame_current
            (path/f"{f:04}.json").write_text(json.dumps(seq[f]),"utf8")
            print("frame",f,round(time.perf_counter()-begin,2),flush=True)
        bpy.app.handlers.frame_change_pre.append(set_frame)
        bpy.app.handlers.render_write.append(after)
        sc.render.filepath=str(path/"####")
        sc.render.use_overwrite=not a.resume
        for start,end in zip(a.span[::2],a.span[1::2]):
            sc.frame_end=end-1
            sc.frame_start=start
            bpy.ops.render.render(animation=True)
        if not all((path/f"{f:04}.json").is_file() for f in a.keys):raise AssertionError("camera")
        return
    for f in a.keys:
        target=path/f"{f:04}.png"
        if a.resume and target.is_file() and (path/f"{f:04}.json").is_file():continue
        meta=fn(sc,obj,f)
        sc.render.filepath=str(target)
        bpy.ops.render.render(write_still=True)
        (path/f"{f:04}.json").write_text(json.dumps(meta),"utf8")
        print("frame",f,round(time.perf_counter()-begin,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("unit")
    p.add_argument("--trace",action="store_true")
    p.add_argument("--width",default=1696,type=int)
    p.add_argument("--samples",default=11,type=int)
    p.add_argument("--folder",default="shots")
    p.add_argument("--keys",nargs="+",type=int)
    p.add_argument("--span",nargs="+",type=int)
    p.add_argument("--resume",action="store_true")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.span:a.keys=[v for x,y in zip(a.span[::2],a.span[1::2]) for v in range(x,y)]
    render(a)
