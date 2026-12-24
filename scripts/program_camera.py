from assembly_layout import *
from assembly_playback import groups,revision
from dataclasses import asdict
from scipy.ndimage import gaussian_filter1d
from assembly_spread import ease

def planned(folder):
    target=AS_BUILT/folder
    target.mkdir(exist_ok=True)
    layout=get(STAGE/"layout.json")
    parts={r["id"]:r for r in get(PANEL)["parts"]}
    pose=get(SEATS)["pose"]
    obj=Plan(tuple(layout["spacing"]))
    obj.table=groups(parts,pose)
    bounds=get(BBOX)["bounds"]
    obj.corners.update({k:np.array(list(product(*np.array(bounds[k]).T))) for k in set(parts)-obj.corners.keys()})
    n=133
    start=View(-30.5,11.5,(2.,0.,110.),308.01,960.,540.,58.)
    apart=View(**layout["rows"]["front"]["view"])
    angles=[]
    walls=[]
    centers=[]
    for t in np.linspace(0.,1.,n).tolist():
        pts=obj.apply(t)
        v=start.blend(apart,ease(t,.13,.91))
        frame0=frame(pts,v.az,v.elevation,v.lens,.076,.075)
        angles.append(v)
        walls.append(np.vstack([p+np.array([0.,0.,10. if k.startswith("Wheel_OffRoad_") else 0.]) for k,p in pts.items()]))
        centers.append(np.array(frame0.target)*ease(t,.025,.38)+np.array(start.target)*(1.-ease(t,.025,.38)))
    centers=gaussian_filter1d(np.stack(centers),5,axis=0)
    demands=[]
    for v,xyz,tgt in zip(angles,walls,centers):
        r=np.array(v.basis())
        q=(xyz-tgt)@r.T
        q=np.vstack((q,q+10.*r[:,2]))
        d=q[:,2]*20.25/v.lens
        demands.append(max(np.max(abs(q[:,0])*9./16./.439+d),np.max(abs(q[:,1])/.44+d),start.height_mm))
    heights=gaussian_filter1d(np.maximum.accumulate(demands),3,mode="nearest")
    for n0,d in enumerate(demands):
        excess=max(0.,d-heights[n0])
        heights+=excess*np.exp(-((np.arange(n)-n0)/6.)**2)
    heights=gaussian_filter1d(np.maximum.accumulate(heights),2,mode="nearest")
    camera=[]
    margin=[]
    for j,v in enumerate(angles):
        view=View(v.az,v.elevation,tuple(centers[j].tolist()),float(heights[j]),960.,540.,v.lens)
        camera.append(asdict(view))
        s=project(view,np.vstack((walls[j],walls[j]+[0.,0.,10.])))[0]
        margin.append(float(np.minimum(s,[1920.,1080.]-s).min()))
    if min(margin)<44.:raise ValueError(("framing",min(margin)))
    print(min(margin),camera[0],camera[-1])
    dump(target/"view.json",dict(drive_release=revision(),camera=camera,margin=margin,manifest=sha(PANEL),take=sha(ROOT/"cad/assembly_take.py"),schedule=sha(STAGE/"layout.json")))
if __name__=="__main__":planned(sys.argv[1])
