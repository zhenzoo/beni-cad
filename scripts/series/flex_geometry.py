from __future__ import annotations
from functools import lru_cache
import math
import json
import skia as sk
from stage_mesh import cv2, ASSETS, ROOT, ensure, read, np, map_points
from exhibits import DATA,HERE,Inserts,unit
from wheel_motion import TIRES,seam,SWING
from kinematics import L1
from rig_motion import move,motion_frames,xyz
import roll_path as R
from roll_motion import arclength
import cable_travel as C

SOURCE=DATA/"series/wheel-flex.npz"
FULL=("Inner","Outer","VM","B","A","GND")
PLATE="Wheel_Quick_Plate_Right"
N=1001


def sources():
    return [SOURCE,SOURCE.with_name("grip-study.npz"),HERE/"archive_grip.py",*(ASSETS/f"checks/release_{s}.json" for s in ("Left","Right")),
            *(HERE/f"{m}.py" for m in ("rig","archive_flex","flex_geometry")),
            *(ROOT/"cad"/f"{m}.py" for m in ("wheel_motion","rig_motion","kinematics","roll_path","roll_motion")),
            *(ROOT/"scripts"/f"{m}.py" for m in ("cable_travel","drive_fit","wheel_release"))]


def endpoints(k,world):
    tr=np.linalg.inv(world["thigh"])@world["shin"]
    coil=R.section_at(np.array([0.,1.]),k)[0]
    pins={}
    errors=[]
    for y in [R.LOW,R.HIGH,*R.CENTERS.values()]:
        start=np.array([R.RO-L1,-y,0.])
        finish=xyz(tr,(R.RI*math.cos(R.BASE),24.-y,R.RI*math.sin(R.BASE)))
        points=np.array([[v[0]-L1,-y,v[1]] for v in coil])
        errors.extend(np.linalg.norm(points-[start,finish],axis=1))
        pins[y]=map_points(world["thigh"],points)
    return float(max(errors)),pins[R.CENTERS["GND"]]


def calculate(g):
    data=g.flex_data
    tests=data["release"]
    total=0
    stops=[]
    for side,entry in tests.items():
        ensure(entry==read(ASSETS/f"checks/release_{side}.json"),"changed release")
        for t in TIRES:
            case=entry["cases"][t]
            gate=entry["tests"][t]
            ensure(not case["overlap"] and case["samples"]==87,(side,t))
            total+=case["samples"]
            ensure(entry["release_deg_each"]==SWING,"angle")
            amounts=gate["locked_axial_1p06_mm"]
            rim=gate["rotated_9deg"]
            ensure(len(amounts)==2 and len(rim)==1 and all(v>1e-4 for v in [*amounts.values(),*rim.values()]),"negative contact")
            stops.append((sum(amounts.values()),sum(rim.values())))
    ensure(np.ptp(stops,axis=0).max()<1e-5,"wheel asymmetry")
    old=data["early"]
    raw=[]
    for s in old["poses"]:
        deg=s["knee_deg"]
        k=.5 if deg==28.648 else math.radians(deg)
        gaps=[]
        for net in C.SIGNALS:
            q,r=C.feed_guides(data["bundle"],k,net)
            contour,length=C.guides(q)
            gaps.append(length-data["bundle"]["Knee_Pass_"+net]["detail"]["length_mm"])
        ensure(np.max(abs(np.subtract(gaps,s["extra_mm"])))<=.000501,"route regression")
        if k!=.5:
            raw.append([deg,*gaps])
    raw=np.array(raw)
    ensure(len(raw)==23 and raw[:,4].max()>17.9 and raw[:,4].min()<-11.3,"slack")
    sample=[]
    angles=np.sort(np.r_[np.radians(np.arange(-45,66)),g.manifest["joint_defaults"]["l2_stand_rad"]])
    for k in angles:
        world=motion_frames(g.manifest["joint_defaults"]["l1_stand_rad"],k,side=-1)
        err,_=endpoints(k,world)
        world["shin"]=move(x=.5)@world["shin"]
        fail,_=endpoints(k,world)
        r=R.solve(float(k),1701)
        sample.append([math.degrees(k),r["radius"]-.5*R.THICKNESS,r["length"],r["self_gap_lower_bound"],err,fail,r["fit"]])
    scan=np.array(sample)
    ensure(scan[:,4].max()<1.e-6 and abs(scan[:,5]-.5).max()<1.e-6,"termination calibration")
    ensure(scan[:,3].min()>0. and abs(scan[:,2]-R.LENGTH).max()<.0001,"stretch or clash")
    length_test=[]
    for k in angles[[0,-1]]:
        r,b,_=R.value(R.NX,R.BASE+k,R.fit(.5))
        length_test.append(float((R.BASE+k)*.5*(R.WEIGHTS@np.hypot(r,b))))
    ensure(min(abs(np.array(length_test)-R.LENGTH))>5,"fixed shape negative")
    return raw,scan,dict(release_sweep=total,verified_controls=stops,feed_samples=len(raw),
        vm_min_max_mm=[raw[:,4].min(),raw[:,4].max()],reference_deg=math.degrees(.5),scan_samples=len(angles),
        arc_mm=R.LENGTH,worst_length_error_mm=abs(scan[:,2]-R.LENGTH).max(),gap_sample_floor_mm=scan[:,3].min(),
        radius_mm=scan[:,1].min(),pin_mm=scan[:,4].max(),injected_pin_mm=scan[:,5].min(),fixed_fit_mm=length_test,
        strip_reference=data["sections"],release=tests,ep10=data["images"],ep10_hash=data["video"])


def faces(n,w,closed=True):
    ring=w if closed else w-1
    i,j=np.indices((n-1,ring))
    a=(i*w+j).ravel()
    b=(i*w+(j+1)%w).ravel()
    return np.vstack((np.stack([a,b,b+w],1),np.stack([a,b+w,a+w],1)))


def historical(bundle,k,net):
    path,r=C.feed_guides(bundle,k,net)
    coords,length=C.guides(path)
    gap=np.linalg.norm(np.diff(coords,axis=0),axis=1)
    x=np.r_[0.,np.cumsum(gap)]
    t=np.linspace(0.,x[-1],451)
    line=np.stack([np.interp(t,x,axis) for axis in coords.T],1)*[1.,-1.,1.]
    z=unit(np.gradient(line,axis=0))
    ref=unit(np.cross(z,[.81,.21,.58]))
    alt=unit(np.cross(z,ref))
    theta=np.arange(14)*(math.tau/14)
    norm=ref[:,None,:]*np.cos(theta)[None,:,None]+alt[:,None,:]*np.sin(theta)[None,:,None]
    v=line[:,None,:]+r*norm
    return v.reshape(-1,3),norm.reshape(-1,3),length


@lru_cache(maxsize=6)
def surface(k):
    t,l=arclength(k)
    u=np.interp(np.linspace(0.,R.LENGTH,N),l,t)
    pt,n,curvature,speed=R.section_at(u,k)
    pt=np.stack([pt[:,0]-L1,np.zeros(len(u)),pt[:,1]],1)
    n=np.stack([n[:,0],np.zeros(len(u)),n[:,1]],1)
    return pt,n,curvature


def strip(detail,k):
    top,bottom=detail["layer"]
    y0,y1=detail["bands"][0]
    pt,n,c=surface(k)
    offset=np.zeros_like(n)
    offset[:,1]=-1.
    points=[]
    directions=[]
    for y,h,normal in [(y0,top,-n),(y1,top,-n),(y1,top,offset),(y1,bottom,offset),
                        (y1,bottom,n),(y0,bottom,n),(y0,bottom,-offset),(y0,top,-offset)]:
        points.append(pt+y*offset+h*n)
        directions.append(normal)
    return np.stack(points,1).reshape(-1,3),np.stack(directions,1).reshape(-1,3)


def bind(g):
    add=Inserts(g)
    with np.load(SOURCE) as archive:
        data=g.flex_data=json.loads(archive["report"].item())
        g.pics={}
        for cut in data["images"]:
            name=cut["shot"]
            src=archive[name]
            ensure(src.std()>12,"missing photograph")
            pic=sk.Image.fromarray(cv2.cvtColor(src,cv2.COLOR_BGR2RGBA),colorType=sk.kRGBA_8888_ColorType)
            ensure(np.asarray(pic)[:,:,:3].std()>12,"photo decode")
            g.pics[name]=pic
        for name in ("hookA","hookB","rim"):
            add.add("intersect_"+name,PLATE,archive[name+"_v"],archive[name+"_f"],color=(1.,.06,.01))
    with np.load(SOURCE.with_name("grip-study.npz")) as op:
        g.index_test=json.loads(op["history"].item())
        ensure(abs(g.index_test[0]["volume"]-3.724232)<.000001 and g.index_test[1]["volume"]<.0001,"archived grip regression")
        for tag in ("wheel02A","wheel02B","wheel03A","wheel03B","contact"):
            points=op[tag+"p"]*[1.,-1.,1.]
            faces0=op[tag+"f"].reshape(-1,3)[:,[0,2,1]]
            add.add("trial_"+tag,"Wheel_Standard_Grip_A_Right",points,faces0)
    k=g.manifest["joint_defaults"]["l2_stand_rad"]
    tri=faces(N,8)
    tri=tri[tri[:,0]%2==0]
    for tag in FULL:
        source="Knee_Spool_"+tag+"_Right"
        item=g.rows[g.lookup[source]]
        prior=data["sections"][source]
        detail=prior["detail"]
        ensure(detail==item["detail"] and detail["knee_rad"]==k and prior["vertices"]>1000,"different layers")
        ensure(abs(prior["ends"][1]-R.LENGTH)<.001 and prior["ends"][0]<1.e-5,"spool end")
        v,n=strip(detail,k)
        add.add("wind_"+tag,source,v,tri,normals=n)
        ensure(np.max(abs(np.array(add.extra[-1][-2])-g.local[g.lookup[source]]))<.05,"local bounds")
    for name in C.SIGNALS:
        v,n,length=historical(data["bundle"],.5,name)
        add.add("old_"+name,"Knee_Spool_VM_Right",v,faces(451,14),normals=n)
    add.apply()


def stream(s,k,legacy=False):
    g=s.g
    mask=g.old_loom if legacy else g.etched
    for i in np.flatnonzero(mask&(s.opacity>.001)):
        tag=g.names[i].split("_",1)[1]
        if legacy:
            v,n,length=historical(g.flex_data["bundle"],k,tag)
        else:
            v,n=strip(g.rows[i]["detail"],k)
        pose=g.origins[i]
        a,b=g.vertex_span[i]
        data=g.v[a:b].copy()
        data[:,:3]=map_points(pose,v)
        data[:,3:6]=n@pose[:3,:3].T
        s.streams[i]=data
