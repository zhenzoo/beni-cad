from pathlib import Path
import os,sys,json,math
from copy import deepcopy
import numpy as np
from archive_senses import HISTORY,ROOT,DATA,read,sha,CHECK
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
import yaw_commutation as motor
import neck_duty as neck
import optical_path as scene
import voice_line as sound
import voice_digital as pdm


def stereo(plate,store):
    a,b=plate["centers"]
    baseline=math.dist(a["Die"]["center"],b["Die"]["center"])
    assert abs(baseline-plate["baseline_mm"])<.000001 and abs(baseline-60.07)<.0001
    assert all(c[k]["solids"]==32 for c in (a,b) for k in ("BGA","Pads"))
    ports=[]
    for j,eye in enumerate([a,b]):
        cases=[]
        for x in np.linspace(69.87,68.17,35):
            ray=scene.visibility(eye,float(x))
            cases.append([x,ray["footprint_mm"],ray["border_mm"]])
        assert np.allclose(np.array(cases)[[0,-1],-1],[c["border_mm"] for c in plate["cones"][2*j:2*j+2]])
        assert cases[0][2]>0. and cases[-1][2]<0.
        ports.append(cases)
    store["stereo"]=np.asarray(ports)
    sat=[scene.bitrate(limit)["overload"] for limit in (170,90)]
    assert sat==[t["overload"] for t in plate["bandwidth"]]==["unsat","sat"]
    return dict(baseline=baseline,cones=plate["cones"],limits=sat,budget=640*480*10*30.1*1.35/1.e6)


def gimbal(meta,store):
    origin=meta["field"]
    pulse=meta["command"]
    board=read(motor.DAT["Encoder"])
    assert origin["hashes"]["Encoder"]==motor.digest(motor.DAT["Encoder"])
    rev=origin["revision"]
    mech=np.arange(720)*math.pi/2520.
    poses=[]
    for idx,first in enumerate((rev["previous_angle"],rev["new_angle"])):
        test=deepcopy(board)
        for j in range(3):
            phase=first+j*120.
            a=math.radians(phase)
            point=next(q for q in test["parts"] if q["ref"]=="H"+str(j+1))
            u=round(14.59*math.sin(a),5)
            v=round(-14.59*math.cos(a),5)
            if idx:
                assert [u,v]==[point["u"],point["v"]]
            point.update(u=u,v=v)
            test["sensor_angles_deg"][j]=phase
        model,mapping=motor.rotor(test)
        low=min(b["torque_coeff_min"] for b in model["scans"])
        assert abs(low-rev[("old_worst","worst")[idx]])<.0001,(first,low,rev)
        hall,flux=motor.hall_at(test,mech)
        levels=[mapping[i] for i in hall]
        store["hall"+str(idx)]=np.c_[np.degrees(mech),flux.T*1000.,hall,levels]
        assert np.unique(hall).tolist()==[1,2,3,4,5,6] and min(levels)==0
        assert model["reverse_lead_min"]<0.
        poses.append([first,low])
    assert model==origin["field"]
    assert motor.logic(mapping)==origin["gates"]
    dr=origin["demand"]
    assert abs(pulse["inertia_kgm2"]-meta["angle"]["motor_kgm2"]*1.08)<1.e-10
    I=pulse["inertia_kgm2"]
    for i,v in enumerate(pulse["runs"]):
        r=dr["trial"][i]
        k=r["kt_Nm_A"]
        if i==1:
            assert v["field_T"]==.19 and r["bearing_and_flex_Nm"]==.0032
        assert abs(k-poses[-1][1]*2.*v["field_T"]*.017536*.00527)<1.e-10
        path=neck.draw(meta["angle"],I,k,v["drag"])
        assert neck.draw(meta["angle"],I,k,k*1.01) is None
        assert abs(np.max(abs(path[:,4]))-v["A"])<1.e-7 and v["A"]<.963001
        assert abs(np.max(abs(path[:,2]))-v["peak_rads"])<1.e-7
        if i==1:
            store["regulated"]=path
            base=neck.draw(meta["angle"],I,k,0.)
            base[:,4]=(I*base[:,3]+np.sign(base[:,2])*v["drag"])/k
            store["initial"]=base
            unguarded=float(np.max(abs(base[:,4])))
            assert unguarded>1. and abs(np.max(abs(base[:,2]))-5.)<1.e-7
            assert path[-1,0]>base[-1,0] and v["peak_rads"]<2.8
            assert abs(path[:,1]).max()<=270.000001 and abs(path[-1,1])<1.e-7
        print("field",v["field_T"],"phase",v["A"],v["peak_rads"],flush=True)
    return dict(angles=poses,trajectory=pulse["runs"][1],inertia=I,limit=.963,before=unguarded,
        torque=dr["trial"][1]["kt_Nm_A"],reverse=model["reverse_lead_min"],cases=len(pulse["runs"]),
        gate=origin["gates"]["forbidden_gate_assignment"],negative=origin["gates"]["forced_stuck_on"])


def distribution(cols,hz,resistance,mass,crop=0.):
    w=2.*np.pi*hz
    p=1.+0j
    q=1j*w*.075*1.e-9/(sound.RHO*sound.SPEED**2)
    orig=crop
    levels=[]
    x=0.
    for d,r,tag in cols:
        if tag=="membrane":
            p=p+(resistance+1j*w*mass)*q/(np.pi*(r*.001)**2)
        elif tag.endswith(("_Inlet","_Sleeve")) and crop:
            skip=min(d,crop)
            d-=skip
            crop-=skip
        length=np.linspace(0.,d,max(2,math.ceil(d/.022)+1))
        a,b,c=sound.duct(hz,length,r)
        values=a*p+b*q
        levels.extend(np.c_[x+length,np.full(len(length),r),values])
        p,q=values[-1],c[-1]*p+a[-1]*q
        x+=d
    rows=np.array(levels)
    ref=sound.calc(cols,hz,.075,resistance,mass,orig)
    assert abs(1./p-ref)<1.e-10 and crop<1.e-7
    return np.c_[np.real(rows[:,:2]),sound.level(rows[:,2]/p),np.angle(rows[:,2]/p)]


def audio(store):
    from voice_monitor import limits
    previous=read(DATA/"microphone.json")
    units=read(CHECK/"aperture.json")["units"]
    response=read(CHECK/"response.json")
    assert response["sha256"]==sha(CHECK/"aperture.json")
    raw=sound.retrieve(previous)
    mod=sound.retrieve(units[0])
    trials=[(raw,180.,.0013,0.),(raw,180.,.0013,2.5),(mod,520.,.00186,0.)]
    for i,(tube,R,mass,x) in enumerate(trials):
        for hz in (1000,6000,9190,13240):
            field=distribution(tube,hz,R,mass,x)
            store[f"path{i}_{hz}"]=field
        print("tube",i,field[0,2],field[-1,0],flush=True)
    paths=[]
    for sensor in [previous,*units]:
        m=deepcopy(sensor)
        del m["radii_mm"]
        paths.append(m)
    control=sound.free_check()
    assert control["error"]<1.e-9 and control["perturbed"]>1.
    assert all(v["clear_segments"]==288 and v["misaligned_edge_paths"] for v in units)
    assert len(units)==3
    modes=pdm.modes()
    dc=read(CHECK/"digital.json")
    assert {k:v["status"] for k,v in modes.items()}=={k:v["status"] for k,v in dc["proof"].items()}
    out=read(CHECK/"electroacoustics.json")
    amp=out["amp"]
    for key,b in (("fixture",True),("uncapped",False)):
        pair=limits(b)
        assert [pair[k] for k in ("domain","over_one")]==[amp[key][k] for k in ("domain","over_one")]
    u=np.linspace(6.4,9.6,81)
    curve=np.array([(1.03*z)**2/u for z in (2.83,2.45)])
    assert curve[0].max()>1.>curve[1].max() and abs(curve[1].max()-amp["maximum_w"])<1.e-10
    store["power"]=np.c_[u,curve.T]
    return dict(ports=paths,fit=control,pdm={k:v["status"] for k,v in modes.items()},uncapped=curve[0].max(),limit=amp["vrms"],
        rated=out["speaker"]["power_W"],peak=amp["maximum_w"],nominal=amp["nominal_w"],samples=out["geometry"]["plenum_points"])


def run(out):
    os.environ["BENI_OPTICS_KERNELS"]=str(out.parent/"kernels")
    bundle=np.load(HISTORY)
    meta=json.loads(str(bundle["meta"]))
    store={}
    base=dict(source=sha(HISTORY),stereo=stereo(meta["pair"],store),drive=gimbal(meta,store),audio=audio(store))
    with out.open("xb") as f:
        np.savez_compressed(f,**store,meta=np.array(json.dumps(base)))
    print(out.name,out.stat().st_size,base["drive"],flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
