from __future__ import annotations
from collections import Counter
import hashlib
import json
import math
import skia as sk

from stage_mesh import cv2, np, ensure, digest, map_points, read, LOG
from exhibits import Inserts, DATA, ROOT, HERE, payload
import kinematics as K
import pin_results
from mount_results import quantile
from rig_motion import motion_frames,punched_centers
from calibrate_drive import fit_grooves

PIN="Knee_Crank_Pin_Left"
CASES=("loose","piloted")
HISTORY=DATA/"series/drive-study.npz"


def sources():
    return [HISTORY,DATA/"drive.json",DATA/"loose.inp",DATA/"piloted.inp",DATA/"Input_Stud_brace03.brep",
            payload("drive","spring.npz"),*[payload("pin",k+".npz") for k in CASES],
            *[ROOT/"scripts"/(k+".py") for k in ("pin_results","mount_results","calibrate_drive","leg_calibration","drive_limits","wheel_em")],
            *[HERE/(s+".py") for s in ("drive_fields","exhibits","archive_drive")]]


def skin(el,p):
    faces=el[:,[[1,2,3],[0,3,2],[0,1,3],[0,2,1]]].reshape(-1,3)
    opposite=el.reshape(-1)
    _,which,count=np.unique(np.sort(faces,axis=1),axis=0,return_index=True,return_counts=True)
    ensure(count.max()==2,"nonmanifold tetrahedra")
    idx=which[count==1]
    boundary=faces[idx].copy()
    tri=p[boundary]
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    flip=np.einsum("ij,ij->i",n,p[opposite[idx]]-tri[:,0])>0
    boundary[flip]=boundary[flip,::-1]
    edges=boundary[:,[[0,1],[1,2],[2,0]]].reshape(-1,2)
    ensure(np.all(np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)[1]==2),"open pin")
    return boundary


def values(packet,clear):
    p,el,d,vm,dv=[packet[k] for k in ("vert","cells","disp","stress","volume")]
    root,fx,probe=pin_results.mount(p,first=True,clear=clear)
    ensure(np.array_equal(np.flatnonzero(root),packet["hold"]) and
           np.allclose(fx,packet["load"],atol=1e-6),"boundary drift")
    ensure(np.max(abs(d[root]))<1.e-10,"fixed node")
    force=fx.sum(0)
    balance=np.linalg.norm(force+packet["reaction"].sum(0))
    ensure(abs(np.linalg.norm(force)-200.)<1.e-6 and balance<.002,"unbalanced ring")
    bend=float(d[probe].mean(0)@force/np.linalg.norm(force))
    q99=quantile(vm.ravel(),dv.ravel(),.99)
    peak=float(vm.max())
    num=np.bincount(el.ravel(),np.repeat((vm*dv).sum(1),4),minlength=len(p))
    den=np.bincount(el.ravel(),np.repeat(dv.sum(1),4),minlength=len(p))
    colour=np.divide(num,den,out=np.zeros_like(num),where=den>0)
    ensure(np.isfinite(colour).all() and np.min(den[el])>0,"corner field")
    scan=[]
    for l,r in zip(np.arange(7.,21.5,.5),np.arange(7.5,22.,.5)):
        area=(p[:,1]>=l)&(p[:,1]<r)
        if area.sum()>4:
            scan.append([l+.25,float(d[area,0].mean()*1000.)])
    audit=dict(nodes=len(p),cells=len(el),fixed=int(root.sum()),axial_projection_mm=bend,stress_p99_MPa=q99,
               stress_peak_MPa=peak,imbalance_N=balance)
    return p,el,colour,np.asarray(scan),audit


def register(g):
    add=Inserts(g)
    field=read(LOG)["results"]["pin"]
    original=g.lookup[PIN]
    results=[]
    first=None
    for name in CASES:
        with np.load(payload("pin",name+".npz")) as package:
            v,f,c,profile,audit=values(package,name=="loose")
        if first is None:
            first=v,f
        ensure(np.array_equal(v,first[0]) and np.array_equal(f,first[1]),"two different meshes")
        target=field["negative" if name=="loose" else "measured"][name]
        for k,value in audit.items():
            ensure(math.isclose(value,target[k],rel_tol=.0002,abs_tol=3e-7),(k,value,target[k]))
        faces=skin(f,v)
        ensure(np.max(abs(g.local[original]-[v.min(0),v.max(0)]))<.025,"pin location")
        results.append(dict(name=name,solved=audit,trace=profile,facets=len(faces)))
        add.add("fea_"+name,PIN,v,faces)
        vs=add.extra[-1][4]
        vs[:,6]=np.clip(c[faces].ravel()/240.,0.,1.)
        ensure(np.ptp(vs[:,6])>.0 and np.count_nonzero(vs[:,6])>0,"no stress variation")
        ensure(np.isclose(vs[:,6].max(),min(c[faces].max()/240.,1.)),"wrong scale")
        results[-1]["surface_peak_MPa"]=float(c[faces].max())
    add.apply()
    ensure(results[0]["surface_peak_MPa"]>240.>results[1]["surface_peak_MPa"],"surface response")
    g.fields=results
    ensure(results[0]["solved"]["fixed"]<results[1]["solved"]["fixed"],"support not present")


def image(a):
    if a.ndim==1:
        frame=sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy(a.tobytes()))
        ensure(frame is not None,"evidence packet")
        return frame
    return sk.Image.fromarray(cv2.cvtColor(a,cv2.COLOR_BGR2RGBA),colorType=sk.kRGBA_8888_ColorType)


def torque_grid():
    import drive_limits as d
    device=d.RecordedDrive(read(DATA/"drive.json"))
    speeds=np.linspace(0.,160.,41)
    tests=[]
    for old,code in ((True,d.INTEGRATED),(False,d.INTEGRATED),(True,d.FET),(False,d.FET)):
        conf=dict(ocv=14.4,temp=80.,field=.75,legacy=old,style=code)
        model=d.motor(device,"Wheel",.75,80.,old,code)
        trial=[]
        for speed in speeds:
            qm,reason=d.limit(device,"Wheel",float(speed),**conf)
            ensure(qm is not None and qm>0.,"no feasible torque")
            below=d.operating(device,{"Wheel":(float(speed),max(qm-.0001,0.))},**conf)
            above=d.operating(device,{"Wheel":(float(speed),qm+.0001)},**conf)
            ensure(below["valid"] and not above["valid"] and len(above["faults"])>0,"boundary not bracketed")
            trial.append([qm,reason,below["pack_A"],below["bus_V"]])
        tests.append(dict(driver=code,turns=model["turns"],conductor_mm=model["conductor_mm"],
            iq_for_point6=model["request_A"],rpm160_back_emf_V=d.load(model,160.,.6)["emf"],
            envelope_Nm=[v[0] for v in trial],constraints=[v[1] for v in trial],
            pack_A=[v[2] for v in trial],loaded_V=[v[3] for v in trial]))
    ensure(all(max(row["envelope_Nm"])<.60 for row in tests),"joint goal")
    return dict(speed_rad_s=speeds,stages=tests,conditions=dict(pair=True,field_T=.75,copper_degC=80.,
                pack_V=14.4,aux_W=10.,bus_degC=50.,cell_ohm=.022,design_A=15.))


def belt_history(g):
    with np.load(HISTORY) as z:
        meta=json.loads(str(z["summary"]))
        calibration=meta["calibration"]
        shots=meta["motion"]["manual_points"]
        obs={k:image(z[k]) for k in z.files if k!="summary"}
        hashes={k:hashlib.sha256(z[k].tobytes()).hexdigest() for k in obs}
    for k in ("marking","driver"):
        ensure(hashes[k]==calibration[k]["sha256"],k)
    for j,row in enumerate(shots):
        ensure(hashes["stroke"+str(j)]==row["sha256"],j)
    for i,rec in enumerate(calibration["driven"]):
        ensure(hashes["groove"+str(i)]==rec["frame_hash"],i)
        for count in (88,96):
            target=rec["projected_pitch_fit"][str(count)]
            result=fit_grooves(rec["manual_landmarks_px"],count)
            ensure(abs(result["mae_px"]-target["mae_px"])<.00051,"arc fit")
    estimate=calibration["estimated"]
    base,alt=K.DRIVE,K.TimingDrive(96)
    old=estimate["old_spacing_mm"]
    ensure(abs(K.pitch_perimeter(old,base.large,base.small)+estimate["slack_at_prior_axes_mm"]-base.loop)<1.e-7,"slack")
    ensure(not any(meta["negative"]["negative_accepted"].values()),"old rejection")
    ensure(base.n==16 and base.N==88 and base.teeth==105 and abs(base.center-estimate["trial_spacing_mm"])<1.e-7,"axis")
    ensure(all(q["harmonic"]==base.n for q in calibration["driver"]["samples"]),"pinion frequencies")
    for drive in (base,alt):
        ensure(abs(K.pitch_perimeter(drive.center,drive.large,drive.small)-210)<1.e-8,"alternative closure")
    try:
        K.TimingDrive(length=base.loop-base.pitch/2)
    except ValueError as err:
        ensure(str(err)=="Non-integral belt","wrong failure")
    else:
        raise ValueError("half pitch accepted")
    samples=meta["link_history"]["source"]["samples"]
    left=meta["link_history"]["sides"]["Left"]
    ensure(all(x["count"]==1963 and max(x["peaks_mm"].values())<1.e-7 for x in meta["link_history"]["sides"].values()),"archive replay")
    ensure(abs(samples[-1][2]-12.672)<.001 and all(abs(x["old_error_mm"]-s[2])<1.e-7 for x,s in zip(left["comparison"],samples,strict=True)),"old slip")
    reps=[]
    for sec,k,error in samples:
        frame=motion_frames(K.STAND_HIP,k)
        points=punched_centers(frame)
        e=max(np.linalg.norm(points[n]-points[m]) for n,m in (("output","output_seat"),("tip","lug")))
        ensure(e<1.e-7,"hole tracking")
        reps.append([sec,k,error,e])
    approach=[]
    for r in shots:
        distance=r["knee"][0]-r["shoulder"][0]
        approach.append([(r[key][0]-r["knee"][0])/distance for key in ("outer_collar","small_eye")])
    lo,hi=np.ptp(approach,axis=0)
    ensure(lo/hi<.082 and lo/hi>.08,"slider travel")
    with np.load(payload("drive","spring.npz")) as z:
        curves={k:z[k] for k in z.files}
    turns=g.rows[g.lookup["Wheel_Hub_Motor_Core_Left"]]["detail"]["turns"]
    wind=meta["old_winding"]
    rows=[v for v in wind["samples"] if v["series_turns"]==120]
    a=max(v["optimistic_torque_Nm"][0] for v in rows)
    drive=read(DATA/"drive.json")
    goal=drive["torque_limits"]["LW"]
    ensure(turns==drive["model"]["coils"]["Wheel"][0]==24 and a<goal,"wheel assumptions")
    diameter=g.rows[g.lookup[PIN]]["detail"]["pilot_diameter_mm"]
    bore=g.rows[g.lookup["Knee_Link_Input_Spacer_Left"]]["detail"]["bore_mm"]
    ensure(math.isclose((bore-diameter)*.5,.002),"radial distance")
    report=dict(earlier=estimate,partial_fit=[r["projected_pitch_fit"] for r in calibration["driven"]],
        old_pin_and_new_pin=reps,holdout_positions=len(samples),collar_over_eye=lo/hi,turns=turns,
        motor_limit_Nm=goal,best_8A_stall_Nm=a,nominal_fit_mm=[diameter,bore],archives=hashes,
        support=g.fields,limits=torque_grid(),scope="Two support assumptions. Surface colour shows averaged von Mises stress at tetrahedron corners. Same 240 MPa display ceiling. Solver quantiles use integration point volumes.")
    return report,meta,obs,curves


if __name__=="__main__":
    from stage_mesh import Meshes
    g=Meshes()
    register(g)
    data,meta,obs,curves=belt_history(g)
    print([(v["facets"],v["solved"]) for v in g.fields])
    print(data["collar_over_eye"],data["best_8A_stall_Nm"],curves.keys())
