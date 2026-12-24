from drive_fit import *
from axis_envelope import select
from layout_esc import OUTPUT
import hashlib
from shapely.geometry import Polygon
from collections import defaultdict

def intersects(a,b):
    return np.all(np.minimum(a[2],b[2])-np.maximum(a[1],b[1])>1.e-4)

def check(job,native=False):
    b,files,focus=select(["trunk02","planet01","coil01","tails01"]+(["esc03L","esc02R"] if native else []))
    world={s:motion_frames(STAND_HIP,STAND_KNEE,None,0.,s) for s in (1,-1)}
    coord={}
    arrays={}
    possible={}
    checks={}
    ignore=("Substrate","Posts","Mask","L1","L2","L3","L4","L5","L6","Bond")
    for name,(row,v,tri) in b.items():
        side=-1 if name.endswith("_Right") else 1
        group=row.get("motion","base")
        if "_ESC_" in name and "Saddle" not in name and "Bond" not in name:
            if not native or name.split("_ESC_",1)[1].rsplit("_",1)[0] in ignore:continue
        if group in ["wheel","wheel_cage","knee_motor","knee_motor_cage","driver","driver_cage","belt","roller","thigh","shin","base"] or "Drop" in name or "_ESC_" in name:
            w=world[side].get(group,np.eye(4))
            x=cast(w,v)
            arrays[name]=x,tri
            coord[name]=(None,x.min(0),x.max(0))
            if native and "_ESC_" in name and "Saddle" not in name and "Bond" not in name:checks[name]=coord[name]
    if not native:
        for s,n in [(1,"Left"),(-1,"Right")]:
            src=OUTPUT/("foc_8323_"+n.lower()+".json")
            files[src.name]=hashlib.sha256(src.read_bytes()).hexdigest()
            card=json.loads(src.read_text("utf8"))
            for g,m in [("Hip","base"),("Knee","thigh"),("Wheel","shin")]:
                main=g+"_ESC_Substrate_"+n
                entry=json.loads((WORK/"trunk02"/"assembly.json").read_text("utf8"))["pcbs"]["boards"][main]
                center=np.array(entry["origin_local_mm"])
                if center[1]*s!=dict(Hip=3.56,Knee=-39.35,Wheel=-8.02)[g]:raise ValueError((g,n,center))
                for p in card["parts"]:
                    if p["ref"]=="R7" and g!="Wheel":continue
                    k=g+"_ESC_"+p["ref"]+"_"+n
                    w=world[s].get(m,np.eye(4))
                    size=np.array([p["du"],p["height"],p["dv"]])
                    loc=center+np.array([p["u"],-s*(.83+p["height"]*.5),p["v"]])
                    shape=mf.Manifold.cube(size,True).translate(loc).transform(w[:3,:])
                    q=np.array(shape.bounding_box())
                    coord[k]=shape,q[:3],q[3:]
                    checks[k]=coord[k]
    others=[n for n in coord if n not in checks]
    for k in others+(list(checks) if native else []):
        if not any(k!=j and intersects(coord[k],v) for j,v in (checks.items() if not k in checks else ((n,coord[n]) for n in others))):continue
        o=manifold(*arrays[k])
        if o.status()!=mf.Error.NoError:raise ValueError(("invalid",k))
        coord[k]=o,*coord[k][1:]
    out=overlap_test(coord,sorted(checks),others,.00005)
    out.update(parts=len(checks),drawings=files,nominal=not native,scope="Package maximum envelopes and installed wire/structural geometry. New copper lies within the same board envelope. Board-internal contacts use planar checks.")
    print(len(checks),out["pairs"],out["boolean_pairs"],len(out["unknown"]),len(out["hits"]),flush=True)
    (WORK/"drive_check01"/(job+".json")).write_text(json.dumps(out,indent=1),"utf8")
    if out["hits"] or out["unknown"]:raise RuntimeError(job)

if __name__=="__main__":check(sys.argv[1],"--native" in sys.argv)
