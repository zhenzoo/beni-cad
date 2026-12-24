import argparse
from collections import Counter
from copy import deepcopy
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import sexpdata

from coupon import ROOT, dump, require, sha, write
from head_check import group, one, field, point, foot_id, layers, readback, verify_footprints, compare_sheet, routes, diagnostic_links
from head_review import COMPUTE, REVIEW, copy_project, inputs, manifest, negative, read
from head_routing import ROUTING
from head_spacing import Layout, solve
from editor_probe import measure


MECH=ROOT/"deliveries/prototype/mechanics"
MASTER=MECH/"BeniStudy.FCStd"
STUDY=COMPUTE/"head-fit"
SOCKETS={"CPU":"JI","ISP":"JX"}
TOL=.00003


def world(frame,uv,z=0.):
    return np.round(np.array(frame["origin"])+np.array([*uv,z])@np.array(frame["basis"]),7).tolist()


def component(fp,frame,model,ref):
    p=model.sources[ref]
    a,b,*rotation=one(fp,"at")[1:]
    theta=math.radians(rotation[0] if rotation else 0.)
    base=point((a,b))
    z=model.thickness*.5*(-1 if field(fp,"layer")=="B.Cu" else 1)
    normal=np.array(frame["basis"][-1])*np.sign(z)
    mount=world(frame,base,z)
    out=dict(reference=foot_id(fp),side=field(fp,"layer"),centre=mount,
             normal=normal.tolist(),angle=round(math.degrees(theta))%360,
             size=[p["du"],p["dv"],p["height"]],pads=[])
    lookup={s["pin"]:s for s in model.pins[ref]}
    for pad in group(fp,"pad"):
        x,y=one(pad,"at")[1:3]
        u=base[0]+math.cos(theta)*x+math.sin(theta)*y
        v=base[1]+math.sin(theta)*x-math.cos(theta)*y
        src=lookup[pad[1]]
        net=field(pad,"net")
        require(net=="/"+src["net"] and math.dist([u,v],[src["x"],src["y"]])<1.e-6,"connector pin geometry")
        if pad[1].isdigit():
            out["pads"].append(dict(pin=int(pad[1]),net=net[1:],xyz=world(frame,[u,v],z)))
    out["pads"].sort(key=lambda p:p["pin"])
    require([q["pin"] for q in out["pads"]]==list(range(1,p["pins"]+1)),"connector pin count")
    return out


def circles(name,frame,pcb,mesh):
    v=(mesh-np.array(frame["origin"]))@np.array(frame["basis"]).T
    out=[]
    for fp in group(pcb,"footprint"):
        key=foot_id(fp)
        if key not in {"H1","H2","H3","H4"}:
            continue
        uv=point(one(fp,"at")[1:])
        pad=one(fp,"pad")
        require(one(pad,"at")[1:3]==[0,0] and str(pad[2])=="np_thru_hole","hole datum")
        radius=field(pad,"drill")*.5
        delta=v[:,:2]-np.array(uv)
        r=np.linalg.norm(delta,axis=1)
        band=np.abs(r-radius)<TOL
        require(abs(r.min()-radius)<TOL and band.sum()>8,"core hole radius "+name+" "+key)
        a=np.unique(np.round(delta[band],6),axis=0)
        angle=np.sort(np.arctan2(a[:,1],a[:,0]))
        require(np.diff(np.r_[angle,angle[0]+math.tau]).max()<.25,"partial hole")
        centre=(a.max(axis=0)+a.min(axis=0))/2
        require(np.linalg.norm(centre)<TOL,"hole centre")
        out.append(dict(key=key,uv=uv,xyz=world(frame,uv),radius=radius,
                        mesh_points=len(a),largest_radius_delta_um=round(float(np.max(abs(r[band]-radius)))*1000,5)))
    require(len(out)==4,"hole count")
    return sorted(out,key=lambda q:q["key"])


def native_plane(name,frame,info,expected):
    p=info["parts"]
    axis=int(np.argmax(np.abs(frame["basis"][2])))
    corners=[]
    for s in ("B","F"):
        row=p["PCB_"+name+"_Mask_"+s]
        require(row["active"]==(name!="Sensor"),"board state")
        corners.append(row["bounds"])
    lo=np.min(np.array(corners)[:,:3],axis=0)
    hi=np.max(np.array(corners)[:,3:],axis=0)
    mid=(hi+lo)*.5
    error=math.dist(mid,frame["origin"])
    require(error<TOL,"installed datum "+name)
    actual=np.abs(np.array(frame["basis"])@(hi-lo))
    require(max(abs(actual-expected))<TOL,"installed dimensions "+name)
    return dict(normal_axis=axis,max_error_um=round(float(max(error,*abs(actual-expected)))*1000.,4),
                mask_bounds=np.round([*lo,*hi],5).tolist())


def inspect_cards(cli,work,native,mesh):
    source=inputs()
    old=read(REVIEW/"audit.json")
    route=read(ROUTING/"routing.json")
    require(manifest(REVIEW)==old["files"] and manifest(ROUTING/"Sensor")==route["files"],"changed boards")
    require(subprocess.check_output([cli,"version"],text=True).strip()==old["kicad"],"changed KiCad")
    models={}
    out={}
    tests=[]
    for k,raw in source.items():
        model=solve(raw)[0] if k=="CPU" else Layout(raw)
        models[k]=model
        path=work/k
        copy_project(REVIEW/k,path)
        electrical=measure(cli,path,k,"U1",refill=True,all_tracks=True)
        require(not electrical["unconnected"] and not electrical["parity"] and
                not any(n.startswith("error.") for n in electrical["drc"]),"changed connectivity "+k)
        ipc=readback(cli,model,path)
        sheet=compare_sheet(model,path/"readback.xml")
        board=sexpdata.loads((path/(k+".kicad_pcb")).read_text("utf8"))
        depth=layers(model,board)
        proof=diagnostics(model,board,path,electrical)
        verify_footprints(model,board)
        frame=native["transform"][k]
        require(abs(np.linalg.det(frame["basis"])-1)<1.e-7,"mirrored native frame")
        dims=[raw[t] for t in ("width","height","thickness")]
        planes=native_plane(k,frame,native,dims)
        if k=="CPU":
            unshifted={**frame,"origin":raw["loc"]}
            require(frame["lift"]>0 and unshifted!=frame,"missing datum control")
            tests.append(negative("omit installed lift",lambda:native_plane(k,unshifted,native,dims),"installed datum CPU"))
        holes=circles(k,frame,board,mesh["PCB_"+k+"_Core_v"])
        footprints={foot_id(fp):fp for fp in group(board,"footprint")}
        connectors={}
        for ref in set(model.sources)&{"JI","JX","JF"}:
            connectors[ref]=component(footprints[model.refs[ref]],frame,model,ref)
        out[k]=dict(transform=frame,location_before_install=raw["loc"],size=dims,
                    active=k!="Sensor",layers=depth,holes=holes,connectors=connectors,validation=proof,
                    verification=dict(**planes,ipc=ipc,sheet=sheet),project=sha(REVIEW/k/(k+".kicad_pcb")))
    require(manifest(REVIEW)==old["files"],"modified sources")
    return out,models,tests


def nearest_axis(profile,pt,axis):
    longest=max(profile,key=lambda row:row[-1]-row[-2])
    offset=math.dist([p for i,p in enumerate(longest[:3]) if i!=axis],[p for i,p in enumerate(pt) if i!=axis])
    require(offset<TOL,"fastener offset")
    return longest


def posts(cards,native):
    report=[]
    for j in range(1,5):
        name="Head_Post"+str(j)
        axes=native["axes"]
        tube=axes[name]
        centre=tube[0][:2]
        screw=nearest_axis(axes[name+"_M2"],centre+[0.],2)
        require(abs(screw[3]-1.)<TOL,"unexpected shank")
        foot=axes[name+"_Foot"]
        shoulder=axes["Head_Bed"+str(j)+"_Upper"]
        tube_r=min(p[3] for p in tube)
        bore=min(p[3] for p in foot)
        seat=max(p[3] for p in foot)
        matches=[p for p in shoulder if math.dist(centre,p[:2])<TOL and abs(p[4]-min(r[4] for r in foot))<TOL]
        require(len(matches)==1 and matches[0][3]>seat,"unverified support")
        spacings={}
        for board in ("CPU","ISP"):
            holes=cards[board]["holes"]
            h=min(holes,key=lambda q:math.dist(q["xyz"][:2],centre))
            nearest_axis(axes[name+"_M2"],h["xyz"],2)
            spacings[board]=[h["key"],h["radius"],round(h["radius"]-screw[3],6)]
        span=min(p[-1]-p[-2] for p in tube)
        low=cards["ISP"]["verification"]["mask_bounds"]
        high=cards["CPU"]["verification"]["mask_bounds"]
        require(abs((high[2]-low[5])-span)<TOL and abs(tube[0][4]-low[5])<TOL,"standoff height")
        require(abs(high[5]-screw[5])<TOL and abs(foot[0][5]-low[2])<TOL,"clamping interfaces")
        overlap=min(screw[5],foot[0][5])-max(screw[4],foot[0][4])
        require(bore>screw[3] and overlap>0 and tube_r>screw[3],"revisit thread representation")
        dims=dict(axis=centre,standoff_mm=round(span,6),shank_radius=screw[3],bore=bore,
                  shank_gap=round(tube_r-screw[3],6),seat_gap=round(matches[0][3]-seat,6),
                  foot_radius=seat,shoulder_bore=matches[0][3],bore_overlap=round(overlap,6),
                  foot_height=round(foot[0][-1]-foot[0][-2],6),shoulder_depth=round(matches[0][-1]-matches[0][-2],6),
                  screw_contact_modelled=False,preload_N=None,threads=None)
        report.append(dict(post=j,boards=spacings,**dims))
    for b in ("CPU","ISP"):
        require(len({t["boards"][b][0] for t in report})==len(report),"duplicated seat")
    return report


def registration(holes,shape):
    for h in holes:
        if not all(shape[i]+h["radius"]<h["xyz"][i]<shape[i+3]-h["radius"] for i in (1,2)):
            raise ValueError("retired mounting outside CameraCore "+h["key"])


def camera(cards,native):
    box=native["parts"]["CameraCore"]["bounds"]
    drawing=read(MECH/"Camera/assembly.json")
    p=drawing["layout"]["layout"]
    size=[round(box[4]-box[1],6),round(box[5]-box[2],6),round(box[3]-box[0],6)]
    require(abs(p["width"]-size[0])<TOL and abs(p["core"]-size[2])<TOL,"camera outline mismatch")
    old=cards["Sensor"]
    for h in old["holes"]:
        bolts=[k for k in native["axes"] if k.startswith("Head_Prime_M14_")]
        key=min(bolts,key=lambda q:math.dist(native["axes"][q][0][1:3],h["xyz"][1:]))
        screw=nearest_axis(native["axes"][key],h["xyz"],0)
        h.update(retired_bolt=key,legacy_clearance_mm=round(h["radius"]-screw[3],7))
        require(not native["parts"][key]["active"],"incorrectly activated camera fastener")
    require(all(abs(v["gap"])<1.e-5 and abs(v["volume"])<1.e-6 for v in native["seats"].values()),"camera overlaps")
    require(len(native["seats"])==6 and len(set(h["retired_bolt"] for h in old["holes"]))==4,"camera fixtures incomplete")
    outside=[h["key"] for h in old["holes"] if not all(box[i]<=h["xyz"][i]<=box[i+3] for i in (1,2))]
    require(len(outside)==4,"revisit camera fit")
    return dict(active_bounds=box,active_size=size,retired_size=old["size"],outside=outside,
                sides=native["seats"],scale_verified=False,assigned_pins=None,
                rejected=negative("reuse retired holes",lambda:registration(old["holes"],box),"retired mounting outside CameraCore"))


def contacts(cards,native):
    table=[]
    for name,ref in SOCKETS.items():
        data=cards[name]["connectors"][ref]
        pads=data["pads"]
        tips=native["contacts"]["PCB_"+name+"_"+ref+"_Fingers"]
        expected=[0,0,-1 if name=="CPU" else 1]
        require(data["normal"]==expected and len(tips)==len(pads)==native["bridge"]["pins"],"socket orientation")
        grouping=sorted(pads,key=lambda a:a["xyz"][1])
        row=[]
        for pad,tip in zip(grouping,tips,strict=True):
            require(abs(pad["xyz"][1]-.5*(tip[1]+tip[4]))<TOL,"pad outside finger")
            row.append(dict(**pad,tip=tip))
        table.append(row)
    result=[]
    for i,(a,b) in enumerate(zip(*table,strict=True)):
        require(a["net"]==b["net"] and a["pin"]+b["pin"]==len(table[0])+1,"crossed contacts")
        result.append(dict(index=i,net=a["net"],JI=a["pin"],JX=b["pin"],CPU=a["tip"],ISP=b["tip"]))
    return result


def diagnostics(model,board,folder,electrical):
    endpoints=routes(model,board)
    records=diagnostic_links(model,folder,endpoints)
    issues={s:electrical[s] for s in ("erc","drc","unconnected","parity")}
    require(issues==read(REVIEW/"audit.json")["cards"][model.name]["issues"],"changed electrical diagnostics")
    require(len(records)==sum(issues["drc"].values()),"unaccounted warnings")
    return dict(issues=issues,segments=len(group(board,"segment")),vias=len(group(board,"via")),
                unverified_u1=len(model.pins["U1"]),endpoints=len(endpoints))


def trial(cli,root,sub,du,model,card,reference):
    name=model.name
    folder=root/sub
    copy_project(REVIEW/name,folder)
    pcb=folder/(name+".kicad_pcb")
    holes=deepcopy(card["holes"])
    if du:
        board=sexpdata.loads(pcb.read_text("utf8"))
        hole,=[q for q in group(board,"footprint") if foot_id(q)=="H2"]
        at=one(hole,"at")
        at[1]=round(at[1]+du,6)
        write(pcb,sexpdata.dumps(board))
        moved,=[row for row in holes if row["key"]=="H2"]
        moved["uv"]=[round(moved["uv"][0]+du,6),moved["uv"][1]]
        moved["xyz"]=world(card["transform"],moved["uv"])
    parsed=sexpdata.loads(pcb.read_text("utf8"))
    check=deepcopy(model)
    check.data["holes"]=[[*h["uv"],h["radius"]] for h in holes]
    verify_footprints(check,parsed)
    require(layers(check,parsed)==card["layers"],"stack changed")
    report=measure(cli,folder,name,"U1",refill=True,all_tracks=True)
    proof=diagnostics(check,parsed,folder,report)
    for k in ("values","nets","erc","drc","unconnected","parity"):
        require(report[k]==reference[k],"unexpected board edit "+k)
    require(compare_sheet(check,folder/"readback.xml")==card["verification"]["sheet"],"sheet drift")
    require(readback(cli,check,folder)==card["verification"]["ipc"],"bare terminals changed")
    require((sha(pcb)!=card["project"])==bool(du),"inactive injection or rollback")
    return dict(shift=du,holes=holes,project=sha(pcb),validation=proof)


def fcrun(python,root,*opts):
    native=Path(__file__).with_name("head_fit_native.py").resolve()
    env=dict(os.environ,PYTHONPATH=os.pathsep.join(str(ROOT/f) for f in ("scripts","cad")),
             PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",QT_QPA_PLATFORM="offscreen",PYTHONUTF8="1")
    subprocess.run([python,"-X","utf8",str(native),"--out",str(root),*opts],check=True,cwd=ROOT,env=env,
                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=900)


def exchange(cli,python,root,native,cards,models):
    cases={}
    for name,card in cards.items():
        cases[name]=dict(card=name,holes=card["holes"],project=card["project"],validation=card["validation"],shift=0.)
    cases["rerouted"]=changed_sensor(cli,root,models["Sensor"],cards["Sensor"])
    origin=measure(cli,root/"CPU","CPU","U1",refill=True,all_tracks=True)
    for label,du in [("offset",.25),("near",.10),("restored",0.)]:
        cases[label]=dict(card="CPU",**trial(cli,root,label,du,models["CPU"],cards["CPU"],origin))
    for case,report in cases.items():
        folder=root/case
        name=report["card"]
        dst=folder/(name+".step")
        require(not dst.exists(),"previous STEP")
        subprocess.run([cli,"pcb","export","step","--board-only","--user-origin","148.5x105mm","-o",
                        dst.name,name+".kicad_pcb"],cwd=folder,capture_output=True,check=True,timeout=105,
                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        require(sha(folder/(name+".kicad_pcb"))==report["project"],"board changed during exchange")
        report.update(path=dst.relative_to(root).as_posix(),sha=sha(dst))
    dump(root/"exchange.json",dict(source=native["file"],cases=cases))
    fcrun(python,root,"--steps")
    steps=read(root/"steps.json")
    require(set(steps["steps"])==set(cases),"missing STEP")
    for key,report in steps["steps"].items():
        spec=cases[key]
        for r in spec["holes"]:
            h=report["holes"][r["key"]]
            require(math.dist(h["xyz"],r["xyz"])<TOL,"STEP pose")
    require(steps["steps"]["CPU"]==steps["steps"]["restored"],"rollback misplaced")
    base,other=(steps["steps"][k] for k in ("Sensor","rerouted"))
    require(all(base[k]==other[k] for k in ("world","thickness","holes")),"reroute changed physical mount")
    return steps


def circular_intrusion(r,b,d):
    if d<=b-r:
        return 0.
    require(b>r>0 and b-r<d<b+r,"circle geometry")
    overlap=r*r*math.acos((d*d+r*r-b*b)/(2*d*r))+b*b*math.acos((d*d+b*b-r*r)/(2*d*b))
    overlap-=.5*math.sqrt((-d+r+b)*(d+r-b)*(d-r+b)*(d+r+b))
    return math.pi*r*r-overlap


def limits(steps):
    table=[]
    for name in ("CPU","offset","near","restored"):
        r=steps[name]
        t,s=(r["checks"][k] for k in ("H2","H4"))
        a,b=(r["holes"][k] for k in ("H2","H4"))
        span=math.dist(t["axis"],s["axis"])
        pitch=math.dist(a["xyz"],b["xyz"])
        slack=a["radius"]+b["radius"]-t["radius"]-s["radius"]-abs(span-pitch)
        exact=circular_intrusion(t["radius"],a["radius"],t["offset"])*r["thickness"]
        require(abs(exact-t["volume"])<1.e-6,"unexpected intrusion")
        require(all(x["margin"]>0 for k,x in r["checks"].items() if k!="H2"),"another hole drifted")
        table.append(dict(case=name,**t,pair_gap=round(slack,7),pair_span=round(span,6),pitch=round(pitch,6),
                          analytic_volume=round(exact,8),fixed_fit=t["margin"]>0))
    require([v["fixed_fit"] for v in table]==[True,False,True,True] and table[1]["pair_gap"]<0
            and 0<table[2]["margin"]<table[0]["margin"],"missing fixture witness")
    return table


def mapped(rows,table):
    by_key={r["key"]:r for r in rows}
    require(len(rows)==len(by_key)>0,"duplicate path key")
    edges={("CPU.JI."+str(p["JI"]),"ISP.JX."+str(p["JX"])) for p in table}
    edges|={(b,a) for a,b in edges}
    used=[]
    names=[]
    unique=set()
    for row in rows:
        seq=row["ordered_path"].split(" > ")
        require(row["basis"] in {"original","expanded"} and row["from"]==seq[0] and row["to"]==seq[-1] and len(seq)>2,
                "path endpoints")
        alias=row["alias_of"]
        if alias:
            require(alias in by_key and not by_key[alias]["alias_of"] and
                    by_key[alias]["ordered_path"]==row["ordered_path"],"broken alias")
            names.append([row["key"],alias])
        else:
            require(tuple(seq) not in unique,"undeclared duplicate")
            unique.add(tuple(seq))
        crossed=False
        for u,v in zip(seq,seq[1:]):
            if u.startswith(("CPU.JI.","ISP.JX.")) and v.startswith(("CPU.JI.","ISP.JX.")):
                require((u,v) in edges,"wrong bridge link "+u+" "+v)
                crossed=True
        if crossed:
            used.append(row["key"])
    return dict(rows=len(rows),original=sum(r["basis"]=="original" and not r["alias_of"] for r in rows),
                new=sum(r["basis"]=="expanded" and not r["alias_of"] for r in rows),
                unique=len(unique),aliases=names,crossing=used)


def paths(table):
    src=COMPUTE/"peripherals/paths.csv"
    with src.open(encoding="utf-8-sig") as fp:
        rows=list(csv.DictReader(fp))
    result=mapped(rows,table)
    require(result["crossing"] and result["aliases"],"path dependencies not exercised")
    result["source"]=sha(src)
    rogue=[{**p,"JX":p["JI"]} for p in table]
    result["reversed"]=negative("straight pin numbering",lambda:mapped(rows,rogue),"wrong bridge link")
    miss=deepcopy(rows)
    next(r for r in miss if r["alias_of"])["alias_of"]="absent"
    result["missing"]=negative("missing alias",lambda:mapped(miss,table),"broken alias")
    return result


def link_power(out,table,native,flex,case):
    from spice import Pair
    from head_flex import verified_ends
    verified_ends(case["contacts"],len(table))
    n=native["bridge"]["pins"]
    require(len(table)==n and [t["index"] for t in table]==list(range(n)),"conductor identity")
    feed=[v["index"] for v in table if v["net"]=="HEAD_5V"]
    ground=[v["index"] for v in table if v["net"]=="GND"]
    require(len(feed)>1 and ground,"unmapped power group")
    foil=native["bridge"]["gauges"][1]
    sample=flex["variants"]["candidate"]
    rho=1.7241e-8
    per=rho*1000*sample["equivalent_length"]/(foil*flex["width"])
    supply=Pair(out/"spice")
    report={}
    for tag,pins in (("full",feed),("lost_stripe",feed[1:]),("restored",feed)):
        deck=["JI to JX local copper slope","Iref 0 source 1"]
        deck.extend(f"Rp{n} source far {per:.14g}" for n in pins)
        deck.extend(f"Rg{n} far 0 {per:.14g}" for n in ground)
        deck.extend([".save v(source) v(far)",".op",".end"])
        answer=supply.run(tag,"\n".join(deck),["v(source)","v(far)"])
        loop=answer["v(source)"][0]
        ret=answer["v(far)"][0]
        req=per/len(pins)+per/len(ground)
        require(abs(req-loop)<1.e-9 and abs(ret-per/len(ground))<1.e-9,"copper network mismatch")
        report[tag]=dict(feed=[table[p]["JI"] for p in pins],round_trip_mOhm=round(loop*1000,6),
                         outgoing_mOhm=round((loop-ret)*1000,6),return_mOhm=round(ret*1000,6))
    supply.finish()
    require(report["full"]==report["restored"] and report["full"]["round_trip_mOhm"]<report["lost_stripe"]["round_trip_mOhm"],
            "missing conductor fault")
    return dict(engine=supply.setup["cli"],embedded=supply.setup["shared"],rho_ohm_m=rho,section_mm=[flex["width"],foil],
                stripe_mOhm=round(per*1000,6),returns=[table[p]["JI"] for p in ground],
                sensitivity=report,actual_current_A=None,contact_ohm=None,temperature_C=20,
                scope="Unit-current DC slope for uniform copper with ideal equal sharing. No contacts, boards, load rating or tolerance.")


def changed_sensor(cli,root,model,card):
    path=root/"rerouted"
    copy_project(ROUTING/"Sensor",path)
    boardfile=path/"Sensor.kicad_pcb"
    pcb=sexpdata.loads(boardfile.read_text("utf8"))
    require(sha(boardfile)!=card["project"],"unchanged routing candidate")
    depth=layers(model,pcb)
    verify_footprints(model,pcb)
    proof=measure(cli,path,"Sensor","U1",refill=True,all_tracks=True)
    from head_geometry import conductors
    from head_hdi import stacking
    earlier=read(ROUTING/"routing.json")["checks"]
    compare={**earlier["drc"]["warnings"]}
    joined=stacking(conductors(pcb,model.layers)[1],read(path/"drc.json"))
    compare["warning.holes_co_located"]=joined["reported_pairs"]
    require(joined=={**earlier["second_run"],"reported_pairs":joined["reported_pairs"]},"unverified layer joins")
    require(proof["drc"]==compare and not earlier["drc"]["errors"] and not proof["unconnected"] and
            not proof["parity"] and not proof["erc"] and depth==card["layers"],"candidate routing diagnostics")
    require(compare_sheet(model,path/"readback.xml")==card["verification"]["sheet"],"routing sheet changed")
    require(readback(cli,model,path)==card["verification"]["ipc"],"routing moved terminal")
    return dict(card="Sensor",holes=card["holes"],project=sha(boardfile),shift=0.,validation=dict(drc=proof["drc"],layers=depth,columns=joined))


def capacitors(root,cards,scene,model):
    before=Layout(inputs()["CPU"])
    frame=cards["CPU"]["transform"]
    arrays={}
    groups={key:scene["PCB_CPU_Set_B_"+suffix].decompose() for key,suffix in
            (("Body","C_Case_Pattern"),("Ends","C_Cap_Pattern"),("Joint","joint_Wet_Pattern"))}
    require(len(groups["Ends"])==2*len(groups["Body"]),"original capacitor terminals")
    parts={}
    summary={}
    def centre(m):
        bb=np.array(m.bounding_box())
        return (bb[:3]+bb[3:])/2
    for ref in ("C362","C363"):
        prior=before.sources[ref]
        after=model.sources[ref]
        def anchor(c):
            return np.array(world(frame,[c["u"],c["v"]],-.5*model.thickness))
        start,end=anchor(prior),anchor(after)
        offset=end-start
        require(TOL<np.linalg.norm(offset)<.02,"unexpected end movement")
        parts[ref]={}
        for name,objects in groups.items():
            found=[m for m in objects if abs(centre(m)[0]-start[0])<TOL and abs(centre(m)[1]-start[1])<.30]
            require(len(found)==(1 if name=="Body" else 2),"capacitor geometry "+ref+name)
            for idx,p in enumerate(sorted(found,key=lambda m:centre(m)[1])):
                key=ref+"_"+name+str(idx+1)
                if name=="Joint":
                    for mode,component in (("original",before),("placed",model)):
                        pads=[world(frame,[q["x"],q["y"]]) for q in component.pins[ref]]
                        pt=p if mode=="original" else p.translate(offset)
                        require(min(math.dist(centre(pt)[:2],a[:2]) for a in pads)<TOL,"wet pattern position")
                next_part=p.translate(offset)
                store=next_part.to_mesh64()
                arrays[key+"_v"]=store.vert_properties[:,:3]
                arrays[key+"_f"]=store.tri_verts
                parts[ref][key]=(p,next_part)
        summary[ref]=dict(initial=start.tolist(),mounted=end.tolist(),delta=np.round(offset,7).tolist(),
                          shapes=list(parts[ref]),face="B.Cu",value=after["label"])
    gaps=[]
    for state in (0,1):
        groups2=[[v[state] for k,v in parts[ref].items() if "Joint" not in k] for ref in ("C362","C363")]
        gaps.append(round(min(p.min_gap(q,1.) for p in groups2[0] for q in groups2[1]),6))
    ref=read(REVIEW/"audit.json")["spacing"]
    require(all(abs(d-ref[k]["pair_gap_mm"])<TOL for d,k in zip(gaps,("baseline","selected"))),"package gap from model")
    np.savez(root/"caps.npz",**arrays)
    return dict(parts=summary,gap_mm=gaps,scope="Only the two changed packages and their joints are advanced in this local review.")



def closure(root,native,cards,models,tests,exchange_result,python):
    from head_flex import assemblies,access,scan,insertion,guided_path,manifold,split,continuity,verified_ends
    from importlib.metadata import version
    steps=exchange_result["steps"]
    flex=exchange_result["flex"]
    table=contacts(cards,native)
    with np.load(root/"native/native.npz") as base,np.load(root/"alternates.npz") as options:
        scene=assemblies(native,base)
        results,faults=scan(native,base,scene,options,flex)
        caps=capacitors(root,cards,scene,models["CPU"])
    with np.load(root/"hands.npz") as hands:
        assembly=access(native,scene,hands)
    with np.load(root/"feed.npz") as sweep:
        guide=guided_path(scene,sweep,exchange_result["feed"])
    straight=insertion(scene,native)
    fcrun(python,root,"--review")
    reopened=read(root/"reopened.json")
    with np.load(root/"reopen.npz") as mesh:
        lanes=split(manifold(mesh,"strip"))
    second={}
    for name,ref in SOCKETS.items():
        key="PCB_"+name+"_"+ref+"_Fingers"
        second[name]=continuity(lanes,split(scene[key]),list(range(len(table))))
    verified_ends(second,len(table))
    require(second==results["candidate"]["contacts"],"different reopened contact")
    for ref,q in caps["parts"].items():
        for name in q["shapes"]:
            box=reopened[name]
            require(abs((box[0]+box[3])/2-q["mounted"][0])<TOL,"moved capacitor "+ref)
    delta=min(b[0]-a[3] for j,b in reopened.items() if j.startswith("C363_Ends")
              for i,a in reopened.items() if i.startswith("C362_Ends"))
    require(abs(delta-caps["gap_mm"][1])<TOL,"reopened capacitor spacing")
    exchange_cases=read(root/"exchange.json")["cases"]
    arithmetic=limits(steps)
    power=link_power(root,table,native,flex,results["candidate"])
    decisions=paths(table)
    inspect_data={k:dict(project=q["project"],readback=q["validation"],**v) for k,v in steps.items()
                  for q in [exchange_cases[k]]}
    arms=posts(cards,native)
    cam=camera(cards,native)
    def armcheck(q):
        require(q["margin"]>0 and q["volume"]<=1.e-7,"fixed shank conflict")
    errors=list(tests)+faults+[cam["rejected"],decisions["reversed"],decisions["missing"]]
    errors.append(negative("H2 shifted towards H4",lambda:armcheck(arithmetic[1]),"fixed shank conflict"))
    armcheck(arithmetic[-1])
    for k,v in flex["variants"].items():
        if k not in ("candidate","facing"):
            del v["stations"]
    def nominal(conn):
        finger=conn[0]["CPU"]
        need=flex["width"]-(finger[4]-finger[1])
        require(need>0,"wider spring than copper")
        return round(need/2,6)
    tests_scope=dict(assembly_complete=False,measured=False,production=False,tools="local swept envelopes only",
                     static_fixed="Wuerth PURE.flex 1 or 2 conductor layers, individual bends <=90 deg. Screen only.",
                     clearance="Bounds-filtered triangulated scene near the bridge and four posts. Board masks and copper details excluded.",
                     bend_rule_multiplier=10,dynamic_reference_multiplier=100,
                     hand_release=False,grip_assumes_stiffener=False)
    sources={k:sha(p) for k,p in {"evidence":MECH/"stack.json","review":REVIEW/"audit.json",
             "routing":ROUTING/"routing.json","signal":ROUTING/"signal.json","paths":COMPUTE/"peripherals/paths.csv"}.items()}
    require(digest_matches(native) and sources["paths"]==decisions["source"],"input drift")
    return dict(scope=tests_scope,inputs=sources,source_fc=native["file"],freecad=native["version"],
                kicad=read(REVIEW/"audit.json")["kicad"],manifold=version("manifold3d"),scene=sorted(scene),
                cards=cards,posts=arms,camera=cam,drill=arithmetic,exchange=inspect_data,review_bounds=reopened,
                registration=caps,bridge=native["bridge"],pairs=table,paths=decisions,nominal_centre_allowance_mm=nominal(table),
                old_profile=flex["variants"]["facing"]["stations"],geometry=flex,flex_checks=results,
                after_reopen=second,tool=assembly,hand=exchange_result["hands"],straight=straight,guide=guide,power=power,
                negatives=errors,ready_to_fabricate=False)


def digest_matches(native):
    from hashlib import file_digest
    with MASTER.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()==native["file"]==read(MECH/"stack.json")["check"]["sha"]


def comparable(data):
    copy=deepcopy(data)
    reread=copy["exchange"]["rerouted"]["readback"]
    reported=reread["columns"].pop("reported_pairs")
    require(reread["drc"].pop("warning.holes_co_located")==reported and reported>=reread["columns"]["stacked_sites"],
            "unexplained reroute report")
    return copy


def generate(root,cli,python,verify):
    import shutil
    work=root/"work"
    work.mkdir(parents=True,exist_ok=False)
    fcrun(python,work/"native")
    native=read(work/"native/native.json")
    require(sha(work/"native/native.npz")==native["mesh_sha"] and digest_matches(native),"native evidence changed")
    with np.load(work/"native/native.npz") as mesh:
        cards,models,tests=inspect_cards(cli,work,native,mesh)
    exchange_result=exchange(cli,python,work,native,cards,models)
    report=closure(work,native,cards,models,tests,exchange_result,python)
    deliver=root/"head-fit"
    deliver.mkdir()
    dump(deliver/"fit.json",report)
    file="HeadFit.FCStd"
    shutil.copyfile(work/file,deliver/file)
    require(sha(work/file)==sha(deliver/file),"changed review copy")
    if verify:
        prior=read(STUDY/"fit.json")
        require(comparable(prior)==comparable(read(deliver/"fit.json")),"updated fit evidence")
    print("H2",report["drill"][1]["volume"],"mm3. Spring ends",sum(x["count"] for x in report["after_reopen"].values()),
          "Readback",len(report["review_bounds"]),"parts. Production release",report["ready_to_fabricate"])


def main():
    import shutil
    a=argparse.ArgumentParser()
    a.add_argument("--cli",default=os.environ.get("KICAD_CLI") or shutil.which("kicad-cli"))
    a.add_argument("--freecad",default=os.environ.get("BENI_FREECAD_PYTHON"))
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--check",action="store_true")
    o=a.parse_args()
    require(o.cli and Path(o.cli).is_file(),"set KICAD_CLI")
    require(o.freecad and Path(o.freecad).is_file(),"set BENI_FREECAD_PYTHON")
    require(not o.out.exists(),"new output path required")
    generate(o.out.resolve(),Path(o.cli).resolve(),Path(o.freecad).resolve(),o.check)


if __name__=="__main__":
    main()
