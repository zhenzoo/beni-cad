from drive_comparison import Board,ROOT,WORK,GRAY,INK
from pathlib import Path
import sys
import json


def export(job):
    p=WORK/job
    b=Board(1760,2076)
    manifest=json.loads((p/"assembly.json").read_text("utf8"))
    audit=json.loads((p/"electrical.json").read_text("utf8"))
    scene=json.loads((p/"coat.receipt.json").read_text("utf8"))
    if manifest["sha256"]!=scene["freecad_sha256"] or audit["cad"]!=manifest["sha256"]:raise ValueError("Rebuild")
    ref=audit["electronics"]["Wheel_ESC_Substrate_Left"]
    counts=ref["counts"]
    layers=len(audit["routed_layers"])
    if not all(counts["L"+str(k+1)]>1 for k in range(layers)):raise ValueError(counts)
    b.type(80,34,"Motor control","r",99)
    b.type(661,43,"轮毂驱动板","cb",83)
    b.type(1674,96,"Beni    /    02 D","mono",30,GRAY,"r")
    b.panel(80,179,1600,900,p/"coat_angle.png")
    b.type(81,1116,"左上为控制器，右上为三相驱动器。下方收发器连接机身串口，顶部焊盘引出电机三相。","cn",34)
    b.panel(80,1220,779,492,p/"coat_mounted.png")
    b.panel(901,1220,779,492,p/"coat_chip.png")
    for x,en,cn,spec in [(80,"Under the cap","轮端后盖内侧",f"Ø{ref['geometry'][0]:.2f} mm   /   {layers} 层铜   /   {audit['vias']} 个过孔"),
                   (901,"Power stage","三相驱动",f"DRV8316R   /   40 引脚及散热焊盘")]:
        b.type(x,1733,en,"r",57)
        b.type(x,1798,cn,"cb",47)
        b.type(x,1870,spec,"cn",35,GRAY)
    b.rule(1941)
    b.type(81,1966,"重建设计    /    设备地址与串口速率有公开记录。芯片选型、具体板位与布线按安装空间推定。","cn",30,GRAY)
    b.type(81,2014,"验证范围    /    已核板层、引脚连接和设定时序。整机峰值扭矩与热余量仍待核实。","cn",30,GRAY)
    out=ROOT/"deliveries/modules/02-drive-board.jpg"
    b.im.save(out,quality=96,subsampling=0)
    b.im.thumbnail((838,1018))
    b.im.save(p/"drive_board.jpg",quality=93)
    print(out)


def verify_right():
    from check_8323 import pin_check,signals,recover,make_graph,check,OUTPUT
    from continuity_media import sha,get,AS_BUILT
    import module_wheel_leg as w
    import math
    key=w.PAD
    inputs=[WORK/"esc02R/assembly.json",WORK/"esc02R/assembly.FCStd",AS_BUILT/"board_register.json",
            AS_BUILT/"interfaces.json",AS_BUILT/"copper_audit.json",OUTPUT/"foc_8323_right.json",
            WORK/"drive_check01/copper_Right.json",ROOT/"scripts/check_8323.py",ROOT/"scripts/laminate.py"]
    assembly,cad,boards,links,audit,netlist,history=inputs[:7]
    reg=get(boards)["boards"][key]
    if reg["job"]!="esc02R" or reg["sha"]!=sha(assembly):raise ValueError("board source")
    document=get(assembly)
    h=sha(cad)
    if any(q!=h for q in (document["sha256"],get(links)["installation"]["esc02R"],get(audit)["assembly"]["esc02R"])):raise ValueError("CAD revision")
    b=document["pcbs"]["boards"][key]
    t=get(netlist)
    if get(history)["sha256"]!=sha(netlist):raise ValueError("resistance estimate revision")
    checks={"pads":"pads","components":"parts","vias":"vias","routes":"routes","stack_copper":"layers","copper":"copper"}
    for lhs,rhs in checks.items():
        if b[lhs]!=t[rhs]:raise ValueError(("artwork",lhs))
    check(t)
    if pin_check(b):raise ValueError("IC netlist")
    b.update(width=b["radius_mm"]*2,height=b["radius_mm"]*2)
    m=recover(b["copper"])
    if make_graph(m,b,True):raise ValueError("electrical open")
    ia=next(p for p in b["vias"] if p["net"]=="IA" and (p["x"],p["y"])==(3.1,-1.))
    removed=dict(b,vias=[p for p in b["vias"] if p!=ia])
    missing=make_graph(m,removed)
    if not any(r[0]=="open" and r[1]=="IA" and "U2.5" in r[2] for r in missing):raise ValueError("open not detected")
    control={}
    for ref,pin,net in (("Q2",4,"LV"),("J1",3,"B"),("U1",33,"GND")):
        mutated=dict(b,pads=[dict(q,net=net) if (q["ref"],q["pin"])==(ref,pin) else q for q in b["pads"]])
        bad=pin_check(mutated)
        if not bad or bad[0][:2]!=(ref,pin) or bad[0][-1]!=net:raise ValueError(("wrong pad",ref,pin))
        control[ref]=bad[0]
    members={p["ref"]:p for p in b["components"]}
    if set(members)!=set(reg["refs"]) or len(members)!=reg["components"]:raise ValueError("bill of materials")
    parts=w.m.rack()[0]
    fitted=[v for k,v in parts.items() if k.startswith("Wheel_ESC_") and k.endswith("_Right") and "ref" in v["detail"]]
    placed={v["detail"]["ref"]:v for v in fitted}
    if len(fitted)!=len(placed) or placed.keys()!=members.keys():raise ValueError("package inventory")
    for ref,ic in members.items():
        r=placed[ref]
        if r["document"]!="esc02R" or any(r["detail"][a]!=v for a,v in ic.items()):raise ValueError(("package",ref))
    transistor=[k for k in members if k.startswith("Q")]
    if set(transistor)!={"Q"+str(j) for j in range(1,7)} or len({members[q]["label"] for q in transistor})!=1:raise ValueError("three phase")
    phases={}
    for index,phase in enumerate("UVW"):
        pair=("Q"+str(2*index+1),"Q"+str(2*index+2))
        high,low=[{p["pin"]:p["net"] for p in b["pads"] if p["ref"]==key} for key in pair]
        for table,source,gate,drain in ((high,phase,"G"+phase,"VM"),(low,"R"+phase,"L"+phase,phase)):
            if [table[i] for i in range(1,10)]!=[source]*3+[gate]+[drain]*5:raise ValueError(("half bridge",phase))
        phases[phase]=pair
    if members["U1"]["label"]!="DRV8323RS":raise ValueError("retired controller")
    pads=[q for q in b["pads"] if q["ref"]=="U1"]
    pins=[q["pin"] for q in pads if q["kind"]!="thermal"]
    if sorted(pins)!=list(range(1,49)) or [(p["pin"],p["net"]) for p in pads if p["kind"]=="thermal"]!=[(49,"GND")]:raise ValueError("exposed pad")
    count={k:len(b[j]) for k,j in [("layers","stack_copper"),("lands","pads"),("vias","vias"),("routes","routes"),("components","components")]}
    count.update(nets=len(set(q["net"] for q in b["pads"])))
    if any(reg[k]!=v for k,v in count.items()):raise ValueError("registry")
    signals_by_kind=signals(b)
    if set(range(count["layers"]))!={q["layer"] for q in b["copper"]}:raise ValueError("empty copper")
    joints=parts["Wheel_ESC_Joints_Right"]
    if joints["detail"]["sites"]!=joints["solid_count"] or joints["solid_count"]+parts["Wheel_ESC_Interfaces_Right"]["solid_count"]!=count["lands"]:raise ValueError("contact sites")
    if parts["Wheel_ESC_IC_Pins_Right"]["solid_count"]!=sum(q["ref"][0] in "UQ" for q in b["pads"]):raise ValueError("leads")
    mask=parts["Wheel_ESC_Mask_Right"]
    metal=[parts["Wheel_ESC_L"+str(i+1)+"_Right"]["detail"]["thickness_mm"] for i in range(count["layers"])]
    prepreg=parts[key]["detail"]["dielectric"]
    if metal!=b["stack_copper"] or prepreg!=b["dielectric"]:raise ValueError("dielectric")
    depth=2*mask["detail"]["base"]+sum(metal+prepreg)
    measured=w.vertices("Wheel_ESC_Mask_Right")[:,1]
    if any(not math.isclose(depth,q,abs_tol=.001) for q in (b["thickness_mm"],max(measured)-min(measured))):raise ValueError("layer stack")
    return dict(cad=h,parts={k:r["label"] for k,r in members.items() if k.startswith(("U","Q"))},
                counts=count,phases=phases,driver_pins=len(pins),power=len(transistor),width_mm=2*b["radius_mm"],thick_mm=b["thickness_mm"],
                signals=signals_by_kind,missing_via=missing,pin_faults=control,source_sha={p.relative_to(ROOT).as_posix():sha(p) for p in inputs})

def publish_sheet(job,plate,clip,angle=0):
    from drive_comparison import Studio,PAPER,STEEL
    from drive_sequence import read,safe_job,TAKES,expose,finish,raw,dump,get,Text,Image,frame_check,open_layers,sha
    import module_wheel_leg as w
    import numpy as np
    base=safe_job(job)
    base.mkdir(exist_ok=True)
    result=verify_right()
    counts=result["counts"]
    driver=result["parts"]
    inputs=[Path(__file__)]+[ROOT/p for p in result["source_sha"]]+[ROOT/p for p in
        ("scripts/drive_comparison.py","scripts/drive_sequence.py","blender/shot_type.py","scripts/field_sound.py","scripts/slate_finish.py","cad/module_wheel_leg.py")]
    for tag in (plate,clip):
        doc=TAKES/tag/"shots.json"
        receipt=get(doc)
        if receipt["drawing"]!=sha(ROOT/"cad/beni_assembly.FCStd"):raise ValueError("assembly")
        inputs.append(doc)
        inputs.extend(ROOT/k for k in receipt["sources"])
    hero=read(plate,"esc")
    if set(hero)!={0,1,2}:raise ValueError("angles")
    a,b=open_layers([clip],"legA","legB",w.SAMPLES,True)
    panel=Studio(2124,"Motor","control","轮毂驱动板","02 D")
    k=angle
    img,meta=hero[k]
    if meta["layer"]!="details" or meta["screen_error"]>.04:raise ValueError("plate")
    inputs.append(img)
    title=Text(k,finish(raw(hero[k]),.81))
    spots=[("Q2","POWER STAGE","三相功率管",f'{result["power"]} × '+driver["Q2"],149),
           ("U1","GATE DRIVER","栅极驱动器",driver["U1"],465),
           ("U3","TRANSCEIVER","通信收发器",driver["U3"],766)]
    for key,en,cn,spec,y in spots:
        item="Wheel_ESC_"+key+"_Right"
        if item not in meta["visible"]:raise ValueError(item)
        title.block(en,cn,spec,59,y,tip=meta["pixels"][item],scale=1.27)
    if np.min(np.diff(np.array(title.points)[:,1]))<95:raise ValueError("leader order")
    panel.tile(60,161,1800,1013,title.im)
    panel.type(60,1197,f'Ø{result["width_mm"]:.2f} mm    /    板厚 {result["thick_mm"]:.2f} mm',"cb",39,PAPER)
    panel.type(1860,1202,f'{counts["layers"]} 层铜    /    {counts["vias"]} 个过孔    /    {counts["components"]} 个元件',"cn",37,STEEL,"r")
    rows=[(409,60,(351,36,1919,918),"Inside the hub","轮毂后盖内侧",f'主控    /    '+driver["U2"]),
          (451,974,(457,72,1897,882),"Three phases","三相半桥",f'{" / ".join(result["phases"])}    每相 {len(result["phases"]["U"])} 颗功率管')]
    for i,x,crop,en,cn,spec in rows:
        layer,r=expose(a,b,i)
        frame_check(i,r,w.layer_clock(i),w.profile(i)["camera"])
        if r["layer"]!="board" or r["housing"] or r["shield"] or r["components"]!=meta["components"]:raise ValueError("mounted")
        inputs.append(a[i][0])
        panel.tile(x,1300,886,498,Image.fromarray(finish(layer,.81)[:,:,::-1]),crop)
        right=panel.type(x,1821,en,"r",56,PAPER)
        panel.type(right+31,1829,cn,"cb",45,PAPER,maxw=x+886-right-31)
        panel.type(x,1910,spec,"cn",36,STEEL,maxw=886)
    panel.footer("右轮工程重建    /    原厂芯片型号待核","已核模型板层、焊盘、引脚与布线连通性")
    rep=base/"esc.json"
    dump(rep,dict(result,angle=angle,anchors=title.points,marks=title.boxes,frames=[r[0] for r in rows]))
    panel.publish(base,"02-drive-board",inputs+[rep])

if __name__=="__main__":
    if sys.argv[1]=="--sheet":publish_sheet(*sys.argv[2:5],int(sys.argv[5]) if len(sys.argv)>5 else 0)
    elif sys.argv[1]=="--check":
        from continuity_media import safe_job,dump
        r=verify_right()
        d=safe_job(sys.argv[2])
        d.mkdir(exist_ok=True)
        dump(d/"esc.json",r)
        print(r["parts"],r["counts"],r["missing_via"])
    else:export(sys.argv[1])
