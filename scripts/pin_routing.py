from pathlib import Path
import numpy as np
import json,sys,math
import copy
from drive_fit import WORK
from rig_motion import motion_frames,xyz,cast
from kinematics import STAND_HIP,STAND_KNEE
from shapely.geometry import Point,Polygon,LineString
from itertools import combinations

POWER=("VM","GND","A","B")


def validate(doc,side="Left"):
    parts={p["id"]:p for p in doc["parts"]}
    boards=doc["pcbs"]["boards"]
    status=[]
    if side not in ("Left","Right"):raise ValueError(side)
    handed=1 if side=="Left" else -1
    frames=motion_frames(STAND_HIP,STAND_KNEE,None,0,handed)
    for harness in ["HIP","KNEE"]:frames["loom_"+side[0]+"_"+harness]=np.eye(4)
    def part(tag):
        return parts[tag+"_"+side]
    def point(tag,key):
        r=part(tag)
        return xyz(frames[r["motion"]],r["detail"][key])
    def require(rule,item):
        if not rule:status.append(item)
    routes={}
    reported=[]
    for role in ("Hip","Knee","Wheel"):
        d=boards[role+"_ESC_Substrate_"+side]
        for sig in POWER+tuple("UVW"):
            key=role+("_Phase_" if role!="Wheel" else "_Power_") if sig in ("U","V","W") else (role+"_Drop_" if role!="Wheel" else "Shin_Harness_")
            name=key+sig
            require(part(name)["detail"]["net"]==sig,"mismatched net "+name)
            p=next(v for v in d["pads"] if v["net"]==sig and v["ref"]==("J2" if sig in ("U","V","W") else "J1"))
            coord="end" if "Drop" in key else "start"
            q=point(name,coord)
            m=np.linalg.inv(frames[d["motion"]])
            loc=xyz(m,q)-np.array(d["origin_local_mm"])
            tolerance=(p["w"]/2-abs(loc[0]-p["x"]),p["h"]/2-abs(loc[2]-p["y"]))
            edge=min(tolerance)-part(name)["detail"]["core_mm"]*.5
            require(edge>-.001,"pad edge "+name)
            reported.append((name,round(float(edge),3)))
            if coord=="end":
                require(abs(loc[1]+handed*1.30)<.0001,"solder distance "+name)
            if key=="Knee_Phase_":
                require(np.linalg.norm(loc[[0,2]]-d["plated_feedthrough"]["UVW".index(sig)])<.002,"phase post "+name)
    pcb=boards["Knee_ESC_Substrate_"+side]
    for sig in POWER:
        p=pcb["spindle_feed"][sig]
        via=p["via"]
        require(any(q["net"]==sig and [q["x"],q["y"]]==via for q in pcb["vias"]),"swapped via "+sig)
        pad=Point(via).buffer(.145)
        require(any(q["net"]==sig and q["layer"]==5 and Polygon(q["boundary"],q["cutouts"]).covers(pad) for q in pcb["copper"]),"L6 tap "+sig)
        q=np.array(p["target"])
        routes[sig]=LineString([via,q[[0,2]]]).buffer(p["width_mm"]*.5)
        name="Knee_Pass_"+sig
        require(part(name)["detail"]["net"]==sig,"wire net "+sig)
        require(np.linalg.norm(q*[1,handed,1]-part(name)["detail"]["start"])<1.e-4,"backplane joint "+sig)
        x=point(name,"end")
        if "winding_interconnect" in pcb:
            from roll_path import CENTERS,TAPS,BASE,RI,RO,LENGTH,COPPER,ENTRIES
            from kinematics import turn,L1
            spec=pcb["winding_interconnect"]
            require(spec["span"]==LENGTH,"section length")
            a=part("Knee_Spool_"+sig)
            w=dict(spec["tracks"])[sig]
            spec_layer=a["detail"]["layer"]
            low,high=a["detail"]["bands"][0]
            require(abs(spec_layer[1]-spec_layer[0]-COPPER)<1.e-7 and abs(high-low-w)<1.e-7,"foil "+sig)
            marker=LENGTH*COPPER*w
            require(a["detail"]["net"]==sig and (abs(a["volume_mm3"]-marker)<.002 or a["volume_mm3"]==round(marker,1)),"winding "+sig)
            ref=[-L1+RO+.506,handed*CENTERS[sig],ENTRIES[sig]]
            require(np.linalg.norm(x-xyz(frames["thigh"],ref))<.0001,"stationary landing "+sig)
            x,z=turn((RI,0.),BASE+TAPS[sig][0]/RI)
            line="Shin_Tail_"+sig
            require(np.linalg.norm(point(line,"start")-xyz(frames["shin"],[x,handed*(12.345-24.),z]))<.0001,"rotating landing "+sig)
            x=point(line,"end")
            for side_tag in ["Knee_Terminal_A","Knee_Terminal_B"]:
                expected=[p[0] for p in spec["tracks"]]
                require(part(side_tag)["detail"]["net_to_solid"]==expected,side_tag+" fanout")
                require(part(side_tag+"_Pad")["detail"]["net_to_solid"]==expected,side_tag+" solder order")
        require(np.linalg.norm(x-point("Shin_Harness_"+sig,"end"))<1.e-4,"axle end "+sig)
    for a,b in combinations(POWER,2):
        require(routes[a].distance(routes[b])>.08,"backplane bridge "+a+" "+b)
    terminal=boards["Wheel_Star_Laminate_"+side]
    assigned=[]
    for i,net in enumerate("UVW"):
        px=part("Wheel_Power_"+net)["detail"]["end"]
        p=next(t for t in terminal["pads"] if t["ref"]=="J" and t["pin"]==i+1)
        require(p["net"]==net,"motor phases "+net)
        require(math.dist((p["x"],p["y"]+terminal["origin_local_mm"][2]),(px[0],px[2]))<.01,"wire landing "+net)
        pins=net
        for j,n in enumerate(terminal["order"][i]):
            assigned.append(n)
            s=sorted([t for t in terminal["pads"] if t["ref"]=="M"+str(n+1)],key=lambda t:t["pin"])
            require(len(s)==2,"winding poles "+str(n))
            if len(s)!=2:continue
            code=terminal["polarity"][n]
            require(code.upper()=="ABC"[i],"wrong phase "+str(n))
            if code.islower():s=s[::-1]
            goal=net+str(j+1) if j!=3 else "N"
            require(s[0]["net"]==pins and s[1]["net"]==goal,"broken winding "+str(n))
            pins=goal
    require(sorted(assigned)==list(range(12)),"incomplete stator")
    return status,reported


def test(job):
    data=json.loads((WORK/job/"assembly.json").read_text("utf8"))
    status,reported=validate(data)
    contact=WORK/job/"native_contact.json"
    if "winding_interconnect" in data["pcbs"]["boards"]["Knee_ESC_Substrate_Left"]:
        physical=json.loads(contact.read_text("utf8"))
        if physical["sha256"]!=data["sha256"] or physical["issues"]:raise ValueError("CAD foil mismatch")
        from roll_path import LENGTH,TRACKS,COPPER
        for key,width in TRACKS:
            if abs(physical["conductor"][key]["cad_mm3"]-LENGTH*COPPER*width)>.002:
                raise ValueError(("foil readback",key))
    mutations={}
    board="Wheel_Star_Laminate_Left"
    faults=["open","plug","polarity","bridge"]
    if "winding_interconnect" in data["pcbs"]["boards"]["Knee_ESC_Substrate_Left"]:faults.append("crossed cable")
    for case in faults:
        fake=copy.deepcopy(data)
        f=fake["pcbs"]["boards"]
        if case=="open":
            f[board]["pads"][1]["net"]="detached"
        elif case=="plug":
            pads=f["Hip_ESC_Substrate_Left"]["pads"]
            h=[p for p in pads if p["ref"]=="J1" and p["net"] in ("A","B")]
            h[0]["net"],h[1]["net"]=h[1]["net"],h[0]["net"]
        elif case=="polarity":
            f[board]["phase_posts"][0]["net"]="V"
            f[board]["pads"][0]["net"]="V"
        elif case=="bridge":
            f["Knee_ESC_Substrate_Left"]["spindle_feed"]["A"]["via"]=[-6.2,10.6]
        elif case=="crossed cable":
            part=next(p for p in fake["parts"] if p["id"]=="Knee_Terminal_B_Pad_Left")
            order=part["detail"]["net_to_solid"]
            order[1],order[2]=order[2],order[1]
        assert fake!=data
        result,_=validate(fake)
        mutations[case]=sorted(set(result)-set(status))
        assert mutations[case]
    report=dict(source=data["sha256"],scope="Left, neutral angle, design routing and contacts",issues=status,edge_margin_mm=dict(reported),counterexamples=mutations)
    (WORK/job/"pin_routing.json").write_text(json.dumps(report,indent=2),"utf8")
    print(report)
    if status:raise SystemExit(2)


if __name__=="__main__":
    test(sys.argv[1])
