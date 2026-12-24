from drive_sequence import *
from esc_comparison import verify_right
import module_wheel_leg as w

@lru_cache(None)
def livepin():
    item=m.rack()[0][w.WIRE]
    guide=np.asarray(item["detail"]["guide"])
    if item["detail"]["net"]!="VM":raise ValueError("power lead")
    target=.75*guide[6]+.25*guide[7]+[0.,.5,0.]
    surface=w.vertices(w.WIRE)
    here=surface[np.argmin(np.linalg.norm(surface-target,axis=1))]
    if np.linalg.norm(here-target)>.6:raise ValueError("missing insulation")
    return here

def motor_wire(i,s):
    req=w.profile(i)
    loc=w.mounted(w.WIRE,req,w.solution(req))
    view=req["camera"]
    center=view.project(w.xyz(loc,m.rack()[2][w.WIRE]))
    if np.linalg.norm(np.subtract(s["pixels"][w.WIRE],center))>.045:raise ValueError("moving reference")
    return view.project(w.xyz(loc,livepin()))

def orange_at(img,xy):
    x,y=np.rint(xy).astype(int)
    if min(x,y)<3 or x>=1917 or y>=1077:return False
    b,g,r=np.median(img[y-2:y+3,x-2:x+3],axis=(0,1))
    return bool(r>g+32. and r>b+32.)

def validate_cable(a,b,folder):
    offsets=[]
    for i in range(372,396):
        img,r=expose(a,b,i)
        xy=motor_wire(i,r)
        if not orange_at(img,xy):raise ValueError(("wire occluded",i,xy))
        offsets.append([i,list(xy),float(np.linalg.norm(np.subtract(xy,r["pixels"][w.WIRE])))])
    if orange_at(expose(a,b,377)[0],(99.,210.)):raise ValueError("backdrop accepted as copper")
    dest=folder/"harness.json"
    dump(dest,dict(anchor=livepin(),verified=offsets))
    return dest

def titles(h,s):
    i=h.frame
    if 371<i<396:s=dict(s,pixels=dict(s["pixels"],wire=motor_wire(i,s)))
    parts=m.rack()[0]
    d=lambda key:parts[key]["detail"]
    bolt=m.rack()[3].fastener
    driver=d(m.VIEWER)
    nr=len([k for k in parts if k.startswith("Wheel_ESC_Q") and k.endswith("_Right")])
    teeth=d(m.SPROCKET)["count"],d(m.DRIVEN_KEY)["count"]
    coils=d(m.AXLE)["coils"]
    poles=d(m.WHEEL)["count"]
    diameters=[d(k)["nominal_diameter_mm"] for k in w.LEGS]
    if driver["label"]!="DRV8323RS" or nr!=6:raise ValueError("controller")
    heads=[
        (-7,60,"Wheel *leg*","轮腿总成"),
        (60,121,"Open the *case*","打开检修盖"),
        (121,213,"Hip *drive*","髋部传动"),
        (213,320,"Knee *joint*","膝关节"),
        (320,385,"Shin *wiring*","小腿线束"),
        (385,483,"Motor *control*","轮端驱动板"),
        (483,601,"Outer *rotor*","外转子电机"),
        (601,660,"Pinch to *release*","捏合解锁"),
        (727,787,"Lock in *place*","回装锁止"),
        (787,w.SAMPLES+8,"Beni","越野轮组")]
    cards=[
        (-7,27,"RIGHT LEG","右侧轮腿","髋部  /  膝部  /  轮端",None,625),
        (28,59,"HIP JOINT","髋关节","沿轴向分离",w.CROWN,685),
        (61,92,"ACCESS SCREW","检修盖螺钉",d(m.FAST)["thread"]+f" × {bolt[-1]:g} mm",m.FAST,667),
        (92,114,"SERVICE COVER","检修盖","沿轴向取下",m.PANEL,686),
        (124,170,"TIMING BELT","同步带",f"{teeth[0]} 齿  /  {teeth[1]} 齿","belt",724),
        (186,220,"FASTENING","检修盖复位",d(m.FAST)["thread"]+f" × {bolt[-1]:g} mm",m.FAST,706),
        (225,266,"KNEE PIVOT","膝轴","轴肩  /  双耳",m.HINGE,686),
        (270,319,"COIL SPRING","弹簧压缩量",f'{s["stroke_mm"]:.1f} mm',m.ELASTIC,697),
        (326,359,"LOWER LINK","小腿连杆",f"孔距  {arm_span():g} mm",None,663),
        (371,396,"WIRE HARNESS","电源与通信","VM  /  GND  /  A  /  B","wire",697),
        (398,436,"GATE DRIVER","栅极驱动器",driver["label"],m.VIEWER,687),
        (436,465,"POWER STAGE","功率管",f"{nr} × "+d(w.SWITCH)["label"],w.SWITCH,695),
        (490,522,"HUB MOTOR","轮毂电机","定子  /  转子",None,674),
        (535,578,"MAGNET RING","永磁转子",f"{coils} 槽  /  {poles} 极","poles",687),
        (609,644,"RELEASE TABS","双斜拨片","向内捏合",tuple(w.TABS),648),
        (644,683,"STANDARD TIRE","标准轮外径",f"Ø{diameters[0]:g} mm",None,680),
        (693,725,"TRAIL TIRE","越野轮外径",f"Ø{diameters[1]:g} mm",None,680),
        (725,751,"DRIVE KEYS","端面键","三组对插",None,687),
        (751,780,"REATTACH","轮腿复位","髋轴对正",w.CROWN,673)]
    if 660<i<727:
        h.top("Change *wheels*","换装越野轮",envelope(i,660,727,6.,6.),80,113,85,67)
    if h.im.width>1:
        left=np.clip((714.-np.arange(714,dtype="f4"))/297.,0.,1.)
        left=left**2*(3.-2.*left)
        top=np.clip((514.-np.arange(1080,dtype="f4"))/221.,0.,1.)
        upper=max(envelope(i,337,386,11.,10.),envelope(i,395,483,12.,11.))
        lower=max(envelope(i,348,390,8.,8.),envelope(i,407,475,10.,10.))
        if max(upper,lower)>.0001:
            shade=.64*lower+(.78*upper-.64*lower)*top**2*(3.-2.*top)
            fog=np.round(255.*np.outer(shade,left)).astype("u1")
            h.im.paste((15,21,27),(0,0,714,1080),Image.fromarray(fog))
    return annotate(h,s,"02",heads,cards,"传动与电路为工程重建" if 108<i<601 else "")

@lru_cache(None)
def arm_span():
    from kinematics import L2
    return L2

def sound(rows,positions=None):
    events=[(32,.41,315,.038),(60,.31,594,.029),(81,.32,994,.045),(102,.31,657,.039),
        (181,.35,622,.037),(202,.17,667,.049),(222,.23,1085,.054),(276,-.21,160,.047),(308,-.09,188,.054),
        (362,.15,560,.033),(381,.3,376,.039),(480,.33,483,.052),(494,.28,870,.034),
        (635,.14,883,.061),(641,.12,730,.047),(656,-.19,421,.033),(727,.17,352,.057),
        (741,.09,938,.061),(745,.18,1217,.043),(790,.04,379,.058)]
    if positions is not None:
        events=[(positions[i],x,hz,g) for i,x,hz,g in events]
    return effects(rows,21.3,events)

def facts():
    result=verify_right()
    parts=m.rack()[0]
    drive=parts["Wheel_Drive_Screws_Right"]
    screws=parts["Wheel_Hub_Return_Screws_Right"]
    if any(a["solid_count"]!=a["detail"]["count"] or a["solid_count"]!=3 for a in (drive,screws)):raise ValueError("hub screws")
    gear=parts[m.WHEEL]
    if gear["solid_count"]!=gear["detail"]["count"] or gear["motion"]!="hub":raise ValueError("pole count")
    for kind in ("Left","Right"):
        doc=get(AS_BUILT/("release_"+kind+".json"))
        if doc["cad_sha256"]!=sha(WORK/"trunk02/assembly.FCStd") or doc["release_deg_each"]!=w.SWING:raise ValueError("release revision")
        for tag in w.TIRES:
            case=doc["cases"][tag]
            if case["overlap"] or case["samples"]<=0:raise ValueError("release")
            if any(not doc["tests"][tag][k] for k in ("locked_axial_1p06_mm","rotated_9deg")):raise ValueError("release negative")
            if any(parts[tag+"Grip_"+k+"_"+kind]["detail"]["signed_unlock_deg"]!=sign*w.SWING for k,sign in (("A",-1.),("B",1.))):raise ValueError("release angle")
            key=tag+"Tread_"+kind
            radius=doc["geometry"][key]["radius_mm"]
            if abs(parts[key]["detail"]["nominal_diameter_mm"]-radius*2.)>.1:raise ValueError("rolling radius")
    return result

def check():
    facts()
    rows=w.inspect()
    class Probe(Text):
        def __init__(self,i):
            self.frame=i
            self.im=Image.new("RGB",(1,1))
            self.points=[]
            self.boxes=[]
        def result(self):return self.boxes,self.points
    n=0
    for i,row in enumerate(rows):
        boxes,points=titles(Probe(i),row)
        if not boxes:raise ValueError(i)
        n+=len(points)
    wav=sound(rows)
    print("test",n,wav.shape,np.min(wav),np.max(wav),flush=True)

def assemble(job,tags):
    folder=safe_job(job)
    folder.mkdir(exist_ok=True)
    data=facts()
    report=folder/"esc.json"
    dump(report,data)
    detail_count=len([k for k in m.rack()[0] if k.startswith("Wheel_ESC_") and k.endswith("_Right")])
    a,b=open_layers(tags,"legA","legB",w.SAMPLES)
    for i in range(w.SAMPLES):
        for t in (a,b):
            if i not in t:continue
            _,row=t[i]
            if row["layer"]=="board":
                if row["housing"] or row["shield"] or row["components"]!=detail_count:raise ValueError(("cover",i))
                if not {m.VIEWER,w.PAD,w.SWITCH}<=set(row["visible"]):raise ValueError("ESC")
            if row["layer"]=="wide" and i in (0,w.SAMPLES-1):
                if max(abs(row["ground_"+k]) for k in ("Left","Right"))>.057:raise ValueError("floor")
            w.seating(row["old"],row["new"])
    files=[report,validate_cable(a,b,folder),Path(__file__),Path(w.__file__),ROOT/"blender/feature_wheel_leg.py",ROOT/"scripts/esc_comparison.py"]+[ROOT/p for p in data["source_sha"]]
    render(tags,job,"legA","legB",w.SAMPLES,w.layer_clock,titles,"02-leg",sound,files,w.profile)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,job,*tags=sys.argv[1:]
    if mode=="check":check()
    elif mode=="test":proof(tags,safe_job(job),w.SAMPLES,"legA","legB",titles)
    elif mode=="render":assemble(job,tags)
    else:raise ValueError(mode)
