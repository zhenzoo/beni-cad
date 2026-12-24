from continuity_media import *
import module_transmission as m
from axis_ratio import RATIO,ZP,N,ZS,ZR
from shot_design import View,ease,envelope
from field_sound import Text,CHALK,SILVER,DULL,blank
from assembly_edit import flag
from slate_finish import finish
from drive_sound import score
from scipy import signal
from PIL import Image
import math

def annotate(h,s,unit,titles,cards,remark):
    i=h.frame
    h.t("BENI    /    "+unit,83,68,"mono",31,1.,SILVER)
    for lo,hi,en,cn in titles:
        if lo<i<hi:
            a=envelope(i,lo,hi,6.,6.)
            h.top(en,cn,a,80,141,85,67)
    for lo,hi,label,cn,metric,key,y in cards:
        if not lo<i<hi:continue
        a=envelope(i,lo,hi,6.,6.)
        marks=key if isinstance(key,tuple) else (key,)
        ends=[s["pixels"][k] for k in marks if k]
        if any(x[0]<486. for x in ends):raise ValueError(("callout gap",i,key,ends))
        h.block(label,cn,metric,81,y,a,*ends,scale=1.12)
    if remark:h.t(remark,83,981,"cn",29,.87,DULL)
    return h.result()

def captions(h,s):
    i=h.frame
    parts=m.rack()[0]
    def data(key):return parts[key]["detail"]
    bolt=m.rack()[3].fastener
    titles=[
        (-7,100,"Inside the *leg*","轮腿传动"),
        (100,243,"Belt *drive*","髋关节带传动"),
        (243,343,"Knee *drive*","膝关节减速"),
        (343,401,"Four-bar *link*","膝关节连杆"),
        (401,486,"Spring *travel*","弹簧压缩与回弹"),
        (486,573,"Close the *case*","外壳复装"),
        (573,m.SAMPLES+9,"Beni","轮腿传动总成")]
    d=data(m.SPROCKET)
    b=data(m.DRIVEN_KEY)
    pins=[data(f"Knee_Planet{x}_Right")["teeth"] for x in range(1,N+1)]
    if set(pins)!={ZP} or d["count"]*s["gears"]!=b["count"]:raise ValueError("drive label")
    blocks=[
        (-7,34,"RIGHT LEG","右侧轮腿","髋轴  /  膝轴",None,615),
        (35,76,"ACCESS SCREW","检修盖螺钉",data(m.FAST)["thread"]+f" × {bolt[-1]:g} mm",m.FAST,653),
        (76,98,"SERVICE COVER","检修盖","沿轴向取下",m.PANEL,688),
        (112,165,"HIP DRIVE","髋部同步带",f'{d["count"]} 齿  /  {b["count"]} 齿',m.SPROCKET,675),
        (166,210,"PINION","主动带轮",f'{d["pitch_mm"]:g} mm  节距',"tooth",636),
        (220,244,"REDUCTION","髋部减速",f'{s["gears"]:g} ∶ 1',"belt",737),
        (247,275,"COAXIAL DRIVE","同轴双电机","髋部  /  膝部",None,640),
        (277,321,"PLANET GEARS","行星齿轮",f'{len(pins)} 颗  /  单轮 {ZP} 齿',m.PLANET,683),
        (322,345,"OUTPUT","行星架输出",f'{RATIO:g} ∶ 1',None,657),
        (362,400,"COUPLER","传动连杆",f'孔距  {data(m.BRACE)["centers_mm"]:g} mm',m.BRACE,711),
        (401,477,"COIL SPRING","弹簧压缩量",f'{s["stroke_mm"]:.1f} mm',m.ELASTIC,703),
        (479,502,"KNEE PIVOT","膝关节","摇臂  /  销轴",m.HINGE,708),
        (516,565,"FASTENING","检修盖复位",data(m.FAST)["thread"]+f" × {bolt[-1]:g} mm",m.FAST,691)]
    return annotate(h,s,"01",titles,blocks,"内部传动为工程推演" if 100<=i<486 else "")

def open_layers(tags,left,right,n,preview=False):
    streams=[{},{}]
    for job in tags:
        summary=get(TAKES/job/"shots.json")
        if summary["drawing"]!=checksum(ROOT/"cad/beni_assembly.FCStd"):raise ValueError(("drawing",job))
        labels=summary["frames"]
        for j,k in enumerate([left,right]):
            if not any(x.startswith(k+"_") for x in labels):continue
            items=read(job,k,not preview)
            if set(items)&streams[j].keys():raise ValueError(("duplicate frame",k))
            streams[j].update(items)
    a,b=streams
    if not preview and set(range(n))!=a.keys():raise ValueError("incomplete track")
    if any(i<0 or i>=n for i in a):raise ValueError("out of bounds")
    if b.keys()!={i for i,(_,row) in a.items() if row["second"]}:raise ValueError(("complement",sorted(b.keys()^{i for i,(_,row) in a.items() if row["second"]})[:10]))
    return a,b

def expose(a,b,i):
    main,meta=a[i]
    pic=raw(a[i])
    if meta["layer"]!=meta["solid"] or meta["screen_error"]>.04:raise ValueError((i,"pose"))
    if i in b:
        if b[i][1]["layer"]!=meta["second"]:raise ValueError(i)
        for k in ("mix","view","q","clock","pixels"):
            if b[i][1][k]!=meta[k]:raise ValueError(("phase",k,i))
        pic=reveal(pic,raw(b[i]),meta["mix"],1.58 if "wide" in (meta["solid"],meta["second"]) else 1.14)
    return pic,meta

def expose_text(pic,meta,i,title=captions):
    img=finish(pic,.81)
    flag(img,636,.886)
    h=Text(i,img)
    out,data=title(h,meta)
    if not data["boxes"]:raise ValueError("caption")
    return out

def proof(tags,path,frames=m.SAMPLES,left="driveA",right="driveB",title=captions):
    path.mkdir(exist_ok=True,parents=True)
    a,b=open_layers(tags,left,right,frames,True)
    for i in sorted(a):
        pic,row=expose(a,b,i)
        out=expose_text(pic,row,i,title)
        write_thumb(path/f"{i}.jpg",out)
        print("grade",i,flush=True)

def test_card():
    entries=m.inspect()
    class Audit(Text):
        def __init__(self,index):
            self.frame=index
            self.im=Image.new("RGB",(1,1))
            self.points=[]
            self.boxes=[]
        def result(self):
            return self.boxes,self.points
    tips=0
    for i,data in enumerate(entries):
        boxes,points=captions(Audit(i),data)
        if not boxes:raise ValueError(i)
        tips+=len(points)
    print("labels checked",len(entries),tips)

def effects(entries,start,events):
    n=len(entries)
    t,bed=score(n/RATE,start,.0505)
    source=np.arange(n)/RATE
    state=np.array([a["q"] for a in entries])
    spring=np.array([a["stroke_mm"] for a in entries])
    travel=np.array([a["hip_motion"] for a in entries])
    turns=np.array([a["rotations"] for a in entries])
    rng=np.random.default_rng(816)
    def up(a):return np.interp(t,source,a)
    def speed(a,peak):return np.clip(up(np.abs(np.gradient(a))*RATE/peak),0.,1.)
    def pan(x):return np.sqrt([.5-.41*x,.5+.41*x])
    def noise(lo,hi):
        x=signal.sosfilt(signal.butter(2,(lo,hi),btype="band",output="sos",fs=FS),rng.normal(size=len(t)))
        return x/rms(x)
    out=np.zeros_like(bed)
    for index,(positions,peak,f,gain,x) in enumerate([(travel,24.,126.,.011,.57),(state[:,4]*RATIO,5.6,179.,.0081,.14),
            (spring,22.,202.,.0065,-.25),(turns,10.,337.,.009,.27),(state[:,5]-state[:,2],8.,104.,.011,.27)]):
        level=speed(positions,peak)
        phase=(2.*np.pi/FS)*np.cumsum(f*(1.+.84*level))
        sound=level**1.23*(.65*noise(168,893)+.63*np.sin(phase)+.28*np.sin(phase*2.05))
        if index==0:sound+=level*.42*noise(708,1910)*(.5+.5*np.cos(np.pi*up(positions)))**6
        out+=(gain*sound)[:,None]*pan(x)
    for frame,x,pitch,gain in events:
        at=round(frame*FS/RATE)
        ticks=t[:min(len(t)-at,round(.19*FS))]
        dry=np.sin(math.tau*pitch*ticks)+.4*np.sin(math.tau*2.78*pitch*ticks+.02)
        dry+=rng.normal(size=len(ticks))*.81*np.exp(-208.*ticks)
        out[at:at+len(dry)]+=(gain*dry*(1.-np.exp(-4100.*ticks))*np.exp(-ticks*57.))[:,None]*pan(x)
    mix=bed+out
    return mix*min(.88/np.abs(mix).max(),.060/rms(mix))

def frame_check(i,row,expected,view):
    for key in ("err","stroke_mm","span_mm","force","rotations","thread_mm","q","mix","clock","hip_motion","gears","lock","center"):
        if not np.allclose(row[key],expected[key],atol=.0001,rtol=0.):raise ValueError(("stale",i,key))
    for key in ("old","new","shift","rotor","lift","lid","cap"):
        if key in expected and not np.allclose(row[key],expected[key],atol=.000001,rtol=0.):raise ValueError(("fit",i,key))
    for key in ("solid","second","trace"):
        if row[key]!=expected[key]:raise ValueError(("state",i,key))
    if not row["visible"] or not 0.<=row["screen_error"]<=.04:raise ValueError(("pose",i))
    if row["pixels"].keys()!=expected["pixels"].keys():raise ValueError(("anchor set",i))
    for k,p in expected["pixels"].items():
        if not np.allclose(row["pixels"][k],p,atol=.045,rtol=0.):raise ValueError(("readback",i,k))
    if view:
        for k,p in vars(view).items():
            if not np.allclose(row["view"][k],p,atol=.000001,rtol=0.):raise ValueError(("view",i,k))

def mechanics(rows):
    curves=lambda key:np.array([r[key] for r in rows],dtype=float)
    camera=lambda key:np.array([r["view"][key] for r in rows],dtype=float)
    delta=lambda v:np.max(np.abs(np.diff(v,axis=0)),axis=0)
    extrema=lambda v:[float(v.min()),float(v.max())]
    release=curves("thread_mm")
    rev=curves("rotations")
    err=curves("err")
    _,_,distance,axis,center,pitch,length=m.rack()[3].fastener
    if not np.allclose(rev*pitch,np.minimum(release,length),rtol=0.,atol=1.e-6):raise ValueError("screw phase")
    if not np.allclose([release[0],release.max(),release[-1]],[0.,distance,0.]):raise ValueError("screw travel")
    if not np.all(np.isfinite(err)) or np.abs(err).max()>1.e-6:raise ValueError("pin or phase")
    if any(row["solid"]!=following["solid"] and (row["second"]!=following["solid"] or row["mix"]<.94) for row,following in zip(rows,rows[1:])):raise ValueError("missing layer")
    displacement=curves("stroke_mm")
    if not 0.<displacement.min()<displacement.max()<m.rack()[0][m.ELASTIC]["detail"]["max_compression_mm"]:raise ValueError("spring limits")
    if not np.allclose(curves("q")[[0,-1],3:5],np.array(m.rack()[4])[3:5],atol=1.e-5):raise ValueError("home")
    return dict(frames=len(rows),pairs=sum(bool(r["second"]) for r in rows),max_pin_mm=abs(err[:,0]).max(),
        max_planet_phase_rad=abs(err[:,1]).max(),max_pinion_phase_rad=abs(err[:,2]).max(),max_projection_px=curves("screen_error").max(),
        screw_mm=release.max(),thread_turns=rev.max(),lead_mm=pitch,stroke_mm=extrema(displacement),spring_N=extrema(curves("force")),
        belt_mm=extrema(curves("hip_motion")),hip_knee_rad_per_frame=delta(curves("q")[:,3:5]),
        max_deg_per_frame=[delta(camera(k)) for k in ("az","elevation")],max_focal_change_mm=delta(camera("lens")),
        max_log_scale_step=delta(np.log(camera("height_mm"))),max_target_step_mm=delta(camera("target")))

def mutants():
    i=183
    state=m.profile(i)
    base=m.solution(state)
    result={}
    for name,perturb,index in (("slider",m.move(x=1.),0),("planet1",m.rotate(.03),1),("driver",m.rotate(.03),2)):
        frames=base[0].copy()
        frames[name]=frames[name]@perturb
        before=m.errors(state["q"],base[0])
        after=m.errors(state["q"],frames)
        if before[index]>1.e-6 or after[index]<=.01:raise AssertionError((name,before,after))
        result[name]=after[index]
    snapshot=m.sightline(state,base)
    actual=dict(snapshot,screen_error=.0,visible=[m.SPROCKET],view=vars(state["camera"]))
    frame_check(i,actual,snapshot,state["camera"])
    for code,fault in (("view",dict(view=dict(actual["view"],az=actual["view"]["az"]+13.))),
            ("readback",dict(pixels=dict(actual["pixels"],tooth=[100.,400.]))),
            ("state",dict(second="wrong")),("stale",dict(rotations=2.))):
        try:frame_check(i,dict(actual,**fault),snapshot,state["camera"])
        except ValueError as exc:
            if exc.args[0][0]!=code:raise
            result[code]=exc.args[0]
        else:raise AssertionError(code)
    return result

def render(tags,job,left="driveA",right="driveB",n=m.SAMPLES,plan=m.layer_clock,title=captions,target="01-transmission",sound=None,extra=(),profile=m.profile,replacement=None):
    a,b=open_layers(tags,left,right,n)
    if replacement is not None:
        front,context,count=replacement
        if set(front)!=set(range(count)) or context.keys()!={i for i in b if i<count}:raise ValueError("opening subset")
        a.update(front)
        b.update(context)
    ordered=[]
    for i in range(n):
        row=a[i][1]
        expected=plan(i)
        view=profile(i)["camera"]
        frame_check(i,row,expected,view)
        if i in b:frame_check(i,b[i][1],expected,view)
        ordered.append(row)
    report=mechanics(ordered)
    report["rejected"]=mutants()
    path=safe_job(job)
    path.mkdir(exist_ok=True)
    audit=path/"mechanics.json"
    if audit.exists():raise ValueError("take exists")
    dump(audit,report)
    if not sound:
        wave=effects(ordered,7.9,[(44,.46,984,.044),(66,.34,1214,.051),(85,.20,462,.049),(96,.09,642,.033),
            (405,-.22,196,.047),(449,-.16,183,.065),(470,-.08,260,.052),(515,.39,591,.058),(534,.39,854,.049),(558,.47,1233,.044)])
    else:wave=sound(ordered)
    def film():
        for i in range(n):
            pic,row=expose(a,b,i)
            yield expose_text(pic,row,i,title)
    sources=list(extra)+[audit,Path(__file__),Path(m.__file__),ROOT/"blender/feature_traction.py",ROOT/"scripts/field_sound.py",ROOT/"scripts/drive_sound.py",
        ROOT/"assets_audio/mixkit/spec.wav",ROOT/"scripts/slate_finish.py",ROOT/"scripts/assembly_edit.py"]+[TAKES/tag/"shots.json" for tag in tags]
    author(job,target,film(),wave,n,sources,bt=True)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,job,*tags=sys.argv[1:]
    if mode=="check":test_card();print(mutants())
    elif mode=="test":proof(tags,safe_job(job))
    elif mode=="render":render(tags,job)
    else:raise ValueError(mode)
