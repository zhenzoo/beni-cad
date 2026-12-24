from prime_probe import cast,sha,load,WORK,ROOT
import math,numpy as np
from collections import Counter
import json,sys

def alphabet(jobs):
    mesh={}
    checks={}
    for j in jobs:
        path=WORK/j
        a=load(path/"assembly.json")
        dig=sha(path/"assembly.FCStd")
        if a["sha256"]!=dig:raise AssertionError("changed assembly "+j)
        checks[j]=dig
        with np.load(path/"assembly.npz") as t:
            for part in a["parts"]:
                k=part["id"]
                if k in mesh:raise KeyError(k)
                if j=="nest02" and not k.startswith(("PCB_Mic","Head_Flex_Mic","Head_RF","Head_Post","Head_FanLead","PCB_CPU_Lands","Head_Flex_Image")):continue
                key=part["prefix"]
                m=t[key+"v"]
                f=t[key+"i"]
                mesh[k]=(m,f,part)
    return mesh,checks

def region(mesh,b,skip=[]):
    indices=[];out=[];ids=[]
    for k,(v,f,p) in mesh.items():
        if k in skip or np.any(v.max(0)<b[0]) or np.any(v.min(0)>b[1]):continue
        polys=v[f]
        a=polys[np.all((polys.min(1)<=b[1]) & (polys.max(1)>=b[0]),axis=1)]
        if len(a):
            indices.extend([len(ids)]*len(a))
            ids.append(k)
            out.append(a)
    return np.concatenate(out).astype(float),np.array(indices),ids
def hit(t,xyz,shift=0.):
    triangles,ix,keys=t
    a,d=cast(triangles,np.array(xyz))
    return np.asarray(keys+["Air"])[np.where(a>=0,ix[a],-1)],d

def annuli(x,y,r,n,start,end):
    phi=np.arange(n)*math.tau/n+.017
    coords=np.stack([x+r*np.cos(phi),y+r*np.sin(phi),np.full(n,start)],axis=1)
    return np.stack([coords,coords+[0.,0.,end-start]],axis=1)
def verify_mic(j,mesh,rec):
    mid=j["board"]
    shell="Head_Cowl_Dorsal"
    top="Head_"+mid+"_"
    film=top+"Screen"
    pkg="PCB_"+mid+"_U1_"
    x,y=j["center"]
    floor=mesh[pkg+"Diaphragm"][0].astype(float)
    aim=(floor.max(0)+floor.min(0))*.5
    if np.linalg.norm(aim[:2]-[x,y])>.004:raise AssertionError(aim)
    reg=np.array([[x-.95,y-.95,91.39],[x+.95,y+.95,101.]])
    skip=[film]+([j["mesh"]] if "mesh" in j else [])
    near=region(mesh,reg,skip)
    wide=region(mesh,reg)
    hollow=np.vstack([annuli(x,y,r,72,101.,91.43) for r in [0.,.05,.123,.18]])
    out,depth=hit(near,hollow)
    if not np.all(out==pkg+"Diaphragm"):raise AssertionError((mid,Counter(out)))
    tight,dm=hit(wide,hollow)
    if not np.all(tight==film):raise AssertionError(Counter(tight))
    if len(skip)>1:
        secondary,_=hit(region(mesh,reg,[film]),hollow)
        if not np.all(secondary==skip[1]):raise AssertionError(Counter(secondary))
    cutoff,_=hit(near,annuli(x,y,.203,80,101.,91.43))
    if not np.all(cutoff==pkg+"Carrier"):raise AssertionError(Counter(cutoff))
    ports,pd=hit(near,annuli(x,y,.389,84,101.,95.))
    if not np.all(ports==shell):raise AssertionError(Counter(ports))
    blocked,_=hit(near,hollow+[.364,0.,0.])
    down,hit0=hit(near,annuli(x,y,.175,84,101.,91.39)+[.204,0.,0.])
    surface=(101.-pd*6.).mean()
    low=(101.-depth[0]*(101.-91.43))
    mem=(101.-dm.mean()*(101.-91.43))
    radius={}
    blocked_web=j.get("mesh","")
    adhesive=top+"ScreenPad"
    if blocked_web:
        outside=mesh[adhesive][0]
        w=float(np.linalg.norm(outside[:,:2]-[x,y],axis=1).min())
        if abs(w-j["window_r"])>.001:raise ArithmeticError(w)
    else:w=.612
    for a,b,step in [(low+.017,91.852,21),(91.915,92.125,18),(92.143,92.658,11),(92.685,93.38,28),(93.411,93.677,8),(93.685,96.01,22),(96.02,surface-.157,30)]:
        z=np.linspace(a,b,step)
        phi=np.arange(40)*math.tau/40+.055
        source=np.stack([0.*z+x,0.*z+y,z],axis=1)[:,None,:]+np.zeros((1,len(phi),1))
        test=np.stack([source,source+.941*np.stack([np.cos(phi),np.sin(phi),0.*phi],axis=-1)[None,:,:]],axis=2)
        part,d=hit(near,test)
        for t,g,h in zip(z,d,part):
            radius[str(round(t,5))]=[round(.941*float(g.min()),4),round(.941*float(g.max()),4),str(h[g.argmin()])]
    report=dict(board=mid,package=pkg,outer_mm=[x,y,float(surface)],r_free=w,mesh=blocked_web,film_mm=float(mem),diaphragm_mm=[x,y,float(low)],depth_mm=float(surface-low),
       clear_segments=len(out),offset_routes=int(np.sum(blocked==pkg+"Diaphragm")),misaligned_edge_paths=int(np.sum(down==pkg+"Diaphragm")),
       face_stops=dict(Counter(tight)),radii_mm=radius)
    if report["offset_routes"]>=len(out)*.25 or report["misaligned_edge_paths"]>=84 or report["depth_mm"]<=3.:raise RuntimeError(report)
    print(mid,report["outer_mm"],report["depth_mm"],report["clear_segments"],report["offset_routes"],report["misaligned_edge_paths"])
    return report
def test(ear,bank=None,target=None):
    target=target or WORK/ear
    pins=load(WORK/ear/"details.json")["inlets"]
    check=load(WORK/ear/"native_fit.json")
    if check["untested"] or any(q["native_mm3"]>1.e-6 for q in check["checks"]):raise ValueError("native")
    if bank is None:
        mesh,versions=alphabet(["nest02","cap02","roof03","visor01",ear])
        if versions!=check["digests"]:raise ValueError("versions")
    else:
        mesh,versions=bank
        if versions[ear]!=check["digests"][ear]:raise ValueError("inlet revision")
    units=[verify_mic(j,mesh,versions) for j in pins]
    if len(units)!=3:raise KeyError("capsules")
    p=np.asarray([s["outer_mm"] for s in units])
    base=np.linalg.norm(p[None,:,:]-p[:,None,:],axis=-1)
    a=p[1]-p[0];b=p[2]-p[0]
    area=np.linalg.norm(np.cross(a,b))*.5
    if area<=0.:raise ValueError("aperture")
    doc=dict(sha=versions,units=units,distances_mm=base.tolist(),area_mm2=area,
       scope="Vertical first intersections on saved tessellation. Exempt specified acoustic media only. Repeat with membrane and with damping fabric as first interceptors. Not a leakage test.")
    print(base,area)
    (target/"aperture.json").write_text(json.dumps(doc,indent=1),"utf8")
if __name__=="__main__":test(sys.argv[1])
