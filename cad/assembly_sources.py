from pathlib import Path
from collections import defaultdict
import json,hashlib
import numpy as np
from axis_ratio import ROLES
from engineering_paths import input_path as _input_path
from rig_motion import motion_frames,cast
from kinematics import STAND_HIP,STAND_KNEE
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
TAPE=WORK/"running01"
JOB_SET="trunk02 esc03L esc02R planet01 coil01 tails01 seat01 nest03 pocket01 cap03 visor03 lens05 ears05 voice04 roof04 swivel02 swind01 yawpcb03 hall02 yw03 clock01 pigtail01 recess01 brace03".split()
OVERWRITE=dict(esc03L=151,esc02R=151,planet01=8,coil01=6,tails01=24,seat01=8,clock01=1,pocket01=6,recess01=2,brace03=8)
REMOVE=["Fastener_Yaw_4"]
MIRROR=("Left","Right")
def sha(path):
    with _input_path(path).open("rb") as fp:return hashlib.file_digest(fp,"sha256").hexdigest()
def get(p):
    return json.loads(_input_path(p).read_text("utf8"))
def dump(p,r):
    p.write_text(json.dumps(r,ensure_ascii=False,indent=1,allow_nan=False,default=lambda a:a.tolist()),"utf8")
def catalog(sources=None,expected=None,check=True):
    docs={}
    byid={}
    old=defaultdict(list)
    if expected is None:expected=OVERWRITE
    for job in JOB_SET if sources is None else sources:
        folder=WORK/job
        doc=get(folder/"assembly.json")
        if check and sha(folder/"assembly.FCStd")!=doc["sha256"]:raise ValueError(job)
        docs[job]=doc
        a={p["id"]:p for p in doc["parts"]}
        if len(a)!=len(doc["parts"]):raise AssertionError(job)
        repeats=a.keys()&byid.keys()
        if len(repeats)!=expected.get(job,0):raise ValueError((job,sorted(repeats)))
        for k in repeats:
            if job=="clock01" and k!="PDB_JX":raise ValueError((k,job))
            old[k].append(byid[k][0])
        byid.update({k:(job,r) for k,r in a.items()})
    for k in REMOVE:old[k].append(byid.pop(k)[0])
    if "planet01" in docs:
        for name,motion in ROLES.items():
            for hand in MIRROR:
                k=name+"_"+hand
                job,prev=byid[k]
                byid[k]=(job,dict(prev,motion=motion))
    return byid,docs,old
def active(k,tire):
    if tire not in ("standard","offroad","both"):raise ValueError(tire)
    return tire=="both" or not k.startswith("Wheel_OffRoad_" if tire=="standard" else "Wheel_Standard_")
def side(k):
    return -1 if k.endswith("_Right") else 1
def frames(h=STAND_HIP,b=STAND_KNEE,spin=0.):
    return {s:motion_frames(h,b,spin=spin,side=s) for s in [-1,1]}
def meshes(byid,tire="standard",low=False,keep=None):
    jobs=defaultdict(list)
    for k,(job,r) in byid.items():
        if active(k,tire) and (not keep or keep(k,job,r)):jobs[job].append(r)
    for job,items in jobs.items():
        f=WORK/job/("studio.npz" if low and job=="swind01" else "assembly.npz")
        with np.load(_input_path(f)) as src:
            for row in items:
                a=row["prefix"]
                v=src[a+"v"]
                i=src[a+"i"]
                if not low and len(i)!=row["polygons"]:raise ValueError((job,row["id"]))
                yield job,row,v,i,src.get(a+"b")

AS_BUILT=WORK/"assembly02"
FINAL_JOBS=["second03","anchor01","clear02","taps01","gel01","term01","iris01"]
def module(key,r):
    parent=r["parent_group"]
    if parent.startswith("Head_"):return "Mod_05_Head_Gimbal_Module"
    if parent=="Mod_05_Front_Perception":return "Mod_04_Torso_Power_Electronics"
    if parent.startswith("Left_"):return "Mod_07_Left_Leg_Assembly"
    if parent.startswith("Right_"):return "Mod_08_Right_Leg_Assembly"
    return parent
def installed(check=True,jobs=None,precise=True):
    jobs=FINAL_JOBS if jobs is None else jobs
    replacements={j:get(WORK/j/"replacement.json") for j in jobs}
    byid,docs,old=catalog(JOB_SET+jobs,{**OVERWRITE,**{j:len(keys) for j,keys in replacements.items()}},check)
    for j,keys in replacements.items():
        found=sorted(k for k,seq in old.items() if byid.get(k,[None])[0]==j)
        if found!=sorted(keys):raise ValueError((j,found,keys))
    bracket="Central_Hip_Motor_Bracket"
    package={
        "CPU":(["Head_Post%d_M2"%i for i in range(1,5)],"四枚 M2 穿螺柱压紧上板","fastener_bolted"),
        "ISP":(["Head_Post%d_Foot"%i for i in range(1,5)],"四处下板铜脚定位，螺柱压合","fastener_bolted"),
        "Sensor":(["Head_Prime_Carrier"]+["Head_Prime_M14_%d"%n for n in range(1,5)],"镜座四角定位与 M1.4 交叉紧固","fastener_bolted"),
        "UWB":(["PCB_UWB_Mask_F","Head_Ranging_Adhesive"],"板面四处环胶与上壳定位柱贴合","adhesive_bonded"),
        "Yaw":(["Head_Yaw_Standoff","Head_Yaw_PCB_Bolts"],"三点螺纹柱与 M1.6 紧固","fastener_bolted"),
        "Encoder":(["Head_Yaw_Stay","Head_Yaw_Dots","Head_Yaw_Sensing"],"隔离柱加胶垫，板边点胶","adhesive_bonded")
    }
    for k in ("EyeL","EyeR"):
        package[k]=(["Head_"+k+"_"+p for p in ("Mount","Upper_M16","Lower_M16")],"后座定位及两枚 M1.6 压紧","fastener_bolted")
    for k in ("Mic1","Mic2","Mic3"):
        package[k]=(["PCB_"+k+"_Mask_F","Head_"+k+"_Bond","Head_"+k+"_Seat"],"声孔同轴，板面环形背胶定位","adhesive_bonded")
    weights={}
    for j,d in docs.items():
        file=AS_BUILT/"receipts"/(j+".json")
        if not _input_path(file).exists():
            if precise:raise FileNotFoundError(file)
            continue
        rec=get(file)
        if rec["source"]!=d["sha256"] or rec["records"]!=sha(WORK/j/"assembly.json"):raise ValueError((j,"weight"))
        desired={k for k,(q,v) in byid.items() if q==j}
        extra=set(rec["parts"])-desired
        if desired-rec["parts"].keys() or any(j not in old.get(k,()) for k in extra):raise ValueError((j,"membership"))
        weights.update({k:rec["parts"][k] for k in desired})
    if not precise and "Knee_Transfer_Vias_Left" not in weights:
        for k,rec in get(AS_BUILT/"wetting.json").items():
            if rec["source"]!=docs[byid[k][0]]["sha256"]:raise ValueError(k)
            weights[k]=rec
    assigned=set()
    for k,(j,a) in byid.items():
        row=dict(a,top_module=module(k,a))
        if k.startswith("Knee_Drop_Solder_"):row["motion"]="knee_feed"
        if j=="term01" and "poles" in row.get("detail",{}):
            row["detail"]=dict(row["detail"])
            row["detail"]["design_guide"]=row["detail"].pop("guide")
        if j=="trunk02" and k.endswith("_Right") and k.startswith(("Hip_Phase_","Knee_Phase_")) and "guide" in row.get("detail",{}):
            detail=row["detail"]
            if detail["start"]!=detail["guide"][0] or detail["end"]!=detail["guide"][-1]:raise ValueError(k)
            points=[[x,-y,z] for x,y,z in detail["guide"]]
            row["detail"]=dict(detail,start=points[0],end=points[-1],guide=points)
        if k==bracket:
            fast=["Fastener_Motor_Deck_"+str(i) for i in range(1,5)]
            if any(k not in byid[q][1]["mating_targets"] for q in fast):raise ValueError("slide")
            row["mating_targets"]=[q for q in row["mating_targets"] if q!="Fasteners_Torso_M25"]+fast
        if not row["mating_targets"]:
            code=row.get("card")
            if k!="PCB_"+str(code)+"_Core":raise KeyError(k)
            peer,process,kind=package[code]
            row.update(mating_targets=peer,mount=process,joint_type=kind)
            assigned.add(code)
        if missing:=set(row["mating_targets"])-byid.keys():raise KeyError((k,missing))
        if k in row["mating_targets"]:raise ValueError("self "+k)
        if k in weights:
            record=weights[k]
            val=record["volume_mm3"]
            if abs(val-row["volume_mm3"])>.051+val*.000001:raise ValueError((k,val,row["volume_mm3"]))
            row.update(volume_mm3=round(val,9),mass_g=round(val*row["density_g_cm3"]*.001,9))
            if "solids" in record and len(record["solids"])!=row["solid_count"]:raise ValueError((k,"member count"))
        if not row["valid"] or row["mass_g"]<0 or row["volume_mm3"]<=0:raise ValueError(k)
        byid[k]=(j,row)
    if assigned!=package.keys():raise KeyError(assigned^package.keys())
    return byid,docs,old
