import argparse
import sys
import json
import math
from candidate_mesh import read_module,WORK,App
from native_bay import bbound,overlap,intrusion,shift
from pack_cells import *


def run(job):
    doc,meta=read_module(job)
    objects={p["id"]:doc.getObject(p["id"]).Shape for p in meta["parts"]}
    parts={p["id"]:p for p in meta["parts"]}
    bounds={k:bbound(q) for k,q in objects.items()}
    def touch(k,v):
        p=objects[k] if isinstance(k,str) else k
        q=objects[v] if isinstance(v,str) else v
        return p.distToShape(q)[0]
    pins=sorted(objects["Battery_9Pin_Female_Contacts"].Solids,key=lambda s:s.CenterOfMass.y)
    tails=objects["BMS_Tails"].Solids
    contacts=[]
    probs=[]
    for i,y in enumerate(CONTACT_Y):
        key=f"Battery_Link_{i+1:02d}"
        tail=min(tails,key=lambda o:math.hypot(o.CenterOfMass.y-y,o.CenterOfMass.z-ORIGIN.z-27.15))
        row=dict(ident=key,to_contact_mm=touch(key,pins[i]),to_pad_mm=touch(key,tail),
                 adjacent_mm=min(touch(key,k) for j,k in enumerate(pins) if abs(i-j)==1))
        if max(row["to_contact_mm"],row["to_pad_mm"])>.0001 or row["adjacent_mm"]<.5:probs.append(row)
        contacts.append(row)
    cap_window=[]
    blockers=[]
    for i,(x,y,s) in enumerate(CELLS):
        for j in range(4):
            a=math.radians(45+j*90)
            v=ORIGIN+V(x+5.46*math.cos(a),y+5.46*math.sin(a),s*31.22)
            probe=Part.makeCylinder(.38,2.43,v,Z*s)
            bb=bbound(probe)
            for name in objects:
                if overlap(bb,bounds[name])<=1.e-5:continue
                q=objects[name]
                if q.common(probe).Volume>1.e-5:blockers.append([i,j,name])
            cap_window.append(probe)
    def ring_present(items):
        return [name for i,(x,y,s) in enumerate(CELLS) for name in [f"Cell_{i+1}_Collar"]
                 if name not in items or not items[name].isInside(ORIGIN+V(x+7.5,y,s*32.37),1e-6,True)]
    rings=ring_present(objects)
    missing=ring_present({k:v for k,v in objects.items() if k!="Cell_3_Collar"})
    bad_lid=Part.makeCylinder(6.39,.57,ORIGIN+V(XA,YT,33.01))
    occluded=[n for n,p in enumerate(cap_window) if bad_lid.common(p).Volume>1.e-5]
    hole=drill(49.28,51.1,0,23.92,.892)
    hole.translate(ORIGIN)
    port=hole.common(objects["Battery_Pack_Nose"]).Volume
    miswire=intrusion(shift(objects["Battery_Link_01"],z=1.67),objects["Battery_Pack_Housing"])[0]
    moved=shift(objects["Battery_Pack_Nose"],-.62,.34)
    jammed=intrusion(moved,objects["Conn_Battery_9Pin_Receptacle"])[0]
    if blockers or rings or port>.00001:probs.append(["vent",blockers,rings,port])
    if missing!=["Cell_3_Collar"] or len(occluded)!=4 or miswire<1e-5 or jammed<1e-5:probs.append(["negative",missing,occluded,miswire,jammed])
    for i in range(1,5):
        key=f"Cell_{i}_"
        for role,net in [("Cap",i),("Can",i-1)]:
            if touch(key+role,f"Pack_Bridge_B{net}")>.0001:probs.append((key,role,net))
    for name in [k for k in objects if k.startswith(("Pack_","Cell_","Battery_Port_"))]:
        for k in parts[name]["mating_targets"]:
            gap=touch(name,k)
            if gap>.0001:probs.append([name,k,"gap",round(gap,5)])
    test=dict(negative_ring=missing,blocked=occluded,clipped_flex_mm3=miswire,cover_shift_mm3=jammed)
    b=dict(source=meta["sha256"],thermal_openings=len(cap_window),sections_checked="0.76 mm diameter through cap only, no fluid or thermal performance",
           window_obstacles=blockers,port_test=port,contacts=contacts,
           key_to_switch=touch("BMS_S1_Key","Battery_Key_Diaphragm"),negative=test,hits=probs)
    if b["key_to_switch"]>.0001:probs.append("switch")
    print("Voids",len(blockers),port,test,"gaps",probs,flush=True)
    (WORK/job/"protection.json").write_text(json.dumps(b,indent=1),encoding="utf8")
    App.closeDocument(doc.Name)
    if probs:raise SystemExit(1)


if __name__=="__main__":
    run(sys.argv[1])
