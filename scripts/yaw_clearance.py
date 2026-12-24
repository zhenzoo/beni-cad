from head_range import *
import math
from rig_motion import move
from scipy.spatial.transform import Rotation
from itertools import product

def yaw_matrix(a):
    mat=np.eye(4)
    mat[:3,:3]=Rotation.from_euler("z",a,degrees=True).as_matrix()
    return mat

PACKED=(math.tau-2.53,math.radians(65.))
PARK=(-2.53,math.radians(65.))
HOME=(.3,.5)

def shellpose(a,b):
    return motion_frames(a,b)

def bankm(items,angles,side):
    m=motion_frames(*angles,side=side)
    out={}
    for k,(r,v,i) in items.items():
        base=k.removesuffix("_Right").removesuffix("_Left")
        group=ROLES.get(base,r["motion"])
        if group not in m or group in ("base","input"):continue
        if k.endswith("_Right") and side==1 or k.endswith("_Left") and side==-1:continue
        w=cast(m[group],v)
        if w[:,2].max()>50. and abs(w[:,1]).min()<83.:out[k]=w,i
    return out

def scan_fold(positions):
    items,sha,_=select(PLATFORM)
    m,verts,source,rows,hashes=take(["cap02","visor01","swivel02","seat01"])
    outside=[k for k in rows if rows[k].get("is_outer_shell") and source[k] in ("cap02","visor01")]
    if len(outside)<8:raise AssertionError(outside)
    bank={k:v for k,v in m.items() if k in outside}
    fail=flood(bank,verts,outside)
    if fail:raise AssertionError(fail)
    result=[]
    for name,pose in positions.items():
        rhs={**bankm(items,pose,-1),**bankm(items,pose,1)}
        legs={k:(None,v.min(0),v.max(0)) for k,(v,i) in rhs.items()}
        bad=flood(legs,rhs,list(rhs))
        if bad:raise ValueError(bad)
        print(name,len(legs),flush=True)
        hit=[]
        for a in [0.,15.,-15.,30.,-30.,45.,-45.,60.,-60.,90.,-90.,120.,-120.,135.,-135.,150.,-150.,180.]:
            scene=legs.copy()
            for k,(g,l,h) in bank.items():
                moved=g.rotate((0.,0.,a))
                box=np.asarray(moved.bounding_box())
                scene[k]=moved,box[:3],box[3:]
            rec=overlap_test(scene,outside,list(legs),.005,False)
            if rec["unknown"]:raise ValueError(rec["unknown"][:2])
            if rec["hits"]:
                first=max(rec["hits"],key=lambda q:q[2])
                hit.append([a,len(rec["hits"]),first[:3]])
        print(name,len(hit),hit[:3],flush=True)
        result.append(dict(name=name,pose=pose,collisions=hit,checked=len(legs)))
    (SAVE/"fold_motion_02.json").write_text(json.dumps(dict(head=hashes,base=sha,tests=result),indent=1),"utf8")

def floor():
    items,sha=envelopes()
    poses={}
    for name,(h,k) in [("carry",PACKED),("over",PARK)]:
        points=[]
        for q in np.linspace(0.,1.,97):
            m=(h+(.3-h)*q,k+(.5-k)*q)
            y=clear(*m,items)
            points.append(y)
        a=np.array(points)
        ix=np.argmax(a[:,8])
        print(name,np.round(a[[0,ix,-1]],3),flush=True)
        print("pivot load mm",np.round(np.max(a[:,3]-40.-a[:,6]),4),"head XY",np.round(np.max(a[:,8]),4))
        poses[name]=a.tolist()
    (SAVE/"swing.json").write_text(json.dumps(dict(sha=sha,paths=poses)),"utf8")

if __name__=="__main__":
    if "floor" in sys.argv:floor()
    else:scan_fold(dict(home=HOME,stored=PACKED))
