from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "deliveries/modules"
sys.path.insert(0, str(ROOT / "cad"))
from engineering_paths import archive as archive_root
WORK = archive_root()
REF = ROOT / "reference"
FONTS = ROOT / "blender/fonts"
TD = REF / "videos/kpopRC_teardown_detail"
XHS = REF / "xhs_notes/06_luoboyi_real_teardown"
ARCH = REF / "xhs_notes/05_embedded_arch"
CHECKS = ROOT / "web/assets/models/checks"
END = "beni_video1_teardown"
FILMS = ("01-transmission", "02-flex", "02-leg", "03-battery", "04-body",
         "05-boards", "06-head", "07-motion", "08-assembly", END)


@dataclass(frozen=True)
class Image:
    path: Path
    box: tuple[int, int, int, int]
    frame: int | None = None


@dataclass(frozen=True)
class Pair:
    focus: str
    source: str
    left: Image
    right: Image
    observed: str
    rebuilt: str


@dataclass(frozen=True)
class Sheet:
    number: str
    title: str
    name: str
    images: tuple[Pair, ...]
    credit: str
    boundary: str


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


@lru_cache(None)
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def td(n, *box):
    path = TD / f"td_{n:03}.jpg"
    row = load(WORK / "frame_index.json")["images"][path.name]
    if row["sha256"] != sha(path) or row["rms_gray"] > 16:
        raise ValueError(path)
    return Image(path, box)


def panel(key, *box):
    return Image(PUB / (key + ".jpg"), box)


def clip(key, frame, *box):
    return Image(PUB / (key + ".mp4"), box, frame)


def real(n, *box):
    return Image(XHS / f"{n:02}.jpg", box)


def wheel(n, side):
    return panel("02-wheel", (98, 856)[side], 279 + n * 659, 707, 555)


def pack(n, side):
    return panel("03-battery", (63, 794, 1525)[side], (198, 1098)[n], 716, (704, 696)[n])


def body(n, side):
    return panel("04-body", 63 + side * 731, 187 + n * 849, 716, 672)


def sheets():
    flex = (
        Pair("膝轴位置", "kpopRC  /  08:34", td(55, 379, 94, 1275, 850),
             clip("02-leg", 223, 592, 100, 1320, 880),
             "小腿与长壳在圆轴处相连", "还原膝轴位置和小腿转动方向"),
        Pair("腿内走线", "kpopRC  /  08:27", td(53, 462, 30, 1071, 714),
             clip("02-flex", 108, 624, 53, 1296, 864),
             "开口处露出彩色线束", "导线沿连杆下方通往膝轴"),
        Pair("跨膝连接", "kpopRC  /  09:27", td(73, 645, 0, 1071, 714),
             clip("02-flex", 175, 588, 124, 1320, 880),
             "轴旁可见引线和固定件", "推演柔板绕轴收放，另一端接小腿"),
    )
    leg = (
        Pair("取下车轮", "小红书拆机  /  图 03", real(3, 0, 0, 1080, 1080),
             clip("02-leg", 700, 624, 0, 1156, 1068),
             "车轮脱开，驱动盘留在小腿上", "沿轮轴分离车轮与驱动盘"),
        Pair("驱动盘定位", "Mondo EP10  /  01:28.0", wheel(1, 0), wheel(1, 1),
             "顶端有红点，盘面有三颗螺钉", "复原定位标记、孔位和外缘筋条"),
        Pair("快拆捏片", "Mondo EP10  /  01:25.9", wheel(2, 0), wheel(2, 1),
             "捏合两片，露出红色圆环", "轮盖留出开口，对准盘上的红点"),
        Pair("合拢锁紧", "Mondo EP10  /  01:17.4", wheel(0, 0), wheel(0, 1),
             "装好后，轮盖中央只留一条缝", "两片复位，轮盖重新闭合"),
    )
    battery = (
        Pair("背部安装位", "Mondo EP2  /  00:20.44",
             Image(REF / "official/Ep2-CN.mp4", (330, 178, 1260, 900), 1225),
             clip("03-battery", 20, 624, 0, 1106, 830),
             "电池装在云台下方，按键朝外", "背壳两侧露出可同时按压的侧扣"),
        Pair("电量显示面", "Mondo EP2  /  00:25.72", pack(0, 0), pack(0, 2),
             "四个灯窗位于圆形按键上方", "重建圆角肩部、凹入按键和两侧卡扣"),
        Pair("侧扣与插座", "京东  /  Beni 电池商品图", pack(1, 1), pack(1, 2),
             "插座在铭牌上方，侧扣位于壳体中段", "插座内嵌，两侧留出按压行程"),
    )
    torso = (
        Pair("机身前壳", "小红书拆机  /  图 08", body(0, 0), body(0, 1),
             "两枚黑色感知窗分列前壳下角", "前壳保留圆角、双目开口和胸标"),
        Pair("电池背板", "小红书拆机  /  图 05", body(1, 0), body(1, 1),
             "上沿是电池触点，两侧有连接座", "按接口和固定孔定位配电板"),
        Pair("机身底舱", "小红书拆机  /  图 04", body(2, 0), body(2, 1),
             "两路软排线从支架之间穿过", "底盖移开后可见排线和双目横板"),
    )
    boards = (
        Pair("主摄与两侧灯板", "kpopRC  /  09:10",
             td(67, 200, 52, 1370, 807), panel("05-boards", 68, 173, 1270, 748),
             "两侧圆罩之间是一枚主摄", "两块圆形灯板分列主摄模组两侧"),
        Pair("影像处理板", "第三方架构图  /  图 02",
             Image(ARCH / "02.jpg", (533, 284, 479, 294)),
             panel("05-boards", 796, 1060, 712, 499),
             "图中主摄连接 A350 相机板", "以 A350 为核心布置影像板和存储卡座"),
        Pair("主控板", "第三方架构图  /  图 01",
             Image(ARCH / "01.jpg", (286, 224, 712, 293)),
             panel("05-boards", 1524, 2518, 712, 314),
             "资料把 X5 主控和相机板放在头部", "模型将 LPDDR4 排在 X5 旁边"),
        Pair("配电板排线座", "小红书拆机  /  图 05",
             real(5, 201, 336, 684, 642), body(1, 2),
             "两条黑色软排线接在板的下沿", "对应两只排线座，补全周围的器件"),
    )
    head = (
        Pair("灯罩和主摄", "kpopRC  /  01:31",
             panel("06-head", 68, 938, 712, 404), panel("06-head", 68, 1355, 712, 404),
             "两枚圆形灯罩夹着方形主摄窗", "正面对齐灯罩间距和主摄位置"),
        Pair("侧壳与橙耳", "京东  /  Beni 侧视商品图",
             panel("06-head", 796, 938, 712, 404), panel("06-head", 796, 1355, 712, 404),
             "耳片上有一字槽，侧壳有分缝", "保留耳片倾角、紧固帽和下壳分缝"),
        Pair("背面卡盖", "实机后视  /  加装支架",
             panel("06-head", 1524, 938, 712, 404), panel("06-head", 1524, 1355, 712, 404),
             "上排四个开孔，下排中间是卡盖", "还原卡盖与两侧开孔，去掉外加支架"),
        Pair("机头底部", "kpopRC  /  09:13",
             td(68, 724, 180, 757, 430), panel("06-audio", 68, 3282, 712, 404),
             "底面露出一组蜂窝状小孔", "按外观布置出音孔，扬声器结构为推演"),
    )
    launch = ROOT / load(WORK / "running01/reference/dirt.json")["source"]
    motion = (
        Pair("起身准备", "Mondo EP4  /  00:54.24",
             panel("07-motion", 68, 1100, 712, 408), panel("07-motion", 68, 1520, 712, 408),
             "机身贴地，双轮抬到机身两侧", "轮腿先抬离地面，留出下摆空间"),
        Pair("林地越野", "Mondo 发布片  /  01:30.80",
             Image(launch, (689, 165, 834, 756), 2724), clip("07-motion", 685, 665, 60, 1101, 998),
             "实机穿过碎石和松土路面", "换上越野轮，演示轮腿随路面起伏"),
        Pair("腾空收腿", "Mondo EP4  /  01:15.91",
             panel("07-motion", 796, 1100, 712, 408), panel("07-motion", 796, 1520, 712, 408),
             "双轮离地，轮腿向机身收起", "对照机身俯仰和双轮相对高度"),
        Pair("仰倒支撑", "Mondo EP4  /  02:15.74",
             panel("07-motion", 1524, 1100, 712, 408), panel("07-motion", 1524, 1520, 712, 408),
             "机头后仰，耳片接近地面", "用后壳和橙耳支撑，准备摆腿回正"),
    )
    assembly = (
        Pair("整机正面", "Mondo EP0  /  00:02.47",
             panel("08-assembly", 68, 255, 712, 648), panel("08-assembly", 68, 915, 712, 648),
             "双轮在草地上撑起机身", "从正面对照轮距、离地间隙和头部比例"),
        Pair("打开背壳", "小红书拆机  /  图 06",
             real(6, 0, 459, 1080, 608), panel("08-assembly", 1020, 1840, 1216, 684),
             "移开电池和背盖，露出配电板", "配电板留在两侧髋座之间"),
        Pair("外壳与模组", "小红书拆机  /  图 01",
             real(1, 0, 160, 1440, 882),
             Image(WORK / "assembly02/sheet08/open100.png", (188, 44, 1950, 1196)),
             "拆下前壳、背盖、耳片和车轮", "按装配位置展开头部、机身和左右轮腿"),
        Pair("拆件平铺", "kpopRC  /  09:25", td(71, 145, 0, 1630, 1070),
             Image(WORK / "assembly02/feature/layoutAll01/F0132.png", (408, 49, 1488, 979)),
             "实拆保留头壳和部分轮腿总成", "继续分解板卡、传动与紧固件"),
    )
    overview = (
        Pair("整机外形 · 侧视", "京东  /  Beni 越野轮商品图",
             panel("08-assembly", 796, 255, 712, 648), panel("08-assembly", 796, 915, 712, 648),
             "侧面可见云台、长臂和大直径越野轮", "按轮径对照机身比例和轮腿折叠位置"),
        Pair("头部 · 主摄与灯罩", head[0].source, head[0].left, head[0].right,
             "主摄位于两枚圆形灯罩之间", "头部中央是单摄，双目感知窗在机身"),
        Pair("板卡 · 影像处理", "第三方架构图  /  图 02",
             boards[1].left, boards[1].right, boards[1].observed, "根据功能推演影像板布局和器件位置"),
        Pair("机身 · 前壳双目", torso[0].source, torso[0].left, torso[0].right,
             "两枚感知窗分布在胸标下方", "对齐前壳棱线、双目间距和下缘圆角"),
        Pair("背部 · 电池与卡扣", battery[2].source, battery[2].left, battery[2].right,
             "铭牌一侧露出插座和解锁扣", "还原插座朝向和侧扣外形，内部为推演"),
        Pair("髋部 · 同步带传动", "kpopRC  /  08:31",
             panel("01-transmission", 60, 822, 886, 498),
             panel("01-transmission", 974, 822, 886, 498),
             "小带轮与齿形带啮合", "按可见齿形重建主动轮与电机的连接"),
        Pair("膝部 · 跨轴走线", flex[2].source, flex[2].left, flex[2].right,
             "膝轴开口露出引线，内部路径不可见", "以绕轴柔板模拟屈伸时的收放"),
        Pair("轮端 · 驱动盘", leg[1].source, leg[1].left, leg[1].right,
             "红点在上，三颗螺钉围绕轴心", "轮盖按红点定位，驱动盘留在轮轴上"),
        Pair("动作 · 腾空收腿", motion[2].source, motion[2].left, motion[2].right,
             "起跳时两侧轮腿向机身收起", "按腾空姿态重建俯仰角与轮腿位置"),
        Pair("整机 · 分解与装配", assembly[2].source, assembly[2].left, assembly[2].right,
             "实拆露出机身、耳片、电池和车轮", "按原装配位置展开模组，隐藏结构为推演"),
    )
    return {
        "02-flex": Sheet("02 F", "Knee flex", "跨膝柔板", flex,
                         "YouTube   /   kpopRC 拆机", "实拍可见引线，轴内柔板及其卷绕方式为工程推演。"),
        "02-leg": Sheet("02 L", "Wheel release", "轮毂与快拆", leg,
                        "《认真的，我拆了妙动Beni》   /   Mondo EP10", "内部锁钩为推演，模型以深色轮胎区分轮盖。"),
        "03-battery": Sheet("03", "Battery pack", "电池模组", battery,
                            "Mondo EP2   /   京东 Beni 电池", "侧扣内部与触片形状为推演，铭牌已重新排版。"),
        "04-body": Sheet("04", "Body shell", "机身与机壳", torso,
                         "小红书   /   《认真的，我拆了妙动Beni》", "隐藏固定件与板内走线为工程推演。"),
        "05-boards": Sheet("05", "Circuit boards", "板卡与线束", boards,
                           "第三方资料   /   《Beni嵌入式架构分析》", "头部板形、器件和走线为推演，存储容量待核。"),
        "06-head": Sheet("06", "Camera head", "头部云台", head,
                         "kpopRC   /   京东   /   实机后视图", "实拍只确认外部特征，镜组和麦克风内部为推演。"),
        "07-motion": Sheet("07", "In motion", "整机动作", motion,
                           "Mondo Robotics   /   发布片与 EP4", "动作按实拍姿态重建，重心轨迹和越障过程为仿真。"),
        "08-assembly": Sheet("08", "Inside Beni", "整机拆解", assembly,
                             "Mondo EP0   /   小红书拆机   /   kpopRC", "实拍未拆开的内部零件由模型补全。"),
        END: Sheet("VIDEO 1", "Beni Tear Down", "整机拆解对照", overview,
                   "架构图   /   《Beni嵌入式架构分析》", "实拍   /   Mondo、kpopRC、《认真的，我拆了妙动Beni》"),
    }


CSS = """
@font-face{font-family:Cover;src:url("$roman")}
@font-face{font-family:Cover;font-style:italic;src:url("$italic")}
@font-face{font-family:Code;src:url("$mono");font-weight:100 900}
*{box-sizing:border-box}
body{margin:0;background:#11171d;color:#f6f5ef;font-family:"Microsoft YaHei",sans-serif}
main{padding:26px 32px 24px;width:960px}
header,.head,.key,.captions,footer{display:flex;align-items:center;justify-content:space-between}
header{padding:0 0 13px;border-bottom:1px solid #4a5159}
.title{font:54px/1.1 Cover;white-space:nowrap;display:flex;align-items:center;gap:21px}
.title strong{font:700 36px/1.2 "Microsoft YaHei";letter-spacing:.02em}
.serial,.src,.order,.alt{font:500 18px/1.25 Code,"Microsoft YaHei";color:#b5c2cc}
.serial{letter-spacing:.09em;font-size:20px}
.head,.captions,.photos{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.head{padding:19px 0 5px}
.head span{font-size:24px;font-weight:700;display:flex;align-items:baseline;justify-content:space-between}
.alt{letter-spacing:.11em;font-size:16px}
section{border-bottom:1px solid #364049;padding:17px 0 19px}
.key{margin-bottom:11px;height:31px}
.key div{font-size:23px;font-weight:600}
.order{font-size:20px;color:#fc9166;margin-right:12px}
.src{font-size:18px}
.crop{overflow:hidden;position:relative;background:#172029}
img{position:absolute;display:block;max-width:none;max-height:none}
.captions{margin-top:11px;color:#d8dfe4;font-size:21px;line-height:1.45}
.captions span,.key div,.src,.serial,.alt,footer span{white-space:nowrap}
footer{padding-top:16px;gap:16px;color:#aebdc9;font-size:17px}
footer span:last-child{color:#ccd4db}
.long section{padding:14px 0 17px}
.long .captions{margin-top:8px;font-size:24px}
.long .key{margin-bottom:9px}
.long .key div,.long .head span{font-size:26px}
.long .src,.long .order{font-size:20px}
"""


def style():
    files = {"roman": "instrumentserif/InstrumentSerif-Regular.ttf",
             "italic": "instrumentserif/InstrumentSerif-Italic.ttf",
             "mono": "geistmono/GeistMono[wght].ttf"}
    css = CSS
    for k, v in files.items():
        url = "data:font/ttf;base64," + base64.b64encode((FONTS / v).read_bytes()).decode()
        css = css.replace("$" + k, url)
    return css


def media(item, directory):
    if item.frame is None:
        return item.path
    dest = directory / f"{item.path.stem}-{item.frame}.png"
    if not dest.exists():
        rate = Fraction(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=r_frame_rate", "-of", "csv=p=0", str(item.path)
        ], text=True).strip())
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "3",
                        "-ss", f"{float(item.frame / rate):.9f}", "-i", str(item.path),
                        "-frames:v", "1", "-c:v", "png", "-threads", "2", str(dest)], check=True)
    return dest


def figure(item, height, directory):
    x, y, w, h = item.box
    url = escape(media(item, directory).as_uri(), quote=True)
    return (f'<div class="crop" style="height:{height}px">'
            f'<img src="{url}" data-box="{x},{y},{w},{h}"></div>')


def layout(sheet, directory, long):
    title, italics = sheet.title.rsplit(" ", 1)
    html = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>', style(),
            f'</style><main class="{"long" if long else "short"}"><header>',
            f'<div class="title"><span>{title} <i>{italics}</i></span><strong>{sheet.name}</strong></div>',
            f'<div class="serial">BENI　/　{sheet.number}</div></header>',
            '<div class="head"><span>原始依据<b class="alt">SOURCE</b></span>',
            '<span>工程重建<b class="alt">RECONSTRUCTION</b></span></div>']
    for pos, pair in enumerate(sheet.images, 1):
        height = round(440 * min(i.box[3] / i.box[2] for i in (pair.left, pair.right)))
        html.extend(['<section><div class="key"><div>',
                     f'<span class="order">{pos:02}</span>{escape(pair.focus)}</div>',
                     f'<span class="src">{escape(pair.source)}</span></div><div class="photos">',
                     figure(pair.left, height, directory), figure(pair.right, height, directory),
                     f'</div><div class="captions"><span>{escape(pair.observed)}</span>',
                     f'<span>{escape(pair.rebuilt)}</span></div></section>'])
    html.extend([f'<footer><span>{escape(sheet.credit)}</span><span>{escape(sheet.boundary)}</span>',
                 '</footer></main></html>'])
    return "".join(html)


FIT = """
async () => {
  await Promise.all([...document.images].map(async img => {
    await img.decode()
    const [x,y,w,h] = img.dataset.box.split(',').map(Number)
    const host = img.parentNode
    if (x < 0 || y < 0 || x+w > img.naturalWidth || y+h > img.naturalHeight)
      throw Error(img.src.slice(-80)+' invalid region '+img.dataset.box)
    const k = Math.max(host.clientWidth/w,host.clientHeight/h)
    img.style.width = img.naturalWidth*k+'px'
    img.style.left = (host.clientWidth-w*k)/2-x*k+'px'
    img.style.top = (host.clientHeight-h*k)/2-y*k+'px'
  }))
  await document.fonts.ready
  if ([...document.fonts].some(f=>f.status!=='loaded')) throw Error('missing typeface')
  for (const node of document.querySelectorAll('.captions span,.title,footer,.key,.head span,header')) {
    if (node.scrollWidth > node.clientWidth+1) throw Error('overflow '+node.innerText)
  }
  return document.querySelector('main').offsetHeight
}
"""


def verify_inputs():
    prog = load(CHECKS / "film_program.json")
    originals = {p.stem for p in PUB.glob("*.jpg")}
    if originals != set(prog["stills"]):
        raise ValueError(sorted(originals ^ set(prog["stills"])))
    from check_beni_release import module_stems
    if module_stems(PUB) != set(FILMS):
        raise ValueError("film inventory")
    for src in PUB.glob("*.jpg"):
        if sha(src) != prog["stills"][src.stem]["sha"]:
            raise ValueError(src)
    for name in FILMS:
        expected = prog["master"] if name == END else prog["clips"][name]["sha"]
        if sha(PUB / (name + ".mp4")) != expected:
            raise ValueError(name)


def run(keys, check=False):
    cards = sheets()
    if tuple(cards) != FILMS[1:]:
        raise ValueError("comparison order")
    verify_inputs()
    output = PUB / "comparisons"
    if not check:
        output.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="beni-pairs-") as tmp, sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 960, "height": 480}, device_scale_factor=2)
        page.goto(Path(__file__).resolve().as_uri())
        for key in keys or cards:
            if key not in cards or key not in FILMS[1:]:
                raise ValueError(key)
            sheet = cards[key]
            page.set_content(layout(sheet, Path(tmp), key == END))
            height = page.evaluate(FIT)
            if height > 5800:
                raise ValueError((key, height))
            data = page.screenshot(type="jpeg", quality=96, full_page=True, scale="device")
            name = output / (key + ".jpg")
            if name.is_symlink() or name.resolve().parent != (PUB.resolve() / "comparisons"):
                raise ValueError(name)
            if check:
                if data != name.read_bytes():
                    raise ValueError(f"render differs from {name}")
            elif not name.exists() or name.read_bytes() != data:
                temporary = name.with_suffix(".jpg.pending")
                with temporary.open("xb") as f:
                    f.write(data)
                temporary.replace(name)
            print(key, len(sheet.images), "1920 ×", 2 * height, len(data), flush=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("films", nargs="*")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    run(args.films, args.check)
