import math
import sys
import hashlib
import json
import argparse
import time
import numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import kinematics as K
from rig_motion import motion_frames,xyz
from drive_camera import frame_at,POSE_SAMPLES

WORK=ROOT/"deliveries/video1_frames/engineering"

JOINTS={
    "input":("Knee_Crank_Pin","Knee_Drive_Crank","Knee_Link_Input_Bush","Knee_Drive_Link_A"),
    "output":("Knee_Control_Pin","Knee_Rocker_A","Knee_Link_Output_Bush","Knee_Drive_Link_B"),
    "anchor":("Knee_Spring_Pin","Thigh_Carrier","Knee_Big_End_Bush","Knee_Spring_Suspension"),
    "distal":("Knee_Rocker_Pin","Knee_Rocker_B","Knee_Small_End_Bush","Knee_Slider"),
    "knee":("Knee_Hinge_Shaft","Knee_Bearing_Races","Knee_Inner_Race"),
    "common_axis":("Knee_Hollow_Spindle","Hip_Main_Bearing")
}


def joint_errors(pins,matrices):
    points={n:xyz(matrices[e["motion"]],(e["x"],0.,e["z"]))[[0,2]] for n,e in pins.items()}
    return {n:max(math.dist(points[names[0]],points[b]) for b in names[1:]) for n,names in JOINTS.items()}


def usable_retainers(clips,grooves):
    return len(clips)==len(grooves)==4 and all(c[0]>=g[0]-1e-6 and c[1]<=g[1]+1e-6 and c[1]-c[0]>.55 for c,g in zip(clips,grooves))


def old_jump():
    file=WORK.parent/"presentation"/"motion.npz"
    data=np.load(file)["jump"]
    old_lug=(-4.5,-14.30)
    old_tip=K.turn(old_lug,.50)
    result=[]
    for i in range(54*12,59*12):
        t=i/12
        progress=t-54.5 if t<54.5 else t-57.5 if t>=57.5 else 0.
        u=max(0.,min(1.,(abs(progress)-.72)/(1.3-.72)))
        rate=.31+.69*u*u*(3.-2.*u)
        real=min(1.,max(-1.,progress*rate))
        row=data[round(1000*(real+1.))]
        b=float(row[1])
        result.append((t,b,math.dist(old_tip,K.turn(old_lug,b))))
    return {"source_sha256":hashlib.sha256(file.read_bytes()).hexdigest(),
        "samples":[(0.,.5,0.),next(p for p in result if p[0]==55.),max(result,key=lambda p:p[2])]}


def check_side(data,side,reference):
    sign=1 if side=="Left" else -1
    bore=data["bores"]
    ax=data["axial"]
    if not usable_retainers(data["clips"],data["grooves"]):
        raise ValueError(("Clip not seated",data["clips"],data["grooves"]))
    if max(abs(ax["stroke"]-K.THROW),abs(ax["return"]-K.SAG),abs(ax["coil_length"]-K.REST.spring_length))>1.e-5:
        raise ValueError(("Axial discrepancy",ax))
    fit={}
    for key,eye in (("Knee_Crank_Pin","Knee_Link_Input_Bush"),("Knee_Control_Pin","Knee_Link_Output_Bush"),("Knee_Spring_Pin","Knee_Big_End_Bush"),("Knee_Rocker_Pin","Knee_Small_End_Bush"),("Knee_Hinge_Shaft","Knee_Inner_Race")):
        pin,slot=bore[key],bore[eye]
        v=min(pin["y"][1],slot["y"][1])-max(pin["y"][0],slot["y"][0])
        gap=slot["radius"]-pin["radius"]
        if v<4.4 or not 0.<gap<.04:
            raise ValueError((key,eye,v,gap))
        fit[key]={"axial_engagement_mm":v,"radial_clearance_mm":gap}
    maxima={k:0. for k in JOINTS}
    rangecheck=[]
    for k in np.linspace(*K.KNEE_LIMITS,2001):
        state=K.closure(k)
        frames=motion_frames(.3,k,side=sign)
        error=joint_errors(bore,frames)
        for key in maxima:
            maxima[key]=max(maxima[key],error[key])
        rangecheck.append((state.crank_mm,state.rocker_mm,state.theta,state.force,
            state.compression,state.spring_torque,state.spring_length-K.SPRING_WIRE*(K.SPRING_TOTAL+1),
            ax["return"]-K.SAG+state.compression,ax["compression"]-state.compression))
    r=np.array(rangecheck)
    if max(maxima.values())>1.e-5 or r[:,[0,6,7,8]].min()<=0. or not r[:,1].min()<0.<r[:,1].max():
        raise RuntimeError(("Linkage",maxima,r.min(axis=0)))
    comparisons=[]
    for old,t in zip(reference["samples"],POSE_SAMPLES):
        f=frame_at(t)
        if abs(f.state.knee-old[1])>1.e-5:
            raise ValueError(("Not replaying same knee",old,t,f.state.knee))
        frames=motion_frames(f.hip,f.state.knee,f.state.compression,side=sign)
        e=joint_errors(bore,frames)
        comparisons.append({"source_s":old[0],"knee_rad":old[1],"old_error_mm":old[2],"replay_s":t,"resolved_error_mm":e})
    broken=[a.copy() for a in data["clips"]]
    broken[2][0]+=.15
    broken[2][1]+=.15
    loose=usable_retainers(broken,data["grooves"])
    f=motion_frames(.30,reference["samples"][-1][1],side=sign)
    f["slider"]=f["thigh"].copy()
    gap=joint_errors(bore,f)["distal"]
    f["coupler"]=f["thigh"].copy()
    upper=joint_errors(bore,f)["input"]
    f["rod"]=f["crank"].copy()
    moving=joint_errors(bore,f)["anchor"]
    if loose or min(gap,upper,moving)<9.:
        raise ValueError(("Counterexample ineffective",loose,gap,upper,moving))
    return {"count":len(rangecheck),"peaks_mm":maxima,"bores":fit,
        "ranges":{key:[float(r[:,i].min()),float(r[:,i].max())] for i,key in enumerate([
        "crank_moment_arm_mm","rocker_moment_arm_mm","crank_angle_rad","force_N","travel_mm","spring_Nm","solid_margin_mm","extension_margin_mm","compression_margin_mm"])},
        "comparison":comparisons,"negative":{"retainer_displaced_accepted":loose,"idle_link_mm":upper,"old_moving_anchor_mm":moving,"shaft_fixed_to_thigh_error_mm":gap}}


def run(job):
    path=WORK/job
    report=json.loads((path/"pins.json").read_text(encoding="utf8"))
    if report["sha256"]!=hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest():
        raise ValueError("Stale CAD")
    reference=old_jump()
    print(reference,flush=True)
    results={"sha256":report["sha256"],"source":reference,"sides":{}}
    for side,geometry in report["sides"].items():
        summary=check_side(geometry,side,reference)
        results["sides"][side]=summary
        print(side,summary["peaks_mm"],summary["ranges"],flush=True)
    (path/"linkage.json").write_text(json.dumps(results,indent=1),encoding="utf8")


if __name__=="__main__":
    run(sys.argv[1])
