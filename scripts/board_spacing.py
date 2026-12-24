from drive_fit import WORK,manifold,mf
from assembly_sources import *
from itertools import chain
import igl

def inspect():
    rows,docs,_=installed()
    inventory=get(AS_BUILT/"board_register.json")
    cards=inventory["boards"]
    requested=set(cards)|set(chain.from_iterable(r["mates"] for r in cards.values()))
    frameset=frames()
    parts={}
    meshes_by_id={}
    for j,r,v,i,_ in meshes(rows,keep=lambda k,j,r:k in requested):
        a=r["id"]
        x=frameset[side(a)].get(r["motion"])
        if x is not None:v=cast(x,v)
        m=manifold(v,i)
        if m.status()!=mf.Error.NoError or m.volume()<=0:raise ArithmeticError((a,m.status()))
        parts[a]=m
        meshes_by_id[a]=np.ascontiguousarray(v,dtype="f8"),np.ascontiguousarray(i,dtype="i8")
    if set(parts)!=requested:raise ValueError("sources")
    result=[]
    for k,r in cards.items():
        for seat in r["mates"]:
            first=parts[k]
            other=parts[seat]
            samples=[]
            for a,b in ((k,seat),(seat,k)):
                v0=meshes_by_id[a][0]
                v,f=meshes_by_id[b]
                d,_,w=igl.point_mesh_squared_distance(v0,v,f)
                i=np.argmin(d)
                samples.append((float(np.sqrt(d[i])),v0[i].tolist(),w[i].tolist(),a))
            upper,p,q,origin=min(samples)
            if upper<1.e-6:gap,method=upper,"vertex-on-face"
            else:gap,method=first.min_gap(other,upper+.00005),"triangle BVH"
            if not np.isfinite(gap) or gap>upper+.00002:raise ValueError((k,seat,gap,upper))
            result.append(dict(board=k,seat=seat,clearance_mm=gap,method=method,vertex_bound_mm=upper,witness=[p,q],origin=origin,nominal=rows[seat][1]["mount"],part=rows[seat][1]["material_key"]))
            print(k,seat,round(gap,6),flush=True)
    k="PCB_CPU_Core"
    mid="Head_Post3_M2"
    v=meshes_by_id[k][0]
    w=meshes_by_id[mid][0]
    axis=int(np.argmin(np.ptp(v,axis=0)))
    shift=np.zeros(3)
    shift[axis]=v[:,axis].max()-w[:,axis].min()+6.
    far=parts[mid].translate(shift).min_gap(parts[k],6.2)
    lower=float((w+shift)[:,axis].min()-v[:,axis].max())
    close=next(q for q in result if q["seat"]==mid)["clearance_mm"]
    if lower<=close+5. or far<lower-1.e-4:raise ValueError(("negative control",far,lower,close,shift))
    print("withdrawn",shift,close,far,lower,flush=True)
    dump(AS_BUILT/"contact_spacing.json",dict(sources={j:r["sha256"] for j,r in docs.items()},register=sha(AS_BUILT/"board_register.json"),seats=result,displaced=far,axis=axis,shift=shift,lower_bound=lower,nominal=close,scope="Closest distances from rigid board substrates to referenced support components on native tessellations, including gaps occupied by masks and solder. No proof of preload, pressure or thread engagement."))
if __name__=="__main__":inspect()
