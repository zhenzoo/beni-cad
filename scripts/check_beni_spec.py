import argparse
import hashlib
import json
from urllib.parse import urlsplit,unquote
from bs4 import BeautifulSoup
from PIL import Image, ImageSequence
from check_beni_release import ROOT, MODELS, PARTS, RECORDS, LOCAL, CAD, WEB, read, sha, fail, reject, handoff

SPEC=ROOT/"docs/SPEC-002-产品规格书.html"
ART=SPEC.parent/"assets/spec-002"
PROOF=RECORDS/"spec_drawings.json"
SECTIONS={
    "m1":"standing pack","motion":"unfold","structure":"frame","m2":"cpu",
    "imaging":"isp","camera":"optics","record":"stack","thermal":"cooling",
    "m3":"radio","uwb":"uwb","m4":"audio","playback":"sound","interaction":"lights",
    "m5":"board","bus":"distribution","m6":"cells","bms":"bms","m7":"stereo",
    "pose":"inertia","m8":"drive","controller":"esc","hip":"belt","knee":"knee",
    "wheels":"wheels","rotor":"rotor","gimbal":"yaw","m9":"motion_tracker",
    "m10":"charging_hub","m11":"cross"
}
ACCESSORIES=WEB/"assets/evidence/official"
TRIALS={
    "20 cm 跳跃":("eco05_trace","recorded"),
    "20 cm 热态":("eco05_trace","both"),
    "20 cm 热态低电压":("eco05_trace","reduced_ocv"),
    "25 cm 跳跃":("take20_trace","recorded")
}

def label(node):
    return node.get_text(" ",strip=True)

def source(uri,doc):
    u=urlsplit(uri)
    if u.scheme=="https":
        fail(u.hostname and u.path,"source address")
        return uri
    fail(not u.scheme and not u.netloc and not u.path.startswith(("/","\\")),"local address")
    if not u.path:
        fail(u.fragment and doc.find(id=unquote(u.fragment)),"anchor")
        return uri
    dest=(SPEC.parent/unquote(u.path)).resolve()
    fail(dest.is_relative_to(ROOT) and dest.is_file() and dest.stat().st_size>0,"local source "+u.path)
    for part in dest.relative_to(ROOT).parts:
        fail(part not in ("reference","video1_frames"),"scratch dependency")
    return dest

def table(doc):
    meta=json.loads(doc.select_one("#document-metadata").string)
    fail(meta["doc_id"]=="SPEC-002" and meta["doc_type"]=="SPEC" and len(doc.find_all("table"))==1,"identity")
    titles=[label(t) for t in doc.select("thead th")]
    fail(titles=="模块 参数 参数值 型号与供应商 典型功耗 示意".split(),"column order")
    anchors=[node["id"] for node in doc.select("[id]")]
    fail(len(anchors)==len(set(anchors)),"duplicate anchor")
    groups=doc.select("table>tbody")
    fail([group["id"] for group in groups]==list(SECTIONS),"section order")
    names=[(group["id"],group.select_one(".module").contents[0].strip()) for group in groups]
    fail([(a["href"][1:],label(a)) for a in doc.select(".toc li a")]==names,"desktop navigation")
    fail([(a["value"],label(a)) for a in doc.select("#module-choice option")]==names,"phone navigation")
    data={}
    for group in groups:
        key=group["id"]
        rows=group.find_all("tr",recursive=False)
        remaining=0
        for i,tr in enumerate(rows):
            expected=["item","value","model","typical"]
            if not i:
                expected.insert(0,"module")
                fail(int(tr.th["rowspan"])==len(rows) and tr.th["scope"]=="rowgroup","module span "+key)
            if not remaining:
                expected.append("illustration")
                art=tr.select_one(".illustration")
                fail(art and len(art.select("figure"))==1,"figure row "+key)
                remaining=int(art.get("rowspan","1"))
                fail(remaining>0,"figure span "+key)
            cells=tr.find_all(["td","th"],recursive=False)
            actual=[c["class"][-1] for c in cells]
            fail(actual==expected and all(c.get("colspan","1")=="1" and ("rowspan" not in c.attrs or k in ("module","illustration")) for c,k in zip(cells,actual)),"row layout "+key)
            remaining-=1
            item=tr.select_one(".item")
            fail(item["scope"]=="row" and item.a and item.a.get("href") and label(item.a),"item source "+key)
            record=(key,label(item.a))
            values=tuple(label(tr.select_one("."+c)) for c in ("value","model","typical"))
            fail(record not in data and values[0] and "峰值" not in values[2],"item values "+key)
            data[record]=values
        fail(rows and not remaining,"figure span "+key)
        figures=group.select("figure")
        fail([urlsplit(f.img["src"]).path.split("/")[-1].split(".")[0] for f in figures]==SECTIONS[key].split(),"figure binding "+key)
        for figure in figures:
            fail(figure.a["href"]==figure.img["src"] and label(figure.figcaption).startswith(figure.img["alt"]),"figure caption "+key)
    for a in doc.select("a"):source(a["href"],doc)
    return data

def check_art(doc,proof,manifest):
    plates,clip=proof["plates"],proof["motion"]
    fail(plates["assembly"]==manifest["sources"]["cad"]==sha(CAD) and plates["manifest"]==sha(PARTS),"drawing assembly")
    parts={r["id"] for r in manifest["parts"]}
    subjects=plates["sheets"]
    images=[source(img["src"],doc) for img in doc.select("img")]
    expected={ART/(key+".png") for key in subjects}
    expected.update([ART/"unfold.png",ART/"unfold.gif"])
    fail({p for p in ART.iterdir() if p.suffix in (".png",".gif")}==expected,"drawing inventory")
    official={ACCESSORIES/(key+".png") for key in ("motion_tracker","charging_hub")}
    fail(set(images)==expected|official and len(images)==len(set(images)),"image inventory")
    for path in official:
        with Image.open(path) as image:image.load()
    for key,rec in subjects.items():
        path=ART/(key+".png")
        fail(sha(path)==rec["sha"],"sheet version "+key)
        fail(0<rec["count"]==len(set(rec["parts"]))==len(rec["parts"]) and set(rec["parts"])<=parts,"subject "+key)
        fail(0<rec["coverage"]<1 and (key=="standing" or rec["silhouette"]>0),"highlight "+key)
        with Image.open(path) as image:
            image.load()
            x,y,r,b=rec["bounds"]
            fail(5<=x<r<=image.width-5 and 5<=y<b<=image.height-5,"crop "+key)
    gif=ART/"unfold.gif"
    fail(sha(gif)==clip["sha"] and sha(ART/"unfold.png")==proof["still"],"unfold version")
    fail(clip["source"]==handoff("trajectories")["files"]["contact03u"],"unfold trajectory")
    picks=clip["selection"]
    fail([p["frame"] for p in picks]==list(range(len(picks))) and len(picks)>=2,"joint coverage")
    fail(all(a["timestamp"]>b["timestamp"] and a["source"]>b["source"] for a,b in zip(picks,picks[1:])),"joint order")
    fail(max(p["angle"][0] for p in picks)-min(p["angle"][0] for p in picks)>1.,"joint travel")
    with Image.open(gif) as film,Image.open(ART/"unfold.png") as first:
        fail(film.n_frames==clip["cycle"]==2*len(picks)-2 and film.info["loop"]==0,"unfold frames")
        fail(first.size==film.size and first.size==(560,440),"unfold dimensions")
        stamps=[]
        for page in ImageSequence.Iterator(film):
            stamps.append(hashlib.sha256(page.convert("RGB").tobytes()).digest())
            fail(page.info["duration"]>0,"frame duration")
        fail(len(set(stamps))>len(picks)//2 and stamps[1:len(picks)-1]==stamps[:len(picks)-1:-1],"return sweep")

def component_sources(rows):
    fail(rows["m1","产品型号"][:2] == ("Beni 智能跟拍机器人", "LZA5211 妙动科技 MONDO Robotics"), "product name")
    fail(rows["m1","AI 算力"][:2] == ("10 TOPS", "旭日 X5 地平线 / 地瓜机器人 固件资料"), "compute origin")
    fail(rows["m1","录像"][1] == "A350 · 影微创新", "imaging chip")
    fail(rows["m4","麦克风"][:2] == ("三麦克风空间阵列", "原机料号待核"), "mic count")
    fail(rows["m4","数字麦克风"][1] == "TDK InvenSense T5838 工程复原", "mic reference")
    fail(rows["playback","扬声器输出"][0] == "1 W", "speaker rating")
    fail(rows["playback","扬声器阻抗"][:2] == ("8 Ω", "MD20N 供应商待核 固件资料"), "speaker origin")
    fail(rows["playback","音频功放"][1] == "AW88166 · 艾为电子 固件资料", "amplifier origin")


def candidates(rows):
    root = ROOT / "deliveries/prototype/mechanics"
    data = read(root / "stack.json")
    checks = root / "checks"
    report = read(checks / "tests.json")
    fail(not report["release"] and not report["hardware_tested"] and not data["release"], "prototype state")
    fail(data["check"]["sha"] == sha(root / "BeniStudy.FCStd"), "prototype version")
    fail(data["master"] == sha(CAD) and not data["measured"], "reference retained")
    for key, mark in report["inputs"].items():
        fail(sha(root / key) == mark, "paired input " + key)
    for key, mark in report["artifacts"].items():
        fail(sha(checks / (key + ".json")) == mark, "paired output " + key)
    fail(read(checks / "neighbours.json")["assembly"] == data["check"]["sha"], "neighbourhood")
    for name in data["local"]:
        part = read(root / name / "assembly.json")
        for key, mark in part["files"].items():
            fail(sha(root / name / key) == mark, "native file " + key)
    load = read(root/"assembly/reactions.json")
    access = read(root/"assembly/access.json")
    retention = read(root/"assembly/retention.json")
    fail(load["release"] is False and load["physical_test"] is False and access["release"] is False and retention["release"] is False,
         "physical evidence")
    for key,mark in load["inputs"].items():
        fail(sha(root/key)==mark,"service report "+key)
    tool = access["placement"]
    hands = access["paths"]["checks"]["P95_neck"]
    five = next(q for q in retention["thread"]["cases"] if q["length_mm"]==5)
    end = min(c["bottom_full_threads_margin_mm"] for c in five["positions"].values())
    failed = load["knee"]["fine"]["tests"]
    lock = load["pack"]["demand"][-1]
    head = load["balance"]
    payload = read(root/"assembly/payload/screen.json")
    fail(payload["release"] is False and payload["tested_hardware"] is False,"payload evidence")
    for key,digest in payload["inputs"].items():
        fail(sha(root/key)==digest,"payload dependency "+key)
    trials=payload["cases"]
    for key in ("lower","bridge"):
        trial=trials[key]
        fail(trial["converged"] and not trial["reject"] and trial["source"]==sha(root/"assembly/payload"/key/"motion.npz"),"loaded solution")
    for key in ("full","warm","direct"):
        trial=trials[key]
        fail(not trial["converged"] and trial["decision"]["goal"]==.2 and trial["reject"]==["no_trajectory"],"loaded non-solution")
    pair=" · ".join(f'{trials[k]["decision"]["goal_m"]*100:g} cm 需 {trials[k]["verification"]["metrics"]["pack_A"]:.2f} A'
                    for k in ("lower","bridge"))
    for item,expected in {
            "隐藏口握持":f'颈宽 {tool["neck_width_mm"]:g} mm · 指尖后退 {tool["fingertip_from_socket_mm"]:g} mm P95 最小余量 {hands["min_gap_mm"]:.3f} mm',
            "压板螺纹":f'M2 × {five["length_mm"]:g} mm 沉头 完整牙底余量 {end:.3f} mm 扭矩待实测',
            "电池锁扣":f'两侧各按 {tool["button_mm"]:.2f} mm 直退 {tool["release_after_mm"]:g} mm 再松开',
            "单扣失效":f'{lock["effective_g"]:g} 倍自重轴向拉拔 余下单扣 {lock["lost_left"]["remaining_N"]:.2f} N 禁止单扣使用',
            "顶部附加质量":f'支架 {head["bracket"]["g"]:g} g · 相机假设 {head["camera"]["g"]:g} g 拆耳后重心上移 {load["whole"]["rise_mm"]:.2f} mm {pair} 20 cm 未收敛 · 支架保持力待测',
            "20 cm 单簧失效":f'左侧失效需 {failed["left"]["peak_A"]:.2f} A 右侧失效需 {failed["right"]["peak_A"]:.2f} A 拒绝原轨迹'
        }.items():
        fail(rows["m11",item][0]==expected,"service observation "+item)
    inputs = read(checks / "interfaces.json")
    assembly = read(checks / "articulation.json")
    gearing = read(checks / "meshing.json")["gear"]
    roll = inputs["yaw"]["roll"]
    probe = read(root / "Camera/assembly.json")["layout"]["contacts"]
    n, m = probe["observed_array"]
    aperture = read(root / "Camera/assembly.json")["layout"]["layout"]
    component_sources(rows)
    fail(rows["m11","换件装配"][0] == f'{data["visible"]} 个对象 模型质量 {data["mass_g"]["proposed"]/1000:.3f} kg', "candidate mass")
    trials = read(root / "motion/screen.json")
    fail(trials["inertia"] == sha(checks / "inertia.json") and not trials["tested_hardware"], "motion provenance")
    cases = trials["jump"]
    for item, names, field in (("20 cm 换向校核", ["switch"], "with_events"),
                               ("20 cm 同动作升温", ["switch"], "warm"),
                               ("20 cm 热态重算", ["air"], "with_events"),
                               ("21.5 cm 换向对照", ["edge", "reserve"], "with_events"),
                               ("25 cm 换件对照", ["control"], "with_events")):
        records = [cases[k][field] for k in names]
        cond = records[0]["conditions"]
        fail(all(val["conditions"] == cond for val in records), "motion baseline")
        peaks = " → ".join(f'{val["metrics"]["pack_A"]:.2f} A' for val in records)
        expected = (f'电池峰值 {peaks} {cond["ocv"]:g} V · 绕组 {cond["temp"]:g} ℃ '
                    f'单芯内阻 {cond["cell"]*1000:g} mΩ')
        fail(rows["m11", item][0] == expected, "revised jump " + item)
    fail(rows["camera","主摄排线"][0] == f'{n} 排 × {m} 列接触位 针序待测' and probe["installed_mapping"] is None, "contact geometry")
    fail(rows["camera","可换保护片"][0] == f'厚 {aperture["cover"]:.2f} mm 通光口 {aperture["clear_w"]:.2f} × {aperture["clear_h"]:.2f} mm', "aperture")
    fail(rows["knee","双联行星"][0] == f'{gearing["planet_count"]} 组 · {gearing["ratio"]:g} ∶ 1 太阳轮 {gearing["sun"]} 齿 · 齿圈 {gearing["annulus"]} 齿', "stage ratio")
    fail(rows["hip","活动限位环"][0] == f'双面挡块 · 总行程 {assembly["limit"]["stop_to_stop_deg"]:g}° 轴向间隙 {assembly["limit"]["nominal_axial_clearance_mm"]:.2f} mm', "hip stops")
    fail(rows["gimbal","穿轴扫掠"][0] == f'{len(inputs["yaw"]["pins"]["order"])} 路 · {roll["poses"]:,} 个姿态 间隔下界估算 {roll["min_separation_screen_mm"]:.3f} mm', "shaft gap")
    fail(inputs["retained"]["hidden_connector"]["assigned_pins"] == [] and rows["bus","电池仓隐藏口"][0].endswith("18 路待测"), "unmapped port")


def evaluate(rows,model):
    candidates(rows)
    flash=read(ROOT/"cad/mfg_parts/head_packages.json")["EMMC"]
    fail(flash["name"]=="Samsung KLMBG2JETD-B041" and len(flash["pins"])==153 and flash["board"]=="CPU","storage package")
    fail(rows["m2","机身存储"][:2]==("32 GB · "+flash["type"],flash["name"].split()[1]+" 三星"),"storage capacity")
    fail(rows["m6","电池"][1].startswith("I0982A ") and rows["bms","管理模块"][1].startswith("NB401 "),"pack identity")
    fail(rows["camera","镜头"][0].endswith("f/2.8") and rows["camera","快门"][0].startswith("1/8000 "),"optical units")
    fail(rows["m1","最高车速"][0].startswith("8 m/s ") and rows["motion","自动避障"][0].endswith("低于 5 m/s"),"speed conditions")
    fail(rows["m1","整机重量"][0]==f'{model["official_mass_g"]/1000:g} kg',"product mass")
    fail("31.83 Wh" in rows["m6","额定容量"][0] and "90 分钟" in rows["m1","单电池续航"][0] and rows["m10","整机录像均功率"][0]==f"约 {31.83/(90/60):.1f} W · 续航折算 31.83 Wh ÷ 1.5 h","recording energy")
    fail("396 mWh" in rows["m9","电池"][0] and "10 小时" in rows["m9","续航"][0] and rows["m10","追踪器静置均功率"][0]==f"约 {110*3.6/10:.1f} mW · 续航折算 396 mWh ÷ 10 h","tracker energy")
    report=handoff("installed_fv")
    fail(not report["hardware_release"] and "电磁兼容" in rows["m11","实机待测"][0],"qualification status")
    n=sum(p["display_default"] for p in model["parts"])
    mass=model["cad_mass_std_wheels_g"]/1000
    fail(rows["m11","标准轮装配"][0]==f"{n} 个对象 模型质量 {mass:.3f} kg","assembly mass")
    fail(rows["m11","板级互连"][0]==f'{len(model["boards"])} 块板 · {len(report["paths"])} 条路径',"wire paths")
    fail(rows["m11","板级时序"][0]==f'{len(handoff("flow_timing")["claims"])} 项约束',"timing count")
    ray=handoff("rays")
    counts={x for line in ray["coverage"] for x in line["frequencies"]}
    fail(len(counts)==1 and rows["m11","光路"][0]==f'{ray["diagonal_fov_deg"]:g}° 视场 · {len(ray["coverage"])} 个方位 每个入射角采样 {min(counts)} 条光线',"ray grid")
    sound=handoff("capture")
    rate=sound["pdm_samples"]/sound["seconds"]
    fail(len(sound["input"]["base_mm"])==3 and rows["m11","拾音链路"][0]==f"三路 PDM · {rate/1e6:g} MHz {rate/64000:g} kHz 数字抽取","sound rate")
    supply=read(MODELS/"jump_power.json")
    fail(supply["study"]==sha(RECORDS/"supply_window.json") and supply["cad"]==model["sources"]["cad"],"supply revision")
    for key,(trace,condition) in TRIALS.items():
        points=[p for p in supply["profiles"][trace]["points"] if p["condition"]==condition]
        fail(len(points)==1,"jump case")
        p=points[0]
        ms=round(p["over15_ms"],1)
        fail((p["peak_A"]>15)==(ms>0),"overcurrent condition")
        expected=f'超过 15 A 累计 {ms:g} ms {p["ocv"]:g} V · 绕组 {p["coil_C"]:g} ℃ 单芯内阻 {p["cell_mohm"]:g} mΩ'
        fail(rows["m11",key][0]==expected,"jump result "+key)

def controls(doc,rows,report,model):
    from copy import deepcopy
    def edit(selector,attr,value,reason):
        changed=deepcopy(doc)
        cell=changed.select_one(selector)
        fail(cell[attr]!=value,"unchanged "+reason)
        cell[attr]=value
        reject(lambda:table(changed),reason)
    for key, index, value, reason in [
            (("m1", "产品型号"), 0, "Beni 4K 多地形跟拍轮式机器人", "product name"),
            (("m1", "AI 算力"), 1, "旭日 X5 地平线", "compute origin"),
            (("m1", "录像"), 1, "旭日 X5", "imaging chip"),
            (("m4", "麦克风"), 0, "六麦克风阵列", "mic count"),
            (("m4", "数字麦克风"), 1, "TDK InvenSense T5838", "mic reference"),
            (("playback", "扬声器输出"), 0, "8 W", "speaker rating"),
            (("playback", "扬声器阻抗"), 1, "MD20N · 艾为电子", "speaker origin"),
            (("playback", "音频功放"), 1, "MD20N", "amplifier origin")]:
        altered = list(rows[key])
        altered[index] = value
        sample = {**rows, key: tuple(altered)}
        fail(sample != rows, "unchanged " + reason)
        reject(lambda: component_sources(sample), reason)
    edit("#m1 .module","rowspan","12","module span m1")
    edit("#m1 .illustration","rowspan","7","row layout m1")
    edit("#m5 img","src",doc.select_one("#m2 img")["src"],"figure binding m5")
    edit("#m11 .item a","href","../reference/unpublished/parts.json","local source")
    bad=dict(rows)
    for key, donor, failure in [
            (("m11", "换件装配"), ("m11", "标准轮装配"), "candidate mass"),
            (("m11", "20 cm 同动作升温"), ("m11", "20 cm 换向校核"), "revised jump 20 cm 同动作升温"),
            (("knee", "双联行星"), ("knee", "同轴减速"), "stage ratio"),
            (("camera", "主摄排线"), ("bus", "双目排线"), "contact geometry"),
            (("m11", "单扣失效"), ("m11", "电池锁扣"), "service observation 单扣失效"),
            (("m11", "20 cm 单簧失效"), ("m11", "20 cm 热态重算"), "service observation 20 cm 单簧失效"),
            (("bus", "电池仓隐藏口"), ("bus", "电池连接"), "unmapped port")]:
        mutant = dict(rows)
        mutant[key] = rows[donor]
        fail(mutant != rows, "unchanged " + failure)
        reject(lambda: candidates(mutant), failure)
    key=("m2","机身存储")
    bad[key]=(rows[key][0],"KLMAG1JETD-B041 三星","")
    fail(bad!=rows,"unchanged flash control")
    reject(lambda:evaluate(bad,model),"storage capacity")
    key=("m11","20 cm 热态低电压")
    bad=dict(rows)
    bad[key]=rows["m11","20 cm 跳跃"]
    fail(bad!=rows,"unchanged heat control")
    reject(lambda:evaluate(bad,model),"jump result "+key[1])
    other=deepcopy(report)
    other["motion"]["source"]=handoff("trajectories")["files"]["contact03b"]
    fail(other!=report,"unchanged joint control")
    reject(lambda:check_art(doc,other,model),"unfold trajectory")

def main(args):
    model=read(PARTS)
    doc=BeautifulSoup(SPEC.read_text("utf8"),"html.parser")
    data=table(doc)
    evaluate(data,model)
    if args.collect:
        work=LOCAL/"spec23"
        report=dict(plates=read(work/"spec-002-plates.json"),motion=read(work/"spec-002-unfold.json"),still=sha(ART/"unfold.png"))
    else:
        report=read(PROOF)
    check_art(doc,report,model)
    if args.selftest:controls(doc,data,report,model)
    if args.collect:
        PROOF.write_bytes((json.dumps(report,ensure_ascii=False,indent=1,allow_nan=False)+"\n").encode("utf8"))
        fail(report==read(PROOF),"illustration receipt")
    print(SPEC.name,len(SECTIONS),"groups",len(data),"items",len(doc.select("figure")),"figures",report["motion"]["cycle"],"frames",len(TRIALS),"load cases")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--collect",action="store_true")
    parser.add_argument("--selftest",action="store_true")
    main(parser.parse_args())
