from drive_sequence import *
from scipy.spatial import ConvexHull,QhullError
import assembly_continuous as r
from assembly_layout import Plan,project,transformed
import assembly_take as events
import assembly_service as service

@lru_cache(None)
def bank(name):
    return np.load(WORK/name/"assembly.npz")

@lru_cache(None)
def hull(k):
    rec=m.rack()[0][k]
    pts=bank(rec["document"])[rec["prefix"]+"v"].astype("f8")
    if k.startswith((service.CLIP,service.BOLTS)) or r.hardware()[k].shape or len(pts)<256:return pts
    try:return pts[ConvexHull(pts).vertices]
    except QhullError:return pts

class Extent:
    def __init__(self):
        p=service.adapt(Plan(get(r.STAGE/"layout.json")["spacing"]))
        self.keys=list(p.ids)
        self.rules=list(p.table)
        self.ref=np.array([p.ref[t.peg] for t in self.rules])
        index={t:i for i,t in enumerate(self.rules)}
        self.which=np.array([index[p.ids[k]] for k in self.keys])
        self.box=np.array([p.corners[k] for k in self.keys])
        for i,k in enumerate(self.keys):
            t=p.ids[k]
            if k.startswith((service.CLIP,service.BOLTS)):
                expand=np.array([service.OPEN if k.startswith(service.CLIP) else .04,0.,service.OPEN if k.startswith(service.CLIP) else .04])
                self.box[i]+=np.where(self.box[i]>self.box[i].mean(0),expand,-expand)
            if not t.shape:continue
            v=hull(k)
            z=v+events.offset(t,v,events.key_time(t))
            lo,hi=np.minimum(v.min(0),z.min(0)),np.maximum(v.max(0),z.max(0))
            self.box[i]=np.where(self.box[i]>self.box[i].mean(0),hi,lo)
    def frame(self,item):
        q=item["q"]
        view=item["camera"]
        mat=self.ref
        if q:mat=mat@np.array([events.local(t,q,base) for t,base in zip(self.rules,self.ref)])
        frame=mat[self.which]
        xyz=self.box@frame[:,:3,:3].transpose(0,2,1)+frame[:,None,:3,3]
        xy=project(view,xyz)[0]
        span=np.column_stack((xy.min(axis=1),np.array((1920.,1080.))-xy.max(axis=1)))
        actual=set()
        for d in range(4):
            while True:
                i=int(span[:,d].argmin())
                if i in actual:break
                k=self.keys[i]
                rule=self.rules[self.which[i]]
                pts=service.deformed(k,hull(k),q)
                if rule.shape:pts=pts+events.offset(rule,pts,q)
                vv=project(view,transformed(pts,frame[i]))[0]
                span[i]=[*vv.min(0),1920.-vv[:,0].max(),1080.-vv[:,1].max()]
                actual.add(i)
        return span.min(0),[self.keys[i] for i in span.argmin(0)]

@lru_cache(None)
def facts():
    from assembly_edit import Shot
    scene=Shot()
    if len(set(scene.cells))!=1 or len(set(scene.planet))!=1:raise ValueError("variant metadata")
    if scene.count!=len(r.hardware()) or scene.groups!=len({t.name for t in r.hardware().values()}):raise ValueError("module count")
    scene.sweep=scene.ps["Head_Yaw_Limiter"]["detail"]["software_deg"]
    if scene.sweep!=get(WORK/"swivel02/angle.json")["manual"]:raise ValueError("yaw limit")
    return scene

def titles(h,s):
    i=h.frame
    raw=facts()
    heads=[
        (-8,65,"Inside *Beni*","整机拆解"),
        (65,137,"Battery *pack*","电池解锁"),
        (137,237,"Power *board*","背部配电板"),
        (237,329,"Wheel *legs*","轮腿分离"),
        (329,407,"Open the *head*","头部与云台"),
        (407,496,"Exploded *view*","整机爆炸图"),
        (522,601,"Reassembly","整机复装"),
        (601,650,"Cross *section*","整机纵剖"),
        (650,730,"Inside the *body*","内部堆叠"),
        (730,863,"Wheel *drive*","轮腿剖视"),
        (880,r.SAMPLES+9,"Beni","标准轮站姿")]
    cards=[
        (-7,52,"HEIGHT","标准轮站姿",f"{raw.height} mm",None,637),
        (72,136,"BATTERY PACK","电池模组",f"{len(raw.cells)} × {raw.cells[0]}",r.LATCH,649),
        (137,166,"BAY SCREWS","电池仓螺钉",m.rack()[0][r.BAY]["mount"].split("，")[0],None,662),
        (176,235,"LEG HARNESS","轮腿线束","供电  /  差分信号",r.PLUGS,688),
        (343,400,"EYE LIGHTS","眼灯模组","灯板  /  扩散罩",r.LIGHT,526),
        (625,649,"PAN AXIS","云台偏航",f"±{raw.sweep:g}°",r.RIM,538),
        (649,683,"LENS STACK","主摄镜组",f"{raw.lenses} 片镜片",r.OPTIC,631),
        (691,725,"CELLS","电池组",f"{len(raw.cells)} × {raw.cells[0]}",r.CELL,697),
        (736,765,"BELT DRIVE","髋部同步带",f"{raw.pinion} 齿  /  {raw.driven} 齿",m.DRIVEN_KEY,694),
        (778,803,"PLANET GEARS","膝部行星轮",f"{len(raw.planet)} 颗  /  单轮 {raw.planet[0]} 齿",r.GEAR,705),
        (822,855,"HUB MOTOR","轮毂电机",f"{raw.coils} 槽  /  {raw.magnets} 极",m.AXLE,692)]
    if 424<i<493:
        a=envelope(i,424,493,13.,8.)
        h.t(f"{raw.groups} MODULES",1841,836,"bold",39,a,CHALK,True)
        h.t(f"{raw.count:,} 个建模对象",1841,897,"cn",42,a,CHALK,True)
        h.t(f"{raw.boards} 块电路板",1841,958,"cn",40,a,SILVER,True)
    if 617<i:
        h.t("内部结构为工程推演",83,981,"cn",29,.87*ease(i,617,631),DULL)
    return annotate(h,s,"08",heads,cards,"")

def soundtrack(items):
    import assembly_mix as fx
    seconds=len(items)/RATE
    phases=np.array([t["q"] for t in items])
    times=np.arange(len(items),dtype=float)/RATE
    def at(q,reverse=False):
        if reverse:return float(np.interp(q,phases[608:480:-1],times[608:480:-1]))
        return float(np.interp(q,phases[74:455],times[74:455]))
    beats=[(at(q),w) for q,w in [(.062,1.),(.23268,.72),(.398,1.),(.458,.6),(.648,.74),(.739,.6),(.94,1.4),(1.,1.7)]]
    beats+=[(at(.42,True),.62),(at(.062,True),1.5)]+[(j/RATE,.87) for j in (622,664,736,783,836,888)]
    track,t,origin=fx.excerpt(seconds,beats)
    gain=.059*ramp(t,0.,.39)*(1.-ramp(t,seconds-1.65,seconds))
    bed=track*(gain/rms(track))[:,None]
    f=fx.Foley(len(bed))
    f.click(at(.062),.2,.127,670.,.027)
    f.click(at(.063),-.22,.099,820.,.023)
    f.glide(at(.066),at(.214),.11,-.43,.029,(138,712),.24)
    f.click(at(.188),-.27,.073,417.,.028,.25)
    f.glide(at(.177),at(.274),-.05,-.19,.018,(233,1321))
    for q in np.linspace(.205,.233,4):f.click(at(q),-.2,.038,949.,.023,.91)
    f.glide(at(.245),at(.371),.21,-.36,.017,(173,813))
    f.click(at(.351),.06,.103,1237.,.017)
    f.click(at(.398),.09,.085,1072.,.021)
    for rev in (False,True):
        def glide(lo,hi,start,end,energy):
            a,b=at(lo,rev),at(hi,rev)
            if rev:a,b,start,end=b,a,end,start
            f.glide(a,b,start,end,energy)
        glide(.403,.648,0.,.76,.022)
        glide(.404,.648,0.,-.71,.021)
        glide(.458,.695,.04,.21,.017)
        glide(.682,.81,-.06,.39,.021)
        glide(.716,.96,-.24,.39,.026)
        glide(.76,.989,.11,-.52,.023)
        for q,pan,pitch in [(.46,.38,572.),(.464,-.41,618.),(.698,.16,812.),(.731,.25,917.),(.739,-.06,777.)]:
            f.click(at(q,rev),pan,.066,pitch,.032)
    f.glide(at(.421,True),at(.244,True),-.34,.23,.018)
    f.glide(at(.214,True),at(.066,True),-.34,.28,.026,(112,887),.23)
    f.click(at(.398,True),.04,.087,1011.,.018)
    f.click(at(.172,True),-.16,.072,399.,.03,.5)
    f.click(at(.045,True),-.15,.124,589.,.031,.46)
    f.click(at(.024,True),.25,.134,314.,.035,.35)
    for a,b,k in r.LAYERS[2:]:
        f.glide(a/RATE,b/RATE,-.38,.4,.015,(132,789),.22)
    f.click(884./RATE,.02,.143,245.,.038,.38)
    mix=bed+f.layers
    mix*=min(.799/np.abs(mix).max(),.06/rms(mix))
    if not np.isfinite(mix).all():raise ValueError("signal")
    return mix,dict(clip=origin,seconds=seconds,events=f.events,source=sha(ROOT/"assets_audio/mixkit/spec.wav"))

class Probe(Text):
    def __init__(self,i):
        self.frame=i
        self.im=Image.new("RGB",(1,1))
        self.boxes=[]
        self.points=[]
    def result(self):return self.boxes,self.points

def coverage(states,strict):
    bounds=Extent()
    windows=[(0,135),(257,313),(425,637),(886,r.SAMPLES-1)]
    checks=[]
    for a,b in windows:
        v=[]
        for i in range(a,b+1):
            w,t=bounds.frame(states[i])
            if strict and min(w)<25.:raise ValueError(("cropped",i,w,t))
            v.append(w)
            if i==0 and abs(r.MARK[1]-round((r.MARK[1]-r.MARK[0])*.5)-w[0])>.05:raise ValueError(("gap",w[0]))
        result=dict(start=a,end=b,minimum_px=np.min(v,0),positions=a+np.argmin(v,0))
        print(result,flush=True)
        checks.append(result)
    return checks

def synchronized(states):
    q=np.array([t["q"] for t in states])
    if q.min()<0. or q.max()>1. or q.max()!=1. or q[0]!=q[-1] or q[-1]!=0.:raise ValueError("end poses")
    if np.diff(q[:482]).min()<0 or np.diff(q[481:]).max()>0:raise ValueError("reversal")
    for a,b in zip(states,states[1:]):
        if a["primary"]!=b["primary"] and (a["overlay"]!=b["primary"] or a["mix"]<.982):raise ValueError("hard cut")
        if a["primary"] in r.SECTIONS and a["q"]!=0.:raise ValueError("cut with release")
    heights=np.array([t["camera"].height_mm for t in states])
    angle=np.array([t["camera"].az for t in states])
    scale=np.max(np.abs(np.diff(np.log(heights))))
    spin=np.max(np.abs(np.diff(angle)))
    if spin>3. or scale>.089:raise ValueError(("camera jump",scale,spin))
    return dict(azimuth_step_deg=spin,height_log_step=scale,peak_frames=np.where(q==1.)[0])

def score_sections():
    out={}
    for k in sorted(r.SECTIONS):
        doc=get(r.CUT/k/"section.json")
        fields=get(r.CUT/k/"verified.json")
        if fields["sha"]!=sha(r.CUT/k/"section.json") or doc["failed"]:raise ValueError("section evidence")
        out[k]=dict(plane=fields["sha"],section_mm2=sum(o["section_mm2"] for o in doc["layers"].values()),
                    partial=len(doc["layers"]),active=sum(v!="hide" for v in doc["sets"].values()))
    count=len(r.hardware())
    ports=sum(t.name!="02" and m.rack()[0][k]["motion"] not in ("dock_screw","bay") for k,t in r.hardware().items())
    out.update(body=dict(active=count),ports=dict(active=ports))
    return out

@lru_cache(None)
def proof_signature():return sha(service.CERT)

@lru_cache(None)
def service_frames():return service.affected()

def check_service(i,data):
    if i not in service_frames():
        if "service" in data:raise ValueError(("unexpected release",i))
        return
    measured=data.get("service",{})
    if measured.get("proof")!=proof_signature():raise ValueError(("disassembly path",i))
    if not 0<=measured["mesh_mm"]<=.0001 or not 0<=measured["mount_mm"]<=.0006:raise ValueError(("placement feedback",i))
    travel=service.progress(data["q"])*service.TRAVEL
    if not abs(measured["release_mm"]-travel)<1.e-6:raise ValueError(("screw travel",i))

def selected(tags):
    original,revision=tags
    base=open_layers([original],"bodyA","bodyB",r.SAMPLES)
    patch=open_layers([revision],"bodyA","bodyB",r.SAMPLES,True)
    specs=[get(TAKES/k/"shots.json") for k in tags]
    for field in ("mode","size","samples","drawing","model"):
        if specs[0][field]!=specs[1][field]:raise ValueError(("render setting",field))
    for old,new in zip(base,patch):
        if set(new)!=service_frames()&set(old):raise ValueError("replacement coverage")
        for i,(_,v) in new.items():
            prior=old[i][1]
            for k in ("view","active","layer","floor","clock","q","solid","second","mix"):
                if v[k]!=prior[k]:raise ValueError(("composition",i,k))
            check_service(i,v)
            try:check_service(i,prior)
            except ValueError as exc:
                if exc.args[0]!=("disassembly path",i):raise
            else:raise ValueError(("no change",i))
        old.update(new)
    return base

def restore(i,data,want,layer,view,scene):
    check_service(i,data)
    if data["layer"]!=layer:raise ValueError(("wrong mask",i,layer))
    for k in ("solid","second","clock"):
        if data[k]!=want[k]:raise ValueError(("plan",k,i))
    for k in ("q","mix","floor"):
        if abs(data[k]-want[k])>1.e-7:raise ValueError(("timing",k,i))
    for k in ("az","elevation","target","height_mm","u","v","lens"):
        if not np.allclose(getattr(view,k),data["view"][k],atol=1.e-6,rtol=0.):raise ValueError(("camera",i,k))
    for k in ("pixels","locations"):
        if want[k].keys()!=data[k].keys():raise ValueError(("point set",i,k))
        for j,pt in data[k].items():
            if np.max(np.abs(np.subtract(pt,want[k][j])))>.0001:raise ValueError(("point",i,j))
    if data["screen_error"]>.04 or data["mount_error"] is None or data["mount_error"]>.0006:raise ValueError(("world",i))
    if not want["pixels"].keys()<=set(data["visible"]) and layer==want["solid"]:raise ValueError(("missing target",i))
    for k,v in scene[layer].items():
        if k=="section_mm2":
            if not abs(v-data[k])<.001:raise ValueError(("cap",i))
        elif data[k]!=v:raise ValueError(("visibility",i,layer,k))
    if 0.<want["q"] and not data["flex_error"]<.0001:raise ValueError(("wire",i))
    if abs(data["travel_mm"]-events.pull(want["q"]))>.0001:raise ValueError(("pull",i))
    if "matrix_error" in data and data["matrix_error"]>.0001:raise ValueError(("basis",i))

def prepare(strict):
    states=[r.profile(i) for i in range(r.SAMPLES)]
    notes=synchronized(states)
    rows=[service.measure(t) for t in states]
    for i,row in enumerate(rows):
        boxes,ends=titles(Probe(i),row)
        if not boxes or i==0 and max(b[1][2] for b in boxes)!=r.MARK[0]:raise ValueError(("lettering",i))
    print("projection",notes,flush=True)
    sections=score_sections()
    for layer,desc in sections.items():print(layer,desc["active"],flush=True)
    frames=coverage(states,strict)
    wav,meta=soundtrack(rows)
    notes.update(sections=sections,source=sha(r.PROOF),extent=frames,sound=meta)
    print("sound",wav.shape,rms(wav),db(np.abs(wav).max()),flush=True)
    return states,rows,wav,notes

def plate(pic,s,i,letters=Text):
    img=finish(pic,.81)
    if 235<i<576:
        w=636
        exposed=img[:,:w].copy()
        flag(img,w,.886)
        y=np.arange(img.shape[0])[:,None]
        def slope(lo,hi):
            u=np.clip((y-lo)/(hi-lo),0.,1.)
            return u*u*(3.-2.*u)
        hold=ease(i,235.,256.)-ease(i,548.,576.)
        detail=(ease(i,333.,346.)-ease(i,397.,408.))*(slope(373,502)-slope(692,833))
        amount=hold*slope(316,520)*(1.-.84*detail)
        layer=img[:,:w].astype("f4")
        img[:,:w]=np.rint(layer+amount.astype("f4")[:,:,None]*(exposed-layer)).astype("u1")
    else:flag(img,636,.886)
    heading=letters(i,img)
    if letters is not Text:
        from film_brand import BOX
        heading.boxes.append(("Mondo Robotics · 妙动科技 · Beni",list(BOX)))
    out,proof=titles(heading,s)
    if not proof["boxes"]:raise ValueError(("missing title",i))
    return out

def preview_assembly(job,tags):
    folder=safe_job(job)
    folder.mkdir(exist_ok=True)
    a,b=open_layers(tags,"bodyA","bodyB",r.SAMPLES,True)
    sections=score_sections()
    for i in sorted(a):
        spec=r.profile(i)
        expected=service.measure(spec)
        for take,field in ((a,"solid"),(b,"second")):
            if i in take:restore(i,take[i][1],expected,expected[field],spec["camera"],sections)
        pic,s=expose(a,b,i)
        write_thumb(folder/f"{i}.jpg",plate(pic,s,i))
    print(job,len(a),len(b))

@lru_cache(None)
def grade_revision():
    refs=[Path(__file__),Path(service.__file__),service.CERT,WORK/"swivel02/angle.json",ROOT/"blender/shot_type.py",ROOT/"web/assets/models/parts_manifest.json"]
    refs.extend(ROOT/"scripts"/(s+".py") for s in ("drive_sequence","assembly_edit","assembly_layout","field_sound","slate_finish","continuity_media"))
    return [checksum(f) for f in refs]

def capture_key(i,row):
    from hashlib import sha256
    body=json.dumps([i,checksum(row[0]),row[1],grade_revision()],sort_keys=True,allow_nan=False)
    return sha256(body.encode()).hexdigest()

def develop(job,start,last):
    if not 0<=start<=last<r.SAMPLES:raise ValueError("frame range")
    folder=safe_job(job)/"plates"
    folder.mkdir(parents=True,exist_ok=True)
    sections=score_sections()
    a=read(job,"bodyA")
    for i in range(start,last+1):
        state=r.profile(i)
        row=a[i]
        expected=service.measure(state)
        restore(i,row[1],expected,expected["solid"],state["camera"],sections)
        if state["overlay"]:continue
        path=folder/f"{i}.png"
        result=plate(raw(row),row[1],i)
        if not cv2.imwrite(str(path),result,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise ValueError(i)
        if not np.array_equal(result,raw((path,None))):raise ValueError(("plate",i))
        dump(path.with_suffix(".json"),dict(source=capture_key(i,row),sha=sha(path)))
        if i%50==0:print("developed",i,flush=True)

def developed(i,row):
    path=safe_job(row[0].parent.name)/"plates"/f"{i}.png"
    receipt=path.with_suffix(".json")
    if not receipt.is_file():return
    record=get(receipt)
    if record["source"]!=capture_key(i,row):return
    if sha(path)!=record["sha"]:raise ValueError(("changed plate",i))
    return raw((path,None))

def render_assembly(job,tags):
    states,rows,wav,notes=prepare(True)
    folder=safe_job(job)
    folder.mkdir(exist_ok=True)
    a,b=selected(tags)
    notes["service"]=dict(proof=proof_signature(),replaced=sorted(service_frames()),takes=tags)
    def validate(i,read):
        restore(i,read,rows[i],rows[i]["solid"],states[i]["camera"],notes["sections"])
    for i in range(r.SAMPLES):
        validate(i,a[i][1])
        if i in b:restore(i,b[i][1],rows[i],rows[i]["second"],states[i]["camera"],notes["sections"])
    for i,purpose,change in [(365,"camera",{"view":dict(a[365][1]["view"],az=-145.)}),(840,"section",{"active":a[840][1]["active"]-1}),(207,"endpoint",{"visible":[]})]:
        try:validate(i,dict(a[i][1],**change))
        except ValueError as exc:
            if exc.args[0][0]!={"camera":"camera","section":"visibility","endpoint":"missing target"}[purpose]:raise
        else:raise ValueError(("weak test",purpose))
    def film():
        for i in range(r.SAMPLES):
            img=None if i in b else developed(i,a[i])
            if img is None or i%47==0:
                pic,s=expose(a,b,i)
                result=plate(pic,s,i)
                if img is not None and not np.array_equal(result,img):raise ValueError(("replay",i))
                img=result
            yield img
    manifest=folder/"assembly.json"
    dump(manifest,notes)
    inputs=[Path(__file__),manifest,WORK/"swivel02/angle.json",ROOT/"scripts/assembly_mix.py",ROOT/"scripts/drive_sequence.py",
        ROOT/"scripts/assembly_edit.py",ROOT/"scripts/assembly_layout.py",ROOT/"scripts/field_sound.py",ROOT/"scripts/slate_finish.py",
        ROOT/"scripts/assembly_release_check.py",ROOT/"assets_audio/mixkit/spec.wav",ROOT/"blender/shot_type.py"]
    for tag in tags:
        src=TAKES/tag/"shots.json"
        inputs.extend([src,*[ROOT/k for k in get(src)["sources"]]])
    author(job,"08-assembly",film(),wav,r.SAMPLES,list(dict.fromkeys(inputs)),bt=True)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,*args=sys.argv[1:]
    if mode=="check":prepare(False)
    elif mode=="test":preview_assembly(args[0],args[1:])
    elif mode=="develop":develop(args[0],int(args[1]),int(args[2]))
    elif mode=="render":render_assembly(args[0],args[1:])
    else:raise ValueError(mode)
