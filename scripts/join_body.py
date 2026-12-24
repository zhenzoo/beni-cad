from rig_pair import *
from build_module import group
from torso_stage import Torso,SKIN_GROUP,PACK_GROUP,FRAME_GROUP,PDB_GROUP,DRIVE_GROUP
from body_feed import install_roads,channel,edge_fit
from torso_reference import shift
from params import MATERIALS
from pathlib import Path
import argparse


def receipt(row,obj):
    shape=obj.Shape
    b=shape.optimalBoundingBox(False,False)
    vol=shape.Volume
    if not shape.isValid() or len(shape.Solids)!=row["solid_count"]:raise ValueError(row["id"])
    row.update(dims_mm=[round(n,2) for n in (b.XLength,b.YLength,b.ZLength)],volume_mm3=round(vol,6),
        mass_g=round(vol*row['density_g_cm3']*.001,7),face_count=len(shape.Faces))
    obj.Mass_g=row["mass_g"]


def in_place(d,main,rows,source,srcs,boards):
    doc,j=read_module(source)
    bundle=np.load(WORK/source/"assembly.npz")
    offset=shift() if source=="pack09" else (0.,0.,0.)
    fixes={}
    if source=="body11":
        s={k:Part.read(str(WORK/"body08"/(k+".brep"))) for k in ("bridge","optics")}
        edge_fit(s)
        fixes["USB_Carrier"]=s["bridge"]
        fixes["Main_Structural_Frame"]=channel(Part.read(str(WORK/source/"Plate_Profile.brep")))
    for old in j["parts"]:
        key=old["id"]
        if source=="pack09" and key=="Battery_Bay_Housing":continue
        if key in rows or d.getObject(key):raise ValueError(("duplicate",key))
        item=deepcopy(old)
        src=doc.getObject(key)
        obj=None if old.get('representation')=='laminate' else fixes[key] if key in fixes else src.Shape.copy()
        if any(offset):
            obj.translate(V(*offset))
            item["body_offset"]=offset
            if item["motion"]=="bay":
                item["motion"]="board"
        parent=item["parent_group"]
        grp=d.getObject(parent) or group(d,parent,main)
        t=clone(d,src,key,grp,obj,opposite=False)
        if hasattr(t,"KinematicGroup"):t.KinematicGroup=item["motion"]
        if item.get("optional"):t.Visibility=False
        if key in fixes:receipt(item,t)
        else:srcs[key]=(bundle,old,offset)
        rows[key]=item
    for code,desc in j["pcbs"]["boards"].items():
        if code in boards:raise ValueError(code)
        data=deepcopy(desc)
        if any(offset):
            data["origin_mm"]=[x+y for x,y in zip(data["origin_mm"],offset)]
        boards[code]=data
    App.closeDocument(doc.Name)


def open_body(src):
    d,j=read_module(src)
    main=d.getObject("Beni_Assembly")
    if main is None:raise ValueError("root")
    bundle=np.load(WORK/src/"assembly.npz")
    rows={q["id"]:deepcopy(q) for q in j["parts"]}
    inherit={q["id"]:(bundle,q) for q in j["parts"]}
    return d,main,rows,inherit,j["pcbs"]


def join(job,src,addons,roads):
    start=time.monotonic()
    d,main,rows,inherit,pcbs=open_body(src)
    print("root",src,len(rows),time.monotonic()-start,flush=True)
    for name in addons:
        for identifier in ("PDB_Cradle","Main_Structural_Frame"):
            asset=WORK/name/(identifier+".brep")
            if not asset.is_file():continue
            if identifier not in rows:raise RuntimeError(identifier)
            o=d.getObject(identifier)
            o.Shape=Part.read(str(asset))
            receipt(rows[identifier],o)
            inherit.pop(identifier)
            rows[identifier]["revision"]="GIM return clearance"
        in_place(d,main,rows,name,inherit,pcbs["boards"])
        print("add",name,len(rows),time.monotonic()-start,flush=True)
    reg=PartRegistry(d)
    groups={n:d.getObject(n) for n in (SKIN_GROUP,PACK_GROUP,FRAME_GROUP,PDB_GROUP,DRIVE_GROUP)}
    b=Torso(reg,groups,PcbLayerCatalog())
    if roads:install_roads(b)
    pcbs["board_count"]=len(pcbs["boards"])
    for r in reg.items:
        if r["id"] in rows:raise ValueError(r["id"])
        rows[r["id"]]=r
    print("wiring",len(rows),time.monotonic()-start,flush=True)
    finish(d,list(rows.values()),pcbs,job,inherit,set(),start)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--source",default="pair01")
    p.add_argument("--add",nargs="*",default=["body11","pack09"])
    p.add_argument("--wires",action="store_true")
    opts=p.parse_args()
    join(opts.job,opts.source,opts.add,opts.wires)
