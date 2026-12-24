import json,sys,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from layout_esc import WORK,ROOT,OUTPUT

KEYS={
    "PDB_Carrier_Board":"配电 机身控制 总线",
    "BMS_Substrate":"电池管理 均衡 保护 充电",
    "Stereo_Bridge":"双目同步 双目汇接",
    "Inertial_Mezzanine":"惯性测量",
    "Charging_Edge_Card":"充电接口",
    "Head_FanPcb":"风机换相",
    "PCB_CPU_Core":"主控 X5 无线 蓝牙 存储 数字音频",
    "PCB_ISP_Core":"影像处理 A350",
    "PCB_Sensor_Core":"主摄 传感器",
    "PCB_UWB_Core":"超宽带定位",
    "PCB_Yaw_Core":"偏航驱动 总线 电流采样",
    "PCB_Encoder_Core":"磁极换相 绕组星点"
}
for i in range(1,4):KEYS["PCB_Mic%d_Core"%i]="收音 第%d路麦克风"%i
for s,t in (("Left","左"),("Right","右")):
    KEYS["PCB_Eye"+s[0]+"_Core"]="灯眼 "+t+"灯板"
    KEYS["Stereo_Sensor_PCB_"+s]="感知摄像头 "+t+"感知"
    KEYS["Wheel_Star_Laminate_"+s]="轮端汇流 "+t+"相线"
    for axis,loc in zip(["Hip","Knee","Wheel"],["髋","膝","轮毂"]):
        KEYS[axis+"_ESC_Substrate_"+s]="运动驱动 "+t+loc+"驱动"

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def length(q):return len(q) if isinstance(q,list) else None

def inventory(jobs,selected=None):
    roles=defaultdict(list)
    index={}
    boards={}
    seen=set()
    for folder in jobs:
        d=WORK/folder
        a=json.loads((d/"assembly.json").read_text("utf8"))
        if digest(d/"assembly.FCStd")!=a["sha256"]:raise ValueError(("source",folder))
        for row in a["parts"]:
            k=row["id"]
            index[k]=folder,row
            if k not in {"PCB_CPU_U8_Base","PCB_CPU_U9_Base"} and row["material_key"] in ("PCB_GLASS","PCB_FR4") and not k.endswith("Insulator_Left") and not k.endswith("Insulator_Right"):seen.add(k)
        boards.update(a["pcbs"]["boards"])
    for i in range(1,4):
        k="Head_Mic%d_Prepreg"%i
        parent="PCB_Mic%d_Core"%i
        if k in seen and parent in boards and parent in index[k][1]["mating_targets"]:seen.remove(k)
    excess=(seen|set(boards))-set(KEYS)
    if excess:raise ValueError(("unassigned board",excess))
    rows={}
    for k,labels in KEYS.items():
        if k not in index:raise KeyError(k)
        job,model=index[k] if selected is None else selected[k]
        if selected is not None:
            if job!=index[k][0] or not model["mating_targets"] or not all(m in selected for m in model["mating_targets"]):
                raise ValueError(("seats",k,job,index[k][0],model["mating_targets"]))
        reg=boards.get(k,{})
        data=reg
        folder=WORK/job
        file=folder/"assembly.json"
        if "package_source" in reg:
            file=ROOT/reg["package_source"]
            if digest(file)!=reg["digest"]:raise RuntimeError(k)
            data=json.loads(file.read_text("utf8"))
        candidate=None
        if "_ESC_Substrate_" in k and job=="trunk02":
            f=OUTPUT/("foc_8323_"+k.split("_")[-1].lower()+".json")
            design=json.loads(f.read_text("utf8"))
            candidate=dict(file=str(f.relative_to(ROOT)),sha=digest(f),lands=len(design["pads"]),vias=len(design["vias"]),design=design["layout"])
        parts=data.get("parts",data.get("components"))
        names=[q["ref"] for q in parts if isinstance(q,dict) and "ref" in q] if isinstance(parts,list) else None
        limits={
            "Stereo_Bridge":"connector envelope only, no manufactured routing",
            "Inertial_Mezzanine":"IMU and footprint, interconnect incomplete",
            "Charging_Edge_Card":"USB subassembly, no production artwork",
            "Head_FanPcb":"commutation envelope only"
        }
        scope=limits.get(k,"candidate layout")
        if k.startswith("Stereo_Sensor_PCB"):scope="land geometry only, not package pin or inner-layer verification"
        if k.startswith("Wheel_Star"):scope="passive coil termination"
        if k in ("PCB_CPU_Core","PCB_ISP_Core","PCB_Sensor_Core"):scope="terminal abstracts where BGA maps are missing"
        if data.get("rationale") and data.get("copper"):scope=data["rationale"]
        layers=data.get("layers",data.get("stack_copper",data.get("stack")))
        r=dict(roles=labels.split(),job=job,source=str(file.relative_to(ROOT)),sha=digest(file),size=model["dims_mm"],material=model["material_key"],
              mount=model["mount"],mates=model["mating_targets"],frame=reg.get("plane"),layers=length(layers),components=length(parts),refs=names,
              lands=length(data.get("pads")),vias=length(data.get("vias")),routes=length(data.get("routes")),nets=len({q["net"] for q in data["pads"] if "net" in q}) if data.get("pads") else None,
              art=bool(data.get("copper")),alternative=candidate,scope=scope)
        if selected is not None:
            r.update(fixing=[dict(id=m,process=selected[m][1]["mount"],material=selected[m][1]["material_key"]) for m in model["mating_targets"]])
        if "active_layers" in data:
            installed_layers=data["active_layers"]
            if not isinstance(installed_layers,list) or len(installed_layers)!=len(set(installed_layers)):raise ValueError((k,"physical copper"))
            if not {a["layer"] for a in data["routes"]}<=set(installed_layers):raise ValueError((k,"route on absent plane"))
            enabled=set(installed_layers)
            if not enabled<={a["layer"] for a in data["copper"]}:raise ValueError((k,"empty conductive plane"))
            if k.startswith("Wheel_Star_"):
                ts=data["stack"]
                if len(ts)!=len(enabled)*2-1 or min(ts)<=0 or abs(abs(data["end_y"]-data["start_y"])-sum(ts))>1.e-5:raise ValueError((k,"laminate sequence"))
                r["dielectric_thickness_mm"]=ts[1::2]
                r["copper_thickness_mm"]=ts[::2]
            r["layers"]=len(enabled)
            r["layout_planes"]=installed_layers
            r["copper_regions"]=sum(a["layer"] in enabled for a in data["copper"])
        if names and "Wheel_" not in k and "_ESC_Substrate_" in k:
            r["DNP"]=["R7"]
            r["components"]-=int("R7" in names)
        rows[k]=r
        for label in labels.split():roles[label].append(k)
    assert all(k in roles[r] for k,q in rows.items() for r in q["roles"])
    assert all(r in rows[k]["roles"] for r,v in roles.items() for k in v)
    missing={"独立 Lens 板":"未见独立镜头基板及致动器证据。光学镜组落在主摄传感板前方。","镜头驱动":"未确认独立对焦或变焦电机、引脚及控制器。","绝对角度编码器":"检测环提供六步换相。回转圈数与 ±2° 回中缺独立位置证据。","滚转俯仰驱动":"待核云台轴数及机械同步关系，不按名称增加板。"}
    return dict(scope="Physical instances of this design, not a manufacturer count. Display electrodes and flex leads excluded. Unknown is null. Alternative layouts are excluded from the physical count.",count=len(rows),artwork=sum(r["art"] for r in rows.values()),roles=roles,boards=rows,unconfirmed=missing)

def assembled():
    sys.path.insert(0,str(ROOT/"cad"))
    from assembly_sources import installed,AS_BUILT,dump
    parts,docs,_=installed()
    out=inventory(list(docs),parts)
    if set(out["boards"])!={b for job in docs.values() for b in job["pcbs"]["boards"]}:raise ValueError("unmatched board record")
    dump(AS_BUILT/"board_register.json",out)
    print("registered",out["count"],out["artwork"],sum(len(r["mates"]) for r in out["boards"].values()))
    return out

if __name__=="__main__":
    if "--assembled" in sys.argv:
        assembled()
        sys.exit(0)
    out=inventory(sys.argv[1:] or ["trunk02","nest02","yawpcb03","hall02"])
    (WORK/"head01"/"board_register.json").write_text(json.dumps(out,indent=1,ensure_ascii=False),"utf8")
    print(out["count"],out["artwork"],"with copper geometry")
    print([k for k,x in out['boards'].items() if not x["art"]])
