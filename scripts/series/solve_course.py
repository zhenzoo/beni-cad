from __future__ import annotations
from pathlib import Path
import tempfile,json,sys
import numpy as np
from archive_course import PARTS,JUMP,PACK,ROOT,E,CHECK,read,sha

sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
sys.path.append(str(E/"deps"))


def restore(target,z,meta):
    with np.load(JUMP) as src:
        model=target/"pieces.json"
        model.write_bytes(src["pieces"].tobytes())
        assert sha(model)==meta["model"]
        for asset,signature in json.loads(str(src["meta"]))["open_beni"].items():
            assert sha(ROOT/"reference/repos/Open-Beni/assets/beni_base"/asset)==signature
    for name in PARTS:
        path=target/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(z[name].tobytes())
        assert sha(path)==meta["curve"][name]
    road=target/"feature/road.json"
    road.parent.mkdir()
    road.write_text(json.dumps({"shots":meta["road"]}),"utf8")
    import assembly_sources as src
    src.AS_BUILT=src.TAPE=target
    import trail_finish as tf
    import pitch_model as pm
    import contact_hulls as ch
    import trail_contact as tc
    assert tf.REV==target/"rev12" and tf.A==ch.TAPE==pm.TAPE==target
    treads={side:(z["tread"+str(side)],PACK) for side in (1,-1)}
    tf.rubber=lambda:treads
    return tf,pm,ch,tc


def straight(pm,z,meta,arrays):
    model,r,ref=pm.model()
    end=None
    result={}
    for name in ("sprint02","brake08"):
        d=meta[name]
        with np.load(pm.TAPE/(name+".npz")) as a:
            t,q,v,acc=(a[k].copy() for k in ("t","q","v","a"))
            assert len(t)==q.shape[1] and np.diff(t).min()>0. and abs(t[-1]-d["duration_s"])<1.e-7
            assert ref["source"]==meta["model"] and abs(ref["total_kg"]-d["mass"])<1.e-8
            values=model(q=q,v=v,a=acc)
            errors={key:float(np.max(abs(np.array(values[key])-a[key]))) for key in ("contact_v","T","wrench","tau","cog","cg_v")}
            assert max(errors.values())<1.e-6
            stat=np.array(values["wrench"])
            speed=np.array(values["cg_v"])
            work=np.array(values["T"]).ravel()
            linear=.5*ref["total_kg"]*np.sum(speed**2,axis=0)
            slip=np.abs(v[0]+r*v[5])
            assert np.max(slip)<1.e-5 and np.min(stat[1])>0. and np.max(abs(stat[2]))<.005
            assert np.min(work-linear)>-1.e-5 and abs(v[0,-1]-d["final_m_s"])<1.e-6
            assert np.max(abs(v[0][::20]+.05*v[5][::20]))>1.9
            assert np.max(abs(q[0]+r*q[5]))<1.e-6
            if end is not None:
                assert np.max(abs(end[0][1:5]-q[1:5,0]))<1.e-6 and np.max(abs(end[1]-v[:,0]))<1.e-6
                q[[0,5],:]+=end[0][[0,5],None]
            end=(q[:,-1],v[:,-1])
            j=len(t)-1 if name=="sprint02" else 0
            assert abs(v[0].max()-v[0,j])<1.e-6 and abs(speed[0,j]-8.)<1.e-7 and abs(speed[1,j])<1.e-7
            rpm=abs(v[5,j])*30./np.pi
            assert abs(rpm-d["rpm"])<1.e-3
            result[name]=dict(duration_s=float(t[-1]),samples=len(t),radius_m=r,mass_kg=d["mass"],rpm=rpm,
                energy_J=work[j],translation_J=linear[j],other_J=work[j]-linear[j],peak_mps=v[0,j],
                rolling_error_mps=float(slip.max()),moment_Nm=float(np.max(abs(stat[2]))),recompute=errors)
            arrays[name]=np.column_stack((t,q.T,v[0],v[5],work,linear,stat.T,speed[0]))
    assert abs(result["sprint02"]["peak_mps"]-8.)<1.e-4
    return result


def vary(rows,tc,tf,output,pm):
    off,_,m=pm.model("offroad")
    assert abs(m["total_kg"]-.001*tf.groups("offroad")[1])<1.e-8
    q0=tc.wheel_center(*tf.road_sample()["trail"]["sequence"][0]["q"][3:5])
    section=rows[120:207]
    trace=[]
    for factor in (0.,.25,.50,.65,.81,.9,1.,1.1,1.2,1.4,1.6,2.,2.4,2.8,3.2,4.,5.):
        curve=[]
        fail=None
        for r in section:
            x=r["xy"][0]
            delta=(tc.lawn(x+12.)-tc.lawn(x-12.))/24.
            q=np.array(r["q"])
            try:
                q[3:5]=tc.inverse((q0[0]+1.1*delta,q0[1]+factor*(r["wheel"][2]-50.)))
            except ValueError as exc:
                if "joint" not in str(exc) and "leg reach" not in str(exc):
                    raise
                fail=r["local"]
                break
            c=tc.center(dict(r,q=q))
            curve.append([*c,q[3],q[4]])
        if fail is not None:
            trace.append(dict(factor=factor,at=fail))
            continue
        curve=np.array(curve)
        span=float(np.ptp(curve[:,2]))
        rate=float(np.abs(np.diff(curve[:,3:],axis=0)).max()*tf.FPS)
        qs=np.array([r["q"] for r in section]).T
        qs[3:5,:]=curve[:,3:].T
        v=np.gradient(qs,axis=1)*tf.FPS
        a=np.gradient(v,axis=1)*tf.FPS
        state=off(q=qs,v=v,a=a)
        force=np.array(state["wrench"])[:,2:-2]
        speed=np.array(state["rate"])[:,2:-2]
        moment=float(np.max(abs(force[2])))
        output[f"force_{factor:.2f}"]=force.T
        trace.append(dict(factor=factor,span_mm=span,rate=rate,torque_residual_Nm=moment,
            speed_rad_s=float(np.max(abs(speed[:2]))),min_N=float(force[1].min())))
        output[f"test_{factor:.2f}"]=curve
    assert np.max(abs(output["test_0.81"][:,:3]-np.array([r["cog"] for r in section])))<1.e-6
    assert trace[0]["span_mm"]>trace[4]["span_mm"]
    print("hip response",trace,flush=True)
    assert any("at" in item for item in trace)
    return trace


def collect(target,dest):
    book=read(CHECK/"film_program.json")["story"]["07-motion"]
    data={}
    with np.load(PACK) as z:
        meta=json.loads(str(z["meta"]))
        assert meta["survey"]==book["survey"] and meta["rubber"]==book["curb"]["tread_meshes"]
        tf,pm,ch,tc=restore(target,z,meta)
        result={"evidence":sha(PACK),"original":meta["transfer"],"straight":straight(pm,z,meta,data)}
        rows=tf.movie("curb02")
        assert len(rows)==meta["original_n"] and rows[tf.HIT]["group"]=="approach"
        stats={}
        changes={}
        for key in ("q","outer","bottom","clearance","speed","wheel","contact"):
            values=np.array([r[key] for r in rows])
            delta=abs(values-z["history_"+key])
            if key in ("outer","clearance","contact"):
                ii=np.flatnonzero(delta.reshape(len(rows),-1).max(axis=1)>1.e-6)
                assert np.array_equal(ii,np.arange(tf.N-14,tf.N+1)),(key,ii)
                changes[key]=dict(count=len(ii),first=int(ii[0]),last=int(ii[-1]),max_mm=float(delta.max()))
                data["prior_"+key]=z["history_"+key]
                delta=np.delete(delta,ii,axis=0)
            stats[key]=float(delta.max())
            assert stats[key]<1.e-5,(key,stats[key])
            data[key]=values
        assert 1.25<changes["clearance"]["max_mm"]<1.27
        for j,row in enumerate(rows):
            pads,front,rear=tf.contacts(row["q"],row["tire"])
            assert np.max(abs(np.array(row["outer"])-[rear,front]))<1.e-6
            assert np.max(abs(np.array(row["contact"][:3])-pads[:3]+row["ground"]))<1.e-6
            assert abs(row["clearance"]-(row["wall"]-front))<1.e-6
        result["field_error"]=stats
        result["changed_measurements"]=changes
        grade=tf.audit(rows[:tf.N+1])
        tests=tf.reject(rows)
        curb=tf.obstacle(rows)
        for d,ref in ((curb,book["curb"]),(grade,book["lawn"])):
            for k,v in ref.items():
                if k!="tread_meshes":
                    assert np.max(abs(np.array(v)-d[k]))<1.e-5,(k,v)
        assert tests==["wall","floor","recovery"]
        points=np.array([[r["local"],r["ground"],r["wheel"][2],r["cog"][2],r["rigid"][2]] for r in rows[120:207]])
        assert points.shape==(87,5) and np.max(abs(points-np.array(book["heights_mm"])))<1.e-6
        data["terrain"]=points
        first_yaw=next(i for i,r in enumerate(rows) if abs(r["head"])>1.e-9)
        assert all("cog" not in r for r in rows[first_yaw:])
        data["cog"]=np.array([r["cog"] for r in rows[:first_yaw]])
        data["fixed"]=np.array([r["rigid"] for r in rows[:tf.N+1]])
        data["touch"]=np.array([r["hits"] for r in rows[:tf.N+1]])
        data["level"]=np.array([r["ground"] for r in rows])
        data["angle"]=np.array([r["head"] for r in rows])
        data["original_air"]=np.array([r["air"] for r in rows])
        data["clock"]=np.array([r.get("clock_s",0.) for r in rows])
        data["left"],data["right"]=tc.boundary("offroad")
        for key,points in ch.shapes("offroad").items():
            data["base_"+key]=points
        first=tf.road_sample()["trail"]["sequence"][0]["q"]
        result.update(grade=grade,curb={k:v for k,v in curb.items() if k!="tread_meshes"},
            rate=tf.FPS,first=first,restore=tf.HOME,contact=tf.HIT,press=tf.N,takeoff=tf.FIRST,land=tf.LAST,negative=tests,
            mass=tf.groups("offroad")[1]*.001,sweep=vary(rows,tc,tf,data,pm))
        print(result["straight"],result["field_error"],result["sweep"],flush=True)
        data["meta"]=np.array(json.dumps(result,allow_nan=False,default=lambda x:x.tolist()))
        with dest.open("xb") as f:
            np.savez_compressed(f,**data)


if __name__=="__main__":
    name=Path(sys.argv[1]).resolve()
    if name.exists():
        raise FileExistsError(name)
    with tempfile.TemporaryDirectory(dir=name.parent) as work:
        collect(Path(work),name)
