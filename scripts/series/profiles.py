from __future__ import annotations
import ast
import json
from archive_leg import SHELL,EXTRA,CARRIER
from exhibits import DATA,ROOT,WORK,HERE,Inserts,payload,digest,read,ensure,np
from stage_mesh import cv2,map_points
from kinematics import L1,L2

INDEX=DATA/"series/leg-history.npz"
RESULT=WORK/"leg-contacts.npz"
OBS=DATA/"profile.json"
PHOTOS={"bench":DATA/"td_055.jpg","profile":ROOT/"docs/assets/beni-evidence/profile.jpg"}
CAD=ROOT/"cad/leg_shell.py"
REPLAY=("Outer_Shell","Return_Shell","Service_Hatch","Service_Screw","Service_Insert",
        "Hip_Shoulder","Hip_Cup","Hip_Inlay","Hip_Dust_Seal")
NAMES=["Thigh_"+k+"_Left" for k in REPLAY]
SOURCE=[INDEX,RESULT,OBS,*PHOTOS.values(),CAD,ROOT/"scripts/engineering_cad.py",
        ROOT/"blender/engineering_preview.py",*[HERE/(k+".py") for k in ("archive_leg","solve_leg","profiles","exhibits")]]


def get_data():
    return payload("cad","thigh.npz"),payload("preview","assembled.png"),payload("preview","removed.png")


def outline(a,group):
    offset=np.array([112.,49.])
    scale=28.
    mask=np.zeros((134*28,173*28),np.uint8)
    for part in group:
        v=a[part+"_v"]
        f=a[part+"_i"].reshape(-1,3)
        p=np.rint((v[:,[0,2]]+offset)*scale).astype(np.int32)
        for tri in p[f]:
            cv2.fillConvexPoly(mask,tri,1)
    contours=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    ensure(len(contours)==1,group)
    return np.float32(contours[0][:,0,:]/scale-offset)


def distances(contour,pts):
    return np.array([cv2.pointPolygonTest(contour,tuple(pt),True) for pt in pts])


def measure(g):
    addon=Inserts(g)
    observations=read(OBS)
    with np.load(INDEX) as records,np.load(RESULT) as checks,np.load(get_data()[0]) as built:
        history=json.loads(str(records["index"]))
        summary=json.loads(str(checks["summary"]))
        ensure(summary["source"]==digest(INDEX),"archive changed")
        pose=g.origins[g.lookup[SHELL]]
        contours=[]
        for j in range(6):
            name=str(j)
            row=history[name]
            targets=observations["sources"]["new" if j else "prior"]["parts"]
            keys=[f"{j}_{key}" for key in targets]
            contours.append(outline(records,keys))
            for k in row["ids"]:
                tag=f"{j}_{k}"
                template=k if k in g.lookup else SHELL
                addon.add(tag,template,records[tag+"_v"],records[tag+"_i"],pose)
                if tag+"_v" in checks:
                    addon.add("fault_"+tag,SHELL,checks[tag+"_v"],checks[tag+"_i"],pose,(.95,.023,.012))
        for j,kind in enumerate([*["p"+str(i) for i in range(9)],"loft","wall135","wall155"]):
            addon.add("cad_"+kind,NAMES[j] if j<9 else SHELL,built[kind+"_v"],built[kind+"_i"],pose)
        g.rings=[map_points(pose,checks["ring"+str(j)]) for j in (0,1)]
        addon.add("fault_hatch",SHELL,checks["hatch_v"],checks["hatch_i"],pose,(1.,.04,.02))
        sites=checks["4_"+CARRIER+"_sites"]
        summary["sites"]=sites
        ensure(abs(sites[:,3].sum()-summary["volumes_mm3"]["4"][0])<1e-6,"two solid overlaps")
        ensure(len(history["4"]["confirmed"])==2 and not history["5"]["confirmed"],"correction")
        ensure(np.isclose(summary["volumes_mm3"]["4"][0],history["4"]["confirmed"][0]["volume_mm3"]),"replayed")
        ensure(all(v>1 for v in summary["volumes_mm3"]["1"]),"first three defects")
        ensure(all(max(summary["volumes_mm3"][str(i)])<1e-7 for i in (2,3,5)),"revisions")
    addon.apply()
    res={}
    for view,file in PHOTOS.items():
        o=observations[view]
        ensure(digest(file)==o["sha256"],view)
        n=len(o["section_xz_mm"])
        xz=np.asarray(o["section_xz_mm"])
        anchor=np.asarray(o["hip"])
        target=np.asarray(o["knee"])
        corners=np.asarray(o["corners_px"])
        pitch=np.linalg.norm(target-anchor)
        k=pitch/L1
        ensure(np.max(abs(xz@o["mm_to_px"]+anchor-corners[:n]))<.004,"registration")
        ensure(abs(k-o["pixels_per_mm"])<1e-6,view)
        holdout=np.linalg.norm(corners[-1]-target)/k
        ensure(abs(holdout-o["knee_wheel_projection_mm"])<1e-6 and abs(holdout-L2)<1.,"wheel scale")
        errs=np.array([distances(line,xz) for line in contours])
        avg=np.abs(errs).mean(axis=1)
        res[view]=dict(scale=k,pitch_px=pitch,mean_mm=avg,holdout_mm=holdout,points=n,signed_mm=errs)
    shell=ast.parse(CAD.read_text("utf-8"))
    params={stmt.targets[0].id:ast.literal_eval(stmt.value) for stmt in shell.body if isinstance(stmt,ast.Assign)
            and getattr(stmt.targets[0],"id","") in ("HOOD","DRAFT","WALL","START","FRONT")}
    ensure(len(params["HOOD"])==9 and params["DRAFT"]==3 and params["WALL"]==1.55,"section definitions")
    summary.update(projection=res,original_mm=history["5"]["prior_mm"],revised_mm=history["5"]["dims_mm"],
                   pairs=[history[str(i)]["exact_count"] for i in (3,4,5)],draft_deg=params["DRAFT"],
                   prior=history["0"]["cad"],final=history["5"]["cad"])
    g.testcase=(observations,contours,history,summary,params,pose)


if __name__=="__main__":
    from stage_mesh import Meshes
    g=Meshes()
    measure(g)
    _,_,_,summary,params,pose=g.testcase
    print(g.n,len(g.index)//3,summary["pairs"],pose)
    for key,reg in summary["projection"].items():
        print(key,reg["mean_mm"].round(6),reg["signed_mm"][:,12 if key=="bench" else -1].round(4))
