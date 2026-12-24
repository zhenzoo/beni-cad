from __future__ import annotations
import json,math
from stage_mesh import ROOT,WORK,read,digest,ensure,np
from archive_senses import CHECK,CAP,DATA,HISTORY,OPTICS,PROGRAM
from archive_ear import EAR
from exhibits import HERE,Inserts,payload

SOLVE=WORK/"scene-sight.npz"
FIELD=WORK/"scene-senses.npz"
VISOR=WORK/"native-visor.npz"
CLOSURE=WORK/"visor-closure.json"
SENSOR="PCB_Sensor_U1_Pixel"
MIC="PCB_Mic1_U1_Diaphragm"
FRAMES=("lens03","lens04","lens05")


def files():
    return [HISTORY,EAR,SOLVE,FIELD,VISOR,CLOSURE,OPTICS,payload("senses","sound.npz"),
        DATA/"rays.json",DATA/"microphone.json",ROOT/"cad/mfg_parts/head/Encoder.json",
        *(CHECK/(k+".json") for k in ("rays","pupil_clearance","aperture","electroacoustics","digital","response","installed_fv")),
        *(HERE/(k+".py") for k in ("archive_leg","archive_senses","archive_ear","solve_sight","solve_senses","solve_visor","verify_visor","sense_geometry","a08_sound")),
        *(ROOT/"scripts"/(k+".py") for k in ("voice_monitor","voice_digital","voice_line","voice_aperture","prime_fit","prime_shift",
          "prime_readout","prime_probe","yaw_commutation","neck_duty","optical_path","optic_relief","pupil_clearance")),
        ROOT/"scripts/prime_sight.cpp",ROOT/"scripts/prime_snell.cpp",ROOT/"cad/head_profile.py"]


def attach(g):
    history=np.load(HISTORY)
    old=np.load(EAR)
    sight=np.load(SOLVE)
    shape=np.load(VISOR)
    field=np.load(FIELD)
    source,air,g.relay,g.solid,g.flow=[json.loads(str(b["meta"])) for b in (history,old,sight,shape,field)]
    g.refine=read(CLOSURE)
    g.corner=read(CHECK/"pupil_clearance.json")
    eye=read(CHECK/"rays.json")
    ensure(digest(HISTORY)==air["archive"]==g.flow["source"]==g.relay["archive"]==g.solid["source"],"CAD cycle")
    ensure(g.refine["native"]==digest(VISOR) and g.refine["frozen"]==digest(EAR),"second integration")
    ensure(abs(g.refine["conservative"])<.03<g.refine["missing_tenth"],"shell volume")
    ensure(air["microphone"]==digest(DATA/"microphone.json"),"microphone")
    ensure(read(OPTICS)==source["variants"]["lens05"] and eye["hashes"]["iris01"]==source["versions"]["iris01"]==air["revision"],"lens export")
    ensure(all(p.is_file() for p in files()),"episode assets")
    g.scale=source["pair"]["centers"][0]
    g.orig=source["cut"]
    g.angles=source["interlock"]
    offset=g.origins[g.lookup[SENSOR]][:3,3].copy()
    ensure(np.max(abs(g.origins[g.lookup[CAP]][:3,:3]-np.eye(3)))<1.e-5,"head axes")
    for tag in (MIC,CAP,"Stereo_Die_Left","Head_Yaw_Shaft","Head_Prime_Lip"):
        ensure(np.max(abs(g.origins[g.lookup[tag]][:3,3]-offset))<1.e-5,"alignment")
    g.world=offset
    g.optic=offset+[0.,0.,68.75]
    g.sense=np.array([d["Die"]["center"] for d in source["pair"]["centers"]])+offset
    for i,k in enumerate(("Left","Right")):
        ensure(np.linalg.norm(g.sense[i]-g.centers[g.lookup["Stereo_Die_"+k]])<.004,"stereo pixels")
    g.ports=np.asarray([m["outer_mm"] for m in g.flow["audio"]["ports"][1:]])+offset
    g.caps=np.asarray([m["diaphragm_mm"] for m in g.flow["audio"]["ports"][1:]])+offset
    for j,cap in enumerate(g.caps):
        key=f"PCB_Mic{j+1}_U1_Diaphragm"
        ensure(np.max(abs(cap-g.centers[g.lookup[key]]))<.004,"membrane")
    g.control={n:field[n] for n in field.files if n!="meta"}
    g.ray={}
    for i,name in enumerate(PROGRAM):
        q=sight[name+"_usable"]
        a=sight[name+"_pass"]
        track=sight[name+"_incoming"]
        r=g.relay["cases"][i]
        ensure(int(a.sum())==r["upper"] and int((~q).sum())==r["internal"],"ray count")
        ensure(np.isfinite(track[q]).all() and np.all(a<=q),"ray evidence")
        g.ray[name]=(track[q]+g.optic,a[q])
    g.axis=sight["normal"]+g.optic
    g.fan=sight["fan"]+g.optic
    g.scatter=sight["lens05_spread"]
    g.ring=read(CHECK/"rays.json")["nominal_f_number"]
    g.plate={}
    add=Inserts(g)
    for nation in FRAMES:
        for k,desc in source["regions"][nation].items():
            if not k.startswith(("Head_Prime_Glass_","Head_Prime_IR","Head_Prime_Ferrule","Head_Prime_Lip","Head_Prime_Iris")):
                continue
            stub=desc["prefix"]
            v=history[stub+"v"]
            add.add(stub,k,v,history[stub+"f"])
            if k.endswith("Lip") or k.endswith("Ferrule"):
                g.plate[stub]=float(np.linalg.norm(v[:,1:]-[0.,68.75],axis=1).min())
    for src in ("cap02","cap03","iris01"):
        prefix=source["regions"][src][CAP]["prefix"]
        add.add(src,CAP,history[prefix+"v"],history[prefix+"f"])
    for k in air["parts"]:
        add.add("before_"+k,k,old[k+"v"],old[k+"i"])
    for k in ("tool","chips"):
        add.add(k,CAP,shape[k+"_v"],shape[k+"_f"])
    add.apply()
    for n in FRAMES:
        ensure(g.starts(n+"_Head_Prime_Glass").sum()==7,n)
    g.noise=dict(np.load(payload("senses","sound.npz")))
    digital=read(CHECK/"digital.json")
    idx=[q["lane"]*2+q["edge"] for q in digital["tails"]]
    ensure(idx==[0,1,2] and idx==[q["field"] for q in digital["tails"]],"PDM slots")
    displaced=idx.copy()
    displaced[1]=0
    ensure(len(set(displaced))==2 and digital["faults"]["phase"]=="drive conflict","PDM collision")
    keys=("slot","missed_clock","muted","can_record")
    ensure([digital["proof"][k]["status"] for k in keys]==["unsat","sat","unsat","sat"],"PDM clock")
    g.pdm=dict(slots=idx,collision=displaced,logic={k:digital["proof"][k]["status"] for k in keys})
    db=g.noise
    expected=np.array([9190.,13240.])
    pk=np.argmax([db["before"],db["cropped"]],axis=1)
    ensure(np.array_equal(db["hz"][pk],expected),"duct calibration")
    measure=db["hz"]<=6000.
    g.deviation=np.max(abs(db["channels"][:,measure]),axis=1)
    ensure(max(g.deviation)<1. and min(g.deviation)>.09,"acoustics")
    for j,curve in enumerate((db["before"],db["cropped"],db["channels"][0])):
        for hz in (1000,6000,9190,13240):
            a=g.control[f"path{j}_{hz}"]
            ensure(abs(a[0,2]-curve[db["hz"]==hz][0])<1.e-6 and abs(a[-1,2])<1.e-7,"field anchors")
    ensure(g.relay["cases"][-1]["admit"]==read(CHECK/"installed_fv.json")["pupil_and_sound"]["admitted_rays"],"frozen rays")


def evidence(g):
    ports=g.flow["audio"]["ports"]
    records=[dict(board=q["board"],top=q["outer_mm"],screen=q["film_mm"],depth_mm=q["depth_mm"]) for q in ports]
    return dict(upper=g.relay,aperture=g.plate,clearance=g.corner["axis_sensitivity"],cut=g.solid,integration=g.refine,
        stereo=g.flow["stereo"],motion=g.flow["drive"],acoustics={**g.flow["audio"],"pdm":g.pdm,"ports":records,"max_abs_db":g.deviation.tolist()})
