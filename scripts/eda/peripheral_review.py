import argparse
import csv
import json
from pathlib import Path

from beni_stack import ROOT, FIELD, SOURCE, digest, need, table
from peripheral_paths import survey
from peripheral_signal import solve_network, bounds
from prototype_build import fresh_copy, safety, load
from spice import must_reject


SCENES=[
("摄像头","主摄至影像处理器","图 27、28","image.D0+ image.D0- exposure camera_select bias.AV_2V8",
 "首轮单排 27 位不再用于配座。新照片的上下两排各有 20 个位置，固定耳另计。",
 "在断电拆离状态拍同面标尺、插座和两端接触面，量首尾距和排距，再建立独立通断表。",
 "未知触点不套用旧针序，不把两排合成一排。"),
("双目","前下方相机至上层计算板","附录 B","stereo.LD+ stereo.RD- stereo.LC- stereo.RC+",
 "旧模型由左右相机经汇接板和机身板转接到上层芯片。中途有连接器不等于中途做图像处理。",
 "核感光芯片丝印和同步脚，逐段确认左右、极性、对地与接收端。",
 "出现转码器、桥片或交换线对时，重画对应链路。"),
("惯性传感","惯性测量板至上层计算板","首轮 IMU 板","CLK MISO MOSI SS IRQ",
 "重建用独立时钟、选通、两根数据线和中断。现有材料不能确定总线时钟及模式。",
 "记录器件标记、供电和中断走向。确认总线后再比对同步信号和帧时间戳。",
 "方向、时间基准和中断来源未核时不参与闭环控制。"),
("板间桥","影像处理器至视觉计算板","首轮 JX 与 JI","isp.+ isp.- osc card",
 "首轮假设 28 芯反序，软件存在跨芯片服务。物理传输类型仍然未知。",
 "核两端锁扣、导体数、线序和地分组。确认实际接口后，再量编码流带宽与时序。",
 "跨芯片服务名不能证明板间走 USB。"),
("存储","计算板与外置存储","首轮板图与 0300 软件记录","mmc.0 mmc.CLK mmc.RESET microsd sdio_cpu card",
 "旧模型将卡座放在影像板，计算板同名 SD_D0 接无线芯片。软件能导出存储内容，两块板同名网不相连。",
 "核卡座数据脚和检测脚分别到哪颗器件，查实际存储料号、密度和内存训练日志。",
 "未确认卡座归属或控制器复用时，禁止跨板合并网络。"),
("三麦","三只数字麦克风至采集端","产品调研第 2.2 节与 T5838 候选","Mic1.U1.data Mic2.U1.data Mic3.U1.data Mic1.U1.clk Mic3.U1.bias",
 "两只麦克风共享 PDM0 的不同边沿，第三只用 PDM1。两条数据线可承载三路单比特信号。",
 "核 SELECT、时钟频率、占空比和同步偏斜。比对声孔与三处方位的声道编号。",
 "同一线上同一边沿有两个驱动，或实测偏斜超出模型时暂停。"),
("扬声器","数字音频至功放和两线扬声器","第 2.2 节与 AW88166 候选","amp.B5 amp.A3 amp.A4 speaker.positive speaker.negative",
 "功放输入与扬声器输出分段检查。重建的两根扬声器线都接到功放输出。",
 "确认功放后缀、扬声器额定阻抗和热路径。输出端采用差分测量。",
 "不得把任一扬声器端子当作公共地。"),
("测距","上层计算板至 UWB 与天线","图 07 与 MK8000 候选","uwb.12 uwb.13 uwb.4 uwb.27 aerial.0 aerial.3",
 "实拍有 UWB 标记。重建位置与数字线可追踪，GPIO 功能、收发方向及天线馈点仍待核。",
 "拍模组完整丝印、屏蔽罩四周与线端。按厂商图确认参考地、天线区和数字电平。",
 "相同网络名无法证明复用功能、匹配或射频性能。"),
("前脸灯","控制总线至左右灯板","附录 B 与 LP5009 候选","LED.L.17 LED.R.17 LED.L.18 LED.R.19 LED.L.A LED.R.G",
 "重建的两板共享时钟和数据线，地址脚配置不同。旧板每侧七个发光位置。",
 "核驱动器和地址绑定位，量两根线上升与下降时间、总电容和使能时刻。",
 "地址相同或边沿越界时不替换原物料。"),
("电池","九位重建接口至保护与监测","图 09 与首轮电量板","gauge.3 gauge.4 gauge.5 gauge.6 gauge.7 presence",
 "铭牌可确认 14.4 V 与充电限制 16.8 V。电量板的总线、告警和识别针是假设。",
 "先取得原厂端子定义和防护资料，核保护、极性、降压及反灌隔离。",
 "电池独立隔离，不从针数或线色推定电压，不直连 5 V 试板。"),
("电源","主供电与独立电压检测","图 09 与首轮两条线束","bus.CPU.U8.1 bus.CPU.R145.1 sense sense_common_source power_good",
 "旧主供电从云台板穿过，检测走 60 位排线第 58、59 位。两路只在下游板外共源。",
 "查独立电源线、屏蔽和采样回路，实测分压器、输入量程与过压保护。",
 "上层板内把检测线直接当主供电，或把分压节点短接到电池时拒绝。"),
("隐藏接口","挡件后的 USB-C 小板","附录 B 与可见接口首轮图","port.A5 port.B5 port.A6 port.B7 port.A4",
 "这里的连线仅为原有 16 芯模型。机身板 JC 另有两个固定脚。拆机补记提到的 18P 线独立保留。",
 "拆电池和挡件后分别记录插座方向、锁扣及两端。先核线数、触点分组和两板间的真实去向。",
 "用途、全功能声明、针序和是否共用原接口都未实测。"),
("机身控制","主机至下层控制板","附录 B","uart_out uart_in key ready",
 "旧图的串行线到测试焊盘为止。下层控制器仍有未分配焊盘，多颗单片机的分工未知。",
 "拍下全部单片机、晶振、复位和调试焊盘。按原理或断电测绘确定供电域与收发方向。",
 "测试点通了不能推断处理器接收，更不能直接套用 1.8 V X5 试板。"),
("云台","云台控制与霍尔反馈","附录 B 与首轮 Yaw","yaw.rs6 yaw.rs7 hall.0 hall.1 hall.2 yaw.1",
 "模型对照一组差分通信、三路相线和三路霍尔。报告称云台和髋同型，驱动板仍可能不同。",
 "查电机铭牌、相序、霍尔电源、回传相位、偏航软限与线束弯折。",
 "未接实物，不能依据同型推断相序、驱动电流或转矩。"),
("轮腿","髋、膝与轮毂控制","附录 B 与首轮左右驱动","foc_8323_left.RS_A foc_knee_right.RS_B wheel_right.RS_A foc_knee_left.H1 wheel_left.H2",
 "首轮左右独立，膝和轮分别有驱动实例。三根霍尔信号在板内接至控制器。",
 "逐侧核电机、驱动板版本、位置传感器、总线终端与支路电源。区分电机转速和输出转速。",
 "膝有一级行星减速，轮毂直驱。禁止直接复用同一输出转速。"),
("散热","上层 5 V 至风扇与转速回传","首轮 Fan 板","fan fan_drive fan_speed return.Fan.UF.2",
 "四线供电、控制与测速来自重建。实物转速信号方式和风道未知。",
 "核转向、测速输出类型、额定电压、叶轮间隙和壳内风道。",
 "转速电平和风道未核，不能据此证明散热达标。")
]


def unique_traces(graph):
    first=graph["original"]
    added=graph["expanded"]
    identity=lambda s:min(tuple(s),tuple(reversed(s)))
    known={identity(v):k for k,v in first.items()}
    need(len(known)==len(first),"repeated legacy path")
    keys={}
    for k,v in added.items():
        token=identity(v)
        keys[k]=known.setdefault(token,k)
    return keys,len(known)


def projected(graph,sim):
    mapping,count=unique_traces(graph)
    paths={**graph["original"],**graph["expanded"]}
    def group(title,name,basis,selection,scope,first,hold):
        keys=selection.split()
        need(len(keys)==len(set(keys)) and all(k in paths for k in keys),"scene references")
        return dict(title=title,name=name,basis=basis,traces={k:paths[k] for k in keys},finding=scope,measure=first,stop=hold)
    rows=[group(*record) for record in SCENES]
    need(len(rows)==len({s["title"] for s in rows}) and set(k for s in rows for k in s["traces"])<=set(paths),"views")
    return dict(release=False,measured=False,scenes=rows,counts={"legacy":len(graph["original"]),
                "unique":count,"new":count-len(graph["original"])},
                settings=graph["addresses"],calculated=graph["pdm"],candidate=sim["proposed"],previous=sim["baseline"],
                signals=[{k:q[k] for k in ("ohm","pf","time_ns","voltage_V","rise_ns","spice_rise_ns","minimum_ns")}
                         for q in sim["simulation"] if q["leak_uA"]==0])


def limited(graph,sim):
    need(graph["release"] is False and graph["hardware_measured"] is False and
         sim["release"] is False, "no hardware release")
    need(graph["ports"]["protocol"] is None and not graph["ports"]["assigned_pins"] and
         graph["ports"]["measured_lead"] is None, "unsupported connector assignment")
    need(sim["baseline"]["failures"]>0 and not sim["proposed"]["failures"] and
         sim["low_cap"]["failures"]==["fast"], "rise envelope")
    for row in sim["simulation"]:
        reference=bounds(row["ohm"],row["pf"],row["voltage"],row["leak_uA"])
        need(row["failures"]==reference["failures"] and abs(row["spice_rise_ns"]-reference["rise_ns"])<.02,
             "wrong rise time")
    for key in ["Mic1.U1.data","Mic2.U1.data","Mic3.U1.data","image.D0+","isp.+","stereo.LD-"]:
        need(any(".BND" in k for k in graph["original"][key]),"no ball data")


DOCUMENTS={
    "AW88166": {
        "file": "AW88166.pdf",
        "url": "https://uploadcdn.oneyac.com/upload/document/1753847259659_6838.pdf",
        "sha256": "fc0cbe7cc59eaaaee994e5e646be96b392684b0fd97d70e8ce04a0963a72eb8f",
        "pages": [
            3,
            5
        ]
    },
    "LP5009": {
        "file": "LP5009.pdf",
        "url": "https://www.ti.com/lit/ds/symlink/lp5009.pdf",
        "sha256": "84235abf85686ac5b07e3e29e0a8d4be17c4026c1ea7b44a90b5bffc7d1ce7f7",
        "pages": [
            4,
            9,
            21
        ]
    },
    "MK8000": {
        "file": "MK8000.pdf",
        "url": "https://www.silicontra.com/Uploads/litpic/product125/68b934a2e8f753.17423763.pdf",
        "sha256": "62694a11e48da220f5b265dec0726797b8158fef3800d2a943363ff6de6d918c",
        "pages": [
            10,
            11
        ]
    },
    "T5838": {
        "file": "T5838.pdf",
        "url": "https://d17t6iyxenbwp1.cloudfront.net/s3fs-public/2026-01/DS-000383-T5838-Datasheet-v1.2.pdf",
        "sha256": "5befb710bfe7a415cdc1aba41ebc18b484d7f9fc320ce15a7481507531cf58a4",
        "pages": [
            7,
            11,
            32,
            33
        ]
    },
    "thvd1450": {
        "file": "thvd1450.pdf",
        "url": "https://www.ti.com/lit/ds/symlink/thvd1450.pdf",
        "sha256": "414d05cf8239e28e1785869a2f446bf09aaa10e509dbf303d9b123bdeb9d18e7",
        "pages": [
            9,
            10,
            11,
            23
        ]
    }
}


def foreign():
    for item in DOCUMENTS.values():
        file=SOURCE/"official"/item["file"]
        need(file.is_file() and not file.is_symlink() and digest(file)==item["sha256"],
             "changed vendor file "+item["file"])
    evidence=ROOT/"deliveries/prototype/compute/original/stack.json"
    original=load(evidence)
    camera=original["contacts"]
    field=json.loads(FIELD.read_text("utf8").split("=",1)[1])
    need(camera["source"]==field["images"][27]["sha256"] and len(camera["sites"])==40 and
         camera["vendor_polarity"] is None and original["device_power_on"] is False,"camera identity")
    for i in (7,9,27,28):
        item=field["images"][i-1]
        file=SOURCE/"beni-product-research"/item["path"]
        need(digest(file)==item["sha256"],"evidence photograph "+str(i))
    return {"manuals":DOCUMENTS,"original":digest(evidence)}


def workers():
    files=["peripheral_paths","peripheral_signal","peripheral_bus","peripheral_register",
           "peripheral_review","beni_stack","spice","coupon","prototype_build"]
    paths=[Path(__file__).with_name(k+".py") for k in files]
    paths+=[ROOT/"scripts"/(n+".py") for n in ("installed_fv","assembled_interfaces","flow_timing",
                                               "board_register","head_binding")]
    paths.append(ROOT/"cad/pose_catalog.py")
    return {p.relative_to(ROOT).as_posix():digest(p) for p in paths}


def details(g,s,stack,parts,lands):
    from peripheral_register import check_physical
    from peripheral_bus import load_window
    from copy import deepcopy
    limited(g,s)
    for board in stack:
        check_physical(board)
    obj=projected(g,s)
    seen=obj["counts"]
    seen.update(boards=len(stack),networks=len({p[0].split(".")[0] for p in lands}),
                lands=len(lands),physical=sum(b["pads"] for b in stack),parts=len(parts),
                vacant=sum(p[5]=="DNP" for p in parts),pairs=len(g["pairs"]),decks=len(s["trials"]),
                selected=sum(len(q["traces"]) for q in obj["scenes"]))
    seen["fitted"]=seen["parts"]-seen["vacant"]
    need(seen["fitted"]==sum(r["installed"] or 0 for r in stack) and
         seen["physical"]-seen["lands"]==sum(r["pads"] for r in stack if not r["net_id"]),
         "land or population coverage")
    need(seen["unique"]==seen["legacy"]+seen["new"] and seen["new"]>0,"trace deduplication")
    need(len(s["simulation"])>0 and s["baseline"]["nominal"]==g["values"]["R133"] and
         (s["proposed"]["nominal"],s["proposed"]["trials"])==(1600,40) and
         len(obj["signals"])==2*len(s["capacitors_pF"]),"load scan")
    mounts=[p for p in parts if p[1]=="CPU" and p[2] in ("R133","R134")]
    need(len(mounts)==2 and all(t[3]=="4k7" for t in mounts),"unexpected resistor swap")
    small=s["low_cap"]
    obj.update(mics=g["physical_mics"],bounds=g["assumptions"],offset=g["pdm_skew5ns"],ports=g["ports"],
               gauge=s["divider"],small={k:small[k] for k in ("ohm","pf","minimum_ns","spice_rise_ns","failures")},
               arms=g["actuation"],rs=s["bus"],boards=stack)
    faults={}
    for k,val in [("assigned_pins",["A5"]),("protocol","USB"),("measured_lead",18)]:
        broken=deepcopy(g)
        broken["ports"][k]=val
        need(broken!=g,"no mutation")
        faults[k]=must_reject(lambda:limited(broken,s),"unsupported connector assignment")
    changed=deepcopy(s)
    changed["simulation"][0]["spice_rise_ns"]+=1
    faults["sample"]=must_reject(lambda:limited(g,changed),"wrong rise time")
    search=lambda name:next(item for item in stack if item["instance"]==name)
    for label,name,edit,why in [
        ("leg","Knee_ESC_Substrate_Right",dict(skip=[]),"termination population"),
        ("height","PCB_CPU_Core",dict(finished_mm=1.014),"stack sum"),
        ("layer","Wheel_Star_Laminate_Left",dict(layers=6),"active layers"),
        ("release","PDB_Carrier_Board",dict(release=True),"production hold")]:
        original=search(name)
        mutated=dict(original,**edit)
        need(original!=mutated,"no change to "+name)
        faults[label]=must_reject(lambda:check_physical(mutated),why)
    for side in ("Left","Right"):
        current=s["bus"][side]["population"]
        load_window(current["layout"])
        need(current["wrong_end"]["ohm"]==current["layout"]["ohm"] and
             current["wrong_end"]["rejected"]=="termination location","same resistance incorrect location")
        for name in ("extra","all","wrong_end","missing"):
            faults[side+"."+name]=must_reject(lambda:load_window(current[name]),current[name]["rejected"])
    return obj,faults


def files(folder,g,s,stock,parts,lands,curves):
    info,faults=details(g,s,stock,parts,lands)
    mapping,_=unique_traces(g)
    aliases={k:v for k,v in mapping.items() if k!=v}
    need(set(mapping)==set(g["expanded"]),"path coverage")
    table(folder/"inspection.csv",("模块","链路","依据","首轮重建与差异","首件确认","停止条件","原路径名"),
          ([r[k] for k in ("title","name","basis","finding","measure","stop")]+[" / ".join(r["traces"])]
           for r in info["scenes"]))
    table(folder/"paths.csv",("key","basis","alias_of","from","to","ordered_path"),
          ([key,stage,aliases.get(key),v[0],v[-1]," > ".join(v)] for stage in ("original","expanded")
           for key,v in g[stage].items()))
    fields=("port_a","net_a","port_b","net_b","via")
    table(folder/"pairs.csv",fields,([r[k] for k in fields] for r in g["pairs"]))
    table(folder/"model-bom.csv",("instance","network","ref","value","package","population","layer_index",
          "u_mm","v_mm","rotation_deg","du_mm","dv_mm","height_mm","install"),parts)
    table(folder/"logical-lands.csv",("terminal","local_net","x_mm","y_mm","layer_index","width_mm",
                                     "height_mm","kind","instance"),lands)
    table(folder/"boards.csv",("instance","net_id","artwork","layers","finished_mm","core_mm","recorded_core_mm",
                               "installed","pads","vias","frame","mount","skip","mates"),
          ([r.get(k) for k in ("instance","net_id","artwork","layers","finished_mm","core_mm","recorded_core_mm",
           "installed","pads","vias","frame","mount")]+[" / ".join(r["skip"])," / ".join(r["mates"])] for r in stock))
    table(folder/"hidden-observation.csv",("sample","image_a","image_b","position_a","position_b","face_a",
          "face_b","ohm","instrument","conclusion"),(["sample-"+str(i).zfill(2)]+[""]*9
          for i in range(1,g["ports"]["reported_lead"]+1)))
    table(folder/"alternatives.csv",("board","ref","baseline_ohm","study_ohm","assumed_pf","counterexample_pf",
          "approved_for_assembly"),(["CPU",r,s["baseline"]["nominal"],s["proposed"]["nominal"],
          " / ".join(map(str,s["capacitors_pF"])),s["low_cap"]["pf"],"no"] for r in ("R133","R134")))
    for row in s["trials"]:
        key=row["test"]
        src=curves/key/"circuit.cir"
        need(row["circuit"]==digest(src) and row["vectors_sha"]==digest(curves/key/"vectors.json"),
             "simulation changed "+key)
        fresh_copy(src,folder/"models"/(key+".cir"))
    for name,data in {"graph":g,"simulation":s,"stack":stock,"witnesses":faults,"sources":foreign()}.items():
        output(folder/(name+".json"),data)
    return info


def output(file,data):
    with file.open("x",encoding="utf8",newline="\n") as f:
        f.write(json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n")


def trace(work,out):
    from peripheral_register import register
    need(not work.exists() and not out.exists(),"fresh output and scratch")
    g=survey()
    stack,parts,lands=register(g)
    s=solve_network(work,g,parts)
    out.mkdir(exist_ok=False,parents=True)
    info=files(out,g,s,stack,parts,lands,work)
    output(out/"manifest.json",dict(files=safety(out),workers=workers(),counts=info["counts"],
           origin="isolated review of legacy models",hardware_test=False,release=False))
    return info


def readback(folder,rebuild=False):
    from peripheral_register import register
    reference=load(folder/"manifest.json")
    need(reference["files"]==safety(folder) and reference["release"] is False and
         reference["hardware_test"] is False and reference["workers"]==workers(),"data version")
    g=load(folder/"graph.json")
    s=load(folder/"simulation.json")
    stack=load(folder/"stack.json")
    def rows(key):
        with (folder/(key+".csv")).open(encoding="utf-8-sig",newline="") as f:
            return list(csv.reader(f))[1:]
    parts=rows("model-bom")
    lands=rows("logical-lands")
    info,faults=details(g,s,stack,parts,lands)
    need(load(folder/"witnesses.json")==faults and reference["counts"]==info["counts"],"outdated counts")
    need(len(rows("hidden-observation"))==g["ports"]["reported_lead"] and
         not any(any(row[1:]) for row in rows("hidden-observation")),"assigned observation template")
    need({p.stem:digest(p) for p in (folder/"models").glob("*.cir")}==
         {r["test"]:r["circuit"] for r in s["trials"]},"decks")
    if rebuild:
        need(load(folder/"sources.json")==foreign(),"manual mismatch")
        graph=survey()
        new,devices,points=register(graph)
        norm=lambda o:json.loads(json.dumps(o,ensure_ascii=False))
        need(norm(graph)==g and norm(new)==stack,"model updates")
        def fields(rows):
            return [["" if x is None else str(x) for x in row] for row in rows]
        need(fields(devices)==parts and fields(points)==lands,"part or pin changes")
    return info


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["build","verify","reopen"])
    ap.add_argument("folder",type=Path)
    ap.add_argument("--work",type=Path)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--output",type=Path)
    group.add_argument("--check",type=Path)
    a=ap.parse_args()
    if a.action!="verify":
        need(a.work and not a.work.exists(),"provide new scratch path")
    if a.action=="build":
        trace(a.work/"spice",a.folder)
    result=readback(a.folder,a.action=="verify")
    if a.action=="reopen":
        location=a.work/"issued"
        trace(a.work/"spice",location)
        other=readback(location)
        first,second=[load(p/"manifest.json") for p in [a.folder,location]]
        changed=[k for k in first["files"] if second["files"].get(k)!=first["files"][k]]
        need(not changed and first==second and result==other,("non-reproducible",changed))
    source="window.beniRecovery="+json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";\n"
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x",encoding="utf8",newline="\n") as f:
            f.write(source)
    if a.check:
        need(source==a.check.read_text(encoding="utf8"),"stale visual data")
    print(a.action,result["counts"])


if __name__=="__main__":
    main()
