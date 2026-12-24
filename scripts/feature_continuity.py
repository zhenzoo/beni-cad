from feature_master import *
from copy import deepcopy

def rolling(poses):
    checks={}
    for key,rows in poses.items():
        linear=[]
        for a,b in zip(rows,rows[1:]):
            if a["radius"]!=b["radius"]:raise ValueError((key,"axle"))
            if b["clock_s"]<a["clock_s"]:raise ValueError((key,"clock reversed"))
            if max(*a["bottom"],*b["bottom"])>.03:continue
            dx=b["xy"][0]-a["xy"][0]
            for k in range(2):
                delta=dx+(b["spin"][k]-a["spin"][k])*a["radius"]
                linear.append(abs(delta))
                if abs(delta)>.01:raise ValueError((key,"rolling",b["local"],k,delta))
        if not linear:raise ValueError((key,"no contact pairs"))
        checks[key]=dict(pairs=len(linear)//2,max_error_mm=max(linear))
    return checks

def air(p):
    home=get(AS_BUILT/"take20_trace.json")
    t=p["flight"]
    peak=max(min(r["bottom"]) for r in t)
    frozen=[(i,r) for i,r in enumerate(t) if abs(r["bottom"][0]-peak)<.01]
    if not 1.5<=len(frozen)/FPS<=2.4:raise ValueError(("hold",len(frozen)))
    first,last=frozen[0][0],frozen[-1][0]
    dt=np.diff([r["clock_s"] for r in t])
    if not np.all(np.abs(dt[first:last])<1.e-6):raise ValueError("moving at hold")
    if max(abs(dt[np.r_[first-5:first,last:last+5]]*FPS-1))>1.e-5:raise ValueError(("speed before apex",dt[first-5:first]))
    angle=abs(t[last]["view"]["az"]-t[first]["view"]["az"])
    if angle<60. or abs(peak-1000*home["motion"]["height_m"])>.01:raise ValueError("apex camera")
    if np.ptp([r["q"] for _,r in frozen],axis=0).max()>.00001:raise ValueError("apex pose")
    moment=home["time_s"]
    jump=[(i,r) for i,r in enumerate(t) if r["air"]]
    a=t[first]["flight"]
    if abs((a[2]-a[0])-moment["flight"])>1./home["hz"]:raise ValueError("flight interval")
    return dict(frames=[first,last],camera_deg=angle,wheel_min_mm=peak,time_s=a[2]-a[0],cg_gain_mm=1000*home["motion"]["com_gain_m"],first_last_in_air=[jump[0][0],jump[-1][0]],launch_s=moment["lift"],motor_bus_A=home["electrical"]["peak_A"],over_15_ms=home["electrical"]["above15_ms"])
def surge(seq):
    speeds=[]
    for i,r in enumerate(seq):
        if abs(r["speed"])>.5 and abs(60*r["speed"]/(2*math.pi*r["radius"]*.001)-r["rpm"])>.05:raise ValueError(("wheel speed",i))
        if 97<i<140:speeds.append((seq[i+1]["clock_s"]-r["clock_s"])*FPS)
    if max(abs(np.array(speeds)*25-1.))>.0001:raise ValueError("sprint clock")
    return dict(peak_m_s=max(r["speed"] for r in seq),rpm=max(r["rpm"] for r in seq),rate=1./float(np.mean(speeds)))
def physics():
    p,b,h,m=survey()
    results=dict(rolling=rolling(p),apex=air(p),sprint=surge(p["dash"]))
    trials=[("dash",120,"spin",1,.22,rolling,"rolling"),("flight",58,"clock_s",None,.0001,air,"moving at hold"),("dash",115,"rpm",None,-20.,lambda d:surge(d["dash"]),"wheel speed")]
    injected=[]
    for name,i,key,k,change,call,expect in trials:
        mod=deepcopy(p)
        if k is not None:mod[name][i][key][k]+=change
        else:mod[name][i][key]+=change
        if mod[name][i][key]==p[name][i][key]:raise ValueError("same test")
        try:call(mod)
        except ValueError as e:
            if expect not in str(e):raise
            injected.append(expect)
        else:raise ValueError("mutation accepted")
    print("physics",results,injected,flush=True)
    return dict(**results,mutations=injected,height_mm=h,kg=m)

def port_trace(row):
    p=ROOT/row["source"]
    if sha(p)!=row["image"]:raise ValueError("microphone image")
    a=row["motion"]["anchors"]["Head_Mic1_Inlet"]
    if not a["visible"]:raise ValueError("hidden microphone")
    u,v=map(round,a["pixel"])
    base=cv2.imread(str(p),cv2.IMREAD_GRAYSCALE)
    roi=base[v-86:v+86,u-86:u+86]
    if roi.shape!=(172,172):raise ValueError("microphone crop")
    n,_,st,cent=cv2.connectedComponentsWithStats(np.uint8(roi<176))
    if n<2:raise ValueError("missing port")
    k=int(np.argmax(st[1:,-1]))+1
    x,y,w,h,area=map(int,st[k])
    if min(x,y,172-x-w,172-y-h)<1 or min(w,h)<4 or not .55<=area/(w*h)<=.92 or not .70<=h/w<=1.3:raise ValueError(("port silhouette",x,y,w,h,area))
    target=cent[k]+[u-85.5,v-85.5]
    x,y=row["points"][-1]
    err=math.dist(target,(x,y))
    if err>1.5:raise ValueError(("port pointer",row["frame"],err))
    return dict(frame=row["frame"],area_px=area,error_px=err)

def transitions(name):
    s=SHOTS[name]
    data=piece(s.start,s.end)
    sample=get(data.with_suffix(".json"))
    if digest(name)!=sample["sources"] or sha(data)!=sample["output"]:raise ValueError((name,"version"))
    thumbs=np.load(data.with_suffix(".npy"))
    frames=sample["frames"]
    if len(frames)!=len(thumbs) or len(frames)!=s.frames:raise ValueError(("frames",name))
    output=dict(samples=len(frames),floor_error_mm=[],hard_changes=[],type_contrast=[],blank=[],whites=[],pointers=0,text_items=0,tips=[],light=[],duplicate_pairs=[],flicker=[])
    differences=[]
    def delta(x,y):return float(cv2.absdiff(x,y).mean())
    for j,(ref,row) in enumerate(zip(thumbs,frames)):
        i=s.start+j
        if row["frame"]!=i:raise ValueError(("order",name,i))
        if j:
            d=delta(thumbs[j-1],ref)
            differences.append([i,d])
            if d<.03:output["duplicate_pairs"].append(i)
            if d>20:output["hard_changes"].append([i,d])
            if 1<j:
                swing=min(d,differences[-2][1])
                side=delta(thumbs[j-2],ref)
                if swing>3 and side<.58*swing:output["flicker"].append([i-1,swing,side])
        y=cv2.cvtColor(ref,cv2.COLOR_BGR2GRAY)
        output["light"].append(float(y.mean()))
        if y.std()<8:output["blank"].append(i)
        white=float((y>=253).mean())
        if white>.02:output["whites"].append([i,white])
        for u,v in row["points"]:
            output["pointers"]+=1
            if not 0<u<1920 or not 0<v<1080:raise ValueError(("off screen",i,u,v))
            for k,(x1,y1,x2,y2) in row["boxes"]:
                if x1<u<x2 and y1<v<y2:output["tips"].append([i,k,u,v])
        for key,(a,b,c,d) in row["boxes"]:
            output["text_items"]+=1
            if min(a,b,1920-c,1080-d)<26:raise ValueError(("text area",i,key))
            if s.frames*.38<=j<=s.frames*.62 and min(c-a,d-b)>=24:
                roi=y[b//6:(d+5)//6,a//6:(c+5)//6]
                if roi.size>16:
                    lo,hi=np.quantile(roi,(.1,.95))
                    output["type_contrast"].append([i,key,round(float(hi-lo),2)])
        if s.unit=="road":
            r=row["motion"]
            if abs(r["residual"])>.065:raise ValueError(("ground error",name,i))
            output["floor_error_mm"].append(r["residual"])
    if name=="ears":
        audit=[port_trace(r) for r in frames[-13:]]
        displaced=deepcopy(frames[-1])
        displaced["points"][-1][0]+=6.
        if displaced["points"]==frames[-1]["points"]:raise ValueError("same pointer")
        try:port_trace(displaced)
        except ValueError as e:
            if "port pointer" not in str(e):raise
        else:raise ValueError("pointer shift undetected")
        output["port_trace"]=dict(measured=audit,max_error_px=max(q["error_px"] for q in audit),rejected_shift_px=6)
    output["type_contrast"]=sorted(output["type_contrast"],key=lambda x:x[2])[:4]
    output["light"]=[min(output["light"]),max(output["light"])]
    output["largest_change"]=max(differences,key=lambda t:t[-1])
    if output["floor_error_mm"]:output["floor_error_mm"]=max(map(abs,output["floor_error_mm"]))
    print(name,s.frames,"cuts",output["largest_change"],"flashes",len(output["flicker"]),"duplicate",len(output["duplicate_pairs"]),"obscured",len(output["tips"]),"contrast",output["type_contrast"][:1],flush=True)
    return output

def review(tag,ordered):
    folder=DATA/"screen"
    folder.mkdir(exist_ok=True)
    stats=physics()
    names=ordered or list(SHOTS)
    inspect={k:transitions(k) for k in names}
    report=dict(inputs={s:sha(piece(SHOTS[s].start,SHOTS[s].end)) for s in names},source=sha(Path(__file__)),engineering=stats,frames=sum(t["samples"] for t in inspect.values()),shots=inspect)
    dump(folder/(tag+".json"),report)
    if any(t["blank"] or t["tips"] for t in inspect.values()):raise ValueError("thumbnail audit")
if __name__=="__main__":
    cv2.setNumThreads(1)
    review(sys.argv[1],sys.argv[2:])
