from pathlib import Path
import json,sys
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad")]
from torso_reference import *
from datum_board import *
import numpy as np
from scipy.optimize import least_squares
from kinematics import L1,L2,turn
def metrics(q,weight=.45):
    x,z,scale,d,tilt,hip,bend=q
    def at(X,Y,Z):
        a=scale/(1.-Y*d)
        return np.array((x-(X*np.cos(tilt)-Z*np.sin(tilt))*a,z-(Z*np.cos(tilt)+X*np.sin(tilt))*a))
    kx,kz=turn((-L1,0.),hip)
    ax,az=turn((0.,-L2),hip+bend)
    sx,sz=turn((12.2,19.4),hip)
    return np.r_[at(kx,85.,kz)-[1114.,567.],at(sx,85.6,sz)-[553.,241.],
                 at(kx+ax,106.,kz+az)-[686.,954.],(100*scale/(1-100*d)-770.)*.4,
                 (75*scale/(1-20*d)-550.)*.49,(166*scale/(1-21*d)-1214.)*weight,
                 at(0.,0.,0.)[0]-609.,tilt*500.]


def solve(weight):
    result=least_squares(lambda q:metrics(q,weight),(606.,408.,7.24,.00053,0.,.30,.51))
    if not result.success:raise ValueError(result.message)
    x,z,s,d,t,a,b=result.x
    dims={}
    for key,i,j,y in PROFILE_KEYS:
        dims[key]=((x-i)*(1.-y*d)/s,(z-j)*(1.-y*d)/s)
    return dict(side_pick_xz=dims,fitted_hip_pixels=[x,z],scale=s,perspective=d,
        pose=[a,b],length_mm=dims["nose"][0]-dims["pack_top"][0],
        height_mm=dims["pack_top"][1]-dims["pack_base"][1],
        residuals=result.fun.tolist(),weighted_rmse_px=float(np.square(result.fun).mean()**.5))


def bottom():
    points={}
    z=[];p=[]
    for key,a,b,c,d in BOTTOM_KEYS:
        z.append((b+d)/2)
        p.append((a+c)/2)
    k,bias=np.polyfit(z,p,1)
    reference=(561-318.)/34.
    for key,a,b,c,d in BOTTOM_KEYS:
        x0=(447.-(b+d)/2.)/reference
        yhalf=(c-a)*.5/reference
        points[key]=[x0,yhalf,(a+c)/2.-(k*(b+d)*.5+bias)]
    return dict(origin_v=447.,scale_from_assumed_spacing_mm=34.,centering_fit=[k,bias],
            points=points,max_axis_error_px=max(abs(q[2]) for q in points.values()))


def run(stage):
    rhs=ROOT/REAR_REFERENCE
    p=solve(.45)
    h=solve(0.)
    left=bottom()
    expected=dict(pack_top=(REAR,BAT_Z+37.5),pack_base=(REAR,BAT_Z-37.5),
                  front_fastener=FLANK_STUDS[0],shoulder=(0,ROOF))
    delta={k:(np.array(v)-p["side_pick_xz"][k]).tolist() for k,v in expected.items()}
    err_before=abs(-81.5-p["side_pick_xz"]["pack_top"][0])
    err_after=abs(REAR-p["side_pick_xz"]["pack_top"][0])
    if not (err_before>err_after and err_before>8. and err_after<1. and
            np.abs(np.array(list(delta.values()))).max()<1.5 and left["max_axis_error_px"]<8.):
        raise ValueError([err_before,err_after,delta,left])
    if max(abs(pt[0]-t) for pt,t in zip(PDB_PIN_YZ,np.arange(4,-5,-1)*CONTACT_PITCH))>.0001:
        raise ValueError("blade datum")
    out=ROOT/"deliveries/video1_frames/engineering"/stage
    out.mkdir(exist_ok=True,parents=True)
    data=dict(status=PROJECTION,source=[SIDE_REFERENCE,BOTTOM_REFERENCE,REAR_REFERENCE,FRONT_REFERENCE,RIB_REFERENCE],
        rear_sha256=sha256(rhs.read_bytes()).hexdigest(),
        side_sha256=sha256((ROOT/SIDE_IMAGE).read_bytes()).hexdigest(),
        source_scale=[Path(SIDE_IMAGE).stem, "I0982A height 75 mm", "off-road 100 mm", "Beni 166 mm standing length on standard tires"],
        side=p,without_length=h,hardware=SERVICE_EVIDENCE,bottom=left,
        design_minus_projected_mm=delta,before_after_abs_mm=[err_before,err_after],
        principal_points=PROFILE_KEYS,bottom_pixels=BOTTOM_KEYS,
        fitted_PDB=dict(width=PDB_W,height=PDB_H,mounts=PDB_MOUNTS,ports=PDB_PORTS,pins=PDB_PIN_YZ))
    (out/"registration.json").write_text(json.dumps(data,indent=2,ensure_ascii=False),"utf-8")
    print("Side",p["length_mm"],h["length_mm"],p["weighted_rmse_px"],delta)
    print("Bottom",left["points"])
    print("Rear",PDB_MIN,PDB_MAX,PDB_MOUNTS,PDB_PORTS)


if __name__=="__main__":run(sys.argv[1])
