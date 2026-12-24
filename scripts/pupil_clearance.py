from optic_relief import *
from assembly_sources import AS_BUILT
from zipfile import ZipFile

def case():
    original=WORK/"cap03"
    final=WORK/"iris01"
    report=get(AS_BUILT/"rays.json")
    cut=get(final/"cut.json")
    records=[]
    shapes=[]
    for directory in [original,final]:
        j=directory.name
        digest=sha(directory/"assembly.FCStd")
        if digest!=report["hashes"][j]:raise ValueError(j)
        with ZipFile(directory/"assembly.FCStd") as z:
            shape=Part.Shape()
            shape.importBrepFromString(z.read(KEY+".Shape.brp").decode("ascii"))
        if not shape.isValid() or len(shape.Solids)!=1:raise ValueError((j,"invalid"))
        records.append(dict(job=j,document=digest,volume_mm3=shape.Volume,faces=len(shape.Faces)))
        shapes.append(shape)
    old,new=shapes
    before=get(WORK/"assembly01"/"rays.json")
    for j in ("lens05","visor03","nest03","ears05","roof04"):
        if report["hashes"][j]!=before["hashes"][j]:raise ValueError("prescription revision")
    with np.load(AS_BUILT/"rays.npz") as p:
        xy=p["path"][:,-2:]
        data=p["admit"]
        if not np.all(data):raise ValueError("diagonal")
    through=xy[:,1]-xy[:,0]
    slopes=through/through[:,0,None]
    radius=cut["radius_mm"]
    taper=cut["slope"]
    x0=cut["front_land_mm"]
    _,tool=relieved(old,radius)
    depth=[float(inside.distToShape(tool)[0]) for inside in cups(1.42)]
    d={}
    x1=new.optimalBoundingBox(False,False).XMax
    for x in (x0,x1):
        p=xy[:,0]+slopes*(x-xy[:,0,0])[:,None]
        r=np.linalg.norm(p[:,1:],axis=1)
        gap=radius+(x-x0)*taper-r
        d[str(x)]=dict(r_max_mm=max(r),radial_mm=min(gap),normal_mm=min(gap)/math.sqrt(1+taper**2))
    effect=[]
    for retreat in (0.,.015,.025,.04,.08,.12):
        worst=[]
        for x in (x0,x1):
            p=xy[:,0]+slopes*(x-xy[:,0,0]+retreat)[:,None]
            r=np.linalg.norm(p[:,1:],axis=1)
            worst.append(radius+(x-x0)*taper-r)
        a=np.minimum(*worst)
        effect.append([retreat,float(a.min()),int((a<0).sum())])
    if min(depth)<=0 or effect[0][2] or not effect[-1][2]:raise ValueError((depth,effect))
    if any(left["azimuth_deg"]!=right["azimuth_deg"] for left,right in zip(before["coverage"],report["coverage"])):raise ValueError("different view")
    measure=dict(files=records,mass_loss_mm3=old.Volume-new.Volume,inner_mm=depth,radii=d,axis_sensitivity=effect,blocked_previous=before["mechanical_blockers"],blocked=report["mechanical_blockers"],rays=sha(AS_BUILT/"rays.npz"),scope="All azimuth rotations of sampled exit rays over the conical cut. Both ends bound the convex radial norm. Negative values lose this clearance guarantee, not necessarily transmission. Mold wall to inner lamp cavity excludes aperture edges.")
    dump(AS_BUILT/"pupil_clearance.json",measure)
    print(depth,d,effect,flush=True)
if __name__=="__main__":case()
