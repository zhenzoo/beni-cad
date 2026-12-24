import argparse
import json
import hashlib
import sys
import math
import time
from pathlib import Path
import numpy as np
import FreeCAD as App
import Part

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad")]
from build_beni import PartRegistry,CMF_PALETTE
from hip_input import bracket,input_machine
from shop import Assembly,V,O,Y
from kinematics import STAND_HIP,STAND_KNEE,L1,L2
from params import HIP_Y,THIGH_L_Y,SHIN_L_Y
from pcb_lib import PcbLayerCatalog

WORK=ROOT/"deliveries/video1_frames/engineering"


def group(doc,name,parent=None,center=None,angle=0.):
    obj=doc.addObject("App::Part",name)
    if parent is not None:
        parent.addObject(obj)
    if center is not None:
        obj.Placement=App.Placement(V(*center),App.Rotation(-Y,math.degrees(angle)))
    return obj


def build(doc,args):
    root=group(doc,"Beni_Assembly")
    reg=PartRegistry(doc)
    catalog=PcbLayerCatalog()
    if args.module=="battery":
        from pack_shell import Pack,external,receiver
        b=Pack(reg,group(doc,"Mod_02_Battery_Pack",root))
        external(b)
        f=Pack(reg,group(doc,"Mod_03_Chassis_Frame_And_Bay",root),"bay")
        receiver(f)
        if args.full:
            from mod_battery import interior
            interior(b,catalog)
        doc.recompute()
        print("Battery",len(reg.items),flush=True)
        return reg,catalog
    if args.full:
        from mod_chassis import build_chassis
        shell=group(doc,"Mod_01_Main_Housing_Shells",root)
        battery=group(doc,"Mod_02_Battery_Pack",root)
        frame=group(doc,"Mod_03_Chassis_Frame_And_Bay",root)
        elec=group(doc,"Mod_04_Torso_Power_Electronics",root)
    base=group(doc,"Mod_06_Central_Hip_Motor_Module",root)
    if args.full:
        build_chassis(reg,shell,frame,base,elec)
    else:
        bracket(reg,base)
    for label,sign,prefix in (("Left",1,"L"),("Right",-1,"R")):
        if not args.both and sign<0:
            continue
        leg=group(doc,"Mod_0"+("7" if sign>0 else "8")+"_"+label+"_Leg_Assembly",root)
        thigh=group(doc,label+"_Thigh_"+prefix+"1",leg,(0,sign*HIP_Y,0),STAND_HIP)
        shin=group(doc,label+"_Shin_"+prefix+"2",thigh,(-L1,sign*THIGH_L_Y,0),STAND_KNEE)
        wheel=group(doc,label+"_Wheel_"+prefix+"W",shin,(0,sign*SHIN_L_Y,-L2))
        a=Assembly(reg,thigh,label,sign)
        input_machine(Assembly(reg,base,label,sign),Assembly(reg,leg,label,sign))
        if args.module=="hip":
            from hip_output import output
            output(a)
        elif args.module=="drive":
            from hip_output import output
            from suspension import linkage
            output(a)
            linkage(a,Assembly(reg,shin,label,sign))
        elif args.module=="leg":
            from mod_legs import build_leg_side
            build_leg_side(reg,thigh,shin,wheel,label,sign,catalog)
        print("Loaded",label,len(reg.items),flush=True)
    doc.recompute()
    return reg,catalog


def check_loaded(doc,rows):
    for rec in rows:
        obj=doc.getObject(rec["id"])
        if obj is None:raise RuntimeError(rec["id"])
        if rec.get("representation")=="laminate":
            m=obj.Mesh
            if m.CountFacets!=rec["face_count"] or not m.isSolid() or m.hasNonUniformOrientedFacets():
                raise RuntimeError(("laminate closure",rec["id"],m.CountFacets))
            vertices,tri=m.Topology
            points=np.array([tuple(p) for p in vertices],dtype=np.float64)
            f=np.asarray(tri,dtype=np.int32)
            points-=points.mean(axis=0)
            volume=np.einsum("ij,ij->",points[f[:,0]],np.cross(points[f[:,1]],points[f[:,2]]))/6
            if abs(volume-rec["volume_mm3"])>.001+rec["volume_mm3"]*.0017:
                raise RuntimeError(("laminate readback",rec["id"],volume,rec["volume_mm3"]))
        else:
            if obj.Shape.isNull() or rec["solid_count"]!=len(obj.Shape.Solids):raise RuntimeError(rec["id"])
            volume=obj.Shape.Volume
        if not rec["valid"] or abs(volume-rec["volume_mm3"])>.051:
            raise RuntimeError((rec["id"],volume,rec["volume_mm3"],rec["valid"]))
        if rec.get("motion") and hasattr(obj,"KinematicGroup") and obj.KinematicGroup!=rec["motion"]:
            raise RuntimeError("Pose lost "+rec["id"])
        if obj.MaterialKey!=rec["material_key"]:
            raise ValueError("Material drift "+rec["id"])


def mesh_file(doc,rows,path,inherit=None):
    from candidate_mesh import save_mesh,polygons
    if inherit is None:
        save_mesh(doc,rows,path)
        return
    baseline,retained=inherit
    old=WORK/baseline
    original=json.loads((old/"assembly.json").read_text(encoding="utf8"))
    if original["sha256"]!=hashlib.sha256((old/"assembly.FCStd").read_bytes()).hexdigest():
        raise ValueError("Baseline changed")
    package=np.load(old/"assembly.npz")
    bank={}
    for n,rec in enumerate(rows):
        key=rec["id"]
        prefix=f"m{n}"
        if key in retained:
            src=rec["prefix"]
            v,i,b=(package.get(src+suffix) for suffix in ["v","i","b"])
            if i is None or v is None or rec["polygons"]!=len(i):
                raise RuntimeError(("Missing source mesh",key))
        else:
            v,i,b=polygons(doc.getObject(key).Shape,key)
            print("New",key,len(i),flush=True)
        rec.update(prefix=prefix,polygons=len(i))
        bank[prefix+"v"]=v
        bank[prefix+"i"]=i
        if b is not None:
            bank[prefix+"b"]=b
    np.savez(str(path),**bank)

def refresh_linkage(source):
    from candidate_mesh import read_module
    from suspension import linkage
    doc,old=read_module(source)
    keep=[]
    groups={}
    for row in old["parts"]:
        key=row["id"]
        if key.startswith("Thigh_Carrier"):
            side=key.split("_")[-1]
            entry=doc.getObject(key)
            groups[side]=[entry.getParentGeoFeatureGroup(),doc.getObject("Knee_Rocker_"+side).getParentGeoFeatureGroup()]
        if key.startswith(("Thigh_Carrier","Knee_")) and not key.startswith(("Knee_Stator","Knee_Pilot","Knee_Aft","Knee_Motor","Knee_Coaxial","Knee_Hollow","Knee_Rotor","Knee_Spindle","Knee_Shaft")):
            doc.removeObject(key)
        else:
            keep.append(row)
    doc.recompute()
    reg=PartRegistry(doc)
    for side,(upper,lower) in groups.items():
        sign=1 if side=="Left" else -1
        linkage(Assembly(reg,upper,side,sign),Assembly(reg,lower,side,sign))
    doc.recompute()
    reg.items=keep+reg.items
    return doc,reg,PcbLayerCatalog(),(source,{row["id"] for row in keep})


def extend(source,stages,both):
    from candidate_mesh import read_module
    from mod_legs import assemble_layers
    doc,old=read_module(source)
    reg=PartRegistry(doc)
    catalog=PcbLayerCatalog()
    catalog.boards.update(old.get("pcbs",{}).get("boards",{}))
    retained={row["id"] for row in old["parts"]}
    for side,sign,prefix in (("Left",1,"L"),("Right",-1,"R")):
        if sign<0 and not both:
            continue
        def target(label,index):
            key=side+"_"+label+"_"+prefix+index
            return Assembly(reg,doc.getObject(key),side,sign)
        if "skin" in stages:
            from upper_carrier import baseplate
            name="Thigh_Carrier_"+side
            if name not in retained:
                raise ValueError("Missing carrier")
            doc.removeObject(name)
            retained.remove(name)
            baseplate(target("Thigh","1"))
        if "hub" in stages:
            from shin import shank
            from wheel_set import add_spindle
            from wheel_motion import PLATE
            if "clutch" not in stages and "wheel" not in stages and "Wheel_Quick_Plate_"+side in retained:
                for raw in PLATE:
                    name=raw+"_"+side
                    doc.removeObject(name)
                    retained.remove(name)
                doc.recompute()
                add_spindle(target("Wheel","W"))
            for raw in ["Shin_Metal_Link","Shin_Hub_Lip","Shin_Wire_Lid"]:
                name=raw+"_"+side
                if name not in retained:
                    raise ValueError(name)
                doc.removeObject(name)
                retained.remove(name)
            doc.recompute()
            shank(target("Shin","2"))
        if "clutch" in stages:
            from wheel_set import wheels
            from wheel_motion import TIRES,PLATE
            for name in sorted(retained):
                if not name.endswith("_"+side) or not name.startswith(PLATE+TIRES):
                    continue
                if name.endswith(tuple("_"+k+"_"+side for k in ("Tire","Tube","Tread","Sidewall"))):
                    continue
                doc.removeObject(name)
                retained.remove(name)
            doc.recompute()
            wheels(target("Shin","2"),target("Wheel","W"),False)
        if "lid" in stages:
            from wheel_hub import add_covers
            for kind in ["Cowl","Back_Cap"]:
                key="Wheel_Hub_"+kind+"_"+side
                doc.removeObject(key)
                retained.remove(key)
            doc.recompute()
            add_covers(target("Shin","2"))
        if "loom" in stages:
            from leg_loom import taps,revise_wheel,loom,valving
            reg._old=old["parts"]
            valving(doc,reg,side,retained,catalog,target("Thigh","1"))
            for raw in taps():
                key=raw+"_"+side
                if key not in retained:raise ValueError(key)
                doc.removeObject(key)
                retained.remove(key)
            doc.recompute()
            revise_wheel(target("Shin","2"))
            loom(target("Thigh","1"),target("Shin","2"),catalog)
        if "feed" in stages:
            from leg_feed import install_feed
            reg._old=old["parts"]
            install_feed(target("Thigh","1"),retained,catalog)
        if "flex" in stages:
            from roll_joint import replace_transfer
            replace_transfer(target("Thigh","1"),target("Shin","2"),retained,catalog)
        assemble_layers(target("Thigh","1"),target("Shin","2"),target("Wheel","W"),catalog,stages)
    if any(r["id"] in retained for r in reg.items):
        raise ValueError("Duplicate in retained layer")
    doc.recompute()
    reg.items=[p for p in old["parts"] if p["id"] in retained]+reg.items
    return doc,reg,catalog,(source,retained)


def insert_cells(source):
    from candidate_mesh import read_module
    from mod_battery import install_cells,Pack
    from pack_bus import bus
    from pack_shell import nose,CAMERA_REF,FACE_REF
    doc,old=read_module(source)
    reg=PartRegistry(doc)
    catalog=PcbLayerCatalog()
    catalog.boards.update(old["pcbs"]["boards"])
    retained={row["id"] for row in old["parts"]}
    name="Battery_Pack_Nose"
    if "Cell_1_Wrap" in retained or "BMS_U1" not in retained:raise ValueError("No partial assembly")
    doc.removeObject(name)
    retained.remove(name)
    doc.recompute()
    b=Pack(reg,doc.getObject("Mod_02_Battery_Pack"))
    b.put(name,nose(),"电池内盒与防反插导轨","PC_ABS_WHITE","导向位抛光，滑块成形侧筋，定位唇压入后盖",
          ["Battery_Pack_Housing","Battery_Bay_Housing"],"keyed_rail",cover=True,evidence=CAMERA_REF+" / "+FACE_REF,
          scope="observed exterior, fitted dimensions, candidate vent")
    for label in list(retained):
        if label.startswith(("Battery_Link_","Pack_Bridge_","Pack_Tap_","Battery_Port_")):
            doc.removeObject(label)
            retained.remove(label)
    doc.recompute()
    bus(b)
    install_cells(b)
    if retained.intersection({r["id"] for r in reg.items}):raise ValueError("Duplicate parts")
    reg.items=[p for p in old["parts"] if p["id"] in retained]+reg.items
    doc.recompute()
    return doc,reg,catalog,(source,retained)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("module",choices=["input","hip","drive","leg","battery"])
    p.add_argument("--job",required=True)
    p.add_argument("--full",action="store_true")
    p.add_argument("--both",action="store_true")
    p.add_argument("--native-only",action="store_true")
    p.add_argument("--refresh-linkage")
    p.add_argument("--extend")
    p.add_argument("--stages",nargs="+",choices=["skin","hub","wheel","clutch","lid","power","loom","feed","flex"],default=["skin"])
    args=p.parse_args()
    start=time.perf_counter()
    path=WORK/args.job
    path.mkdir(exist_ok=True,parents=True)
    model=path/"assembly.FCStd"
    output=path/"assembly.json"
    inherit=None
    if args.extend and args.module=="battery":
        if args.extend==args.job:raise ValueError("Choose another candidate")
        doc,reg,pcbs,inherit=insert_cells(args.extend)
    elif args.extend:
        if args.extend==args.job or args.module!="leg":
            raise ValueError("Select a fresh leg candidate")
        doc,reg,pcbs,inherit=extend(args.extend,args.stages,args.both)
    elif args.refresh_linkage:
        if args.refresh_linkage==args.job or args.module!="drive":
            raise ValueError("Change the candidate name")
        doc,reg,pcbs,inherit=refresh_linkage(args.refresh_linkage)
    else:
        doc=App.newDocument("Beni"+args.module)
        reg,pcbs=build(doc,args)
    rows=reg.items
    bad=[r["id"] for r in rows if not r["valid"]]
    if bad:
        raise ValueError(("Invalid CAD",bad))
    doc.saveAs(str(model))
    App.closeDocument(doc.Name)
    read=App.openDocument(str(model))
    check_loaded(read,rows)
    if not args.native_only:
        mesh_file(read,rows,path/"assembly.npz",inherit)
    data=dict(sha256=hashlib.sha256(model.read_bytes()).hexdigest(),parts=rows,pcbs=pcbs.to_dict(),
              inherited_from=inherit[0] if inherit else None,freecad=".".join(App.Version()[:3]),seconds=time.perf_counter()-start)
    output.write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding="utf-8")
    print("Read back",len(rows),"parts",sum(r["solid_count"] for r in rows),"solids",
        sum(r.get("polygons",0) for r in rows),"triangles",round(data["seconds"],1),"s",flush=True)
    App.closeDocument(read.Name)


if __name__=="__main__":
    main()
