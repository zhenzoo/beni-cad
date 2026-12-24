import argparse
import json
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
sys.path.insert(0,str(ROOT/"cad"))
import FreeCAD as App
from shop import V
from roll_path import TRACKS,COPPER,LENGTH


def check(job):
    path=WORK/job
    meta=json.loads((path/"assembly.json").read_text("utf8"))
    native=path/"assembly.FCStd"
    if hashlib.sha256(native.read_bytes()).hexdigest()!=meta["sha256"]:raise ValueError("stale")
    doc=App.openDocument(str(native))
    def get(name):
        obj=doc.getObject("Knee_"+name+"_Left")
        return obj.Shape.copy()
    issues=[]
    contacts={}
    volumes={}
    for name,width in TRACKS:
        part=get("Spool_"+name)
        delta=part.Volume-LENGTH*width*COPPER
        volumes[name]=dict(cad_mm3=part.Volume,delta_mm3=delta)
        if abs(delta)>.002:issues.append(name)
        for layer in ("Inner","Outer"):
            mask=get("Spool_"+layer)
            overlap=part.common(mask)
            separation=part.distToShape(mask)[0]
            entry=name+" / "+layer
            contacts[entry]=dict(volume_mm3=overlap.Volume if len(overlap.Solids) else 0.,solids=len(overlap.Solids),separation=separation)
            if contacts[entry]["volume_mm3"]>1.e-6 or separation>.0001:issues.append(entry)
            print(entry,contacts[entry],flush=True)
    for layer in ("Mask","Film"):
        lands=get("Terminal_B")
        mask=get("Terminal_B_"+layer)
        overlap=lands.common(mask)
        entry="terminal / "+layer
        volume=overlap.Volume if len(overlap.Solids) else 0.
        contacts[entry]=dict(volume_mm3=volume,solids=len(overlap.Solids),separation=lands.distToShape(mask)[0])
        print(entry,contacts[entry],flush=True)
        if volume>1.e-6 or contacts[entry]["separation"]>.0001:issues.append(entry)
    perturb=get("Terminal_B_Film")
    before=get("Terminal_B")
    perturb.translate(V(-.002,0,-.007))
    neg=perturb.common(before)
    if not neg.Solids or neg.Volume<.001:raise ValueError(("undetected layer distortion",len(neg.Solids),neg.Volume))
    report=dict(sha256=meta["sha256"],conductor=volumes,contacts=contacts,issues=issues,negative_volume=neg.Volume)
    (path/"native_contact.json").write_text(json.dumps(report,indent=2),"utf8")
    print(issues,neg.Volume)
    App.closeDocument(doc.Name)
    if issues:raise SystemExit(2)


if __name__=="__main__":
    check(sys.argv[1])
