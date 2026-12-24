import argparse
import os
import shutil
import subprocess
from sexpdata import dumps
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from copper import holes, item, rows, single, loads, stroke
from coupon import ROOT, sha, dump
from port_readback import inspect as inspect_port
from port_solve import inventory
from prototype_build import analyze, source_files, load
from x5_build import board_report, verify_set
from x5_native import fc

PROTO=ROOT/"deliveries/prototype"
BOARDS={k:PROTO/"interfaces"/k for k in ("Map18","SenseC")}
PLATFORM=PROTO/"compute/platform"
BOARDS["X5Bench"]=PLATFORM/"X5Bench"
DEST=PROTO/"handoff"
PURPOSE={"Map18":"18 路断电测绘","SenseC":"独立 USB-C 5 V 负载","X5Bench":"独立 X5 核心板验证载板"}
FIRST="REVIEW-ONLY"


class ReviewError(ValueError):
    pass


def check(ok,key,*context):
    if not ok:
        raise ReviewError(key,*context)


def same(a,b,tol=1.e-5):
    return len(a)==len(b) and all(abs(u-v)<=tol for u,v in zip(a,b))


def table(path):
    with path.open("r",encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def singleton(seq,key):
    check(len(seq)==1,key,len(seq))
    return seq[0]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def xy(node):
    return tuple(float(node.get(k)) for k in ("x","y"))


def field(path,name):
    data=path.read_text("utf-8-sig")
    return singleton(re.findall(r"(?m)^%TF\."+re.escape(name)+r",([^*]+)\*%$",data),"Gerber tag "+name)


def frame(tree):
    sx,sy=item(item(tree,"setup"),"aux_axis_origin")
    box=singleton([r for r in rows(tree,"gr_rect") if single(r,"layer")=="Edge.Cuts"],"outline count")
    x0,y0=item(box,"start")
    x1,y1=item(box,"end")
    width=single(item(box,"stroke"),"width")
    check(x1>x0==sx and y1==sy>y0 and width>0,"outline origin")
    return (sx,sy),(x1-x0,y1-y0),width


def film(folder,tree,ipc):
    name=folder.name
    raw=folder/"output/gbr"
    summary=raw/(name+"-job.gbrjob")
    job=load(summary)
    spec=job["GeneralSpecs"]
    (sx,sy),size,lw=frame(tree)
    nominal=single(item(tree,"general"),"thickness")
    zone=item(tree,"title_block")
    rev=single(zone,"rev")
    source=spec["ProjectId"]
    check((source["Name"],source["Revision"])==(name,rev) and rev=="P0","project identity")
    copper=[v[1] for v in item(tree,"layers") if str(v[1]).endswith(".Cu")]
    n=len(copper)
    check(n==(4 if name=="X5Bench" else 2) and n==spec["LayerNumber"] and
          copper==["F.Cu",*["In%d.Cu"%i for i in range(1,n-1)],"B.Cu"],"layer number")
    jobsize=[spec["Size"][k] for k in "XY"]
    check(nominal==spec["BoardThickness"]==1.6 and same(jobsize,[v+lw for v in size]),"job envelope")
    films={"Edge_Cuts":("Profile","Profile,NP","Positive")}
    for i,layer in enumerate(copper,1):
        label="Top" if i==1 else "Bot" if i==n else "Inr"
        tag="Copper,L"+str(i)+","+label
        films[layer.replace(".","_")]=(tag,tag,"Positive")
    for side,face in [("F","Top"),("B","Bot")]:
        for k,g,fmt in [("Silkscreen","Legend","Legend"),("Mask","SolderMask","Soldermask"),("Paste","SolderPaste","Paste")]:
            films[side+"_"+k]=(g+","+face,fmt+","+face,"Negative" if k=="Mask" else "Positive")
    expected={name+"-"+k+".gbr":v for k,v in films.items()}
    records=job["FilesAttributes"]
    check(Counter(v["Path"] for v in records)==Counter(expected.keys()) and
          {p.name for p in raw.glob("*.gbr")}==set(expected),"film inventory")
    for row in records:
        p=raw/row["Path"]
        a,b,polarity=expected[p.name]
        check(row["FileFunction"]==a and field(p,"FileFunction")==b,"film function",p.name)
        tags=re.findall(r"(?m)^%TF\.FilePolarity,([^*]+)\*%$",p.read_text("utf8"))
        check(row["FilePolarity"]==polarity and tags==([] if a=="Profile" else [polarity]),"film polarity",p.name)
        check(field(p,"ProjectId")==",".join([name,source["GUID"],rev]),"film revision",p.name)
        check(field(p,"SameCoordinates")=="Original" and "%MOMM*%" in p.read_text("utf8"),"film coordinates")
    profile=singleton(ipc.findall(".//{*}Profile/{*}Polygon"),"IPC outline")
    nodes=[xy(v) for v in profile]
    corner=[(round(x-sx,6),round(y+sy,6)) for x,y in nodes]
    w,h=size
    check(len(corner)==5 and corner[0]==corner[-1] and set(corner)=={(0,0),(w,0),(w,h),(0,h)}
        and all((p[0]==q[0])!=(p[1]==q[1]) for p,q in zip(corner,corner[1:])),"IPC frame")
    stack=singleton(ipc.findall(".//{*}Stackup"),"IPC stack count")
    layers=[(p.get("layerOrGroupRef"),float(p.get("thickness"))) for p in stack.findall(".//{*}StackupLayer")
            if float(p.get("thickness"))>0]
    mask=float(stack.get("overallThickness"))
    facets=[p["Thickness"] for p in job["MaterialStackup"] if p.get("Thickness")]
    check(stack.get("stackupStatus")=="PROPOSED" and stack.get("whereMeasured")=="MASK" and
          abs(sum(v for k,v in layers)-mask)<1.e-6 and [k for k,v in layers if k.endswith(".Cu")]==copper
          and same(facets,[v for k,v in layers],.000051),"proposed laminate")
    return dict(revision=rev,axis_mm=[sx,sy],size_mm=list(size),edge_pen_mm=lw,job_size_mm=jobsize,
                copper=copper,functions=[v[1] for v in expected.values()],nominal_mm=nominal,mask_mm=mask,
                layers=layers, finish=spec["Finish"],impedance=spec.get("ImpedanceControlled"))


def drill(folder,tree,meta):
    def centered(t):
        x,y,*ang=t
        a,b=meta["axis_mm"]
        check(not ang or ang==[0],"source turn")
        return x-a,b-y
    assigned={}
    for fp in rows(tree,"footprint"):
        ref={q[0]:q[1] for q in rows(fp,"property")}["Reference"]
        x,y=centered(item(fp,"at"))
        for pad in rows(fp,"pad"):
            z=item(pad,"drill",[])
            if not z:
                continue
            u,v,*ang=item(pad,"at")
            check(not ang or ang==[0],"rotated drill")
            check(len(z)==1 or len(z)==3 and str(z[0])=="oval","drill shape")
            dx,dy=z[1:] if len(z)==3 else (z[0],z[0])
            d=min(dx,dy)
            rx,ry=(dx-d)/2,(dy-d)/2
            col={"thru_hole":"PTH","np_thru_hole":"NPTH"}[str(pad[1])]
            cut=stroke(x+u-rx,y-v-ry,x+u+rx,y-v+ry,d)
            check(cut not in assigned,"double drill",ref)
            assigned[cut]=(col,ref,str(pad[0]))
    for via in rows(tree,"via"):
        x,y=centered(item(via,"at"))
        cut=stroke(x,y,x,y,single(via,"drill"))
        check(cut not in assigned,"double via")
        assigned[cut]=("PTH","via","")
    raw=folder/"output/gbr"
    check({p.name for p in raw.glob("*.drl")}=={folder.name+"-"+k+".drl" for k in ("PTH","NPTH")},"missing drill file")
    for col,tag in (("PTH","Plated"),("NPTH","NonPlated")):
        file=raw/(folder.name+"-"+col+".drl")
        expected=f"TF.FileFunction,{tag},1,{len(meta['copper'])},{col}"
        check([s.split("TF.FileFunction,")[-1] for s in file.read_text("ascii").splitlines() if "TF.FileFunction," in s]
              ==[expected.split("TF.FileFunction,")[-1]],"plating")
        target=Counter(t for t,(m,r,p) in assigned.items() if col==m)
        check(target==Counter(holes(file)),"drill locations",col)
    return [dict(kind=m,ref=r,pin=p,cut=list(c)) for c,(m,r,p) in sorted(assigned.items())]


def coords(v):
    return tuple(round(float(t),6) for t in v)


def pose_records(folder,tree,meta,ipc):
    out=folder/"output"
    name=folder.name
    large=name=="X5Bench"
    parts,pins=inventory(folder/"wiring.xml")
    purchase=table(out/("order-review.csv" if large else "order.csv"))
    placements=table(out/"parts.csv")
    keys=set(parts)
    check(Counter(q["Ref"] for q in placements)==Counter(keys),"place inventory")
    rows_by_ref={q["Ref"]:q for q in placements}
    buy={}
    for gs in purchase:
        mn=gs["MPN" if large else "Manufacturer_Part_Number"]
        refs=gs["References"].split()
        check(gs["Disposition" if large else "Status"]=="REVIEW" and len(refs)==int(gs["Quantity"]),"order state")
        for ref in refs:
            check(ref in parts and ref not in buy and mn==parts[ref]["order"],"MPN",ref)
            buy[ref]=mn
    extras={q for q in keys if q.startswith("TP") or q=="J8" and large}
    check(keys-set(buy)==extras and len(buy)=={"Map18":1,"SenseC":8,"X5Bench":53}[name],"buy population")
    labels=table(out/"materials.csv")
    check(Counter((q["Refs"],q["Value"],q["Footprint"].split(":")[-1],q["Qty"],q["DNP"]) for q in labels)
          ==Counter((r,c["value"],c["footprint"],"1","") for r,c in parts.items()),"bill of materials")
    packages=ipc.findall(".//{*}Package")
    packs={element.get("name"):element for element in packages}
    check(len(packs)==len(packages),"repeated package")
    refs=ipc.findall(".//{*}Component")
    components={c.get("refDes"):c for c in refs}
    check(len(components)==len(refs) and set(components)==keys|{"H1","H2","H3","H4"},"IPC population")
    approved={}
    if large:
        raw=table(out/"orientation-review.csv")
        check(Counter(q["Reference"] for q in raw)==Counter(buy.keys()),"angle coverage")
        approved={q["Reference"]:q for q in raw}
    ox,oy=meta["axis_mm"]
    catalog={}
    for inst in rows(tree,"footprint"):
        fields={q[0]:q[1] for q in rows(inst,"property")}
        r=fields["Reference"]
        check(r in components,"nonexistent footprint",r)
        c=components.pop(r)
        a,b,*rot=item(inst,"at")
        x,y=coords([a-ox,oy-b])
        check(not rot or rot==[0],"board-level rotation")
        check(c.get("layerRef")==single(inst,"layer")=="F.Cu","board side")
        transforms=c.findall("{*}Xform")
        check(not transforms or len(transforms)==1 and transforms[0].attrib=={"rotation":"180.0"} and r[0] in "RDC","IPC rotation")
        turn=-1 if transforms else 1
        check(same(xy(c.find("{*}Location")),(a,-b)),"IPC location",r)
        if r not in parts:
            check(r in {"H1","H2","H3","H4"} and c.get("mountType")=="OTHER","not mounting hole")
            continue
        q=rows_by_ref[r]
        fp=inst[0].split(":")[-1]
        check(q["Package"]==parts[r]["footprint"]==fp and fields["Value"]==q["Val"]==parts[r]["value"],"pose identity",r)
        check(same((x,y),[float(q["PosX"]),float(q["PosY"])]) and q["Side"]=="top","XY or side",r)
        check(float(q["Rot"])==0.,"CSV rotation",r)
        if r in extras:
            check(not rows(inst,"model"),"unexpected mounted part")
            continue
        check(fields["MPN"]==buy[r],"order ID")
        world=packs[c.get("packageRef")]
        code="A1" if name=="SenseC" and r=="J1" else "1"
        check(world.get("pinOne")==code,"IPC pin one",r)
        marks=[]
        for pad in rows(inst,"pad"):
            key=str(pad[0])
            u,v,*pr=item(pad,"at")
            check(not pr or pr==[0],"pad rotation")
            sw,sh=item(pad,"size")
            marks.append(dict(label=key,x=round(x+u,6),y=round(y-v,6),w=sw,h=sh,
                        form=str(pad[2]),mount=str(pad[1]),net=pins.get(r+"."+key)))
        first=singleton([q for q in marks if q["label"]==code],"index pad count")
        pin=[first["x"],first["y"]]
        ip=singleton([p for p in world.findall("{*}Pin") if p.get("number")==code],"IPC index count")
        u,v=xy(ip.find("{*}Location"))
        check(same((x+turn*u,y+turn*v),pin),"IPC index position",r)
        model=item(inst,"model")
        prefix="${KIPRJMOD}/"
        check(model[0].startswith(prefix) and re.fullmatch(r"models/[A-Za-z_0-9]+\.step",model[0][len(prefix):])
              and all(item(item(model,key),"xyz")==vec for key,vec in [("offset",[0,0,0]),("rotate",[0,0,0]),("scale",[1,1,1])]),"STEP frame",r)
        path=model[0][len(prefix):]
        check((folder/path).is_file(),"package model")
        hint=re.search(r"_at(90|180|270|0)$",fp)
        baked=int(hint[1]) if hint else 180 if fp.endswith("_R") else 0
        if len(marks)==2 and r.startswith(("C","R","D")):
            axis={0:(-1,0),90:(0,-1),180:(1,0),270:(0,1)}[baked]
            dx,dy=coords((pin[0]-x,pin[1]-y))
            check(abs(dx*axis[1]-dy*axis[0])<1.e-7 and dx*axis[0]+dy*axis[1]>.1,"orientation witness",r)
        if large:
            audit=approved[r]
            check(audit["MPN"]==buy[r] and audit["Library"]==fp and audit["Side"]=="TOP" and
                  same([float(audit[k]) for k in ("X_mm","Y_mm","pad1_X_mm","pad1_Y_mm")],[x,y,*pin]),"cross-board pad",r)
            check(baked==float(audit["local_rotation_CCW_deg"]),"library rotation",r)
        land_types={p["mount"] for p in marks}
        case="mixed" if {"smd","thru_hole"}<=land_types else "lead" if "thru_hole" in land_types else "reflow"
        catalog[r]=dict(mpn=buy[r],footprint=fp,anchor=[x,y],step=path,reference=code,index=pin,
                        ipc_turn_deg=180 if transforms else 0,embedded_deg=baked,place_deg=float(q["Rot"]),mount=case,contacts=marks)
    check(not components and set(catalog)==set(buy),"incomplete placements")
    return dict(sorted(catalog.items())),sorted(extras)


def read_board(folder,ipc_file=None):
    tree=loads((folder/(folder.name+".kicad_pcb")).read_text("utf-8-sig"))
    ipc=ET.parse(ipc_file or folder/"output/stack.ipc2581")
    meta=film(folder,tree,ipc)
    drills=drill(folder,tree,meta)
    parts,extra=pose_records(folder,tree,meta,ipc)
    meta.update(drills=drills,bores=[q["cut"] for q in drills],packages=parts,ignored=extra)
    return meta


def measure_solids(folder,meta,work):
    src,dest=work/(folder.name+"-board.json"),work/(folder.name+"-step.json")
    dump(src,meta)
    fc(work,"handoff_step.py",folder,src,dest)
    measured=load(dest)
    for ref,obj in measured.pop("parts").items():
        meta["packages"][ref].update(obj)
    meta.update(step=measured)
    return meta


def native_ipc(folder,original,stage):
    tree=loads((folder/(folder.name+".kicad_pcb")).read_text("utf-8-sig"))
    ipc=ET.fromstring(original)
    refs={v.get("refDes"):v for v in ipc.findall(".//{*}Component")}
    packages={v.get("name"):v for v in ipc.findall(".//{*}Package")}
    rotated={}
    for fp in rows(tree,"footprint"):
        fields={e[0]:e[1] for e in rows(fp,"property")}
        ref=fields["Reference"]
        if ref[0] not in "RDC":
            continue
        r=refs[ref]
        check(r.find("{*}Xform") is None,"prior rotation")
        pk=packages[r.get("packageRef")]
        pack={n.get("number"):xy(n.find("{*}Location")) for n in pk.findall("{*}Pin")}
        local=rows(fp,"pad")
        expected={pad[0]:(item(pad,"at")[0],-item(pad,"at")[1]) for pad in local}
        check(set(expected)==set(pack)=={"1","2"},"two-lead case")
        if all(same(pt,pack[k]) for k,pt in expected.items()):
            continue
        check(all(same(pt,[-z for z in pack[k]]) for k,pt in expected.items()),"not a half turn")
        rotated[ref]=[expected["1"],pack["1"]]
        def token(row,k):
            return singleton([sub for sub in row if isinstance(sub,list) and str(sub[0])==k],k)
        at=token(fp,"at")
        check(len(at)==3,"embedded only")
        at.append(180)
        for v in [*rows(fp,"property"),*local]:
            xy0=token(v,"at")
            xy0[1],xy0[2]=-xy0[1],-xy0[2]
            check(len(xy0)<4 or xy0[3]==0,"not axis-aligned")
        for q in rows(fp,"fp_rect"):
            check(same(item(q,"start"),[-z for z in item(q,"end")]),"non-symmetric footprint")
    if not rotated:
        return original,{}
    stage.mkdir(parents=True,exist_ok=False)
    p=stage/(folder.name+".kicad_pcb")
    p.write_text(dumps(tree),encoding="utf8")
    shutil.copyfile(folder/(folder.name+".kicad_pro"),stage/(folder.name+".kicad_pro"))
    target=stage/"stack.ipc2581"
    exe=Path(os.environ["KICAD_CLI"])
    def launch(args):
        task=subprocess.run([exe,"pcb","export",*args,p.name],cwd=stage,timeout=180,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        check(task.returncode==0,"KiCad export",task.stdout[-290:])
    launch(["ipc2581","--units","mm","-o",target.name])
    return target.read_bytes(),rotated


def contacts(tree,ipc):
    layer=singleton([e for e in ipc.findall(".//{*}LayerFeature") if e.get("layerRef")=="F.Cu"],"IPC top")
    realized=Counter()
    for group in layer.findall("{*}Set"):
        for pad in group.findall("{*}Pad"):
            for marker in pad.findall("{*}PinRef"):
                at=coords(xy(pad.find("{*}Location")))
                wire=group.get("net","").removeprefix("/")
                realized[marker.get("componentRef"),marker.get("pin"),at,wire]+=1
    catalog={p.get("name"):p for p in ipc.findall(".//{*}Package")}
    rows_by_ref={c.get("refDes"):c for c in ipc.findall(".//{*}Component")}
    actual=Counter()
    checked,shield=0,0
    for fp in rows(tree,"footprint"):
        ref={q[0]:q[1] for q in rows(fp,"property")}["Reference"]
        x,y=item(fp,"at")
        comp=rows_by_ref[ref]
        sign=-1 if comp.find("{*}Xform") is not None else 1
        native={}
        anonymous=0
        for pad in rows(fp,"pad"):
            if str(pad[1])=="np_thru_hole":
                continue
            u,v=item(pad,"at")
            label=pad[0]
            if not label:
                check(str(pad[1])=="smd" and ref=="J1","unnamed signal")
                label="PAD"+str(anonymous)
                anonymous+=1
            native.setdefault(label,[]).append(coords([u,-v]))
            net=single(pad,"net",[""]).removeprefix("/")
            actual[ref,label,coords([x+u,-y-v]),net]+=1
        lib=catalog[comp.get("packageRef")]
        lib_pin={}
        for pin in lib.findall("{*}Pin"):
            k=pin.get("number")
            if k.startswith("NPTH"):
                continue
            check(k not in lib_pin,"duplicate library index")
            pos=xy(pin.find("{*}Location"))
            lib_pin[k]=coords([sign*t for t in pos])
        check(set(lib_pin)==set(native),"package pin names",ref,list(set(lib_pin)^set(native))[:4])
        for k,ps in native.items():
            check(lib_pin[k] in ps,"IPC lead location",ref,k,lib_pin[k],ps)
            if len(ps)>1:
                check(k=="SH","unsupported common pad",ref)
                shield+=len(ps)
            checked+=1
    check(actual==realized,"IPC top lands",list((actual-realized).items())[:3],list((realized-actual).items())[:3])
    return dict(layer_pads=sum(actual.values()),named_package_contacts=checked,shield_sites=shield)


def archived_analysis(folder,record):
    if folder.name=="X5Bench":
        probe,_,_,_=board_report(folder,load(PLATFORM/"device/module.json"))
        original=load(PLATFORM/"verification/board.json")["artwork"]
    else:
        probe,_=inspect_port(folder,load(PROTO/"interfaces/mechanical.json"))
        original=load(BOARDS[folder.name]/"checks.json")
    check(json.loads(json.dumps(probe))==original,"archive differs from electrical validation")
    record["ipc_pads"]=contacts(loads((folder/(folder.name+".kicad_pcb")).read_text("utf-8-sig")),ET.parse(folder/"output/stack.ipc2581"))
    record["source_sha256"]=sha(BOARDS[folder.name]/(folder.name+".kicad_pcb"))
    record["schematic_sha256"]=sha(BOARDS[folder.name]/(folder.name+".kicad_sch"))
    record["release"]=False


def stage_inputs(folder):
    wanted=source_files(folder)
    project=folder.name
    wanted+=[folder/k for k in (project+".pdf","wiring.xml","erc.json","drc.json")]
    out=folder/"output"
    wanted.extend(p for p in out.rglob("*") if p.is_file())
    result={}
    for f in wanted:
        permitted={".json",".kicad_pcb",".kicad_sch",".kicad_pro",".kicad_mod",".kicad_sym",
                   ".xml",".step",".d356",".pdf",".png",".gbrjob",".gbr",".drl",".csv",".spice",".ipc2581",".FCStd"}
        check(f.is_file() and not f.is_symlink() and (f.suffix in permitted or f.name in {"sym-lib-table","fp-lib-table"}),"unlisted export",f.name)
        key=f.relative_to(folder).as_posix()
        check(key not in result and key.isascii(),"archive source identity")
        result[key]=f.read_bytes()
    return result


def report_csv(header,entries):
    buf=io.StringIO(newline="")
    rows_out=csv.writer(buf,lineterminator="\n")
    rows_out.writerow(header)
    rows_out.writerows(entries)
    return buf.getvalue().encode("utf-8-sig")


def brief(name,record):
    arr=record["packages"]
    swapped=record["corrected"]
    index=[
        ["用途",PURPOSE[name]],["状态","禁止加工、下单及上电，仅用于评审"],
        ["版本",record["revision"]],["板图与原理图",name+".kicad_pro"],
        ["原生封装","BeniPrototype.pretty 与 models 使用项目相对路径"],
        ["生产层","output/gbr 内为 Gerber、作业单和两份独立钻孔文件"],
        ["电测及交换","output/"+name+".d356 与 output/stack.ipc2581"],
        ["坐标","顶视，板框中心线左下角为原点，向右和向上为正，单位 mm"],
        ["板框"," × ".join(map(str,record["size_mm"]))+" mm，按刀路中心线复核，不含线宽"],
        ["采购位号",str(len(arr))+" 处，见 review/placement.csv，材料和替代件待确认"],
        ["不采购", " ".join(record["ignored"])+" 为测试焊盘或接线点"],
        ["角度","封装已含局部角。IPC 角作用在交换文件里的共用封装上，不叠加至原板"],
        ["拾取","CAD 锚点、包围盒中心和首脚是不同的基准。须向贴片厂核吸取中心、料带零度与极性"],
        ["成品外形","板体 STEP 去掉两面的外层铜及阻焊。标称厚度、叠层与板厂公差需分别确认"],
        ["复验","重导时用 scripts/eda/handoff.py，不能沿用源目录的旧交换文件"],
        ["失效范围","禁止搭接 Beni 原机电池、摄像头及未知接口"],
    ]
    if swapped:
        index.append(["共用封装修正"," ".join(sorted(swapped))+" 经单独导出并按板上焊盘复核"])
    if name=="X5Bench":
        index.append(["外购物料","output/fixture-additions.csv，核心板与安装件另核"])
    result={"scope.csv":report_csv(["核对项","限定条件"],index)}
    result["placement.csv"]=report_csv(
        ["Designator","MPN","Package","Method","Side","AnchorX_mm","AnchorY_mm","StepBoxX_mm","StepBoxY_mm",
         "Pin","PinX_mm","PinY_mm","LocalCCW_deg","KiCad_deg","IPC_relative_deg","Status"],
        [[ref,s["mpn"],s["footprint"],s["mount"],"Top",*s["anchor"],*s["center_mm"],s["reference"],*s["index"],
          s["embedded_deg"],s["place_deg"],s["ipc_turn_deg"],"REVIEW_ONLY"] for ref,s in arr.items()])
    result["drilling.csv"]=report_csv(["Plating","Reference","Pad","StartX_mm","StartY_mm","EndX_mm","EndY_mm","Tool_mm"],
                                    [[h["kind"],h["ref"],h["pin"],*h["cut"]] for h in record["drills"]])
    result["layers.csv"]=report_csv(["Feature","Thickness_mm","Datum"],[
        ["Drawing",record["nominal_mm"],"nominal"],["IPC-2581",record["mask_mm"],"outside mask"],
        ["STEP",record["step"]["measured_mm"],"board body"],*[[k,v,"stack component"] for k,v in record["layers"]]])
    result["stack-adjustments.csv"]=report_csv(["Ref","Native_Pin1_dX_mm","Native_Pin1_dY_mm",
                 "Shared_Pin1_dX_mm","Shared_Pin1_dY_mm","Exchange_CCW_deg"],
               [[r,*v[0],*v[1],arr[r]["ipc_turn_deg"]] for r,v in sorted(swapped.items())])
    return {"review/"+k:v for k,v in result.items()}


def write_archive(path,root,entries):
    with ZipFile(path,"x",compression=ZIP_DEFLATED,compresslevel=7) as z:
        for name,data in sorted(entries.items()):
            tag=ZipInfo(root+"/"+name)
            tag.compress_type=ZIP_DEFLATED
            z.writestr(tag,data)


def unpack(path,root,entries,stage):
    with ZipFile(path) as z:
        check(Counter(z.namelist())==Counter(root+"/"+k for k in entries),"invalid archive list")
        for key,data in entries.items():
            name=root+"/"+key
            check(z.getinfo(name).file_size==len(data) and z.read(name)==data,"archive content",key)
            dst=stage/key
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open("xb") as f:
                f.write(data)


def rejection(controls,label,reason,action):
    try:
        action()
    except ReviewError as exc:
        check(exc.args[0]==reason,"control failure",label,reason,exc.args)
        controls[label]=reason
    else:
        raise ReviewError("control missed",label)


def inject(folder,record):
    effects={}
    name=folder.name
    def test(file,change,label,reason,action=lambda:read_board(folder)):
        target=folder/file
        original=target.read_bytes()
        altered=change(original)
        check(altered!=original,"empty injection",label)
        target.write_bytes(altered)
        try:
            rejection(effects,label,reason,action)
        finally:
            target.write_bytes(original)
    def csv_swap(key,transform):
        def reset(raw):
            rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
            row=next(t for t in rows if t.get("Ref",t.get("Reference"))=="J1")
            row[key]=transform(row[key])
            return report_csv(list(row),[r.values() for r in rows])
        return reset
    def missing():
        f=folder/"output/gbr"/(name+"-B_Cu.gbr")
        f.rename(f.with_suffix(".held"))
        try:
            read_board(folder)
        finally:
            f.with_suffix(".held").rename(f)
    rejection(effects,"no_back_copper","film inventory",missing)
    test("output/parts.csv",csv_swap("Rot",lambda _:90),"turn","CSV rotation")
    test("output/parts.csv",csv_swap("Side",lambda _:"bottom"),"mirror","XY or side")
    test("output/parts.csv",csv_swap("PosX",lambda a:float(a)+.05),"offset","XY or side")
    test("output/gbr/"+name+"-F_Cu.gbr",lambda _: (folder/"output/gbr"/(name+"-B_Cu.gbr")).read_bytes(),"swap","film function")
    test("output/gbr/"+name+"-F_Cu.gbr",lambda b:b.replace(b",P0*%",b",A0*%"),"stale_layer","film revision")
    test("output/gbr/"+name+"-NPTH.drl",lambda b:b.replace(b"NonPlated,",b"Plated,"),"plating","plating")
    test("output/gbr/"+name+"-NPTH.drl",lambda b:re.sub(rb"T1C[\d.]+",b"T1C2.00",b,count=1),"bore","drill locations")
    if record["corrected"]:
        test("output/stack.ipc2581",lambda _:(BOARDS[name]/"output/stack.ipc2581").read_bytes(),"prior_ipc","IPC index position")
    if name=="X5Bench":
        test("output/orientation-review.csv",csv_swap("local_rotation_CCW_deg",lambda _:0),"package_turn","library rotation")
    return effects


def stable_ipc(blob):
    tree=ET.fromstring(blob)
    for tag,dates in (("HistoryRecord",("origination","lastChange")),("AvlHeader",("datetime",))):
        row=singleton(tree.findall(".//{*}"+tag),"markup history")
        for attr in dates:
            value=row.get(attr)
            check(value and re.fullmatch(r"[0-9T:+-]+",value),"history date")
            row.set(attr,"")
    def code(node):
        kind=node.tag.split("}")[-1]
        keys=tuple(sorted(node.attrib.items()))
        group=[code(c) for c in node]
        if kind in ("DictionaryUser","DictionaryStandard","DictionaryLineDesc","EntryUser","LayerFeature","Set","LogicalNet","Bom","BomItem","Avl"):
            group.sort()
        return (node.tag,keys,(node.text or "").strip(),tuple(group))
    for entry,reference in [("EntryUser","UserPrimitiveRef"),("EntryStandard","StandardPrimitiveRef"),("EntryLineDesc","LineDescRef")]:
        symbols={}
        for el in tree.findall(".//{*}"+entry):
            key=el.attrib.pop("id")
            check(key not in symbols,"duplicate interchange identifier")
            symbols[key]=el.attrib["id"]=digest(repr(code(el)).encode("utf8"))
        for ref in tree.findall(".//{*}"+reference):
            ref.attrib["id"]=symbols[ref.get("id")]
    return code(tree)


def evaluate(folder,swapped,work):
    record=read_board(folder)
    check(set(swapped)=={k for k,v in record["packages"].items() if v["ipc_turn_deg"]==180},"IPC turn list")
    record["corrected"]=swapped
    archived_analysis(folder,record)
    measure_solids(folder,record,work)
    record["controls"]=inject(folder,record)
    return record


def prepare(source,root,target,write):
    name=source.name
    inputs=stage_inputs(source)
    ipc="output/stack.ipc2581"
    raw=inputs[ipc]
    fresh,swapped=native_ipc(source,raw,root/("ipc-"+name))
    if not write:
        with ZipFile(target) as package:
            packaged=package.read(name+"/"+ipc)
        check(stable_ipc(packaged)==stable_ipc(fresh),"export revision")
        fresh=packaged
    inputs[ipc]=fresh
    local=root/name
    for key,data in inputs.items():
        path=local/key
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data)
    record=evaluate(local,swapped,root)
    inputs.update(brief(name,record))
    if write:
        write_archive(target,name,inputs)
    final=root/"readback"/name
    unpack(target,name,inputs,final)
    extracted=read_board(final)
    check(extracted["bores"]==record["bores"] and extracted["packages"].keys()==record["packages"].keys(),"archive reread")
    record.pop("bores")
    record.update(name=name,purpose=PURPOSE[name],files=len(inputs),bytes=target.stat().st_size,archive=target.name,
                  sha256=sha(target),prior_ipc=digest(raw),review_ipc=digest(fresh))
    return record


def run(destination,write):
    if write:
        destination.mkdir(parents=True,exist_ok=False)
    analyze(PROTO/"interfaces")
    verify_set(PLATFORM)
    reports={}
    for name,folder in BOARDS.items():
        print("Reading",name,flush=True)
        archive=destination/(name+"-P0-"+FIRST+".zip")
        with tempfile.TemporaryDirectory(prefix="beni-"+name+"-") as tmp:
            report=prepare(folder,Path(tmp),archive,write)
            reports[name]=report
            print(name,len(report["packages"]),report["step"]["drill_count"],report["ipc_pads"],sorted(report["corrected"]),flush=True)
    result=destination/"review.json"
    evidence=dict(release=False,tested_hardware=False,boards=reports)
    if write:
        dump(result,evidence)
    check(load(result)==json.loads(json.dumps(evidence)),"incorrect package report")
    check({q.name for q in destination.iterdir()}=={"review.json",*[item["archive"] for item in reports.values()]},"archive list")
    return evidence


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path,nargs="?",default=DEST)
    cli.add_argument("--create",action="store_true")
    args=cli.parse_args()
    run(args.folder.resolve(),args.create)


if __name__=="__main__":
    main()
