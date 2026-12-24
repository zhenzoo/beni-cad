from __future__ import annotations
import math
import json
import numpy as np
import skia as sk
from stage_mesh import ASSETS,WORK,ROOT,read,digest,map_points,ensure,cv2
from exhibits import Inserts,DATA,HERE
from studio_render import tr
from archive_battery import HISTORY,BACK,FOAM,TAB,NOSE,BAY,BLADES,LEAVES,EARLY,PICKS,BRIDGES
from pack_profile import VIEWS,LATCH_TRAVEL,compare,HEIGHT,GRIP_WIDTH,COVER

CONTACTS=WORK/"battery-contacts.npz"
POWER=WORK/"battery-power.npz"
LAYOUT=ROOT/"cad/mfg_parts/gauge_4s.json"
DISPLACE=np.array([-11.85,0.,-4.05])
SPINE="BMS_Substrate"


def sources():
    return [HISTORY,CONTACTS,POWER,LAYOUT,*(HERE/f"{f}.py" for f in ("battery_geometry","archive_battery",
        "solve_power","solve_battery","solve_leg","archive_leg")),*(ROOT/"cad"/f"{f}.py" for f in
        ("mod_battery","pack_cells","pack_bus","pack_shell","pack_profile","params")),
        *(ROOT/"scripts"/f"{f}.py" for f in ("pack_lock","pack_solver","pack_circuit","layout_pack","native_bay","pack_clearance"))]


def install(g):
    adds=Inserts(g)
    with np.load(HISTORY) as archive,np.load(CONTACTS) as cad,np.load(POWER) as power:
        history=g.history=json.loads(str(archive["meta"]))
        rec=g.cc=json.loads(str(cad["summary"]))
        field=g.pwr=json.loads(str(power["summary"]))
        ensure(rec["sha256"]==field["cad"]==digest(HISTORY) and digest(LAYOUT)==field["layout"],"stale studies")
        c=history["9"]
        ensure(c["face"]["width"]==COVER,"width")
        for a,b in zip(c["face"]["datum"],compare(),strict=True):
            ensure(a["source"]==b["source"] and a["model_minus_projection"]==b["model_minus_projection"],"reference")
            ensure(a["apparent"].keys()==b["apparent"].keys() and all(abs(v-b["apparent"][k])<1.e-9 for k,v in a["apparent"].items()),"calibration")
        ensure(not c["protection"]["hits"] and len(c["protection"]["contacts"])==9,"pack protection")
        ensure(len(rec["withdrawn"])==len(c["fit_outer"]["withdrawal_mm"])==14 and len(rec["terminal_mm"])==9,"contacts")
        ensure(rec["turned_mm3"]>0. and rec["reverse_leaves_mm"]>0. and rec["misplug_mm3"]>0.,"keying")
        for key in ("fit_inside","fit_contact","fit_outer"):
            ensure(not c[key]["hits"],key)
        raw=archive["ep2"]
        g.photo=sk.Image.fromarray(cv2.cvtColor(raw,cv2.COLOR_BGR2RGBA),colorType=sk.kRGBA_8888_ColorType)
        ensure(raw.std()>13 and np.asarray(g.photo)[:,:,:3].std()>13,"no EP2")
        pose=g.origins[g.lookup[BACK]]@tr(*DISPLACE)
        offset=g.pack_base=pose[:3,3]
        ensure(np.max(abs(pose[:3,:3]-np.eye(3)))<1.e-6,"bay orientation")
        for k in (BACK,NOSE,TAB,LEAVES,*PICKS,FOAM):
            v=archive["9_"+k+"_v"]+offset
            err=np.max(abs(g.bounds[g.lookup[k]]-[v.min(0),v.max(0)]))
            ensure(err<.035,(k,err))
        g.old_width=np.ptp(archive["0_"+TAB+"_v"][:,1]).item()
        ensure(abs(g.old_width-72.4)<.01 and abs(c["fit_outer"]["dimensions_mm"][1]-GRIP_WIDTH)<.001,"overall")
        for n,group in [(0,EARLY),(6,(*PICKS,*BRIDGES)),(8,(FOAM,)),(9,(BAY,))]:
            for name in group:
                tag=f"{n}_{name}"
                adds.add("sample_"+tag,name,archive[tag+"_v"],archive[tag+"_i"],pose=pose)
        refs={"inverted":NOSE,"press0":TAB,"press10":TAB,"misplug":BLADES,"overlap6_1":PICKS[0],"overlap6_14":PICKS[1]}
        refs.update({f"probe{i}":"Cell_1_Cap" for i in range(16)})
        for tag,source in refs.items():
            adds.add("probe_"+tag,source,cad[tag+"_v"],cad[tag+"_i"],pose=pose)
        b=read(LAYOUT)
        g.via_pair=[(-v["x"],v["y"]) for v in b["vias"] if v["net"]=="MC"]
        ensure(len(g.via_pair)==2,"MC indication")
        g.mc_ends=[v["ref"]+"."+str(v["pin"]) for v in b["pads"] if v["net"]=="MC"]
        ensure(set(g.mc_ends)=={"R40.1","U1.19"},"MC endpoints")
        for name in ["Q2","U1","U2"]:
            part=next(p for p in b["parts"] if p["ref"]==name)
            model=g.centers[g.lookup["BMS_"+name]]
            ensure(np.max(np.abs([model[1]+part["u"],model[2]-offset[2]-2.-part["v"]]))<.035,"circuit axes")
        live=power["plus"]
        ensure(len(live)==sum(field["planes"]) and abs(live[:,3].max()-field["plus_mV"])<1.e-5,"field limits")
        step=field["grid"][-1]["pitch_mm"]
        for plane in range(6):
            mask=live[:,0]==plane
            selected=live[mask,1:]
            key="BMS_Foil"+str(plane+1)
            base=g.centers[g.lookup[key]]
            points=np.zeros((len(selected),3))
            points[:,0]=base[0]-.04
            points[:,1]=-selected[:,0]
            points[:,2]=offset[2]+2.+selected[:,1]
            vertices=points[:,None,:]+np.array([[0.,-.5,-.5],[0.,-.5,.5],[0.,.5,.5],[0.,.5,-.5]])*step
            vertices=vertices.reshape(-1,3)
            normals=np.zeros_like(vertices)
            normals[:,0]=-1.
            indices=np.arange(len(points))[:,None]*4+np.array([0,1,2,2,3,0])
            adds.add(f"volts_{plane+1}",key,vertices,indices,pose=np.eye(4),normals=normals)
            adds.extra[-1][4][:,6]=np.repeat(selected[:,2]/field["plus_mV"],4)
    adds.apply()
    i=g.lookup[BACK]
    s,v=g.vertex_span[i]
    part=g.v[s:v]
    x=part[:,0]
    triangles=g.commands[i]
    tri=g.index[triangles[2]:triangles[2]+triangles[0]].reshape(-1,3)-s
    plane=tri[np.ptp(x[tri],axis=1)<.005]
    pts=np.unique(plane[np.max(x[plane],axis=1)<x.min()+.005])
    ensure(len(pts)>18 and part[pts,3].max()<-.97 and np.ptp(part[pts,2])>60.,"front surface")
    part[pts,3:6]=[-1.,0.,0.]


def review(g):
    h=g.history
    r=g.cc
    curr=h["9"]
    v=g.pwr
    estimate=v["model"]["modeled_sum_mohm"]
    ensure(abs(v["at_8A"]["heat_W"]-8.**2*estimate*.001)<1.e-8,"load")
    ensure(abs(v["release"]["min_release_clearance_mm"]-.1)<1.e-8,"clearance")
    ensure(r["tests"]["9"]==[] and len(r["tests"]["6"])==2 and r["probe_count"]==16,"window")
    ensure(len(v["unplugged"])>0 and v["timing"]["normal"]["prohibited"]=="unsat","logic")
    center=np.array(g.centers[g.lookup[SPINE]])
    return dict(ep2=h["video"],gauges=compare(),overall_mm=[g.old_width,GRIP_WIDTH],face_mm=COVER,
        versions={k:h[k]["revision"] for k in ("0","6","8","9")},pack_count=curr["parts"],mounted=g.modules.tolist().count(2),
        pairs={s:curr["fit_"+s]["pairs"] for s in ("outer","inside","contact")},
        circuit={k:curr["schematic"][k] for k in ("parts","nets","lands","vias","foil_layers")},
        contacts=r,power=v,board_axes=[-1,1],board_center_mm=center.tolist(),relative_to_hip_mm=DISPLACE.tolist())
