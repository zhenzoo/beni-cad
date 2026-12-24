from pathlib import Path
import math,json
from collections import defaultdict
import numpy as np
import shapely as sh
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu
from scipy.sparse.csgraph import connected_components
from head_copper import recover,topology,land_shape,nt,OUT
from head_process import ASSEMBLY

RHO=1.724e-5
PINS={"PACK":["JG.4","JV.1","U2.9","U2.19","U4.3"],"GND":["JG.3","JV.2","R15.2","U4.10"],
      "PH_A":["U2.10","JP.1"],"PH_B":["U2.13","JP.2"],"PH_C":["U2.15","JP.3"],
      "SHUNT":["R15.1","U2.11","U2.12","U2.16"]}
def tess(g,h):
    x,y,u,v=g.bounds
    i,j=np.mgrid[x-.0497:u+h:h,y-.068:v+h:h]
    cells=sh.box(i.ravel(),j.ravel(),i.ravel()+h,j.ravel()+h)
    sh.prepare(g)
    cut=sh.intersection(cells[sh.intersects(g,cells)],g)
    tri=sh.get_parts(sh.constrained_delaunay_triangles(cut))
    return sh.get_coordinates(tri).reshape(-1,4,2)[:,:3,:]

def sheet(b,poly,net,pins,h):
    barrels=[p for p in b["vias"] if p["net"]==net]
    terms=[next(q for q in b["pads"] if nt(q)==name and q["net"]==net) for name in pins]
    ties=defaultdict(list)
    for i,v in enumerate(barrels):
        r=v["drill"]*.5
        region=sh.Point(v["x"],v["y"]).buffer(r,quad_segs=3)
        for t in range(v["lo"],v["hi"]+1):ties[t].append((i,region))
    for i,p in enumerate(terms):
        ties[p["layer"]].append((len(barrels)+i,land_shape(p).buffer(-.033)))
    m=[]
    off=0
    table={}
    links=[]
    for (l,n),copper in poly.items():
        if n!=net:continue
        apertures=sh.union_all([v for _,v in ties[l]])
        region=copper.difference(apertures)
        tri=tess(region,h)
        tri=np.round(tri,7)
        e=np.roll(tri,-1,axis=1)-np.roll(tri,1,axis=1)
        den=np.abs(e[:,0,0]*e[:,1,1]-e[:,1,0]*e[:,0,1])
        good=den>1.e-10
        tri,e,den=tri[good],e[good],den[good]
        xy,inv=np.unique(tri.reshape(-1,2),return_inverse=True,axis=0)
        tags=np.arange(len(xy))+off
        for j,obj in sorted(ties[l],key=lambda z:-z[0]):
            on=sh.contains_xy(obj.buffer(.00002),xy[:,0],xy[:,1])
            if j<len(barrels):
                matched=[table[l,k] for k,v in ties[l] if k>=len(barrels) and v.intersects(obj)]
                if matched:table[l,j]=matched[0];tags[on]=matched[0];continue
            if not on.any():raise ValueError(("electrode",net,l,j,obj.bounds))
            key=tags[on][0]
            tags[on]=key
            table[l,j]=key
        val=(e@e.transpose(0,2,1))*(b["layers"][l]/(2*RHO*den[:,None,None]))
        ids=tags[inv.reshape(-1,3)]
        i=np.broadcast_to(ids[:,:,None],val.shape).ravel()
        j=np.broadcast_to(ids[:,None,:],val.shape).ravel()
        m.append((i,j,val.ravel()))
        off+=len(xy)
    for j,v in enumerate(barrels):
        r=v["drill"]*.5
        area=math.pi*((r+.022)**2-r*r) if v["role"]=="stitch" else math.pi*r*r
        for l in range(v["lo"],v["hi"]):
            thick=b["foil_z"][l]-b["foil_z"][l+1]
            a,c=table[l,j],table[l+1,j]
            k=area/(thick*RHO)
            m.append(([a,c,c,a],[a,c,a,c],[k,k,-k,-k]))
            links.append((a,c,k))
    i,j,g=[np.concatenate(z) for z in zip(*m)]
    k=coo_matrix((g,(i,j)),shape=(off,off)).tocsc()
    k.eliminate_zeros()
    nodes=[table[p["layer"],len(barrels)+i] for i,p in enumerate(terms)]
    _,cc=connected_components(k,directed=False)
    if len(set(cc[nodes]))!=1:raise ValueError("open "+net)
    valid=cc==cc[nodes[0]]
    valid[nodes[0]]=False
    rhs=np.zeros((off,len(nodes)-1))
    rhs[nodes[1:]]=np.eye(len(nodes)-1)
    voltage=rhs.copy()
    voltage[valid]=splu(k[valid,:][:,valid]).solve(rhs[valid])
    rhs[nodes[0]]=-1
    residual=np.max(abs(k@voltage-rhs))
    r=voltage[nodes[1:]]*1000.
    if residual>1.e-6 or not np.allclose(r,r.T,atol=1.e-6) or min(np.diag(r))<=0:raise ValueError(("reciprocity",net,residual))
    branch=np.array([(voltage[i]-voltage[j])*g for i,j,g in links])
    return dict(nodes=int(valid.sum()),isolated=int((k.diagonal()[~valid]>0).sum()-1),
                terminals=pins,kcl=float(residual),R_milliohm=r.round(6).tolist(),max_via_ratio=np.max(abs(branch),axis=0).round(5).tolist() if len(branch) else [])

def main():
    file=ASSEMBLY/"Yaw.json"
    b=json.loads(file.read_text("utf8"))
    g=recover(b["copper"])
    v=next(i for i,q in enumerate(b["vias"]) if q["role"]=="fanout" and q["net"]=="PACK" and q["x"]==-10.9 and q["y"]==17.)
    one=dict(b,vias=b["vias"][:v]+b["vias"][v+1:])
    err,details=topology(one,g)
    if any(i[0]!="island" or any(a[0][1]!="PACK" for a in i[2]) for i in err):raise ValueError(err)
    details["orphan_lands_after_open_failure"]=err
    missing=dict(b,vias=[u for i,u in enumerate(b["vias"]) if i!=v and u.get("pin")!="JG.4"])
    errs,_=topology(missing,g)
    if not any(i[0]=="open" and i[1]=="PACK" for i in errs):raise ValueError(errs)
    report=dict(lost_one_via=details,lost_bundle=errs[:2],mesh={},notes="2D resistive film FE, contact windows equipotential, no connector or solder losses. Copper 20 C; no temperature rise guarantee.")
    for n,port in PINS.items():
        out=report["mesh"][n]=[]
        for h in ([.85,.46,.28] if n in ("GND","PACK") else [.291,.141,.077]):
            row=sheet(b,g,n,port,h)
            out.append(dict(row,h_mm=h))
            print(n,h,row["nodes"],np.diag(row["R_milliohm"]),row["isolated"],flush=True)
        row["delta_pct"]=round(100*float(np.max(abs(np.diag(out[-2]["R_milliohm"])/np.diag(row["R_milliohm"])-1))),4)
    import hashlib
    report["source_sha256"]=hashlib.sha256(file.read_bytes()).hexdigest()
    (OUT/"Yaw.sheet.json").write_text(json.dumps(report,indent=2),"utf8")

if __name__=="__main__":main()
