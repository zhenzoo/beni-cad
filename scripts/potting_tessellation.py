from assembled_fit import *
import igl
def potting():
    key="PDB_HV_Bond"
    collection=installed()[0]
    region=AS_BUILT/"potting01"
    original=catalog()[0]
    parts=collection[key][1]
    trim=parts["detail"]["subtractions_mm3"]
    shape={}
    for j,r,v,i,b in meshes(original,"both",keep=lambda a,j,r:a in trim or a==key):
        shape[r["id"]]=manifold(v,i)
    gel=shape[key]
    previous={o:abs((shape[key]^shape[o]).volume()) for o in trim}
    if any(abs(previous[t]-trim[t])>.001 for t in trim):raise ArithmeticError("cavity")
    for t in trim:gel=gel-shape[t]
    out=gel.to_mesh64()
    v=np.ascontiguousarray(out.vert_properties[:,:3],dtype="f8")
    i=np.ascontiguousarray(out.tri_verts,dtype="i4")
    copy=manifold(v,i)
    fraction=abs(copy.volume()/parts["volume_mm3"]-1.)
    hits=get(AS_BUILT/"fit02"/"summary.json")
    probes=set()
    for a,b,*r in hits["unknown"]:
        if key not in (a,b):raise ValueError((a,b))
        probes.add(b if a==key else a)
    if not set(trim).issubset(probes):raise AssertionError("sleeves")
    mat=frames()
    values={}
    for j,r,points,tri,b in meshes(collection,"both",keep=lambda a,j,r:a in probes):
        k=r["id"]
        scale=mat[side(k)].get(r["motion"])
        if scale is not None:points=cast(scale,points)
        inter=copy^manifold(points,tri)
        if inter.status()!=mf.Error.NoError:raise ValueError(k)
        values[k]=abs(inter.volume())
    if set(values)!=probes:raise ValueError("missing")
    print(len(probes),max(values.values()),fraction,len(copy.decompose()),flush=True)
    if fraction>.001 or len(copy.decompose())!=parts["solid_count"]:raise AssertionError("deposit")
    file=region/"bead.npz"
    np.savez(file,v=v,i=i)
    dump(region/"display.json",dict(assembly=hits["model"],file=sha(file),mesh_volume_mm3=copy.volume(),source_volume_mm3=parts["volume_mm3"],errors=values,original=previous,mesh_interference={k:y for k,y in values.items() if y>hits["detectable_mm3"]}))
if __name__=="__main__":potting()
