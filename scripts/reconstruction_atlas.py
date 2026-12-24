from __future__ import annotations

import argparse
import math
import sys
from functools import lru_cache
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from playwright.sync_api import sync_playwright

from film_comparisons import (
    CHECKS, END, FONTS, PUB, REF, ROOT, WORK, Image, body, clip, load, media,
    pack, panel, sha, td, wheel
)

sys.path.insert(0, str(ROOT / "cad"))

ASSEMBLY = WORK / "assembly02"
CONTINUITY = ASSEMBLY / "continuity"
OUT = ROOT / "deliveries/reconstruction"
INK = "#11191f"
IVORY = "#f6f3ec"
EMBER = "#ff925e"
RED = "#bd3f20"
TEAL = "#63e2ca"
SEA = "#00796c"
BLUE = "#9cb4c1"
MUTE = "#51646a"
WHITE = "#ffffff"

CSS = """
@font-face{font-family:Display;src:url("$display")}
@font-face{font-family:Display;font-style:italic;src:url("$italic")}
@font-face{font-family:Mono;src:url("$mono");font-weight:100 900}
*{box-sizing:border-box}
body,main,figure{margin:0}
body{background:#11191f;color:#f6f3ec;font:26px/1.45 "Microsoft YaHei",sans-serif}
main{width:960px;isolation:isolate}
section{padding:35px 44px 36px}
section:first-of-type{padding-top:0}
section+section{border-top:1px solid #445156}
section.paper{background:#f6f3ec;color:#11191f;border-top:none}
section.paper+section{border-top:none}
figure{position:relative;overflow:hidden;background:#1a242d}
figure img,figure svg{position:absolute;display:block;left:0;top:0;max-width:none}
svg{display:block;width:100%;overflow:visible}
header,.row,.strip,.legend,footer,.duo,.trio,.mast{display:flex;align-items:center;justify-content:space-between}
header{margin:0 44px;padding:25px 0 21px;border-bottom:1px solid #50616c}
header,.code,footer,.key{font:500 20px/1.42 Mono,"Microsoft YaHei",sans-serif;letter-spacing:.035em}
header em{font:italic 46px/1 Display;color:#f6f3ec;letter-spacing:-.02em}
header b{color:#63e2ca;font-weight:500}
header span{color:#b0c1ca}
.mast{padding:27px 0 22px;gap:20px}
h1,h2,h3,p{margin:0}
h1{font-size:52px;letter-spacing:.012em;line-height:1.28}
h2{font-size:39px;line-height:1.28;margin-bottom:13px}
h3{font-size:27px;line-height:1.36}
.mast i,.en{font:italic 42px/1.1 Display;color:#9cb4c1;white-space:nowrap}
.en{font-size:33px}
.paper .en{color:#657278}
p{font-size:26px;line-height:1.52;color:#cbd5da;overflow-wrap:break-word}
p b{color:#fff;font-weight:700}
.paper p{color:#334349}
.paper p b{color:#14242c}
.mini,.cap{font-size:21px;line-height:1.48;color:#bac9d2}
.paper .mini,.paper .cap{color:#526269}
.cap{margin-top:9px}
.tag{color:#63e2ca}
.old{color:#ff925e}
.paper .tag{color:#00796c}
.paper .old{color:#bd3f20}
b.num,.num{font:550 29px/1.26 Mono,"Microsoft YaHei";letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.row{gap:18px}
.duo,.trio{gap:12px;align-items:flex-start}
.duo>div,.trio>div{flex:1 1 0;min-width:0}
.legend{font:550 23px/1.4 "Microsoft YaHei";padding:12px 0 18px;gap:12px}
.legend>span{display:flex;align-items:center;gap:11px}
.legend s{display:inline-block;width:34px;border-top:4px solid currentColor}
.legend s.dash{border-top-style:dashed}
.legend s.dot{border:2px solid #fff;background:#141f2a;width:12px;height:12px;border-radius:50%}
.strip{gap:18px;padding:17px 0 13px;border-top:1px solid #40545f;margin-top:20px}
.paper .strip{border-color:#bac4c2}
.stats{margin:22px 0 12px;border-top:1px solid #435159;display:flex;align-items:stretch;justify-content:space-between}
.stats>div{padding:15px 0 3px;flex:1;white-space:nowrap}
.stats .num{display:block;font-size:32px}
.paper .stats{border-top-color:#acb8b9}
.sp{margin-top:20px}
.tight{margin-top:9px}
footer{padding:18px 44px 28px;border-top:1px solid #40525d;color:#adbec6;gap:20px;font-size:18px}
footer b{white-space:nowrap;font-size:21px;font-weight:500;color:#63e2ca}
"""

FIT = """
async () => {
  await Promise.all([...document.images].map(async (node) => {
    await node.decode()
    const [x,y,w,h] = node.dataset.crop.split(',').map(Number)
    const iw = node.naturalWidth, ih = node.naturalHeight
    const W = w || iw, H = h || ih
    if (x < 0 || y < 0 || W <= 0 || H <= 0 || x+W > iw+0.01 || y+H > ih+0.01)
      throw Error(node.src+' · '+[x,y,W,H,iw,ih])
    const a = node.parentElement.getBoundingClientRect()
    const scale = Math.max(a.width / W, a.height / H)
    node.style.width = iw*scale+'px'
    node.style.height = ih*scale+'px'
    node.style.left = ((a.width-W*scale)/2 - x*scale)+'px'
    node.style.top = ((a.height-H*scale)/2 - y*scale)+'px'
  }))
  await Promise.all([...document.fonts].map(f=>f.load()))
  await document.fonts.ready
  if ([...document.fonts].some(f=>f.status!=='loaded')) throw Error('font')
  for (const n of document.querySelectorAll('header, footer, .mast, .stats, .legend, .strip, .duo, .trio, p, h1, h2, h3, .cap, section, main, .stats>div')) {
    if (n.scrollWidth>n.clientWidth+1) throw Error('width '+n.innerText.slice(0,120))
  }
  for (const t of document.querySelectorAll('svg text')) {
    const b=t.getBoundingClientRect(),s=t.ownerSVGElement.getBoundingClientRect()
    if (b.left<s.left-2 || b.top<s.top-4 || b.right>s.right+2 || b.bottom>s.bottom+4)
      throw Error('text bounds '+t.textContent)
  }
  return [document.querySelector('main').offsetHeight,document.images.length]
}
"""


def require(cond, label):
    if not cond:
        raise ValueError(label)


def close(a, b, tol=1e-7):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol)


@lru_cache(None)
def report(key):
    base = CHECKS if "/" not in key and (CHECKS / f"{key}.json").exists() else WORK
    return load(base / f"{key}.json")


def raw(name, *box):
    return Image(WORK / name, box or (0, 0, 0, 0))


def photo(item, height, overlay=""):
    if item.path.parent == PUB:
        program = report("film_program")
        expect = (program["stills"][item.path.stem]["sha"] if item.frame is None else
                  program["master"] if item.path.stem == END else program["clips"][item.path.stem]["sha"])
        require(sha(item.path) == expect, item.path)
    src = media(item, CACHE).as_uri()
    crop = ",".join(str(n) for n in item.box)
    return (f'<figure style="height:{height}px"><img src="{escape(src)}" data-crop="{crop}">'
            f'{overlay}</figure>')


def start(page, area, title, word):
    return (f'<header><em>Beni</em><span>RECONSTRUCTION　/　{area}</span>'
            f'<b>{page:02}　/　03</b></header><section>'
            f'<div class="mast"><h1>{title}</h1><i>{word}</i></div>')


def stop(source, page):
    return f'</section><footer><span>{source}</span><b>BENI　/　{page:02}</b></footer>'


def section(name, en, paper=False):
    area = ' class="paper"' if paper else ""
    return f'</section><section{area}><div class="row"><h2>{name}</h2><i class="en">{en}</i></div>'


def grid(rows, height):
    return ('<div class="' + ("duo" if len(rows) == 2 else "trio") + '">' +
            ''.join(f'<div>{photo(src, height)}<div class="cap">{s}</div></div>' for src, s in rows) + '</div>')


def stats(items):
    return '<div class="stats">' + ''.join(
        f'<div><div class="mini">{name}</div><span class="num {cls}">{value}</span></div>'
        for name, value, cls in items) + '</div>'


def chart(w, h, items):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'+''.join(items)+'</svg>'


def line(x1, y1, x2, y2, color, width=2, dash=""):
    return (f'<path d="M{x1:.2f},{y1:.2f}L{x2:.2f},{y2:.2f}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')


def trace(points, color, width=3, dash="", fill="none", closed=False):
    d = "M"+"L".join(f"{x:.2f},{y:.2f}" for x,y in points) + ("Z" if closed else "")
    return (f'<path d="{d}" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" '
            f'stroke-linecap="round" stroke-dasharray="{dash}" fill="{fill}"/>')


def circle(x, y, r, color, stroke="none", width=1):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{color}" '
            f'stroke="{stroke}" stroke-width="{width}"/>')


def label(x, y, s, color, size=22, anchor="start", weight=550, halo="none", font="Mono"):
    return (f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" font-family="{font}, Microsoft YaHei" '
            f'stroke="{halo}" stroke-width="6" stroke-linejoin="round" paint-order="stroke">{escape(str(s))}</text>')


def axis_label(x, y, s, color, size=24, anchor="start"):
    return label(x, y, s, color, size, anchor, 650, "none", "Microsoft YaHei")


def projected_outline():
    from hood_projection import project, fit
    obs = report("leg_observation")
    pair = report("leg05/profile_fit")
    require(pair["assembly"] == report("leg05/assembly")["sha256"] == report("leg05/outer_skin")["assembly"], "leg identity")
    close(obs["rig"]["L2"]["side_pitch_mm"], 70)
    shot = obs["bench"]
    x, y, w, h, a, b = shot["crop_xywh"]
    src = td(55, x+282*w/a, y+6*h/b, 750*w/a, 480*h/b)
    scale = 872/750
    def point(u):
        return (np.asarray(u)-[282, 6])*scale
    items = []
    results = {}
    for name, job, ids, color, dash in [
        ("prior", "pre_leg", ["Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left"], "#d84716", "13 9"),
        ("new", "leg05", ["Thigh_Outer_Shell_Left", "Thigh_Return_Shell_Left", "Thigh_Service_Hatch_Left"],
         "#007463", "")]:
        contour = project(job, ids)
        for key in ["bench", "profile"]:
            d = obs[key]
            require(sha(ROOT / Path(d["file"].replace("\\", "/"))) == d["sha256"], d["file"])
            p = np.array(d["section_xz_mm"])
            result = fit(contour, p)
            record = pair["tests"][key]
            close(result["residuals_mm"], record[name]["residuals_mm"])
            results[key, name] = result["mean_abs_projection_mm"]
        visible = (["Thigh_Fairing_Left"] if name=="prior" else ["Thigh_Hip_Cup_Left"])
        contour = project(job, ids+visible)
        for key in ["bench","profile"]:
            measured = fit(contour,np.array(obs[key]["section_xz_mm"]))
            results[key, name, "visible"] = measured["mean_abs_projection_mm"]
        sample = point(contour[::16] @ np.array(shot["mm_to_px"]).T+shot["hip"])
        items += [trace(sample, "#ffffffc4", 7, dash, closed=True), trace(sample, color, 4, dash, closed=True)]
    for z in shot["corners_px"][:len(shot["section_xz_mm"])]:
        items.append(circle(*point(z), 5.1, INK, WHITE, 2.5))
    hip, knee = map(point, (shot["hip"], shot["knee"]))
    items.append(line(*knee, *hip, INK, 2.3))
    for pt, name in [(hip, "髋"), (knee, "膝")]:
        u,v = pt
        items += [circle(u,v,12,INK,WHITE,2.5),circle(u,v,3,WHITE),
                  label(u,v-26,name,INK,26,"middle",700,IVORY)]
    middle = (hip+knee)/2
    items += [label(middle[0],middle[1]-24,"70 mm",INK,26,"middle",700,IVORY)]
    return photo(src, 480*scale, chart(872,480*scale,items)), results


def belt_plot():
    import kinematics as k
    from scipy.optimize import brentq
    roll = report("calibration")
    frozen = roll["estimated"]
    require(roll["marking"]["legible"] == "2M-210", "drive marking")
    require(all(u["harmonic"] == k.DRIVER for u in roll["driver"]["samples"]), "drive teeth")
    for sample in roll["driven"]:
        errs = sample["projected_pitch_fit"]
        require(errs["88"]["mae_px"] > errs["96"]["mae_px"], "partial tooth counts")
    drive = k.DRIVE
    old = frozen["old_spacing_mm"]
    R,r = drive.large, drive.small
    def length(c):
        alpha = math.asin((R-r)/c)
        return 2*math.sqrt(c*c-(R-r)**2)+R*(math.pi+2*alpha)+r*(math.pi-2*alpha)
    new = brentq(lambda c: length(c)-drive.loop, R+r+.5, drive.loop/2)
    close([new, drive.loop-length(old)], [drive.center, frozen["slack_at_prior_axes_mm"]])
    plot = []
    f, x, y = 5.1, 173, 163
    X = x+new*f
    A,B = R*f,r*f
    angle = math.acos((R-r)/new)
    for t in (-1,1):
        plot.append(line(x+A*math.cos(angle), y+t*A*math.sin(angle),
                         X+B*math.cos(angle), y+t*B*math.sin(angle), SEA, 5))
    for cx,rad,teeth in [(x,A,k.DRIVEN),(X,B,k.DRIVER)]:
        plot += [circle(cx,y,rad,"#e2e9e5",SEA,4),circle(cx,y,rad*.76,IVORY,"#b4ccc3",1.4)]
        for a in np.arange(teeth)*math.tau/teeth:
            plot.append(line(cx+math.cos(a)*(rad-1),y+math.sin(a)*(rad-1),
                             cx+math.cos(a)*(rad-8),y+math.sin(a)*(rad-8),SEA,1.8))
    plot += [circle(x+old*f,y,B,"none",RED,2.7),
             line(x,y,X,y,INK,2,"7 6"),circle(x,y,5,INK),circle(X,y,4.5,INK),
             label(x,y-26,f"{k.DRIVEN} 齿",INK,29,"middle"),
             label(x,y+41,"候选",MUTE,21,"middle"),
             label(X+20,y-49,f"{k.DRIVER} 齿",INK,24,"middle"),
             line(x+old*f,y+30,x+old*f,241,RED,2,"5 5"),line(X,y+30,X,241,SEA,2),
             line(x+old*f,220,X-2,220,INK,2.5),
             trace([(X-10,215),(X,220),(X-10,225)],INK,2.5),
             label(408,275,f"+{new-old:.2f} mm",INK,24,"middle")]
    for sy,title,cl,c in [(58,"旧轴距",RED,old),(205,"新轴距",SEA,new)]:
        plot += [axis_label(533,sy,title,cl,24),
                 label(872,sy,f"{c:.3f} mm",cl,32,"end",660),
                 label(533,sy+46,f"节线长  {length(c):.3f} mm",INK,24)]
    plot += [line(533,143,870,143,"#bbc6c4",1.5)]
    return chart(872,327,plot),drive.loop-length(old)


def spring_plot():
    import kinematics as k
    import leg_calibration as test
    record = test.measure()
    checked = report("leg05/passive_knee")
    require(record["sha256"] == checked["sha256"], "actuator revision")
    theta = np.sort(np.r_[np.linspace(*k.KNEE_LIMITS,1001),1.,k.STAND_KNEE])
    base = test.torque_law()(theta)
    before = np.array([test.legacy(x) for x in theta])
    after = np.array([-k.closure(x).spring_torque for x in theta])
    for curve,key in [(before,"legacy"),(after,"reconstructed")]:
        close(np.max(np.abs(curve-base)),checked[key]["max_error_Nm"])
    lo = math.floor(min(before.min(),base.min(),after.min())*5)/5
    hi = math.ceil(max(before.max(),base.max(),after.max())*5)/5
    def sx(deg):
        return 94+747*(deg+45)/110
    def sy(value):
        return 45+211*(hi-value)/(hi-lo)
    items = [label(8,26,"N·m",BLUE,21)]
    for v in np.arange(lo,hi+.001,.2):
        items += [line(93,sy(v),841,sy(v),"#798c95" if abs(v)<.01 else "#39505a",1.5),
                  label(76,sy(v)+7,f"{v+1e-9:.1f}",BLUE,20,"end")]
    for angle in (-45,-20,0,20,40,65):
        items += [line(sx(angle),sy(lo),sx(angle),sy(hi),"#405159",1,"3 5"),
                  label(sx(angle),sy(lo)+34,f"{angle}°",BLUE,21,"middle")]
    for curve,color,width,dash in [(before,EMBER,3.8,"10 8"),(after,TEAL,7,""),(base,WHITE,3.2,"3 7")]:
        pts = [(sx(math.degrees(t)),sy(v)) for t,v in zip(theta[::3],curve[::3])]
        items.append(trace(pts,color,width,dash))
    return chart(872,306,items),record


def legs():
    photo_overlay, residual = projected_outline()
    skin = report("leg05/outer_skin")
    old = skin["original_thigh_bounds_mm"]
    new = skin["thigh_bounds_mm"]
    part = next(v for v in load(CHECKS.parent/"parts_manifest.json")["parts"] if v["id"]=="Thigh_Outer_Shell_Left")
    close(np.round(new,2),part["dims_mm"])
    for test in skin["thigh_and_hatch_g1"]:
        require(test["closed"] and test["max_turn_deg"] < .01, "open edge or tangent discontinuity")
    close(np.array(skin["outer_wall_yz_mm"])[:,-1], 1.55,.00005)
    old_overlap = report("leg04/exact")["overlaps"]
    require(len(old_overlap) == 2 and all(q["volume_mm3"] > 1.67 for q in old_overlap), "leg04")
    for source in ("leg05/exact","leg05/relief"):
        check = report(source)
        require(check["overlaps"] == [] and check["unresolved"] == [] and check["actual"], source)
    poses = report("leg05/sweep_operating")
    require({p["side"] for p in poses} == {-1,1} and all(
        p["poses"] == 27 and not p["peak_mesh_overlap"] for p in poses), "leg sweep")
    belt, extra = belt_plot()
    curve, spring = spring_plot()
    motion = report("leg_observation")["motion"]
    ratio = motion["body_range"]/motion["eye_range"]
    latch = report("wheel04/release")
    require(len(latch["cases"]) == 2 and all(
        q["samples"] == 87 and not q["overlap"] and min(latch["tests"][key]["rotated_9deg"].values()) > 0
        and min(latch["tests"][key]["locked_axial_1p06_mm"].values()) > 0 for key,q in latch["cases"].items()), "wheel negative")
    flex = report("flex02/roll_audit")
    length = flex["samples"][0]["roll_length"]
    require(len(flex["samples"]) == 112 and not flex["issues"] and not flex["contacts"], "roll audit")
    close([p["roll_length"] for p in flex["samples"]],length)
    need = max(max(p["extra_mm"]) for p in report("feed01/cable_travel")["poses"])
    def dim(vec):
        return " × ".join(f"{x:.2f}" for x in vec)
    def err(key):
        return f'{residual[key,"prior"]:.2f} → {residual[key,"new"]:.2f} mm'
    def visible_err(key):
        return f'{residual[key,"prior","visible"]:.2f} → {residual[key,"new","visible"]:.2f} mm'
    before = spring["legacy"]["max_error_Nm"]
    after = spring["reconstructed"]["max_error_Nm"]
    return ''.join([
        start(1, "MECHANISM", "大腿为什么要收窄？", "From image to form"),
        photo_overlay,
        '<div class="legend"><span><s class="dot"></s>实拆图上取的 18 个点</span>'
        '<span class="old"><s class="dash"></s>旧罩与整流罩</span><span class="tag"><s></s>新罩与髋圆盖</span></div>',
        '<p>用髋、膝两轴的<b>侧投影间距</b>定比例。旧罩上缘偏低，下缘多出一截。'
        '沿轴线拉长轮廓，收起下缘，再绕开髋端圆盖。</p>',
        '<div class="sp"></div>',
        grid([(raw("pre_leg/case_closed.png"),f'<b class="old">原外罩</b>　{dim(old)} mm'),
              (raw("leg05/housing_closed.png"),f'<b class="tag">新外罩</b>　{dim(new)} mm')],242),
        stats([("拆机照 · 18 点平均偏差",visible_err('bench'),"tag"),("整机侧视 · 12 点平均偏差",visible_err('profile'),"tag")]),
        f'<p class="mini">原脚本未计入整流罩与髋圆盖，结果为 {err("bench")} 和 {err("profile")}。</p>',
        '<p class="mini">外罩尺寸按长、厚、高排列。两张图都参与了造型，投影偏差仅衡量轮廓贴合度。</p>',
        '<div class="strip"><h3>轮廓贴合了，合壳时还会相撞</h3><span class="code old">LEG 04　→　05</span></div>',
        f'<p>侧壁加上 3° 拔模斜度后，外罩与支架每侧重叠约 <b>{old_overlap[0]["volume_mm3"]:.2f} mm³</b>。'
        '耳座半径收至 7.63 mm，筋根下移 0.75 mm。重新合壳，原来两处重叠消失。</p>',
        section("带子有多长，决定电机放在哪","Drive geometry", True),
        grid([(td(43,265,170,622,320),"实拆　带面印着 2M-210"),
              (td(54,901,267,465,286),"实拆　沿小轮数出 16 齿"),
              (panel("01-transmission",974,1402,886,498),"重建　大轮暂取 88 齿")],174),
        belt,
        f'<p>把直段长度和两段弧长相加，原轴距下带子会多出 <b>{extra:.2f} mm</b>。把小轮往外移，'
        '直到总长达到 210 mm。局部照片不足以确定大轮齿数或实装张力。</p>',
        section("外筒动得少，内部怎样传力？","Spring response"),
        grid([(panel("01-transmission",60,1982,886,498),"实拆　对照外筒与小腿销孔的运动"),
              (panel("01-transmission",974,1982,886,498),"重建　让连杆带动弹簧压缩")],241),
        f'<p class="sp">以膝轴为基准，四帧中外筒的位移只有销孔的 <b>{ratio:.1%}</b>。改用近似固定的外筒，'
        f'再用膝关节的力矩曲线选弹簧。候选线径 {spring["wire_mm"]:.2f} mm，预压 {spring["design_preload_mm"]:.2f} mm。</p>',
        '<div class="legend sp"><span class="old"><s class="dash"></s>原设计</span>'
        '<span class="tag"><s></s>新设计</span><span><s class="dash"></s>Open-Beni 参考</span></div>',
        curve,
        f'<p>横轴为膝角。{spring["sample_count"]:,} 个角度上，最大力矩误差从 <b class="old">{before:.3f}</b> 降至 '
        f'<b class="tag">{after:.3f} N·m</b>。曲线覆盖关节理论范围，合壳后的运动另验。</p>',
        '<div class="strip"><h3>装回车轮，再让膝关节动起来</h3><span class="code">FIT　/　TRAVEL</span></div>',
        grid([(raw("wheel04/q_release.png"),"捏合开锁　偏转 9° 插入会受阻"),
              (clip("02-flex",188,613,26,1290,887),"跨膝柔板　沿转轴收放")],254),
        f'<p class="sp">两种轮胎各回放 87 个拆装位置。普通走线屈膝时最多还缺 <b>{need:.2f} mm</b>。'
        f'改成绕轴柔板后，112 个姿态都维持 <b>{length:.1f} mm</b>，最小弯曲半径 {flex["min_bend_mm"]:.2f} mm。</p>',
        stop("kpopRC 07:57–08:37  /  Mondo EP10  /  Open-Beni  /  leg05 · flex02",1)
    ])


def electrical_paths():
    fv = report("installed_fv")
    timing = report("flow_timing")
    require(fv["hardware_release"] is False, "hardware scope")
    require(timing["domain"]=="sat" and timing["violation_search"]=="unsat", "timing")
    require(fv["inputs"]["timing"] == len(timing["claims"]) and len(timing["negative_controls"])==12, "timing cases")
    for key,digest in fv["checksums"].items():
        require(sha(CHECKS/f"{key}.json")==digest, key)
    require(fv["inputs"]["paths"] == len(fv["paths"]) and len(fv["wire_faults"])==10, "installed paths")
    fault = fv["wire_faults"]["return"]
    a,b = fault["edge"]
    broken = sorted(k for k,path in fv["paths"].items() if (a,b) in zip(path,path[1:]))
    require(broken==sorted(fault["failed"])==["foc_knee_left.return","wheel_left.return"], "return interruption")
    roots = ("gauge_4s.P.2","gauge_4s:MINUS","gauge_4s.J1.8","bc2.JB.8","bc2:GND",a,b)
    for name in broken:
        require(tuple(fv["paths"][name][:len(roots)])==roots, name)
    items = []
    for x,name,ref,fill in [(77,"电池负极","J1.8",TEAL),(307,"机身配电板","JL_KNEE.3",TEAL),
                            (582,"左膝驱动板","J1.1",EMBER),(796,"左轮驱动板","J1.1",EMBER)]:
        items += [axis_label(x,38,name,IVORY,24,"middle"),label(x,127,ref,BLUE,21,"middle")]
    for start,end,cl in [(77,307,TEAL),(307,426,TEAL),(465,582,EMBER),(582,796,EMBER)]:
        items.append(line(start,77,end,77,cl,5))
    for x,cl in [(77,TEAL),(307,TEAL),(582,EMBER),(796,EMBER)]:
        items.append(circle(x,77,10,INK,cl,4.5))
    items += [line(429,91,442,63,EMBER,4),line(449,91,462,63,EMBER,4),
              axis_label(446,34,"断开",EMBER,24,"middle")]
    return chart(872,144,items)


def optical_plot():
    names = ["原前框","前移镜组","修整压圈","装回头壳","修整眼罩"]
    docs = [report(s) for s in ["lens03/rays","lens04/rays","lens05/rays","assembly01/rays","rays"]]
    view = report("pupil_clearance")
    require(view["blocked_previous"] == docs[-2]["mechanical_blockers"] and
            view["blocked"] == docs[-1]["mechanical_blockers"], "pupil files")
    for part in ["lens05","visor03","nest03","ears05","roof04"]:
        require(docs[-2]["hashes"][part] == docs[-1]["hashes"][part], part)
    lost = list(sum(s.values()) for s in view["blocked_previous"].values() if s)
    require(len(lost) == 2 and len(set(lost)) == 1 and not any(view["blocked"].values()), "pupil blockers")
    admitted = sum(sum(v["frequencies"]) for v in docs[-1]["coverage"])
    require(admitted == report("installed_fv")["pupil_and_sound"]["admitted_rays"],"ray count")
    values = []
    for d in docs:
        n=d["aperture_stations"]
        require(n==89 and d["diagonal_fov_deg"]==155, "different pupil")
        corners = [v["frequencies"] for v in d["coverage"] if
                   round(v["azimuth_deg"],3) in (-36.87,216.87)]
        require(len(corners)==2 and corners[0]==corners[1] and len(corners[0])==23, "asymmetric corners")
        values.append(corners[0][-1])
    source=report("lens05/readout")["media"]
    require(source["bit_exact"] and source["swapped_lane_samples"]>0, "RAW control")
    items = []
    for j,(name,value) in enumerate(zip(names,values)):
        x=84+j*176
        color = SEA if value==n else RED
        if j:items.append(label(x-88,99,"→",MUTE,29,"middle"))
        items += [axis_label(x,34,name,INK,24,"middle"),circle(x,100,48,"#d7e0de"),
                  f'<circle cx="{x}" cy="100" r="43" transform="rotate(-90 {x} 100)" pathLength="{n}" '
                  f'stroke="{color}" stroke-width="10" fill="none" stroke-dasharray="{value} {n}"/>',
                  circle(x,100,37,IVORY),label(x,111,str(value),color,32,"middle",650)]
    return chart(872,167,items),lost[0],admitted


def audio_plot():
    from voice_line import retrieve,calc,level,free_check
    control = free_check()
    require(control["error"] < 1e-9 and control["perturbed"] > 1, "duct sensitivity")
    f = np.arange(100.,16001.,10)
    def hz(v):
        return 76+(v-100.)*752/15900
    def db(v):
        return 64+(22.-v)*255/27
    items = [f'<rect x="76" y="{db(22)}" width="{hz(6000)-76}" height="255" fill="#16373a"/>',
             label(4,39,"dB",BLUE,21),axis_label(94,99,"100 Hz 至 6 kHz",TEAL,22)]
    for d in (-5,0,5,10,15,20):
        items += [label(57,db(d)+7,str(d),BLUE,20,"end"),line(76,db(d),828,db(d),
                                                               "#779098" if d==0 else "#40525b",1.6)]
    for x in (100,3000,6000,9000,12000,16000):
        items += [line(hz(x),db(22),hz(x),db(-5),"#526977",1,"4 5"),
                  label(hz(x),352,"100 Hz" if x==100 else f"{x//1000}k",BLUE,21,"middle")]
    for key,cut,cl,dash in [("ears02/",0,EMBER,""),("ears02/",2.5,IVORY,"8 7"),("ears03/",0,TEAL,"")]:
        ap = report(key+"aperture")["units"][0]
        port = report(key+"response")["ports"][0]
        cfg = port["cropped"] if cut else port["sweep"][0]
        require(port["board"]=="Mic1" and ap["board"]=="Mic1","microphone selection")
        gain = level(calc(retrieve(ap),f,cfg["compliance_eq_mm3"],cfg["membrane_specific_R"],
                          report(key+"response")["face_mass_kg_m2"],crop=cut))
        ix = gain.argmax()
        close([gain[ix],f[ix],max(gain[f<=6000])],[cfg["peak_db"],cfg["peak_Hz"],cfg["max_band_db"]])
        items.append(trace(list(zip(hz(f),db(gain))),cl,4.4,dash))
        if key=="ears02/":
            x,y=hz(f[ix]),db(gain[ix])
            items += [circle(x,y,6,cl,INK,2),label(x,y-19,f"{f[ix]/1000:.2f} kHz",cl,23,"middle")]
    actual = report("response")["ports"]
    band = max(abs(v["sweep"][0][k]) for v in actual for k in ("max_band_db","min_band_db"))
    require(0 < band < 1. and len(actual)==3, "installed acoustic path")
    return chart(872,375,items),band


def systems():
    import pack_profile
    old = next(p for p in report("pre_refinement")["items"] if p["id"]=="Battery_QuickRelease_Latch")
    width = old["dimensions_local_mm"][1]
    dims = report("pack09/fit_inside")["dimensions_mm"]
    close(dims,[pack_profile.LENGTH,pack_profile.GRIP_WIDTH,pack_profile.HEIGHT],1e-5)
    vents = report("pack09/protection")
    blocked = len(report("pack06/protection")["window_obstacles"])
    require(not vents["window_obstacles"] and blocked>0 and len(vents["contacts"])==9, "pack revision")
    load = report("pack09/dc_timing")["power"]
    state = next(d for d in load["cases"] if d["load_A"]==8)
    close(load["modeled_sum_mohm"]*8**2/1000,state["heat_W"])
    port = report("body08/protection")["usb_handle"]
    close(max(port["with_cap"].values()),0.)
    require(report("wire02/sample")["errors"] and report("wire06/sample")["errors"]==[], "loom")
    nets = report("power02/electrical")["electronics"]
    copper = [sum(row["regions"] for row in d["layers"]) for d in nets.values()]
    require(len(nets)==3 and len(set(copper))==1, "copper counts")
    circuit = electrical_paths()
    graph, lost, count = optical_plot()
    curve, band = audio_plot()
    ifaces = report("installed_fv")["inputs"]
    return ''.join([
        start(2, "SYSTEMS", "电、光、声，真的通了吗？","Tracing paths"),
        grid([(pack(0,0),"实拍　Mondo EP2 · 25.72 s"),
              (raw("pack09/film/0221.png",545,35,740,740),"推演　四节电芯与保护板"),
              (raw("pack09/film/0126.png",391,0,850,680),"重建　电池背面九触点")],250),
        f'<p class="sp">以总高 {dims[2]:.0f} mm 对齐实拍，含扣宽从 <b class="old">{width:.1f}</b> 收至 <b class="tag">{dims[1]:.0f} mm</b>。'
        f'内部两片抽头挡住 {blocked} 处泄压窗。重排镍片和支点后，{vents["thermal_openings"]} 处开口都留了出来。</p>',
        '<div class="strip"><h3>电池装得进，插头还要拔得出</h3><span class="code">BODY　/　BC-2</span></div>',
        grid([(body(1,0),"实拆　用螺孔与插座定位"),
              (body(1,1),"重建　板边与壳体让位"),
              (raw("power02/esc_planes.png",272,0,995,801),"轮端　铜层分解")],226),
        f'<p class="sp">旧壳与 USB 插头重叠 <b>{port["before_mm3"]:.2f} mm³</b>。让位后重叠消失。'
        f'电调曾因重名丢失顶层铜，修正后三块样板各有 <b>{copper[0]} 块铜区</b>。</p>',
        '<div class="strip"><h3>拔掉一段共用地线，哪两块板会断？</h3><span class="code old">GND</span></div>',
        circuit,
        '<p>从电池负极沿端子逐段追踪。切断机身到左膝的连接，<b class="old">左膝和左轮</b>同时失去回流路径。其余支路保持连通。</p>',
        stats([("设计板件",f'{ifaces["boards"]} 块',"tag"),("模型连接路径",f'{ifaces["paths"]} 条',"tag"),
               ("电池导电损耗 · 8 A",f'{state["heat_W"]:.2f} W',"tag")]),
        '<p class="mini">线路按候选接线表计算。损耗未含电芯、外部触点和温升反馈。</p>',
        section("镜片通过了，装回头壳又被挡住","Ray tracing",True),
        '<div class="duo"><div>'+photo(raw("lens05/film/0003.png"),219)+'</div>'
        '<div>'+photo(raw("lens05/film/0007.png"),219)+'</div></div>',
        '<div class="duo tight"><div class="mini">七片镜组　14 个折射面</div><div class="mini">剖面　从右向左追迹 588 nm 单色光</div></div>',
        '<div class="sp"></div>',
        grid([(raw("glass01/field32799.png"),"场景　跑者正立"),
              (raw("lens05/film/0008.png",298,142,1170,707),"感光面　倒像"),
              (raw("lens05/film/0010.png"),"读出　排线接到影像板")],167),
        '<p class="sp">对角视场按 155° 设计。沿同一条上角对角线，取最边缘的 <b>89 条光线</b>，'
        '看每次改动后还能通过多少条。</p>',
        graph,
        f'<p>前移 0.937 mm 后压圈仍挡光。扩大通口后单体全通，装回头壳时，'
        f'眼罩把最外组全挡住了。加上相邻一组，上方两角各损失 <b class="old">{lost} 条</b>。</p>',
        f'<p class="tight">修整眼罩后，8 个方向共 <b class="tag">{count:,} 次</b>采样全部通过。'
        '后移 0.04 mm，最小余量转负。</p>',
        '<p class="mini tight">这是候选镜组的遮挡检查。感光面上的倒像来自镜头成像，显示时再转正。</p>',
        section("只缩短声孔，会把峰推到更高频","Acoustic response"),
        grid([(raw("ears03/film/0000.png"),"三麦　前二后一"),
              (raw("ears03/film/0002.png"),"前麦　顶盖到进声孔"),
              (raw("ears03/film/0003.png"),"局部　膜、网与振膜")],178),
        '<div class="legend sp"><span class="old"><s></s>原长孔</span>'
        '<span><s class="dash"></s>只缩短 2.5 mm</span><span class="tag"><s></s>膜网前移并增加声阻</span></div>',
        curve,
        '<p>前麦原有的 <b class="old">9.19 kHz</b> 峰在缩孔后移到 13.24 kHz。把膜网移近入口，'
        '按合计 520 Pa·s/m 的假设声阻重算，振幅曲线明显变平。</p>',
        f'<p class="tight">三麦装机后，100 Hz 至 6 kHz 的模拟声压偏差最大为 <b class="tag">{band:.2f} dB</b>。</p>',
        '<p class="mini tight">曲线为前麦声压相对入口的变化。未计外壳绕射、漏气和麦克风本身的响应。</p>',
        stop("Mondo EP2  /  小红书拆机 05  /  Mixkit 32799  /  iris01 · ears03",2)
    ])


def flight_plot():
    source = report("running01/timing")
    marks = {p["frame"]:p for p in source["landmarks"]}
    require(sha(ROOT / Path(source["reference"].replace("\\","/"))) == source["sha256"], "EP4 source")
    phases = {p["phase"]:p["frame"] for p in marks.values()}
    a,b = phases["release"],phases["catch"]
    fps = source["fps"]
    close((b-a)/fps, source["jump"]["air_s"])
    require((a,b)==(4545,4570) and source["jump"]["tire_crest"]==4556, "event frames")
    frozen = report("installed_fv")["actuators"]["take20_trace"]
    flight = frozen["flight"]
    with np.load(ASSEMBLY/"take20_trace.npz") as d:
        air = d["air"]
        t = d["t"][air] - d["t"][air][0]
        cg = d["cog"][1,air]
        gain = 1000*(cg-cg[0])
        tread = 1000*(d["q"][1,air]-.040)
        vertical = d["cg_v"][1,air][0]
        close(gain,1000*(vertical*t-9.80665*t*t/2))
        close(t[-1],flight["flight"])
        close(gain.max(),flight["com_gain_m"]*1000)
        close(tread.max(),report("assembly02/take20_trace")["motion"]["height_m"]*1000)
        close(frozen["wheel_bottom_mm"],tread.max(),.03)
        required = d["wrench"][1].max()
    def x(s):
        return 94+s*1810
    def y(v):
        return 314-v*.993
    items = [label(10,35,"mm",BLUE,21)]
    for v in range(0,251,50):
        items += [line(x(0),y(v),x(t[-1]),y(v),"#52636f" if v==0 else "#354958",1.35),
                  label(73,y(v)+7,v,BLUE,20,"end")]
    for s in (0,.100,.200,.300,t[-1]):
        items += [line(x(s),y(250),x(s),y(-12),"#57707d",1.1,"5 8"),
                  label(x(s),358,f"{s*1000:.0f} ms",BLUE,21,"middle")]
    for curve,cl in [(tread,IVORY),(gain,TEAL)]:
        points = [(x(u),y(v)) for u,v in zip(t,curve)]
        peak = int(curve.argmax())
        cx,cy=points[peak]
        items += [trace(points[::2]+[points[-1]],cl,4.6),circle(cx,cy,6,cl,INK,1),
                  label(cx,cy-17,f"{curve[peak]:.1f} mm",cl,25,"middle",650,INK)]
    f = load(ASSEMBLY/"rev12/driveSolve01/track.json")
    views = [r for r in f["frames"] if 176 <= r["local"] <= 227]
    require(len(views)==52 and all(r["source"]=="take20_trace" for r in views),"apex shots")
    close(np.ptp([r["clock_s"] for r in views]),0.)
    close(np.ptp([r["q"] for r in views],axis=0),np.zeros(6))
    turn = abs(views[-1]["view"]["az"]-views[0]["view"]["az"])
    return dict(svg=chart(872,381,items),reference=1000*(b-a)/fps,tolerance=2000/fps,
                simulated=1000*t[-1],v=vertical,energy=.5*frozen["weight_kg"]*vertical**2,
                support=required,turn=turn,frames=len(views))


def current_plot():
    from trajectory_check import integral, pack as replay
    rows = {r["case"]:r for r in report("supply_window")["traces"]}
    def x(t):
        return 92+627*(t+.38)
    def y(a):
        return 291-7.1*a
    items=[label(7,38,"A",MUTE,22)]
    for a in (0,5,10,15,20,25,30):
        color = RED if a==15 else "#b8c9c8"
        items += [line(x(-.375),y(a),x(.81),y(a),color,2 if a==15 else 1.2,"6 7" if a==15 else ""),
                  label(72,y(a)+7,a,RED if a==15 else MUTE,20,"end")]
    for t in [-.3,0,.3,.6]:
        items += [line(x(t),y(32),x(t),y(0),MUTE if t==0 else "#c6caca",1.4,"4 5"),
                  label(x(t),328,"离地" if t==0 else f"{t*1000:+.0f} ms",MUTE,22,"middle")]
    items.append(label(828,y(15)-9,"15 A 比较线",RED,21,"end",550,IVORY))
    metrics={}
    configs=[]
    for key,cl in [("take20",RED),("eco05",SEA)]:
        row=rows[key]
        configs_by_name={sample["assumption"]:sample for sample in row["cases"]}
        same=configs_by_name["common"]
        spec=dict(same["spec"],limit=15.)
        configs.append(spec)
        tracefile=ASSEMBLY / (key+"_trace.npz")
        require(sha(tracefile)==row["trace"] and row["hz"]==1800, "supply trace")
        with np.load(tracefile) as d:
            t=d["t"]
            elapsed=t-t[d["air"]][0]
            proof,raw=replay(d["rate"],d["tau"],dict(spec=spec))
            require(proof["known"],"unsupported channel")
            amps=raw["I"]
            close(amps.max(),same["recalculated"]["peak_A"])
            excess=1000*integral((amps>15.).astype(float),t)
            close(excess,same["above15_ms"])
            peak=int(amps.argmax())
            point=(x(elapsed[peak]),y(amps[peak]))
            keep=np.unique(np.r_[np.arange(0,len(t),2),peak,len(t)-1])
            items += [trace(list(zip(x(elapsed[keep]),y(amps[keep]))),cl,3.6),
                      circle(*point,5.6,cl,IVORY,1.4)]
            if key=="take20":
                items.append(label(point[0],point[1]-18,f"{amps[peak]:.2f} A",cl,24,"middle",650,IVORY))
            else:
                items += [line(point[0]-6,point[1],point[0]-65,point[1]+28,cl,1.5),
                          label(point[0]-49,point[1]+50,f"{amps[peak]:.2f} A",cl,23,"end",650,IVORY)]
            metrics[key] = dict(peak=amps[peak],above=excess,recorded=float(d["I"].max()),
                                warmer=configs_by_name["both"]["recalculated"]["peak_A"])
    require(configs[0]==configs[1] and metrics["take20"]["above"]>0 and metrics["eco05"]["above"]==0,
            "common assumptions")
    return chart(872,346,items),metrics,configs[0]


def speed_energy():
    rows=[]
    for key in ("sprint02","sprint51","follow07","brake08"):
        d=report("assembly02/"+key)
        with np.load(ASSEMBLY/(key+".npz")) as z:
            m=d["mass"]
            speed=float(z["cg_v"][0,-1])
            radius=float(z["q"][1,-1])
            close(speed,d["final_m_s"],1e-6)
            rpm=speed/radius*60/(2*math.pi)
            close(rpm,abs(z["v"][5,-1])*30/math.pi,1e-4)
            kinetic=.5*m*speed**2
            total=float(z["T"][0,-1])
            if key=="brake08":
                close(z["T"][0,0],rows[0]["total"],1e-6)
                close(total,0.)
                require("unverified_regen" in d["current"]["faults"],"regeneration caveat")
            else:
                require(0 < kinetic < total, key)
            rows.append(dict(mass=m,speed=speed,rpm=rpm,kinetic=kinetic,total=total,
                             radius=radius*1000,delta=d["duration_s"]))
    return rows


def lawn_plot():
    cert = report("film_program")["story"]["07-motion"]
    rows = load(ASSEMBLY/"rev12/fieldSolve03/track.json")
    survey = load(ASSEMBLY/"rev12/floorCheck05/survey.json")
    require(survey["first_hit"]==cert["curb"]["strike_frame"] and
            survey["ground_rays"]==cert["surface"]["ground_rays"], "field contact")
    lawn = cert["lawn"]
    pts = [p for p in rows["frames"] if lawn["first"]<=p["local"]<=lawn["last"]]
    derived = np.array([[p["local"],p["ground"],p["wheel"][2],p["cog"][2],p["rigid"][2]] for p in pts])
    close(derived,np.asarray(cert["heights_mm"]))
    close(np.ptp(derived[:,1:],axis=0),[lawn[k] for k in ("road_mm","axle_mm","center_mm","locked_mm")])
    first=cert["clock"]["grass"]+pts[0]["local"]
    last=cert["clock"]["grass"]+pts[-1]["local"]
    require(first==cert["clock"]["uneven"] and last==cert["clock"]["level"], "movie timing")
    def x(t):
        return 91+(t-first)*711/(last-first)
    def y(z):
        return 137-z*7.2
    items=[label(8,27,"mm",BLUE,20)]
    for tick in (-12,-6,0,6,12):
        items += [line(x(first),y(tick),x(last),y(tick),"#455760",1.3),
                  label(71,y(tick)+7,tick,BLUE,20,"end")]
    for f in (first,720,744,768,last):
        items.append(label(x(f),269,f"{f/24:.2f} s",BLUE,20,"middle"))
    for col,cl,dash in [(4,EMBER,"9 7"),(3,TEAL,"")]:
        raw_z = derived[:,col]
        points = list(zip(x(first+np.arange(len(pts))),y(raw_z-raw_z.mean())))
        items.append(trace(points,cl,4,dash))
    return chart(872,287,items),lawn,100*(1.-lawn["center_mm"]/lawn["locked_mm"])


def motion():
    jump = flight_plot()
    amps,limits,spec = current_plot()
    high,low = limits["take20"],limits["eco05"]
    hard,trail,follow,brake = speed_energy()
    grass,lawn,reduction = lawn_plot()
    def take(frame,x):
        return raw(f"assembly02/feature/driveRun01/F{frame-47:04d}.png",x,54,848,980)
    def still(i,x,width=1130):
        return photo(raw(f"assembly02/feature/fieldRun01/F{i-577:04d}.png",x,0,width,1080),168)
    def checkpoint(name):
        return report("running01/bearing/mInputSt74n2brace03q"+name)
    loose,held = checkpoint("loose"),checkpoint("piloted")
    require(loose["native_brep_sha"]==held["native_brep_sha"] and loose["cells"]==held["cells"], "pin meshes")
    close(loose["load_N"],held["load_N"])
    close(loose["load_N"],[200,0,0])
    require(max(loose["imbalance_N"],held["imbalance_N"])<.001, "finite element reaction")
    rows=[]
    for f,title in [(750,"草坪"),(853,"上路沿"),(908,"触墙"),(943,"倒地"),(998,"复位")]:
        x={750:733,853:451,908:564,943:619,998:620}[f]
        rows.append(f'<div style="width:168px">{still(f,x)}<div class="cap">{f/24:.1f} s　{title}</div></div>')
    return ''.join([
        start(3,"DYNAMICS","跳高 25 cm，量的是哪里？","In motion"),
        '<div class="row"><h3>实拍 · Mondo EP4</h3><span class="code">59.94 fps</span></div>',
        '<div class="tight"></div>',
        grid([(raw(f"running01/reference/bounce/{j:05d}.jpg",1040,0,860,960),f"第 {j} 帧　{what}")
              for j,what in [(4545,"离地"),(4556,"收腿"),(4570,"接地")]],296),
        '<div class="row sp"><h3>重建 · 07 Motion</h3><span class="code">24 fps</span></div>',
        '<div class="tight"></div>',
        grid([(take(171,745),"蹬伸末段"),(take(176,704),"轮底最高"),(take(232,743),"接地初段")],296),
        f'<p class="sp">实拍腾空 25 帧，约 <b>{jump["reference"]:.0f} ± {jump["tolerance"]:.0f} ms</b>。'
        f'模型腾空 <b class="tag">{jump["simulated"]:.0f} ms</b>。成片在顶点保持同一姿态 {jump["frames"]} 帧，'
        f'相机转过约 {jump["turn"]:.0f}°。下图用仿真时间。</p>',
        '<div class="legend sp"><span><s></s>轮底离地高度</span><span class="tag"><s></s>重心相对离地瞬间的升高</span></div>',
        jump["svg"],
        f'<p>重心离地时向上速度 <b>{jump["v"]:.2f} m/s</b>，对应竖直动能 <b>{jump["energy"]:.2f} J</b>。'
        '腿在空中收起，轮底相对地面升得更高。</p>',
        section("动作能算出来，电池能供得上吗？","Power budget",True),
        '<div class="legend"><span class="old"><s></s>25 cm 轨迹</span>'
        '<span class="tag"><s></s>20 cm 轨迹</span><span>电池电流</span></div>',
        amps,
        f'<p class="mini">两条轨迹从离地时刻对齐。开路电压 {spec["voltage"]:.2f} V，线圈 {spec["temp"]:.0f} °C，'
        f'单节内阻 {1000*spec["cell"]:.0f} mΩ，磁场 {spec["field"]:.2f} T，辅助负载 {spec["load"]:.0f} W。</p>',
        f'<p class="sp">25 cm 轨迹超出 15 A 约 <b class="old">{high["above"]:.0f} ms</b>。'
        f'20 cm 轨迹峰值 <b class="tag">{low["peak"]:.2f}&nbsp;A</b>。<br>线圈升至 65 °C、单节内阻升至 21 mΩ，后者升到 <b>{low["warmer"]:.2f}&nbsp;A</b>。</p>',
        f'<p class="mini tight">片中 25 cm 的 {high["recorded"]:.1f} A 采用另一组参数。15 A 是设计比较线，原厂允许的脉冲电流未知。</p>',
        '<div class="strip"><h3>销轴有没有支撑，也会改变结果</h3><span class="code">200 N</span></div>',
        f'<p>同一销轴和网格，支座未贴合时，沿载荷方向位移为 <b>{loose["axial_projection_mm"]:.4f}&nbsp;mm</b>。'
        f'约束支承面后为 <b>{held["axial_projection_mm"]:.4f} mm</b>。实物的配合状态仍需测量。</p>',
        section("从轮速算动能，再换轮上草地","Speed & terrain"),
        grid([(raw("assembly02/feature/driveRun01/F0288.png",500,0,1420,1080),"标准轮 · 铺装路面"),
              (raw("assembly02/feature/fieldRun01/F0041.png",410,0,1470,1080),"越野轮 · 平整草地")],266),
        stats([("标准轮半径",f'{hard["radius"]:.0f} mm',""),
               ("冲刺末速",f'{hard["speed"]:.0f} m/s',""),
               ("对应轮速",f'{hard["rpm"]:,.0f} rpm',"tag")]),
        f'<p>按标准轮装配质量 {hard["mass"]:.3f} kg，末速时平动动能 <b>{hard["kinetic"]:.2f} J</b>。'
        f'计入转动后为 <b class="tag">{hard["total"]:.2f} J</b>。越野轮另算，'
        f'半径 {trail["radius"]:.0f} mm，速度 {trail["speed"]:.0f} m/s 时约 {trail["rpm"]:.0f} rpm。</p>',
        '<div class="strip"><h3>同一段起伏草坪，只改变髋膝角度</h3><span class="code">07 MOTION</span></div>',
        '<div style="display:flex;justify-content:space-between">'+''.join(rows)+'</div>',
        '<div class="legend sp"><span class="old"><s class="dash"></s>锁定髋膝</span>'
        '<span class="tag"><s></s>髋膝随地势调整</span><span>重心高度变化</span></div>',
        grass,
        f'<p>地面起伏 {lawn["road_mm"]:.2f} mm。锁住髋膝时，重心最高与最低相差 <b class="old">{lawn["locked_mm"]:.2f} mm</b>。'
        f'让关节补偿后相差 <b class="tag">{lawn["center_mm"]:.2f} mm</b>，减少约 <b class="tag">{reduction:.0f}%</b>。</p>',
        '<p class="mini tight">两条曲线均减去各自均值，纵轴同尺度。两次使用同一套越野轮。路沿高 80 mm，触墙和复位为动作演示。</p>',
        stop("Mondo EP4  /  Beni 手册 E.1  /  take20 · eco05 · sprint02 · fieldSolve03",3)
    ])


PAGES = {"01-wheel-leg":legs, "02-body-head":systems, "03-whole-motion":motion}


def run(keys, check):
    global CACHE
    require(not OUT.is_symlink(), OUT)
    if not check:
        OUT.mkdir(exist_ok=True)
    css = (CSS.replace("$display",(FONTS/"instrumentserif/InstrumentSerif-Regular.ttf").as_uri())
           .replace("$italic",(FONTS/"instrumentserif/InstrumentSerif-Italic.ttf").as_uri())
           .replace("$mono",(FONTS/"geistmono/GeistMono[wght].ttf").as_uri()))
    with TemporaryDirectory(prefix="beni-evidence-") as temp, sync_playwright() as pw:
        CACHE = Path(temp)
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width":960,"height":540}, device_scale_factor=2)
        page.goto(Path(__file__).resolve().as_uri())
        for k in keys or PAGES:
            body_text = PAGES[k]()
            page.set_content(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>{css}</style><main>{body_text}</main></html>')
            h,count = page.evaluate(FIT)
            require(1 < count and 1600 <= h <= 4800, (k,count,h))
            buf = page.screenshot(type="jpeg", quality=96, full_page=True, scale="device")
            require(0 < len(buf) < 10_000_000, len(buf))
            out = OUT / f"{k}.jpg"
            require(not out.is_symlink() and out.resolve().parent == OUT.resolve(), out)
            if check:
                require(out.read_bytes() == buf, f"render differs from {k}")
            elif not out.is_file() or out.read_bytes() != buf:
                tmp = out.with_suffix(".jpg.pending")
                with tmp.open("xb") as f:
                    f.write(buf)
                tmp.replace(out)
            print(k, "1920 ×", 2*h, count, "images", len(buf), "bytes", flush=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sheets",nargs="*")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    run(args.sheets,args.check)
