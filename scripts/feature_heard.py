from feature_letters import *
from beni_audio import FS
from feature_field_mix import scene_audio
from math import cos,sin,pi

ZONE=DATA/"field"

@lru_cache(1)
def signals():
    capture=get(ZONE/"capture.json")
    data=np.load(ZONE/"spatial.npz")
    actual=data["capsule"]
    digital=scene_audio(data["decoded"],FS)
    if len(actual)!=6*FS or actual.shape[1]!=3 or digital.shape!=(len(actual),2):raise ValueError("limits")
    maxv=np.quantile(np.abs(actual),.998)
    per=np.sqrt(np.mean(actual.reshape(RATE*6,-1,3)**2,axis=1))
    mic=np.array(capture["input"]["base_mm"])+np.array((13.6595,0.,capture["input"]["reference_z_m"]*1000.))
    return actual,digital,per/per.max(),maxv,mic

def ribbon(h,samples,x,y,w,height,a,limit):
    if a<.02:return
    values=samples.reshape(w,-1)/limit
    pos=height*np.tanh(values.max(1)*1.09)
    neg=height*np.tanh(values.min(1)*1.09)
    layer=Image.new("RGBA",(2*w,4*height+12))
    pen=ImageDraw.Draw(layer)
    for i,(u,v) in enumerate(zip(pos,neg)):
        px=2*i
        py=round(2*height+5-u*2.)
        end=round(2*height+7-v*2.)
        pen.line([(px,py),(px,end)],fill=(*CHALK,round(255.*a)),width=2)
    layer=layer.resize((w,2*height+6),Image.Resampling.LANCZOS)
    h.im.paste(layer,(x,y-height-3),layer)

def trace_port(h,wave,lim,end,px,py,zoom):
    spec=wave[end-10240:end,0].reshape((1024,10))/lim
    xx=np.linspace(87.,px-44.,len(spec))
    p=np.linspace(0.,1.,len(spec))
    baseline=715.+(py-715.)*np.asarray([ease(u,.14,.8) for u in p])
    width=116.*np.sin(pi*p)**.52
    above=baseline-width*np.tanh(spec.max(1)*1.4)
    below=baseline-width*np.tanh(spec.min(1)*1.4)
    top=max(0,int(min(baseline.min()-110,py-80)))
    bottom=min(H,int(max(baseline.max()+110,py+80)))
    art=Image.new("RGBA",(2*int(px+82),2*(bottom-top)))
    draw=ImageDraw.Draw(art)
    for x,y0,y1 in zip(xx,above,below):
        draw.line([(round(x*2),int((y0-top)*2)-2),(round(x*2),int((y1-top)*2)+2)],fill=(*INK,round(236.*zoom)),width=4)
    r0=37.
    draw.ellipse((2*(px-r0),2*(py-top-r0),2*(px+r0),2*(py-top+r0)),outline=(*INK,round(216*zoom)),width=4)
    art=art.resize((art.width//2,art.height//2),Image.Resampling.LANCZOS)
    h.im.paste(art,(0,top),art)
    h.points.append([px,py])

def microphones(h,r,j,a):
    wave,stereo,per,lim,coords=signals()
    t=h.frame-FIELD
    v=View(**r["view"])
    y=r["yaw"]
    s,c=sin(y),cos(y)
    origin=np.array([13.6595,0.,0.])
    q=(coords-origin)@np.array([[c,s,0.],[-s,c,0.],[0.,0.,1.]])+origin
    zoom=ease(j,40.,45.)
    if zoom>.01:
        port=r["anchors"][ANCHORS["ears"][0]]
        if not port["visible"]:raise ValueError("blocked microphone")
        px,py=v.project(q[0])
        end=min(len(wave),round((t-.5*j+.5)*(FS//RATE)))
        trace_port(h,wave,lim,end,px,py,zoom)
    w=envelope(j,-1,42,6,4)
    if w<.01:return
    play=min(143,round(t-.5*j))
    for i,at in enumerate(q):
        u,b=v.project(at)
        if not (70.<u<W-70 and 70.<b<H-70):raise ValueError((j,i,u,b))
        tip=r["anchors"][ANCHORS["ears"][i]]["pixel"]
        if math.dist(tip,(u,b))>41.:raise ValueError(("head",j,i))
        level=per[play,i]**.49
        rings=[]
        for radius in (15.,23.+level*25.,36.+level*37.):
            if radius>22. and j>25:continue
            rings.append([(u+radius*cos(g),b+radius*sin(g)) for g in np.linspace(0.,2.*pi,81)])
        mark(h,rings,w*(1. if j>25 else .89),(6,2))
    a*=w
    h.block("Spatial audio","空间音频","3 × MEMS",79,460,a,scale=1.17)
    for i in range(3):
        k=(play+1)*(FS//RATE)
        ribbon(h,wave[k-5600:k,i],80,715+i*91,400,33,w,lim)

@lru_cache(1)
def inlet_center():
    k=ANCHORS["ears"][0]
    pose=get(AS_BUILT/"studio02/catalog.json")["pose"]
    center=np.mean(get(AS_BUILT/"studio04/local_bounds.json")["bounds"][k],axis=0)
    m=np.array(pose["global_mm"][pose["pegs"][k]])
    return m[:3,:3]@center+m[:3,3]

def aperture(v,recorded,point):
    center=inlet_center()
    if math.dist(v.project(center),recorded)>.05:raise ValueError("inlet center")
    if math.dist(center[:2],point[:2])>.02 or point[2]<=center[2]:raise ValueError("inlet surface")
    return v.project(point)

def measure_port(img,xy):
    u,v=map(round,xy)
    roi=cv2.cvtColor(img[v-86:v+86,u-86:u+86],cv2.COLOR_BGR2GRAY)
    if roi.shape!=(172,172):raise ValueError("aperture crop")
    n,_,st,cent=cv2.connectedComponentsWithStats(np.uint8(roi<176))
    if n<2:raise ValueError("aperture missing")
    hit=int(np.argmax(st[1:,-1]))+1
    a,b,w,h,area=map(int,st[hit])
    if min(a,b,172-a-w,172-b-h)<1 or min(w,h)<4 or not .55<=area/(w*h)<=.92 or not .70<=h/w<=1.3:raise ValueError("aperture silhouette")
    err=math.dist(cent[hit]+[u-85.5,v-85.5],xy)
    if err>1.5:raise ValueError("aperture projection")
    return err

def sound(h,r,name,j,a):
    if name=="step":
        wave,stereo,per,lim,mic=signals()
        pos=(h.frame-FIELD+1)*(FS//RATE)
        q=envelope(j,-1,42,5,6)
        ribbon(h,stereo[pos-22050:pos].mean(1),80,841,441,65,q,.31)
    elif name=="ears":microphones(h,r,j,a)
    elif name=="pdm":
        wf,s,per,lim,mic=signals()
        if j<5 and "inlet" in r:
            xy=aperture(View(**r["view"]),r["inlet"],mic[0])
            trace_port(h,wf,lim,len(wf),*xy,1.-ease(j,0.,5.))
        k=(85+j)*(FS//RATE)
        w=envelope(j,-1,48,6,6)
        ribbon(h,s[k-8064:k].mean(1),80,855,448,69,w,.36)
        p=r["anchors"][ANCHORS[name][0]]
        if j>=12 and not p["visible"]:raise ValueError("chip aperture")
        q=envelope(j,11,48,6,6)
        h.block("Diaphragm","麦克风振膜","PDM  →  48 kHz",78,566,w,scale=1.15)
        if q>.01:h.path((470,636),p["pixel"],q)

def pickup(first,second,output):
    from feature_master import Shot
    from copy import deepcopy
    target=DATA/output
    if target.exists():raise FileExistsError(target)
    job=Shot()
    data=[]
    for prefix in (first,second):
        job.add("pdm",prefix)
        data.append(get(DATA/prefix/"shots.json"))
    main,extra=data
    job.add("ears",first)
    for field in ("model","drawing","samples","mode","size"):
        if main[field]!=extra[field]:raise ValueError(("version",field))
    sources=main["sources"]|extra["sources"]
    for path in (Path(__file__),DATA/first/"shots.json",DATA/second/"shots.json"):
        sources[str(path.relative_to(ROOT))]=sha(path)
    def get_frame(book,base,tag):
        frame=book["frames"][tag]
        path=DATA/base/frame["file"]
        if sha(path)!=frame["sha"]:raise ValueError(("changed",tag))
        sources[str(path.relative_to(ROOT))]=frame["sha"]
        return still(path),frame["readback"]
    before,last=get_frame(main,first,key("ears",SHOTS["ears"].frames-1))
    inlet=last["anchors"]["Head_Mic1_Inlet"]["pixel"]
    def verify(j,p,q):
        if p["view"]!=q["view"] or p["yaw"]!=q["yaw"]:raise ValueError("microphone camera")
        if (p["active"],q["active"])!=((33,356) if j<7 else (33,30) if j<11 else (30,33)):raise ValueError("microphone set")
        if j>=7 and p["section"]==q["section"]:raise ValueError("microphone cut")
        k=ANCHORS["pdm"][0]
        if math.dist(p["anchors"][k]["pixel"],q["anchors"][k]["pixel"])>.05:raise ValueError("diaphragm")
        if j==0 and math.dist(inlet,q["inlet"])>.05:raise ValueError("inlet")
    prior=before
    frames={}
    stats=[]
    for j in range(16):
        tag=key("pdm",j)
        a,p=get_frame(main,first,tag)
        if j<=14:
            b,q=get_frame(extra,second,tag)
            verify(j,p,q)
            if j==0:
                wrong=deepcopy(q)
                wrong["inlet"][0]+=.8
                try:verify(j,p,wrong)
                except ValueError as e:
                    if str(e)!="inlet":raise
                else:raise ValueError("untracked port")
            t=1.-ease(j,0.,7.) if j<7 else ease(j,7.,15.) if j<11 else 1.-ease(j,7.,15.)
            out=cv2.addWeighted(a,1.-t,b,t,0.)
            report=deepcopy(p)
            report.update(overlay=t,active_layer=q["active"],section_level=ease(j,7.,15.),housing_level=1.-ease(j,0.,7.),inlet=q["inlet"])
            target.mkdir(exist_ok=True)
            path=target/f"F{j+1:04d}.png"
            if not cv2.imwrite(str(path),out,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(path)
            if j<7:
                xy=aperture(View(**q["view"]),q["inlet"],signals()[-1][0])
                report["surface_px"]=xy
                report["error_px"]=measure_port(b,xy)
                if j==0:
                    wrong=(xy[0]+6.,xy[1])
                    try:measure_port(b,wrong)
                    except ValueError as exc:
                        if str(exc)!="aperture projection":raise
                    else:raise ValueError("untracked projection")
            frames[tag]=dict(sha=sha(path),file=path.name,readback=report)
        else:out=a
        stats.append([j,float(cv2.absdiff(before,a).mean()),float(cv2.absdiff(prior,out).mean())])
        before,prior=a,out
    if stats[0][2]>8. or max(r[2] for r in stats[:8])>.45*stats[0][1]:raise ValueError(("inlet transition",stats[:8]))
    if abs(stats[11][1]-stats[11][2])<.3:raise ValueError("uncut")
    dump(target/"shots.json",dict(main,sources=sources,frames=frames,change=stats))
    print(output,len(frames),stats[0],stats[11],max(r[2] for r in stats))

if __name__=="__main__":
    cv2.setNumThreads(1)
    pickup(*sys.argv[1:])
