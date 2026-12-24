from __future__ import annotations
import json
import hashlib
import numpy as np
import skia as sk
from scipy.spatial import cKDTree
from itertools import combinations
from stage_mesh import ROOT,WORK,ensure,digest,cv2
from exhibits import Inserts,HERE,DATA
from archive_frame import HISTORY
from archive_battery import HISTORY as CELLS,NOSE,BAY,BLADES,BACK
from torso_registration import solve,bottom
from torso_reference import REAR,BAT_Z,shift,PROFILE_KEYS,REAR_REFERENCE
from datum_board import PDB_X,PDB_CONTOUR,PDB_PIN_YZ,SCALE,MOUNT_PIXELS,PORT_PIXELS,PIN_PIXELS,PCB_PIXELS

CAD=WORK/"frame-fit.npz"
RHS=ROOT/REAR_REFERENCE


def spacing(data,meta,n):
    paths=meta["wire"+str(n)]["ns"]
    trees={}
    for k in paths:
        q=data[f"wire{n}_"+k+"_path"]
        pts=np.vstack([np.linspace(a,b,2+int(np.linalg.norm(a-b)/.045)) for a,b in zip(q,q[1:])])
        trees[k]=cKDTree(pts)
    trace={}
    for k,q in combinations(paths,2):
        a=trees[k]
        b=trees[q]
        r=paths[k]["radius"]+paths[q]["radius"]
        ds,idx=a.query(b.data)
        j=ds.argmin()
        trace[k+"/"+q]={"gap":float(ds[j]-r),"spot":list((a.data[idx[j]]+b.data[j])*.5),"from":k,"to":q}
    worst=min(trace.values(),key=lambda v:v["gap"])
    hits=[k for k,v in trace.items() if v["gap"]<0.]
    check=[k for k in meta["wire"+str(n)]["errors"] if isinstance(k,list)]
    ensure(len(trace)==120 and len(check)==len(hits),"wire pairs")
    for x,y,gap,pt in check:
        ensure(abs(trace[x+"/"+y]["gap"]-gap)<.00051,"bundle distance")
    return {"count":len(trace),"worst":worst,"hits":hits,"pairs":trace}


def calculate(g):
    with np.load(HISTORY) as src,np.load(CAD) as data:
        info=g.info=json.loads(str(src["meta"]))
        r=g.cad=json.loads(str(data["summary"]))
        ensure(r["frame"]==digest(HISTORY) and r["battery"]==digest(CELLS),"replay")
        g.spaces={n:spacing(data,info,n) for n in (2,6)}
        ensure(g.spaces[6]["worst"]["gap"]>=.11,"gap")
        plan=info["pose"]
        ensure(np.allclose(shift(),plan["delta"]),"case origin")
        ensure(plan["trial_at_previous_x_using_new_outline"],"frozen test")
        ensure(not info["pairs"]["clashes"] and not info["surface"]["hardware"]["fail"],"structure")
        ensure(info["service"]["thread_countercase"]["issues"]==["short_thread"],"bolt length")
        ensure(np.allclose([p["mm"] for p in info["surface"]["wall"]],2.1),"sampled wall")
        chart=info["photo"]
        for weight,ref in [(.45,"side"),(0.,"without_length")]:
            m=solve(weight)
            ensure(np.allclose(m["residuals"],chart[ref]["residuals"]),"projection")
            ensure(abs(chart[ref]["length_mm"]-m["length_mm"])<.0001,"length")
        ensure(np.isclose(bottom()["max_axis_error_px"],chart["bottom"]["max_axis_error_px"]),"bottom")
        for name in ("rear","side"):
            raw=src["image_"+name]
            ensure(hashlib.sha256(raw).hexdigest()==info["images"][name],"photo")
            pic=cv2.imdecode(raw,cv2.IMREAD_COLOR)
            if name=="side":
                ensure(pic.shape==(3000,2250,3) and info["photo"]["source_scale"][0]=="user_img_06","side")
                pic=cv2.resize(pic[1206:2376,600:1662],(1360,1498),interpolation=cv2.INTER_CUBIC)
            setattr(g,name+"_photo",sk.Image.fromarray(cv2.cvtColor(pic,cv2.COLOR_BGR2RGBA),colorType=sk.kRGBA_8888_ColorType))
        g.offset=g.origins[g.lookup[BACK]][:3,3].copy()
        pose=g.origins[g.lookup[BACK]]
        ensure(np.allclose(pose[:3,:3],np.eye(3),atol=.00001),"origin")
        refs={"board":"PDB_Carrier_Board","drive":"Hip_Timing_Belt_Left","bay":BAY,"nose":NOSE,"blade":BLADES,
              "plug":"Hip_Crown_Left","early":"Front_Torso_Shell","front":"Front_Torso_Shell",
              "cap":"USB_Port_Cover","slot":"Main_Structural_Frame","plate":"Main_Structural_Frame","part":"PDB_C8"}
        adds=Inserts(g)
        for key in data.files:
            if not key.endswith("_v"):
                continue
            tag=key[:-2]
            if tag.startswith("wire"):
                side,rest=tag.split("_",1)[1].split("-")
                motor,net=rest.split("_")
                source=motor.title()+"_Drop_"+net+"_Cover_"+("Left" if side=="L" else "Right")
            elif tag.startswith("x_"):
                source=NOSE
            else:
                source=refs[tag]
            adds.add("trial_"+tag,source,data[key],data[tag+"_i"],pose=pose)
        adds.apply()
        g.samples={k:data[k]+g.offset for k in data.files if k.endswith("_path")}
        for n,alias in [("nose",NOSE),("blade",BLADES)]:
            part=g.bounds[g.lookup["trial_"+n]]
            err=np.max(abs(part-g.bounds[g.lookup[alias]]))
            ensure(err<.05,(n,err))
        g.trial_rms=chart["side"]["weighted_rmse_px"]


def sources():
    return [CAD,HISTORY,CELLS,*(HERE/(k+".py") for k in ("archive_frame","solve_frame","frame_geometry","archive_leg","solve_leg","archive_battery")),
        *(ROOT/"cad"/(k+".py") for k in ("body_feed","datum_board","torso_reference","torso_barrier","leg_loom","params")),
        *(ROOT/"scripts"/(k+".py") for k in ("torso_registration","bay_pose","frame_service","body_routes"))]


def proof(g):
    r=g.cad
    m=g.info
    return dict(center=g.offset.tolist(),fit=r,side=m["photo"]["side"],image=m["images"],delta=m["pose"]["delta"],
        holdout_mm=m["photo"]["without_length"]["length_mm"],pairs=len(m["pairs"]["intersect_tests"]),
        fasteners=len(m["surface"]["hardware"]["result"]),wire_errors=[len(m[f"wire{i}"]["errors"]) for i in range(2,7)],
        wire_spacing=g.spaces,wall=[q["mm"] for q in m["surface"]["wall"]],shaft=m["pose"]["axial_spans_mm"]["shaft_x"])
