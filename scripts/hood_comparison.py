import json
import sys
from pathlib import Path
import hashlib
import math
import numpy as np
from PIL import Image,ImageDraw,ImageOps
from drive_comparison import Board,ROOT,WORK,source,read_json
from kinematics import STAND_HIP,STAND_KNEE,L1,L2

BASE=(16,22,29)
TYPE=(246,246,243)
TEXT=(197,208,220)
MUTED=(163,180,197)
HAIR=(61,72,85)


def photograph():
    q=read_json(WORK/"leg_observation.json")["bench"]
    if not math.isclose(q["hip_angle_estimate_rad"],-math.atan2(92,341),abs_tol=1.e-5):
        raise ValueError("Registration needs the measured hip angle")
    src=ROOT/q["file"]
    if hashlib.sha256(src.read_bytes()).hexdigest()!=q["sha256"]:
        raise ValueError(src)
    x,y,w,h,outw,outh=q["crop_xywh"]
    with Image.open(src) as im:
        crop=im.convert("RGB").crop((x,y,x+w,y+h))
    p=ImageOps.mirror(crop)
    ppm=q["pixels_per_mm"]
    u,v=outw-1-q["hip"][0],q["hip"][1]
    left=u-(80.-31.)*ppm
    top=v-(45.+10.2)*ppm
    return p.crop(tuple(round(i*s) for i,s in zip((left,top,left+160*ppm,top+90*ppm),(w/outw,h/outh,w/outw,h/outh))))


def read_checks(job):
    path=WORK/job
    meta=read_json(path/"assembly.json")
    native=read_json(path/"outer_skin.json")
    fit=read_json(path/"profile_fit.json")
    if not meta["sha256"]==fit["assembly"]==native["assembly"]==hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest():
        raise ValueError("Unmatched build")
    for e in ("exact","relief"):
        proof=read_json(path/(e+".json"))
        if proof["hash"]!=meta["sha256"] or proof["overlaps"] or proof["unresolved"]:
            raise ValueError("Contacts not cleared")
    poses=read_json(path/"sweep_operating.json")
    if set(p["side"] for p in poses)!={-1,1} or any(p["peak_mesh_overlap"] for p in poses):
        raise ValueError("Installed sweep")
    return native,fit


def page(job,dest,render="housing",trial=False):
    path=WORK/job
    native,fit=read_checks(job)
    h0=native["original_thigh_bounds_mm"][2]
    h1=native["thigh_bounds_mm"][2]
    d=fit["tests"]["bench"]
    ob=d["prior"]["mean_abs_projection_mm"]
    nb=d["new"]["mean_abs_projection_mm"]
    if not trial:
        receipt=read_json(path/(render+".receipt.json"))
        if receipt["freecad_sha256"]!=native["assembly"] or receipt["camera_mm"]!=58. or receipt["no_occlusion_node"]:
            raise ValueError("Check Blender file")
    poster=Board(1840,2600)
    poster.draw.rectangle((0,0,1840,2600),fill=BASE)
    def heading(x,y,s,t="cn",pt=36,color=TYPE,align="l",maxw=826):
        return poster.type(x,y,s,t,pt,color,align,maxw)
    def bar(y):
        poster.draw.line((80,y,1760,y),fill=HAIR,width=2)
    def panel(x,y,name):
        if isinstance(name,Image.Image):
            im=name
        else:
            im=Image.open(name)
        poster.im.paste(ImageOps.fit(im.convert("RGB"),(824,464),Image.Resampling.LANCZOS),(x,y))
    def pic(mode):
        p=path/(render+"_"+mode+".png")
        if not p.exists() and trial:
            return WORK/"leg04"/("leg_shell_"+mode+".png")
        return p
    heading(80,51,"BENI     /     MECHANISM     02","bold",30,TEXT)
    heading(1760,51,"FREECAD    ×    BLENDER","mono",30,TEXT,"r")
    bar(108)
    heading(76,137,"The wheel leg.","r",103)
    heading(1760,151,"轮腿外壳","cn",82,TYPE,"r")
    poster.panel(80,278,1680,784,pic("hero"))
    heading(80,1096,"THIGH   /   SHIN","bold",31,MUTED)
    heading(80,1148,"髋部圆盖与小腿轴座","cb",46)
    heading(1760,1093,"PIVOT TO PIVOT","mono",31,MUTED,"r")
    heading(1760,1146,f"髋至膝 {L1:g} mm   /   膝至轮轴 {L2:g} mm","cn",42,TYPE,"r")
    bar(1233)
    heading(80,1272,"实拆  ·  画面已镜像","cb",40)
    heading(904,1281,source(55).split("  /  ")[-1],"mono",29,TEXT,"r")
    heading(936,1272,"重建  ·  打开检修盖","cb",40)
    heading(1760,1281,"OPEN","mono",29,TEXT,"r")
    panel(80,1347,photograph())
    panel(936,1347,pic("match"))
    heading(80,1862,"旧模型","cb",40)
    heading(904,1865,f"外罩高度  {h0:.2f} mm","cn",36,TEXT,"r")
    heading(936,1862,"新模型","cb",40)
    heading(1760,1865,f"外罩高度  {h1:.2f} mm","cn",36,TEXT,"r")
    panel(80,1938,WORK/"pre_leg"/"case_closed.png")
    panel(936,1938,pic("closed"))
    heading(80,2440,f"实拆图取 {d['landmarks']} 处轮廓点，平均投影偏差从 {ob:.2f} mm 降至 {nb:.2f} mm。按髋膝轴距估算。","cn",36,TEXT,"l",1670)
    bar(2514)
    heading(80,2542,"kpopRC   /   youtube.com/watch?v=Ds3sKpndzTA","mono",28,MUTED)
    heading(1760,2538,"轮端电机与轮胎另图展示","cn",32,MUTED,"r")
    dest.parent.mkdir(parents=True,exist_ok=True)
    poster.im.save(dest,quality=97,subsampling=0)
    (path/"shell_board.json").write_text(json.dumps(dict(entries=poster.entries,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),trial=trial),ensure_ascii=False,indent=1),encoding="utf8")
    print(dest,poster.im.size,flush=True)


if __name__=="__main__":
    page(sys.argv[1],Path(sys.argv[2]),trial="--trial" in sys.argv)
