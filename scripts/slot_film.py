from drive_fit import WORK,ROOT,read,manifold,mf,overlap_test,np,sys,math,json
from hashlib import sha256
sys.path.insert(0,str(ROOT/"blender"))
from shot_design import ease

def motion(cue,f,skew=0.):
    u=np.eye(4)
    if cue=="sd_cap":
        a=ease(f,98,113)
        b=ease(f,103,121)
        u[:3,3]=[-11.2*a,18.7*b,-19.38*b]
    elif cue=="sd_card":
        x=ease(f,117,143)
        t=ease(f,131,155)
        phi=math.radians(-16.*t)
        u[:3,:3]=[[math.cos(phi),0.,math.sin(phi)],[0.,1.,0.],[-math.sin(phi),0.,math.cos(phi)]]
        o=np.array([-36.7,0.,72.28])
        u[:3,3]=o-u[:3,:3]@o+np.array([-16.2*x-5.2*t,-.3*t,.09*t+skew])
    return u
def move(r,f,skew):
    geom,kind=r
    q=motion(kind,f,skew)
    x=geom.transform(q[:3]) if kind in ["sd_cap","sd_card"] else geom
    bo=np.asarray(x.bounding_box())
    return (x,bo[:3],bo[3:])
def storage():
    raw={}
    caps=[]
    card=[]
    fixed=[]
    for job in ["visor01","cap02","roof03","nest02","lens05","ears03","voice04"]:
        for r,v,i,_ in read(job):
            if np.any(v.min(0)>[-24.,36.,77.]) or np.any(v.max(0)<[-74.,-18.,43.]):continue
            k=r["id"]
            g=manifold(v,i)
            if g.status()!=mf.Error.NoError or g.volume()<=0:raise ValueError(k)
            raw[k]=(g,r["motion"])
            (caps if r["motion"]=="sd_cap" else card if r["motion"]=="sd_card" else fixed).append(k)
    print("sets",card,caps,len(fixed),flush=True)
    assert len(card)==2 and len(caps)==2 and "Head_Cowl_Dorsal" in fixed
    prior={k:move(raw[k],0,0.) for k in fixed}
    def query(f,skew):
        bank={**prior,**{k:move(raw[k],f,skew) for k in caps+card}}
        a=overlap_test(bank,card,fixed+caps,floor=.0004,emit=False)
        b=overlap_test(bank,caps,fixed,floor=.0004,emit=False)
        if a["unknown"] or b["unknown"]:raise ValueError("mesh intersection")
        return a["hits"]+b["hits"],a["boolean_pairs"]+b["boolean_pairs"]
    faults=[]
    count=0
    grid=np.arange(98.,155.001,.5)
    for f in grid:
        hits,checks=query(float(f),0.)
        count+=checks
        if hits:faults.append((float(f),hits))
    negative=query(119.,1.45)[0]
    report=dict(shell=fixed,cards=card,covers=caps,samples=len(grid),intersections=count,limits_mm3=.0004,path=grid.tolist(),
       interference=faults,moved_into_tray=negative,source=sha256((ROOT/"blender/field_studio.py").read_bytes()).hexdigest(),
       scope="Reconstruction of card and cover path at 48 Hz from the approved export. Mesh shared volumes, not moulded fit tolerances or a model of the socket eject spring.")
    print("result",len(faults),faults[:1],"bad",negative[:2],flush=True)
    (WORK/"ears03/story/slot.json").write_text(json.dumps(report,indent=1),"utf8")
    if faults or not negative:raise AssertionError("slot")
if __name__=="__main__":storage()
