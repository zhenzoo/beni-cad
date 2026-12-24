from feature_letters import *
from feature_timeline import key

def inputs(name):
    if name in ("step","ears","pdm"):
        return [ROOT/"scripts/feature_heard.py",ROOT/"scripts/feature_field_mix.py",DATA/"field/spatial.npz",DATA/"field/capture.json"]
    if name in ("follow","window","glass","silicon","depth","scale"):
        return [DATA/"plate/plates.json",AS_BUILT/"studio04/local_bounds.json",AS_BUILT/"studio02/catalog.json"]
    from feature_inside import references
    return [ROOT/"scripts/feature_inside.py"]+references(name)

@lru_cache(1)
def parts():
    doc=get(MASTER)
    return {r["id"]:r for r in doc["parts"]}

@lru_cache(1)
def eyes():
    pose=get(AS_BUILT/"studio02/catalog.json")["pose"]
    bounds=get(AS_BUILT/"studio04/local_bounds.json")["bounds"]
    points=[]
    for side in ["Right","Left"]:
        k="Stereo_Window_"+side
        loc=np.mean(bounds[k],axis=0)
        m=np.array(pose["global_mm"][pose["pegs"][k]])
        points.append(m[:3,:3]@loc+m[:3,3])
    return points

def detail(r,name,x,y,z):
    a=r["angle"]
    origin=np.array(r["anchors"][ANCHORS[name][0]]["world"])
    if not r["anchors"][ANCHORS[name][0]]["visible"]:raise ValueError("hidden lens")
    op=origin+np.array((x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a),z))
    return View(**r["view"]).project(op)

def title(h,name,j,a):
    start,end,en,cn=chapter(h.frame)
    if name=="scale":
        h.top("To *scale*","尺寸对照",envelope(j,-1,28,5,6),79,103,82,65)
    elif name=="step" or name=="ears":
        h.top(en,cn,a,80,100,85,65)
    else:
        w={ "glass":75, "silicon":75,"pdm":78,"depth":80,"isp":76,"x5":76,"yaw":74,"pack":74,"supply":74,"socket":73,"switch":73,"spring":76,"hub":76,"belt":76,"gear":76,"attach":74,"pinch":74,"swap":74,"inventory":71,"whole":71}
        c=w.get(name,86)
        h.top(en,cn,a,78,101,c,round(c*.794))

def layer(h,r,name,j,a):
    def target(n=0):
        pt=r["anchors"][ANCHORS[name][n]]
        if not pt["visible"]:raise ValueError(("invisible",name,j,n))
        return pt["pixel"]
    if name=="follow":
        h.block("Pan axis","云台偏航","±270°",78,482,envelope(j,4,46,6,6),target(),scale=1.17)
    elif name=="window":
        h.block("Main camera","主摄像头","50 MP   /   1/1.3 型",78,667,envelope(j,-1,34,5,4),detail(r,name,1.74,-4.47,-2.4),scale=1.16)
    elif name=="glass":
        k=envelope(j,-1,36,6,4)
        if k>.003:
            q=sum(p.startswith("Head_Prime_Glass_") for p in parts())
            h.block("Lens stack","主摄镜组",f"{q} 片镜片",78,671,k,target(),scale=1.16)
    elif name=="silicon":
        k=envelope(j,9,40,5,4)
        if k>.003:
            h.block("Image sensor","传感器倒像","RAW10",78,667,k,detail(r,name,.014,-4.51,-2.47),scale=1.17)
    elif name=="depth":
        r1,r2=[r["anchors"][p]["world"] for p in ANCHORS[name]]
        baseline=round(math.dist(r1,r2))
        v=View(**r["view"])
        l,u=[v.project(k) for k in eyes()]
        if abs(math.dist(*eyes())-math.dist(r1,r2))>.15:raise ValueError("baseline")
        if a>.01:
            b=[(q[0],q[1]-143.) for q in (l,u)]
            if min(q[1] for q in b)<36.:raise ValueError(("baseline",j))
            mark(h,[b]+[[(x0,y0+19),(x0,y0-19)] for x0,y0 in b],a)
        h.block("Stereo pair","双目基线",f"{baseline} mm",79,715,a,l,scale=1.16)
    elif name in ("step","ears","pdm"):
        from feature_heard import sound
        sound(h,r,name,j,a)
    elif name!="scale":
        from feature_inside import notes
        notes(h,r,name,j,a)

def framecard(img,name,j,r,quality=True):
    f=SHOTS[name].start+j
    pic=finish(img,.84) if quality else img.copy()
    a,b,en,cn=chapter(f)
    level=envelope(f,a,b,6,6)
    if name=="ears":level*=1.-ease(j,35.,43.)
    if name not in ("inventory","screws","out"):
        width,opacity=(652,.904)
        if name in ("window","depth","silicon","pdm","ears"):width,opacity=717,.955
        if name in ("step","scale"):width,opacity=498,.58
        if name=="follow":width,opacity=432,.694
        if name=="ears":opacity*=level
        if name=="pdm":opacity*=ease(j,-1.,6.)
        flag(pic,width,opacity)
    h=Text(f,pic)
    if name not in ("out","inventory","screws"):title(h,name,j,level)
    layer(h,r,name,j,level)
    return h.result()
