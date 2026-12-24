import json,math,sys
import z3
import numpy as np
from pathlib import Path
from hashlib import sha256
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
sys.path.insert(0,str(ROOT/"cad"))
from body_io import SENSE01


def read(job):
    f=WORK/job
    j=json.loads((f/"assembly.json").read_text("utf8"))
    if sha256((f/"assembly.FCStd").read_bytes()).hexdigest()!=j["sha256"]:raise ValueError("stale "+job)
    return j,np.load(f/"assembly.npz")


def reach(a,tag):
    j,d=a
    q=next(z for z in j["parts"] if z["id"]==tag)
    return q,d[q["prefix"]+"v"]


def fit(s,side):
    data={}
    for name in ("Sensor","BGA","Pads","Die","Cover_Glass","Window","Frit","Face","Barrel","Gland","Stop","L1","L2","L3","L4","L5"):
        p,v=reach(s,"Stereo_"+name+"_"+side)
        low,high=v.min(0).astype(float),v.max(0).astype(float)
        data[name]=dict(center=((low+high)*.5).tolist(),span=(high-low).tolist(),bounds=[low.tolist(),high.tolist()],solids=p["solid_count"])
    active=np.array(data["Die"]["center"])
    center=np.array(data["Sensor"]["center"])
    err=np.max(np.abs((active-center)[1:]-np.array([.03898,-.172655])))
    offset=math.dist(data["Sensor"]["center"][1:],data["BGA"]["center"][1:])
    if offset>.002:raise ValueError(("die to BGA mismatch",offset))
    if err>.0001 or data["BGA"]["solids"]!=32 or data["Pads"]["solids"]!=32:raise ValueError((err,data["BGA"]))
    for k in ("Window","Frit","L1","L2","L3","L4","L5","Stop","Barrel"):
        _,v=reach(s,"Stereo_"+k+"_"+side)
        rim=v[:,1:].astype(float)
        rough=np.array(data[k]["center"])[1:]
        distance=np.linalg.norm(rim-rough,axis=1)
        pts=rim[distance>distance.max()-.024]
        if len(pts)<12:raise ValueError(("perimeter samples",k))
        x,y,c=np.linalg.lstsq(np.column_stack((2*pts,np.ones(len(pts)))),np.sum(pts**2,axis=1),rcond=None)[0]
        ax=np.array([x,y])
        data[k]["ring_fit_yz"]=ax.tolist()
        data[k]["residual_mm"]=float(np.std(np.linalg.norm(pts-ax,axis=1)))
        if np.max(abs(ax-active[1:]))>.003:raise ValueError((k,ax,active))
    for k in ("Stop","Face","Frit","Barrel"):
        p,v=reach(s,"Stereo_"+k+"_"+side)
        data[k]["clear_mm"]=float(np.linalg.norm(v[:,1:]-active[1:],axis=1).min())
    return data


def visibility(lens,pupil_x):
    active=lens["Die"]["span"]
    f=1.54
    theta=.5*math.hypot(active[1],active[2])/f
    pupil=lens["Stop"]["clear_mm"]
    aperture=lens["Face"]["clear_mm"]
    back=lens["Window"]["bounds"][0][0]
    front=lens["Window"]["bounds"][1][0]
    window=lens["Frit"]["clear_mm"]
    rim=72.65
    radius=pupil+(back-pupil_x)*math.tan(theta)
    refracted=math.asin(math.sin(theta)/1.518)
    seen=radius+(front-back)*math.tan(refracted)+(rim-front)*math.tan(theta)
    margin=min(window-radius,aperture-pupil-(lens["Face"]["bounds"][1][0]-pupil_x)*math.tan(theta),6.588-seen)
    return dict(equidistant_mm=f,pupil_x_mm=pupil_x,semiangle_deg=theta*180./math.pi,footprint_mm=seen,border_mm=margin,vignette=margin<0)


def stereo_data(s,leads,torso,side):
    board=s[0]["pcbs"]["boards"]["Stereo_Sensor_PCB_"+side]
    ball={q["net"]:q["pin"] for q in board["pads"]}
    l=leads[0]
    tape=next(q for q in l["parts"] if q["id"]=="Vision_Ribbon")["detail"]
    b=torso[0]["pcbs"]["boards"]["PDB_Carrier_Board"]
    pair=side[0]
    follow=dict(SDA="I2C_D",SCL="I2C_C",XSHUTDN="RESET",EXTCLK="XCLK",TRIG="VSYNC",MD0P=pair+"D+",MD0N=pair+"D-",MCP=pair+"C+",MCN=pair+"C-")
    mapping=[]
    for role,net in follow.items():
        refs={q["ref"]:q["pin"] for q in b["pads"] if q["net"]==net}
        lane=refs["JF1"]
        if tape["net_order"][lane-1]!=net or SENSE01[lane-1]!=net:raise ValueError(net)
        total=sum(sum(math.dist(a,b) for a,b in zip(q["pts"],q["pts"][1:])) for q in b["routes"] if q["net"]==net)
        mapping.append(dict(signal=role,pin=ball[role],interface=net,fpc=lane,head_contact=refs["JX"],routed_copper_mm=total))
    if {q["signal"]:q["pin"] for q in mapping}!={"MCN":"H3","MCP":"G4","MD0P":"F3","MD0N":"G2","EXTCLK":"D1","TRIG":"B3","SDA":"C2","SCL":"D3","XSHUTDN":"B7"}:raise ValueError(mapping)
    length={q["signal"]:q["routed_copper_mm"] for q in mapping}
    delta=[abs(length[a]-length[d]) for a,d in (("MD0P","MD0N"),("MCP","MCN"))]
    return dict(pins=mapping,physical=tape,chip_rails={q:[p["pin"] for p in board["pads"] if p["net"]==q] for q in ("DOVDD","AVDD","DVDD","AGND","DOGND")},
        extra_mm=delta,skew_ps=[x/0.15 for x in delta],status="Pin mapping candidate. Estimated planar differences exclude vias and sensor path. Carrier regulators 1.8 / 2.8 / 1.5 V, level shifting, on-carrier fanout, JX to compute board and CSI receiver not certified.")


def bitrate(rate):
    fps,oh,bits=z3.Reals("fps overhead word_length")
    s=z3.Solver()
    s.add(fps>=29.9,fps<=30.1,oh>=1.,oh<=1.35,bits==10,640*480*fps*bits*oh>rate*1000000)
    found=s.check()
    return dict(case_Mbps=rate,overload=str(found),example=str(s.model()) if found==z3.sat else None)


def main(sens,bar,body):
    s,l,b=read(sens),read(bar),read(body)
    data=[fit(s,k) for k in ("Left","Right")]
    base=math.dist(*[q["Die"]["center"] for q in data])
    if abs(base-60.07)>.001:raise ValueError(base)
    beams=[visibility(q,x) for q in data for x in (69.87,68.17)]
    if [r["vignette"] for r in beams]!=[False,True,False,True]:raise ValueError(beams)
    timing=[bitrate(t) for t in (170,90)]
    if [k["overload"] for k in timing]!=["unsat","sat"]:raise ValueError(timing)
    res=dict(source=[z[0]["sha256"] for z in [s,l,b]],scopes="Geometry and packet-budget design check only. Entrance pupil x, 1.54 mm equidistant F, refractive index and serial link clocks assumed. No original prescription, calibration, distortion or physical eye diagram measurements.",
        baseline_mm=base,centers=data,cones=beams,bandwidth=timing,interfaces=[stereo_data(s,l,b,k) for k in ("Left","Right")])
    out=WORK/bar/"optical_path.json"
    out.write_text(json.dumps(res,indent=1,ensure_ascii=False),"utf8")
    print(base,beams[:2],timing,[q["skew_ps"] for q in res["interfaces"]])


if __name__=="__main__":main(*sys.argv[1:])
