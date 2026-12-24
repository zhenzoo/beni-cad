import json
import os
import html
import sys
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_JSON = os.path.join(ROOT, "reference", "beni_spec_ssot.json")
BOM_JSON = os.path.join(ROOT, "reference", "beni_bom_ssot.json")
LINT_JSON = os.path.join(ROOT, "docs", "cad_structural_lint_report.json")
OUT_HTML = os.path.join(ROOT, "web", "index.html")
if "--review" in sys.argv:
    OUT_HTML = os.path.join(ROOT, "deliveries", "video1_frames", "engineering", "assembly02", "web_tool", "index.html")

with open(SPEC_JSON, "r", encoding="utf-8") as f:
    data = json.load(f)
with open(BOM_JSON, "r", encoding="utf-8") as f:
    bom_data = json.load(f)
if os.path.exists(LINT_JSON):
    with open(LINT_JSON, "r", encoding="utf-8") as f:
        lint_data = json.load(f)
else:
    lint_data = {}

required_assets = [
    "assets/vendor/three.min.js",
    "assets/vendor/OrbitControls.js",
    "assets/vendor/GLTFLoader.js",
    "assets/models/models_bundle.js",
    "assets/models/scenes_bundle.js",
]
for rel in required_assets:
    p = os.path.join(ROOT, "web", rel.replace("/", os.sep))
    if not os.path.exists(p):
        raise FileNotFoundError(f"Missing required asset: {p}")

EDITORIAL_ACCENTS = {
    "outer_shell":   "#B84A32",
    "inner_frame":   "#3F5E4D",
    "locomotion":    "#24473A",
    "gimbal_cam":    "#5E4A3B",
    "stereo_vision": "#2B5B6C",
    "compute_elec":  "#8F5732",
    "power_bms":     "#2F6A4A",
    "rf_uwb":        "#7A3E3E",
    "interaction":   "#3B4F54",
    "fasteners":     "#7C4A28",
}

media_count = 0
row_count = 0
for mod in data["modules"]:
    for row in mod["rows"]:
        row_count += 1
        for m in row.get("media", []):
            media_count += 1
            p = os.path.join(ROOT, "web", m["src"].replace("/", os.sep))
            if not os.path.exists(p):
                raise FileNotFoundError(f"Missing media: {p}")

mod_nav_html = []
for idx, mod in enumerate(data["modules"], 1):
    acc = EDITORIAL_ACCENTS.get(mod["id"], "#24473A")
    mod_nav_html.append(
        f'<a class="mod-nav-item" href="#mod-{mod["id"]}" data-target-mod="{mod["id"]}" onclick="scrollToMod(\'{mod["id"]}\');return false;">'
        f'<span class="mod-idx" style="color:{acc}">{idx:02d}</span>'
        f'<span class="mod-name">{html.escape(mod["name"])}</span>'
        f'<span class="mod-count">{len(mod["rows"]):02d}</span>'
        f'</a>'
    )
mod_nav_html.append(
    f'<a class="mod-nav-item" href="#mod-bom" data-target-mod="bom" onclick="scrollToMod(\'bom\');return false;">'
    f'<span class="mod-idx" style="color:#B84A32">11</span>'
    f'<span class="mod-name">完整工程零件明细表 (BOM)</span>'
    f'<span class="mod-count">{len(bom_data["items"]):02d}</span>'
    f'</a>'
)
mod_nav_html.append(
    f'<a class="mod-nav-item" href="#mod-fem" data-target-mod="fem" onclick="scrollToMod(\'fem\');return false;">'
    f'<span class="mod-idx" style="color:#24473A">12</span>'
    f'<span class="mod-name">结构体检与 CalculiX FEM</span>'
    f'<span class="mod-count">{len(lint_data.get("fem_static_analysis", {}).get("cases", [])):02d}</span>'
    f'</a>'
)

def line_items(value):
    rows=[html.escape(i.strip()) for i in re.split(r"[；;\n①②③④⑤⑥⑦⑧⑨⑩]+|\s*→\s*(?=Layer \d)",value) if i.strip()]
    return '<ul class="sd-val">'+"".join("<li>"+x+"</li>" for x in rows)+"</ul>"

table_rows_html = []
for m_idx, mod in enumerate(data["modules"], 1):
    rows = mod["rows"]
    span = len(rows)
    accent = EDITORIAL_ACCENTS.get(mod["id"], "#24473A")
    for r_idx, row in enumerate(rows):
        tr_attrs = f' id="mod-{mod["id"]}"' if r_idx == 0 else ""
        tr_cls = "mod-start-row" if r_idx == 0 else "mod-cont-row"
        search_txt = " ".join([
            mod["name"], row["item"], row.get("spec", ""),
            row.get("function", ""), row.get("metrics", ""), row.get("tech_solution", "")
        ]).lower()
        parts = [f'<tr class="{tr_cls}" data-mod="{mod["id"]}" data-search="{html.escape(search_txt)}"{tr_attrs}>']
        if r_idx == 0:
            parts.append(
                f'<td class="col-module" rowspan="{span}" style="border-left:3px solid {accent};">'
                f'<div class="mod-sticky">'
                f'<div class="mod-num" style="color:{accent}">SECTION {m_idx:02d}</div>'
                f'<div class="mod-title">{html.escape(mod["name"])}</div>'
                f'<div class="mod-sub">{html.escape(mod["subtitle"])}</div>'
                f'</div></td>'
            )
        parts.append(f'<td class="col-item">{html.escape(row["item"])}</td>')

        spec_txt = row.get("spec", "").strip()
        fn_txt = row.get("function", "").strip()
        met_txt = row.get("metrics", "").strip()
        tech_txt = row.get("tech_solution", "").strip()
        statement, note, detail = tech_txt.partition("（注：")
        if note and detail.endswith(("，留空。）","，留空不臆造。）")):
            tech_txt = statement + detail.rsplit("，",1)[0] + "。"
        spec_blocks = []
        if spec_txt:
            spec_blocks.append(f'<div class="sd-row"><span class="sd-tag">规格参数</span>{line_items(spec_txt)}</div>')
        if fn_txt:
            spec_blocks.append(f'<div class="sd-row"><span class="sd-tag fn">产品功能</span>{line_items(fn_txt)}</div>')
        if met_txt:
            spec_blocks.append(f'<div class="sd-row"><span class="sd-tag met">功能指标</span>{line_items(met_txt)}</div>')
        if tech_txt:
            spec_blocks.append(f'<div class="sd-row"><span class="sd-tag tech">技术方案</span>{line_items(tech_txt)}</div>')
        if spec_blocks:
            parts.append(f'<td class="col-spec"><div class="spec-dl">{"".join(spec_blocks)}</div></td>')
        else:
            parts.append('<td class="col-spec col-empty"></td>')

        src_links = [
            f'<a class="src-link" href="{html.escape(s["url"])}" target="_blank" rel="noopener noreferrer">'
            f'<span class="src-arrow">↗</span><span>{html.escape(s["label"])}</span></a>'
            for s in row.get("sources", [])
        ]
        media_cards = []
        for m in row.get("media", []):
            is_gif = m["type"] == "gif"
            badge = '<span class="media-tag gif">GIF</span>' if is_gif else '<span class="media-tag">FIG</span>'
            cap_esc = html.escape(m["caption"]).replace("'", "\\'")
            media_cards.append(
                f'<figure class="ev-card" onclick="openLightbox(\'{html.escape(m["src"])}\', \'{cap_esc}\')">'
                f'<div class="ev-img-wrap">{badge}<img src="{html.escape(m["src"])}" alt="{html.escape(m["caption"])}" /></div>'
                f'<figcaption>{html.escape(m["caption"])}</figcaption>'
                f'</figure>'
            )
        ev_inner = ""
        if src_links:
            ev_inner += '<div class="src-list">' + "".join(src_links) + '</div>'
        if media_cards:
            ev_inner += '<div class="ev-grid">' + "".join(media_cards) + '</div>'
        parts.append(f'<td class="col-evidence">{ev_inner}</td>')
        parts.append("</tr>")
        table_rows_html.append("\n".join(parts))

def classify_bom_proc(proc_str):
    p = proc_str.lower()
    if "cnc" in p:
        return "cnc"
    if "sla" in p or "mjf" in p or "sls" in p or "fdm" in p or "打印" in p:
        return "print3d"
    if "pcba" in p or "smt" in p or "fpc" in p:
        return "pcba"
    return "ots"

bom_rows_html = []
for b in bom_data["items"]:
    pcat = classify_bom_proc(b["process"])
    opt_tag = ' <span class="bom-opt">选配</span>' if b.get("optional") else ""
    src_chips = " ".join(
        f'<a class="bom-src" href="{html.escape(s["url"])}" target="_blank" rel="noopener noreferrer">↗{html.escape(s["label"].split(" ")[0])}</a>'
        for s in b.get("sources", [])[:2]
    )
    bom_rows_html.append(
        f'<tr data-pcat="{pcat}" data-mod="{html.escape(b["module_id"])}">'
        f'<td class="mono">{html.escape(b["part_no"])}</td>'
        f'<td><strong>{html.escape(b["name_zh"])}</strong>{opt_tag}<div class="bom-en">{html.escape(b["spec"])}</div></td>'
        f'<td class="mono num">{b["qty"]}</td>'
        f'<td>{html.escape(b["material"])}<div class="bom-en">ρ={b["density"]:.2f} g/cm³ · {html.escape(b["process"])}</div></td>'
        f'<td class="mono num">{b["total_g"]:.1f} g</td>'
        f'<td>{html.escape(b["fastening"])}<div class="bom-src-row">{src_chips}</div></td>'
        f'</tr>'
    )

brep_info = lint_data.get("brep_and_materials", {})
mfg_ss_info = lint_data.get("mfg_single_solid", {})
conn_info = lint_data.get("connectivity", {})
intf_info = lint_data.get("interferences", {})
fem_info = lint_data.get("fem_static_analysis", {})
lint_overall = bool(lint_data.get("overall_passed", False))
lint_part_cnt = brep_info.get("total_parts", 82)
lint_mfg_ok = mfg_ss_info.get("parts_checked", 12) - len(mfg_ss_info.get("failures", []))
lint_mfg_tot = mfg_ss_info.get("parts_checked", 12)
lint_float_cnt = len(conn_info.get("floating_parts", []))
lint_intf_tot = intf_info.get("pairs_checked", 22)
lint_intf_fail = len(intf_info.get("failures", []))
lint_fem_pass = fem_info.get("cases_passed", 0)
lint_fem_tot = fem_info.get("cases_total", 7)
lint_min_sf = fem_info.get("min_safety_factor_p99", 0.0)
lint_max_d1 = fem_info.get("max_displacement_1G_mm", 0.0)
lint_max_d25 = fem_info.get("max_displacement_2p5G_mm", 0.0)

fem_rows_html = []
for c in fem_info.get("cases", []):
    st_cls = "fem-pass" if c.get("passed") else "fem-fail"
    st_txt = "PASS" if c.get("passed") else "FAIL"
    loads_txt = " + ".join(f'{ld["name"]} ({ld["force_N"]} N)' for ld in c.get("applied_loads", []))
    fem_rows_html.append(
        f'<tr>'
        f'<td class="mono"><strong>{html.escape(c.get("case",""))}</strong></td>'
        f'<td>{html.escape(c.get("material",""))}<div class="bom-en">E={c.get("E_MPa",0):.0f} MPa · σy={c.get("yield_MPa",0):.0f} MPa</div></td>'
        f'<td class="mono num">{c.get("gravity_g",1.0):.1f} G</td>'
        f'<td class="mono num">{c.get("mesh_tets",0):,}</td>'
        f'<td>{html.escape(loads_txt)}</td>'
        f'<td class="mono num">{c.get("max_displacement_mm",0):.4f} mm</td>'
        f'<td class="mono num">{c.get("p99_von_mises_MPa",0):.3f} MPa</td>'
        f'<td class="mono num"><strong>{c.get("safety_factor_p99",0):.1f}×</strong></td>'
        f'<td class="mono"><span class="{st_cls}">{st_txt}</span></td>'
        f'</tr>'
    )

sys.path.insert(0, os.path.join(ROOT, "cad"))
from film_edition import MARK as FILM_MARK, LENGTH as FILM_FRAMES, RATE as FILM_RATE
FILM_DURATION = FILM_FRAMES / FILM_RATE
with open(os.path.join(ROOT,"web","assets","models","parts_manifest.json"),encoding="utf8") as f:
    installed=json.load(f)
profile=installed["power"]["profile"]
with open(os.path.join(ROOT,"web","assets","models","jump_power.json"),encoding="utf8") as f:
    jump_supply=json.load(f)
if jump_supply["cad"]!=installed["sources"]["cad"]:raise ValueError("jump assembly")
def supply_caption(key):
    item=jump_supply["profiles"][key]
    ref={p["condition"]:p for p in item["points"]}
    a,b=ref["recorded"],ref["both"]
    if abs(a["peak_A"]-profile[key]["peak_A"])>1.e-6 or b["ocv"]!=a["ocv"]:raise ValueError(key)
    return a,b
low_ref,low_stress=supply_caption("eco05_trace")
high_ref,high_stress=supply_caption("take20_trace")
rating=installed["perf"]
std_mass=installed["cad_mass_std_wheels_g"]*.001
field_mass=installed["cad_mass_offroad_wheels_g"]*.001
modes=[
    (f'标准轮 {rating["max_speed_mps"]:g} m/s',"sprint02"),
    (f'越野轮 {rating["grass_mps"]:g} m/s',"sprint51"),
    ("低跳 20 cm","eco05_trace"),
    (f'腾空 {100*rating["max_jump_m"]:g} cm',"take20_trace")]
power_rows="".join(f'<tr data-run="{key}"><th scope="row">{motion}</th><td>{profile[key]["peak_A"]:.2f} A</td><td>{profile[key]["over15_ms"]:.1f} ms</td></tr>' for motion,key in modes)

def film_time(seconds):
    mins, secs = divmod(int(seconds), 60)
    return f"{mins:02d}:{secs:02d}"
chapters = [("stand", "展开与尺度"), ("follow", "光学与感知"), ("step", "三麦收音"), ("isp", "影像与主控"),
            ("pack", "电池与配电"), ("switch", "轮腿传动"), ("dash", "冲刺"), ("flight", "腾空"),
            ("pinch", "快拆换轮"), ("trail", "越野与复位"), ("screws", "全件平铺"), ("whole", "复装")]
chapter_menu = "".join(f'<option value="{FILM_MARK[k] / FILM_RATE:.6f}">{film_time(FILM_MARK[k] / FILM_RATE)}　{name}</option>' for k, name in chapters)
film_link = '<a href="../deliveries/modules/beni_video1_teardown.mp4" target="_blank" rel="noopener" data-film="Beni · 从感知到运动" data-feature'
film_caption = f'<span aria-hidden="true">▶</span> 视频 1 · 从感知到运动<time datetime="PT{FILM_DURATION:.3f}S">{film_time(FILM_DURATION)}</time></a>'

html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Beni 4K · 从感知到运动与整机装配 | Mondo Robotics</title>
<style>
  :root {{
    --paper: #F5F1E8;
    --oat: #ECE6DA;
    --linen: #E2DACB;
    --paper-hi: #FAF7F0;
    --rule: #CBC1AE;
    --rule-soft: #DCD4C4;
    --rule-strong: #2B2823;
    --ink: #1F1D1A;
    --ink-2: #524D45;
    --ink-3: #7A7367;
    --terracotta: #B84A32;
    --forest: #24473A;
    --ochre: #8C6034;

    --font-serif: "Helvetica Neue", "Noto Sans SC", "PingFang SC", "Microsoft YaHei UI", sans-serif;
    --font-sans: "Helvetica Neue", "Noto Sans SC", "PingFang SC", "Microsoft YaHei UI", system-ui, sans-serif;
    --font-mono: "Cascadia Mono", "JetBrains Mono", "Consolas", monospace;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    height: 100%; background: var(--paper); color: var(--ink);
    font-family: var(--font-sans); overflow: hidden;
    -webkit-font-smoothing: antialiased;
  }}

  body::before {{
    content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 999; opacity: 0.025;
    background-image: radial-gradient(#1F1D1A 0.6px, transparent 0.6px);
    background-size: 6px 6px;
  }}

  .app {{ display: flex; height: 100vh; width: 100vw; }}

  /* ==================== LEFT EDITORIAL SIDEBAR ==================== */
  .sidebar {{
    width: 316px; min-width: 296px; background: var(--oat); color: var(--ink);
    display: flex; flex-direction: column; border-right: 1px solid var(--rule-strong); z-index: 30;
  }}

  .brand {{
    padding: 16px 18px 13px; border-bottom: 1px solid var(--rule-strong);
    display: grid; grid-template-columns: 1fr auto; gap: 5px 12px; align-items: end;
  }}
  .brand-kicker {{
    grid-column: 1 / -1; font-family: var(--font-mono); font-size: 10px;
    letter-spacing: .14em; text-transform: uppercase; color: var(--terracotta); font-weight: 600;
  }}
  .brand-title {{
    font-family: var(--font-serif); font-size: 22px; font-weight: 700; color: var(--ink);
    line-height: 1.08; letter-spacing: -0.02em;
  }}
  .brand-issue {{
    font-family: var(--font-mono); font-size: 10px; color: var(--ink-2);
    text-align: right; line-height: 1.38; border-left: 1px solid var(--rule); padding-left: 10px;
  }}

  .tab-bar {{
    display: grid; grid-template-columns: 1fr 1fr;
    background: var(--paper); border-bottom: 1px solid var(--rule-strong);
  }}
  .tab-btn {{
    appearance: none; border: none; border-right: 1px solid var(--rule); background: transparent;
    color: var(--ink-2); padding: 10px 8px; font-family: var(--font-mono); font-size: 11.5px;
    font-weight: 600; letter-spacing: .04em; cursor: pointer; position: relative;
    transition: background .12s, color .12s; text-align: center;
  }}
  .tab-btn:last-child {{ border-right: none; }}
  .tab-btn:hover {{ background: var(--linen); color: var(--ink); }}
  .tab-btn.active {{ background: var(--ink); color: var(--paper); }}
  .tab-btn.active::after {{
    content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: var(--terracotta);
  }}

  .sidebar-body {{
    flex: 1; overflow-y: auto; padding: 0;
    scrollbar-width: thin; scrollbar-color: var(--rule) transparent;
  }}
  .sidebar-panel {{ display: none; }}
  .sidebar-panel.active {{ display: block; }}

  .sec-block {{
    padding: 12px 16px 13px; border-bottom: 1px solid var(--rule);
  }}
  .sec-head {{
    display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 8px;
  }}
  .sec-label {{
    font-family: var(--font-mono); font-size: 10px; letter-spacing: .1em;
    text-transform: uppercase; color: var(--ink-2); font-weight: 700;
  }}
  .sec-val {{
    font-family: var(--font-mono); font-size: 11px; color: var(--terracotta);
    font-weight: 700; font-variant-numeric: tabular-nums;
  }}

  .row-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }}
  .row-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; }}
  .row-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }}
  .env-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }}

  .btn {{
    appearance: none; border: 1px solid var(--rule); background: var(--paper-hi); color: var(--ink);
    padding: 6px 7px; border-radius: 1px; font-family: var(--font-sans); font-size: 12px;
    font-weight: 600; cursor: pointer; transition: background .1s, border-color .1s, color .1s;
    text-align: center; line-height: 1.3;
  }}
  .btn:hover {{ background: var(--linen); border-color: var(--ink); }}
  .btn.active {{ background: var(--ink); border-color: var(--ink); color: var(--paper); }}
  .btn.forest.active {{ background: var(--forest); border-color: var(--forest); color: var(--paper); }}
  .btn.terra.active {{ background: var(--terracotta); border-color: var(--terracotta); color: var(--paper); }}
  .btn.reset-btn {{
    background: var(--paper); border-color: var(--ink-2); color: var(--ink);
    font-family: var(--font-mono); font-size: 11px;
  }}
  .btn.reset-btn:hover {{ background: var(--terracotta); border-color: var(--terracotta); color: var(--paper); }}

  .slider-wrap {{ margin: 4px 0 8px; }}
  input[type=range] {{
    -webkit-appearance: none; appearance: none; width: 100%; height: 2px;
    background: var(--rule-strong); outline: none; cursor: pointer;
  }}
  input[type=range]::-webkit-slider-thumb {{
    -webkit-appearance: none; appearance: none; width: 11px; height: 14px;
    background: var(--terracotta); border: 1px solid var(--ink); border-radius: 0; cursor: pointer;
  }}

  .action-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }}
  .action-btn {{
    appearance: none; border: 1px solid var(--rule); background: var(--paper-hi); color: var(--ink);
    padding: 6px 7px; border-radius: 1px; font-size: 11.5px; font-weight: 600; cursor: pointer;
    text-align: left; display: flex; align-items: baseline; gap: 5px;
    transition: background .1s, border-color .1s;
  }}
  .action-btn .idx {{
    font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-3); flex-shrink: 0;
  }}
  .action-btn:hover {{ background: var(--linen); border-color: var(--ink); }}
  .action-btn.active {{
    background: var(--forest); border-color: var(--forest); color: var(--paper);
  }}
  .action-btn.active .idx {{ color: #C6D8CF; }}

  .reset-strip {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--rule); }}

  .layer-list {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }}
  .layer-chk {{
    display: flex; align-items: center; gap: 5px; font-size: 11.5px; color: var(--ink);
    cursor: pointer; padding: 4px 6px; background: var(--paper); border: 1px solid var(--rule-soft);
  }}
  .layer-chk input {{ accent-color: var(--forest); }}

  /* ==================== MAIN VIEWPORT AREA ==================== */
  .main {{ flex: 1; height: 100vh; overflow: hidden; position: relative; display: flex; flex-direction: column; }}
  .view {{ display: none; flex: 1; height: 100%; overflow: hidden; position: relative; }}
  .view.active {{ display: flex; flex-direction: column; }}

  #viewport-3d {{ width: 100%; height: 100%; position: relative; background: #181A1E; }}
  #canvas-3d {{ width: 100%; height: 100%; display: block; outline: none; }}

  .loading-overlay {{
    position: absolute; inset: 0; background: var(--paper); z-index: 40;
    display: flex; flex-direction: column; align-items: center; justify-content: center; color: var(--ink); gap: 10px;
  }}
  .load-bar {{ width: 180px; height: 2px; background: var(--rule); position: relative; overflow: hidden; }}
  .load-bar::after {{ content: ""; position: absolute; left: -60px; width: 60px; height: 2px; background: var(--terracotta); animation: slide 1s linear infinite; }}
  @keyframes slide {{ to {{ left: 180px; }} }}

  /* Top-Left Editorial Drawing Title Block */
  .vp-badge {{
    position: absolute; top: 14px; left: 16px; z-index: 15; pointer-events: none;
    background: rgba(245, 241, 232, 0.92); border: 1px solid var(--rule-strong);
    border-left: 3px solid var(--terracotta); color: var(--ink); padding: 8px 13px;
  }}
  .vp-badge .vb-k {{ font-family: var(--font-mono); font-size: 9.5px; letter-spacing: .12em; color: var(--ink-2); text-transform: uppercase; }}
  .vp-badge .vb-t {{ font-family: var(--font-serif); font-size: 15px; font-weight: 700; margin-top: 2px; }}
  .vp-badge .vb-s {{ font-size: 11px; color: var(--ink-2); margin-top: 2px; }}

  /* Top-Right Live Main Camera Feed (~15% viewport area, 16:9; hidden in studio for pure CAD inspection!) */
  .pip-frame {{
    position: absolute; top: 14px; right: 16px;
    width: clamp(360px, 36.5vw, 576px); aspect-ratio: 16 / 9;
    z-index: 18; border: 1.5px solid var(--rule-strong);
    border-top: 3px solid var(--terracotta); pointer-events: none; display: none;
    background: transparent;
  }}
  .pip-frame.visible {{ display: block; }}
  .pip-top-bar {{
    position: absolute; top: 0; left: 0; right: 0; padding: 5px 9px;
    display: flex; justify-content: space-between; align-items: center;
    background: rgba(25, 23, 20, 0.62); color: #FAF7F0;
    font-family: var(--font-mono); font-size: 10.5px; font-weight: 700; letter-spacing: .05em;
  }}
  .pip-rec {{ color: #F5DDD4; display: inline-flex; align-items: center; gap: 6px; }}
  .pip-dot {{ width: 7px; height: 7px; border-radius: 50%; background: var(--terracotta); }}
  .pip-reticle {{
    position: absolute; inset: 22% 28%; border: 1px solid rgba(250, 247, 240, 0.22);
    pointer-events: none;
  }}
  .pip-reticle::before, .pip-reticle::after {{
    content: ""; position: absolute; left: 50%; top: 50%; background: rgba(250, 247, 240, 0.45);
    transform: translate(-50%, -50%);
  }}
  .pip-reticle::before {{ width: 12px; height: 1px; }}
  .pip-reticle::after {{ width: 1px; height: 12px; }}
  .pip-bot-bar {{
    position: absolute; bottom: 0; left: 0; right: 0; padding: 4px 9px;
    display: flex; justify-content: space-between; align-items: center;
    background: rgba(25, 23, 20, 0.62); color: #FAF7F0;
    font-family: var(--font-mono); font-size: 10px; letter-spacing: .04em;
  }}
  .pip-stab-pill {{ color: #B8DFCA; font-weight: 700; }}
  .pip-stab-pill.raw {{ color: #F5B8A8; }}

  /* Part Info Popup Card — docked cleanly at Bottom-Right so it NEVER overlaps Top-Right Main Cam */
  .part-popup {{
    position: absolute; bottom: 16px; right: 16px; width: 344px; max-width: calc(100% - 32px); z-index: 22;
    background: rgba(250, 247, 240, 0.96); border: 1px solid var(--rule-strong);
    border-top: 3px solid var(--terracotta); color: var(--ink); padding: 13px 15px; display: none;
  }}
  .part-popup.open {{ display: block; }}
  .pp-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; padding-bottom: 9px; border-bottom: 1px solid var(--rule); }}
  .pp-sub {{ font-family: var(--font-mono); font-size: 10px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--forest); }}
  .pp-title {{ font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: var(--ink); margin-top: 3px; line-height: 1.25; }}
  .pp-id {{ font-family: var(--font-mono); font-size: 10.5px; color: var(--ink-3); margin-top: 3px; }}
  .pp-close {{
    appearance: none; border: 1px solid var(--rule); background: var(--oat); color: var(--ink);
    width: 24px; height: 24px; font-family: var(--font-mono); font-size: 15px; cursor: pointer; flex-shrink: 0;
  }}
  .pp-close:hover {{ background: var(--ink); color: var(--paper); }}
  .pp-grid {{ display: grid; grid-template-columns: 1fr 1fr; border-bottom: 1px solid var(--rule); }}
  .pp-kv {{ padding: 8px 10px 8px 0; }}
  .pp-kv:nth-child(2) {{ border-left: 1px solid var(--rule); padding-left: 10px; padding-right: 0; }}
  .pp-kv .k {{ font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-3); text-transform: uppercase; }}
  .pp-kv .v {{ font-family: var(--font-mono); font-size: 12px; font-weight: 700; color: var(--ink); margin-top: 2px; font-variant-numeric: tabular-nums; }}
  .pp-cmf {{ display: flex; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--rule); font-size: 12px; color: var(--ink-2); }}
  .pp-swatch {{ width: 13px; height: 13px; border: 1px solid var(--rule-strong); flex-shrink: 0; }}
  .pp-mount {{ padding: 8px 0 10px; font-size: 12px; line-height: 1.5; color: var(--ink-2); }}
  .pp-mount strong {{ color: var(--ink); }}
  .pp-jump {{
    width: 100%; padding: 7px 10px; border: 1px solid var(--ink); background: var(--ink);
    color: var(--paper); font-family: var(--font-mono); font-size: 11px; font-weight: 600; cursor: pointer;
  }}
  .pp-jump:hover {{ background: var(--terracotta); border-color: var(--terracotta); }}

  /* Simplified Bottom-Left Editorial Telemetry Strip (ONLY Core Kinematics: Velocity, CoM Height, Joint Angles) */
  .hud-bar {{
    position: absolute; bottom: 16px; left: 16px; z-index: 15;
    display: flex; align-items: stretch;
    background: rgba(250, 247, 240, 0.94); border: 1px solid var(--rule-strong);
    border-top: 2px solid var(--ink); color: var(--ink);
  }}
  .hud-item {{ padding: 9px 15px 10px; border-right: 1px solid var(--rule); min-width: 132px; }}
  .hud-item:last-child {{ border-right: none; }}
  .hud-item .hk {{
    font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-3);
    text-transform: uppercase; letter-spacing: .09em; font-weight: 600;
  }}
  .hud-item .hv {{
    font-family: var(--font-mono); font-size: 14px; font-weight: 700; color: var(--ink);
    font-variant-numeric: tabular-nums; margin-top: 3px; letter-spacing: -0.01em;
  }}
  .hud-item.accent .hv {{ color: var(--terracotta); }}

  /* ==================== TAB 2: EDITORIAL SPEC SHEET ==================== */
  .search-wrap {{ padding: 12px 16px; border-bottom: 1px solid var(--rule); }}
  .search-box {{
    width: 100%; padding: 8px 10px; border: 1px solid var(--rule-strong); border-radius: 0;
    background: var(--paper-hi); color: var(--ink); font-family: var(--font-mono); font-size: 12px; outline: none;
  }}
  .search-box:focus {{ border-color: var(--terracotta); }}

  .mod-nav-list {{ padding: 6px 0; border-bottom: 1px solid var(--rule); }}
  .mod-nav-item {{
    display: flex; align-items: baseline; gap: 10px; padding: 9px 16px;
    color: var(--ink); text-decoration: none; font-size: 13px; font-weight: 500;
    border-left: 2px solid transparent; transition: background .08s, border-color .08s;
  }}
  .mod-nav-item:hover, .mod-nav-item.active {{
    background: var(--linen); border-left-color: var(--terracotta);
  }}
  .mod-idx {{ font-family: var(--font-mono); font-size: 11px; font-weight: 700; flex-shrink: 0; }}
  .mod-name {{ flex: 1; }}
  .mod-count {{ font-family: var(--font-mono); font-size: 11px; color: var(--ink-3); }}

  .spec-colophon {{
    padding: 14px 16px; font-family: var(--font-mono); font-size: 11.5px; line-height: 1.75; color: var(--ink-2);
  }}
  .spec-colophon strong {{ color: var(--ink); }}

  .spec-header {{
    background: var(--paper); border-bottom: 2px solid var(--rule-strong);
    padding: 22px 32px 18px; display: grid; grid-template-columns: 1.55fr 1fr; gap: 24px;
    align-items: end; flex-shrink: 0;
  }}
  .spec-kicker {{
    font-family: var(--font-mono); font-size: 10.5px; letter-spacing: .14em;
    text-transform: uppercase; color: var(--terracotta); font-weight: 700; margin-bottom: 6px;
  }}
  .spec-header h1 {{
    font-family: var(--font-serif); font-size: 28px; font-weight: 700; color: var(--ink);
    letter-spacing: -0.02em; line-height: 1.15;
  }}
  .spec-header p {{ font-size: 13.5px; color: var(--ink-2); margin-top: 6px; line-height: 1.5; }}

  .meta-grid {{
    display: grid; grid-template-columns: 1fr 1fr; border-left: 1px solid var(--rule-strong);
    padding-left: 20px; gap: 8px 16px;
  }}
  .meta-cell {{ border-top: 1px solid var(--rule); padding-top: 6px; }}
  .meta-cell .mk {{ font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-3); text-transform: uppercase; letter-spacing: .08em; }}
  .meta-cell .mv {{ font-family: var(--font-mono); font-size: 13px; font-weight: 700; color: var(--ink); margin-top: 2px; }}

  .spec-scroll {{ flex: 1; overflow-y: auto; padding: 0 32px 64px; background: var(--paper); }}

  table.spec-table {{
    width: 100%; border-collapse: collapse; background: var(--paper-hi);
    border-left: 1px solid var(--rule); border-right: 1px solid var(--rule); border-bottom: 1px solid var(--rule-strong);
    margin-top: 18px;
  }}
  .spec-table thead th {{
    position: sticky; top: 0; z-index: 10; background: var(--oat); color: var(--ink);
    font-family: var(--font-mono); font-size: 12px; font-weight: 700; letter-spacing: .06em;
    text-transform: uppercase; text-align: left; padding: 13px 16px;
    border-top: 2px solid var(--rule-strong); border-bottom: 2px solid var(--rule-strong);
    border-right: 1px solid var(--rule);
  }}
  .spec-table thead th:last-child {{ border-right: none; }}
  .spec-table th.th-mod {{ width: 15%; min-width: 170px; }}
  .spec-table th.th-item {{ width: 17%; min-width: 180px; }}
  .spec-table th.th-spec {{ width: 31%; min-width: 270px; }}
  .spec-table th.th-ev {{ width: 37%; min-width: 340px; }}

  .spec-table td {{
    padding: 16px; vertical-align: top; border-bottom: 1px solid var(--rule-soft);
    border-right: 1px solid var(--rule-soft); font-size: 14.5px; line-height: 1.65;
  }}
  .spec-table td:last-child {{ border-right: none; }}
  .spec-table tr.mod-start-row td {{ border-top: 2px solid var(--rule-strong); }}
  .spec-table tbody tr:first-child td {{ border-top: none; }}
  .spec-table tbody tr:hover td:not(.col-module) {{ background: #F1ECE0; }}
  .spec-table tr.flash-row td {{ background: #E9DFCC !important; transition: background .6s ease; }}

  .col-module {{ background: var(--paper); }}
  .mod-sticky {{ position: sticky; top: 56px; }}
  .mod-num {{ font-family: var(--font-mono); font-size: 10.5px; font-weight: 700; letter-spacing: .12em; margin-bottom: 6px; }}
  .mod-title {{ font-family: var(--font-serif); font-size: 18px; font-weight: 700; color: var(--ink); line-height: 1.3; }}
  .mod-sub {{ font-family: var(--font-mono); font-size: 11px; color: var(--ink-3); margin-top: 5px; line-height: 1.4; }}

  .col-item {{ font-weight: 700; color: var(--ink); font-size: 14.5px; }}
  .col-spec {{ color: var(--ink); font-weight: 500; font-size: 14.5px; font-variant-numeric: tabular-nums; }}
  .col-empty {{ background: var(--paper); }}

  .src-list {{ display: flex; flex-direction: column; gap: 5px; margin-bottom: 12px; }}
  .src-link {{
    display: inline-flex; align-items: baseline; gap: 6px; color: var(--forest);
    text-decoration: none; font-size: 13px; font-weight: 600; line-height: 1.4;
    border-bottom: 1px solid transparent; width: fit-content;
  }}
  .src-link:hover {{ color: var(--terracotta); border-bottom-color: var(--terracotta); }}
  .src-arrow {{ font-family: var(--font-mono); font-size: 11px; }}

  .ev-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 4px; align-items: start;
  }}
  .ev-card {{
    border: 1px solid var(--rule); background: var(--paper); cursor: zoom-in;
    transition: border-color .12s;
  }}
  .ev-card:hover {{ border-color: var(--terracotta); }}
  .ev-img-wrap {{ position: relative; background: var(--oat); }}
  .ev-card img {{
    width: 100%; height: auto; display: block; object-fit: contain;
  }}
  .ev-card figcaption {{
    background: var(--oat); color: var(--ink-2); font-family: var(--font-mono);
    font-size: 11.5px; padding: 6px 9px; line-height: 1.4; border-top: 1px solid var(--rule);
  }}
  .media-tag {{
    position: absolute; top: 6px; left: 6px; font-family: var(--font-mono); font-size: 10px;
    font-weight: 700; padding: 2px 6px; background: rgba(31,29,26,.82); color: var(--paper); letter-spacing: .08em;
  }}
  .media-tag.gif {{ background: var(--terracotta); color: var(--paper); }}

  .lightbox {{
    display: none; position: fixed; inset: 0; background: rgba(31,29,26,.92); z-index: 100;
    align-items: center; justify-content: center; flex-direction: column; padding: 28px; cursor: zoom-out;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox img {{ max-width: 92vw; max-height: 82vh; border: 1px solid var(--rule); background: var(--paper-hi); }}
  .lightbox-cap {{ color: var(--paper); font-family: var(--font-mono); font-size: 13.5px; margin-top: 14px; text-align: center; }}

  /* Tiered Spec Text-Links Rows, Complete Engineering BOM & CalculiX FEM Sections */
  .spec-dl {{ display: flex; flex-direction: column; gap: 7px; }}
  .sd-row {{ display: grid; grid-template-columns: 68px 1fr; gap: 8px; align-items: baseline; }}
  .sd-tag {{
    font-family: var(--font-mono); font-size: 10.5px; font-weight: 700; letter-spacing: .04em;
    color: var(--paper); background: var(--ink); padding: 2px 5px; text-align: center;
  }}
  .sd-tag.fn {{ background: var(--forest); }}
  .sd-tag.met {{ background: var(--terracotta); }}
  .sd-tag.tech {{ background: var(--ochre); }}
  .sd-val {{ font-size: 13.8px; line-height: 1.58; color: var(--ink); }}

  .dossier-sec {{ margin-top: 30px; border-top: 2px solid var(--rule-strong); padding-top: 18px; }}
  .dossier-head {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }}
  .dossier-head h2 {{ font-family: var(--font-serif); font-size: 22px; font-weight: 700; color: var(--ink); }}
  .dossier-sub {{ font-family: var(--font-mono); font-size: 11px; color: var(--ink-2); margin-top: 4px; }}
  .bom-filter-bar {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .bom-filter-btn {{
    appearance: none; border: 1px solid var(--rule-strong); background: var(--paper-hi); color: var(--ink);
    padding: 5px 10px; font-family: var(--font-mono); font-size: 11px; font-weight: 600; cursor: pointer;
  }}
  .bom-filter-btn.active {{ background: var(--ink); color: var(--paper); }}

  table.eng-table {{
    width: 100%; border-collapse: collapse; background: var(--paper-hi);
    border: 1px solid var(--rule); border-bottom: 2px solid var(--rule-strong); font-size: 13px;
  }}
  .eng-table th {{
    background: var(--oat); color: var(--ink); font-family: var(--font-mono); font-size: 11px;
    font-weight: 700; text-transform: uppercase; letter-spacing: .05em; text-align: left;
    padding: 10px 12px; border-bottom: 2px solid var(--rule-strong); border-right: 1px solid var(--rule);
  }}
  .eng-table th:last-child, .eng-table td:last-child {{ border-right: none; }}
  .eng-table td {{
    padding: 9px 12px; vertical-align: top; border-bottom: 1px solid var(--rule-soft);
    border-right: 1px solid var(--rule-soft); line-height: 1.5;
  }}
  .eng-table tbody tr:hover td {{ background: #F1ECE0; }}
  .eng-table .mono {{ font-family: var(--font-mono); font-size: 12px; }}
  .eng-table .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .bom-en {{ font-family: var(--font-mono); font-size: 11px; color: var(--ink-3); margin-top: 2px; }}
  .bom-opt {{ font-family: var(--font-mono); font-size: 10px; padding: 1px 5px; background: var(--linen); color: var(--terracotta); border: 1px solid var(--terracotta); margin-left: 5px; }}
  .bom-src-row {{ margin-top: 3px; display: flex; gap: 8px; flex-wrap: wrap; }}
  .bom-src {{ font-family: var(--font-mono); font-size: 11px; color: var(--forest); text-decoration: none; }}
  .bom-src:hover {{ color: var(--terracotta); text-decoration: underline; }}

  .fem-kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }}
  .fem-kpi {{ background: var(--paper-hi); border: 1px solid var(--rule-strong); border-top: 3px solid var(--forest); padding: 10px 12px; }}
  .fem-kpi .fk {{ font-family: var(--font-mono); font-size: 10px; color: var(--ink-3); text-transform: uppercase; letter-spacing: .08em; }}
  .fem-kpi .fv {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; color: var(--ink); margin-top: 3px; }}
  .fem-kpi .fs {{ font-size: 11.5px; color: var(--ink-2); margin-top: 2px; }}
  .fem-pass {{ display: inline-block; padding: 2px 7px; background: var(--forest); color: var(--paper); font-weight: 700; font-size: 10.5px; }}
  .fem-fail {{ display: inline-block; padding: 2px 7px; background: var(--terracotta); color: var(--paper); font-weight: 700; font-size: 10.5px; }}

  .lint-sidebar-box {{
    background: var(--paper-hi); border: 1px solid var(--rule-strong); border-left: 3px solid var(--forest);
    padding: 8px 10px; font-family: var(--font-mono); font-size: 10.8px; line-height: 1.6; color: var(--ink);
  }}
  .pp-eng {{ padding: 6px 0; border-bottom: 1px solid var(--rule); font-family: var(--font-mono); font-size: 11px; color: var(--ink-2); line-height: 1.45; }}
  .pp-actions {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
  .pp-iso {{
    width: 100%; padding: 7px 8px; border: 1px solid var(--forest); background: var(--forest);
    color: var(--paper); font-family: var(--font-mono); font-size: 11px; font-weight: 600; cursor: pointer;
  }}
  .pp-iso:hover {{ background: var(--terracotta); border-color: var(--terracotta); }}

  /* Isolated Cavity Inspection Top-Right Banner (zero overlap with Top-Left Title Block!) */
  .iso-banner {{
    position: absolute; top: 14px; right: 16px; z-index: 24;
    display: none; align-items: center; gap: 12px; max-width: calc(100% - 420px);
    background: rgba(250, 247, 240, 0.96); border: 1px solid var(--rule-strong);
    border-top: 3px solid var(--forest); padding: 7px 13px; color: var(--ink);
  }}
  .iso-banner.visible {{ display: flex; }}
  .iso-banner .ib-txt {{ font-family: var(--font-mono); font-size: 11.5px; font-weight: 700; letter-spacing: .03em; }}
  .iso-banner .ib-meta {{ font-family: var(--font-mono); font-size: 10.5px; color: var(--ink-2); }}
  .iso-banner .ib-exit {{
    appearance: none; border: 1px solid var(--ink); background: var(--ink); color: var(--paper);
    padding: 4px 10px; font-family: var(--font-mono); font-size: 10.5px; font-weight: 700; cursor: pointer;
  }}
  .iso-banner .ib-exit:hover {{ background: var(--terracotta); border-color: var(--terracotta); }}

  /* CalculiX 3D FEM Scientific Colorbar Legend (Top-Right in Studio, zero overlap with HUD/Popup) */
  .fem-legend {{
    position: absolute; top: 14px; right: 16px; width: 292px; z-index: 20;
    display: none; background: rgba(250, 247, 240, 0.96);
    border: 1px solid var(--rule-strong); border-top: 3px solid var(--terracotta);
    padding: 11px 13px; color: var(--ink);
  }}
  .fem-legend.visible {{ display: block; }}
  .fl-k {{ font-family: var(--font-mono); font-size: 9.5px; letter-spacing: .1em; color: var(--terracotta); font-weight: 700; text-transform: uppercase; }}
  .fl-t {{ font-family: var(--font-serif); font-size: 15px; font-weight: 700; margin-top: 2px; }}
  .fl-bar {{
    height: 11px; margin: 9px 0 4px; border: 1px solid var(--rule-strong);
    background: linear-gradient(90deg, #1E3A8A 0%, #0EA5A4 28%, #2E8B57 52%, #EAB308 76%, #DC2626 100%);
  }}
  .fl-ticks {{ display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 10px; color: var(--ink-2); font-variant-numeric: tabular-nums; }}
  .fl-list {{ margin-top: 8px; padding-top: 7px; border-top: 1px solid var(--rule); font-family: var(--font-mono); font-size: 10.5px; line-height: 1.55; color: var(--ink); }}
  .fl-row {{ display: flex; justify-content: space-between; gap: 6px; }}
  .fl-row span:last-child {{ color: var(--forest); font-weight: 700; }}
    .assembly-finder input,.assembly-finder select {{display:block;width:100%;margin:6px 0;padding:6px 7px;font:500 12px/1.5 var(--font-sans);background:var(--paper);border:1px solid var(--rule);color:var(--ink)}}
    .assembly-finder select[size] {{padding:1px 0}}
    .assembly-finder option {{padding:4px 6px}}
    .assembly-finder input:focus,.assembly-finder select:focus {{outline:1px solid var(--forest)}}
    #model-stats>div,.row-spaced {{display:flex;justify-content:space-between;gap:8px;align-items:center}}
    #model-stats>div {{padding:3px 0;border-bottom:1px solid var(--rule)}}
    #motion-meter {{margin:8px 0 4px}}
    #motion-meter .btn {{padding:4px 14px}}
    #motion-status,#part-result {{font:12px var(--font-mono);font-variant-numeric:tabular-nums}}
    .tech-note {{font:500 12px/1.65 var(--font-sans);margin:6px 0;color:var(--ink-2)}}
    .tech-note a {{color:var(--forest);font-weight:600}}
    #power-compare {{font-size:13px}}
    #power-compare summary {{cursor:pointer;font-weight:600;color:var(--ink);padding:5px 0}}
    #power-compare table {{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
    #power-compare :is(td,th) {{font-size:13px;color:var(--ink);background:transparent;text-align:right;white-space:nowrap;padding:5px 1px;border-bottom:1px solid var(--rule-soft)}}
    #power-compare th:first-child {{text-align:left;font-weight:500}}
    #power-compare p {{line-height:1.55;margin:7px 0}}
    #pp-eng-text {{white-space:pre-line}}
    .pp-eng,.pp-mount,.pp-id {{overflow-wrap:anywhere}}
    .assembly-review {{display:grid;gap:2px;margin-top:6px}}
    .assembly-review a {{font:600 12px/1.6 var(--font-sans);padding:6px 0;color:var(--ink);text-decoration:none;border-bottom:1px solid var(--rule)}}
    .assembly-review a:hover {{color:var(--terracotta)}}
    #assembly-films .media-pair {{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:stretch;gap:4px}}
    #assembly-films .media-pair a {{display:flex;align-items:center;gap:7px;min-height:38px}}
    #assembly-films .media-pair a:nth-child(2) {{color:var(--terracotta);padding-left:7px}}
    #assembly-films summary {{font:600 12px/1.6 var(--font-sans);padding:10px 0;cursor:pointer}}
    #assembly-films details a {{display:inline-block;margin:0 12px 2px 0}}
    @media (pointer:coarse) {{#assembly-films .media-pair a {{min-height:44px}}}}
    #film-viewer {{width:min(94vw, calc((100dvh - 82px) * 16 / 9), 1920px);max-width:94vw;padding:0;border:0;color:#f4f4ef;background:#10161b;margin:auto;overflow:hidden;box-shadow:0 24px 90px #0007}}
    #film-viewer::backdrop {{background:rgba(9,14,18,.78)}}
    #panel-3d a[data-feature] {{display:flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font:600 14px/1.4 var(--font-sans);min-height:44px}}
    #panel-3d a[data-feature] span {{color:var(--terracotta);font-size:12px}}
    #panel-3d a[data-feature] time {{margin-left:auto;font:600 12px/1.2 var(--font-mono);color:var(--ink-2)}}
    #open-feature {{padding:6px 16px;border-bottom:1px solid var(--rule);background:var(--paper-hi)}}
    #panel-3d a[data-feature]:hover,#panel-3d a[data-feature]:focus-visible {{color:var(--terracotta)}}
    #film-chapters {{font:13px/1.2 var(--font-sans);background:#1d262e;color:#f4f4ef;border:1px solid #ffffff29;padding:6px;cursor:pointer}}
    #film-chapters:focus-visible {{outline:2px solid #efb99c}}
    @media (max-width:600px) {{
      #film-viewer .film-top:has(#film-chapters:not([hidden])) {{gap:6px;padding:0 5px 0 9px}}
      #film-chapters {{padding:6px 2px;font-size:12px}}
      #film-viewer #film-file {{font-size:12px}}
    }}
    #film-viewer .film-top {{display:flex;gap:16px;align-items:center;padding:0 8px 0 18px;height:52px;font:14px/1.4 var(--font-sans)}}
    #film-name {{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}}
    #film-file {{font-size:13px;text-decoration:none;color:#c8d2da;white-space:nowrap}}
    #film-close {{border:none;background:transparent;color:inherit;font-size:26px;line-height:36px;width:38px;cursor:pointer}}
    #film-video {{display:block;width:100%;aspect-ratio:16/9;max-height:calc(100dvh - 82px);background:#10161b;object-fit:contain}}
    #film-error {{padding:10px 18px;font-size:14px;position:absolute;top:60px;background:#10161b;color:#f4f4ef}}
    .hud-bar .hv {{font-variant-numeric:tabular-nums}}
    ul.sd-val {{margin:0;padding-left:1.12em}}
    ul.sd-val li:only-child {{list-style:none;margin-left:-1.12em}}
    .vp-badge,.hud-bar {{pointer-events:none}}
    .iso-banner.visible ~ .hud-bar {{opacity:.4}}
    #viewport-3d:has(.iso-banner.visible) .vp-badge {{display:none}}
    #viewport-3d .iso-banner {{max-width:calc(100% - 32px)}}
    .iso-banner .ib-txt {{overflow-wrap:anywhere}}
    .iso-banner .ib-exit {{flex-shrink:0}}
    @media(max-width:760px){{
        .app {{height:100dvh;flex-direction:column-reverse}}
        .sidebar {{flex:0 0 44%;width:100%;height:44%;min-width:0;min-height:0;border:0;border-top:1px solid var(--rule-strong)}}
        .main {{height:56%;min-height:0}}
        .brand {{padding:6px 12px;gap:0 8px}}
        .brand-kicker,.brand-issue,.vp-badge .vb-k,.vp-badge .vb-s,.iso-banner .ib-meta {{display:none}}
        .brand-title {{font-size:17px}}
        .spec-header {{display:block;padding:12px 14px 10px}}
        .spec-header h1 {{font-size:19px}}
        .spec-header p {{font-size:12px}}
        .spec-header .meta-grid {{margin-top:8px;padding-left:8px;gap:4px 8px}}
        .brand-title br {{display:none}}
        .brand-title br+span {{margin-left:5px}}
        .sidebar-body {{min-height:0}}
        .vp-badge {{top:8px;left:8px;padding:3px 8px}}
        .vp-badge .vb-t {{font-size:13px}}
        .hud-bar {{bottom:6px;left:6px;right:6px;justify-content:space-between}}
        .hud-item {{min-width:0;padding:6px 4px;flex:auto}}
        .hud-item .hk {{font-size:9px;letter-spacing:0}}
        .hud-item .hv {{font-size:11px}}
        .pip-top-bar,.pip-bot-bar {{font-size:8px;padding:2px;white-space:nowrap;letter-spacing:0}}
        .iso-banner {{top:6px;padding:3px 8px;gap:4px}}
        #part-popup {{max-width:calc(100% - 24px);max-height:calc(100% - 18px);overflow:auto}}
    }}
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-kicker">MONDO ROBOTICS · SPEC NO. LZA5211</div>
      <div class="brand-title">Beni 4K<br/><span>Robot</span></div>
      <div class="brand-issue">
        FREECAD 1.1.4<br/>
        <span id="node-count">ASSEMBLY</span><br/>
        <span id="cmf-count">MATERIALS</span>
      </div>
    </div>

    <nav class="tab-bar" aria-label="主页面切换">
      <button class="tab-btn active" id="btn-tab-3d" onclick="switchTab('3d')">01 整机装配</button>
      <button class="tab-btn" id="btn-tab-spec" onclick="switchTab('spec')">02 规格书与BOM</button>
    </nav>

    <div class="sidebar-body">

      <div class="sidebar-panel active" id="panel-3d">
        {film_link} id="open-feature">{film_caption}

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">01 / 运行环境</span>
            <span class="sec-val" id="val-env">工程检视台</span>
          </div>
          <div class="env-grid">
            <button class="btn active" id="env-studio" onclick="setEnv('studio')">工程检视台</button>
            <button class="btn forest" id="env-street" onclick="setEnv('street')">街景</button>
            <button class="btn terra" id="env-coastal" onclick="setEnv('coastal')">滨海滑板</button>
            <button class="btn forest" id="env-park" onclick="setEnv('park')">草地运动</button>
            <button class="btn forest" id="env-court" onclick="setEnv('court')">球馆打球</button>
            <button class="btn terra" id="env-dance" onclick="setEnv('dance')">街舞舞台</button>
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">02 / 壳体透视与拆解</span>
            <span class="sec-val" id="val-opacity">100%</span>
          </div>
          <div class="slider-wrap">
            <input type="range" id="rng-opacity" min="0" max="100" value="100" oninput="setShellOpacity(this.value)" />
          </div>
          <div class="row-4">
            <button class="btn active" id="op-100" onclick="presetOpacity(100)">实心</button>
            <button class="btn" id="op-25" onclick="presetOpacity(25)">半透</button>
            <button class="btn" id="op-0" onclick="presetOpacity(0)">隐壳</button>
            <button class="btn" id="op-xray" onclick="toggleXray()">X-Ray</button>
          </div>

          <div class="sec-head" style="margin-top:11px;">
            <span class="sec-label">爆炸视图</span>
            <span class="sec-val" id="val-explode">0%</span>
          </div>
          <div class="slider-wrap">
            <input type="range" id="rng-explode" min="0" max="100" value="0" oninput="setExplode(this.value)" />
          </div>
          <div class="row-2">
            <button class="btn active" id="whl-std" onclick="setWheelType('std')">静音轮 Ø80mm</button>
            <button class="btn terra" id="whl-off" onclick="setWheelType('offroad')">越野轮 Ø100mm</button>
          </div>
          <div style="margin-top:6px;">
            <button class="btn forest" id="btn-cad-edges" onclick="toggleCadEdges()" style="width:100%;">CAD 工程边线</button>
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">02B / 单件内腔 · 剖切 · 3D应力</span>
            <span class="sec-val" id="val-eng-mode">整机</span>
          </div>
          <div class="row-2" style="margin-bottom:5px;">
            <button class="btn active" id="iso-all" onclick="exitIsolate()">恢复整机</button>
            <button class="btn forest" id="iso-front" onclick="isolatePreset('front')">前躯干壳内腔</button>
            <button class="btn forest" id="iso-rear" onclick="isolatePreset('rear')">底部检修盖</button>
            <button class="btn forest" id="iso-frame" onclick="isolatePreset('frame')">主骨架</button>
            <button class="btn forest" id="iso-head" onclick="isolatePreset('head')">头壳内腔</button>
            <button class="btn forest" id="iso-thigh" onclick="isolatePreset('thigh')">大腿与髋罩</button>
            <button class="btn forest" id="iso-shin" onclick="isolatePreset('shin')">小腿连杆</button>
            <button class="btn forest" id="iso-hub" onclick="isolatePreset('hub')">轮毂电机</button>
            <button class="btn forest" id="iso-cpu" onclick="isolatePreset('cpu')">X5 主板</button>
            <button class="btn forest" id="iso-isp" onclick="isolatePreset('isp')">A350 影像板</button>
            <button class="btn forest" id="iso-esc" onclick="isolatePreset('esc')">髋关节驱动板</button>
            <button class="btn forest" id="iso-lens" onclick="isolatePreset('lens')">主摄镜组</button>
            <button class="btn forest" id="iso-battery" onclick="isolatePreset('battery')">电池内构</button>
          </div>

          <div class="sec-head">
            <span class="sec-label">实时三轴剖切面</span>
            <span class="sec-val" id="val-slice">关闭</span>
          </div>
          <div class="row-4">
            <button class="btn active" id="slc-off" onclick="setSliceAxis('off')">关闭</button>
            <button class="btn terra" id="slc-x" onclick="setSliceAxis('x')">X 纵剖</button>
            <button class="btn terra" id="slc-y" onclick="setSliceAxis('y')">Y 横剖</button>
            <button class="btn terra" id="slc-z" onclick="setSliceAxis('z')">Z 水平</button>
          </div>
          <div class="slider-wrap" style="margin-top:6px;margin-bottom:9px;">
            <input type="range" id="rng-slice" min="-85" max="85" value="0" oninput="setSlicePos(this.value)" disabled />
          </div>

          <div class="sec-head">
            <span class="sec-label">旧版 CalculiX 应力云图</span>
            <span class="sec-val" id="val-fem-mode">关闭</span>
          </div>
          <div class="row-3">
            <button class="btn active" id="fem-off" onclick="setFemMode('off')">关闭</button>
            <button class="btn forest" id="fem-1g" onclick="setFemMode('1g')">1G 重力</button>
            <button class="btn terra" id="fem-25g" onclick="setFemMode('25g')">2.5G 冲击</button>
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">03 / 机械动作与物理仿真</span>
            <span class="sec-val" id="val-act">待机自平衡</span>
          </div>
          <button class="btn terra" id="act-full_demo" onclick="setAction('full_demo')" style="width:100%;margin-bottom:6px;padding:8px 10px;letter-spacing:.03em;">连续演示 · 起身、冲刺、跳跃、复原</button>
          <div class="action-grid">
            <button class="action-btn active" id="act-idle" onclick="setAction('idle')"><span class="idx">01</span><span>待机自平衡</span></button>
            <button class="action-btn" id="act-sprint" onclick="setAction('sprint')"><span class="idx">02</span><span>8 m/s 冲刺</span></button>
            <button class="action-btn" id="act-jump" onclick="setAction('jump')"><span class="idx">03</span><span>25 cm 跳跃</span></button>
            <button class="action-btn" id="act-stairs" onclick="setAction('stairs')"><span class="idx">04</span><span>翻 15cm 台阶</span></button>
            <button class="action-btn" id="act-obstacle" onclick="setAction('obstacle')"><span class="idx">05</span><span>飞跃 20cm 障</span></button>
            <button class="action-btn" id="act-bounce" onclick="setAction('bounce')"><span class="idx">06</span><span>减速带弹跳</span></button>
            <button class="action-btn" id="act-reverse" onclick="setAction('reverse')"><span class="idx">07</span><span>普通倒退</span></button>
            <button class="action-btn" id="act-reverse_head" onclick="setAction('reverse_head')"><span class="idx">08</span><span>扭头180°倒退</span></button>
            <button class="action-btn" id="act-recover" onclick="setAction('recover')"><span class="idx">09</span><span>倒地自复原</span></button>
            <button class="action-btn" id="act-tour" onclick="setAction('tour')"><span class="idx">10</span><span>街景全巡演</span></button>
            <button class="action-btn" id="act-unfold" onclick="setAction('unfold')"><span class="idx">11</span><span>起身展开</span></button>
            <button class="action-btn" id="act-fold" onclick="setAction('fold')"><span class="idx">12</span><span>折叠回放</span></button>
            <button class="action-btn" id="act-eco" onclick="setAction('eco')"><span class="idx">13</span><span>20 cm 低跳</span></button>
          </div>
          <div id="motion-meter" hidden>
            <div class="slider-wrap"><input type="range" min="0" max="10000" value="0" id="motion-range" oninput="Assembly.scrub(this.value/10000)" aria-label="演示时间" /></div>
            <div class="row-spaced"><button class="btn" id="motion-toggle" onclick="Assembly.toggleMotion()">暂停</button><span id="motion-status"></span></div>
          </div>
          <p class="tech-note">标准轮 {rating["max_speed_mps"]:g} m/s · 越野轮 {rating["grass_mps"]:g} m/s<br/>街景演示运动路径。跳跃高度从地面量至轮底。</p>
          <details class="tech-note" id="power-compare">
            <summary>四种工况的电池电流仿真</summary>
            <table aria-label="不同运动轨迹的电池电流">
              <thead><tr><th scope="col">工况</th><th scope="col">瞬时峰值</th><th scope="col">超过 15 A</th></tr></thead>
              <tbody>{power_rows}</tbody>
            </table>
            <p>模型质量为标准轮 {std_mass:.3f} kg、越野轮 {field_mass:.3f} kg。两种跳跃均使用标准轮。</p>
            <p>20 cm 起跳按 {low_ref["ocv"]:g} V、{low_ref["coil_C"]:g} °C 计算。<br/>25 cm 起跳按 {high_ref["ocv"]:g} V、{high_ref["coil_C"]:g} °C 计算。<br/>基准单芯内阻 {low_ref["cell_mohm"]:g} mΩ。</p>
            <p>绕组升至 {low_stress["coil_C"]:g} °C 且单芯内阻增至 {low_stress["cell_mohm"]:g} mΩ 时，保持各自电压和原动作，峰值分别为 {low_stress["peak_A"]:.2f} A 和 {high_stress["peak_A"]:.2f} A。</p>
            <p>15 A 为设计比较值。实机脉冲放电能力待核。</p>
          </details>
          <div class="reset-strip">
            <button class="btn reset-btn" id="btn-reset-beni" onclick="resetBeni()">复位 Beni 姿态</button>
            <button class="btn reset-btn" id="btn-reset-cam" onclick="resetCamera()">复位 Camera 视角</button>
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">04 / 实机主摄与云台防抖</span>
            <span class="sec-val" id="val-yaw">0°</span>
          </div>
          <div class="row-3">
            <button class="btn active" id="zoom-1" onclick="setCamZoom(1.0)">1.0× 广角</button>
            <button class="btn" id="zoom-15" onclick="setCamZoom(1.5)">1.5× 跟拍</button>
            <button class="btn" id="zoom-2" onclick="setCamZoom(2.0)">2.0× 特写</button>
          </div>
          <div class="row-2" style="margin-top:6px;">
            <button class="btn forest active" id="btn-stab" onclick="toggleStabilization()">模拟防抖</button>
            <button class="btn terra" id="btn-fov" onclick="toggleFovCone()">155° 视锥辅助</button>
          </div>
          <div class="row-2" style="margin-top:6px;">
            <button class="btn forest active" id="btn-track" onclick="toggleAutoYaw()">云台自动锁拍</button>
            <button class="btn" id="btn-cam-reset-yaw" onclick="setManualYaw(0)">云台回中 0°</button>
          </div>
          <div class="slider-wrap" style="margin-top:9px;margin-bottom:2px;">
            <input type="range" id="rng-yaw" min="-270" max="270" value="0" oninput="setManualYaw(this.value)" />
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">05 / 子系统显隐层</span>
          </div>
          <div class="layer-list">
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('outer_shell', this.checked)" />外覆件与护甲</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('inner_frame', this.checked)" />内壳承力骨架</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('head', this.checked)" />头部支架与云台</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('drivetrain', this.checked)" />传动与轮组</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('electronics', this.checked)" />PCB 与走线束</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('power', this.checked)" />4S 电池与BMS</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('rf', this.checked)" />无线与天线</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('vision', this.checked)" />镜头与双目</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('interaction', this.checked)" />表情眼与音频</label>
            <label class="layer-chk"><input type="checkbox" checked onchange="toggleSubsys('fasteners', this.checked)" />螺钉与铜螺母</label>
          </div>
        </div>

        <div class="sec-block">
          <div class="sec-head">
            <span class="sec-label">06 / 零件检索</span>
            <span class="sec-val" id="val-parts"></span>
          </div>
          <div class="assembly-finder">
            <select id="assembly-group" onchange="Assembly.find()" aria-label="模组"><option value="*">全部模组</option></select>
            <input type="search" id="part-lookup" placeholder="名称、料号、材质或工艺" oninput="Assembly.find()" aria-label="查找零件" />
            <select size="5" id="part-list" aria-label="零件列表"></select>
            <div class="row-spaced"><span id="part-result"></span><button class="btn" id="info-part" onclick="Assembly.readPart(false)">查看工艺</button><button class="btn" id="focus-part" onclick="Assembly.readPart(true)">单独查看</button></div>
          </div>
        </div>
        <div class="sec-block">
          <div class="sec-head"><span class="sec-label">07 / 装配清单</span><span class="sec-val">工程复原</span></div>
          <div class="lint-sidebar-box" id="model-stats"></div>
          <p class="tech-note">模型质量按选材和几何估算。内部板卡与布线包含推演设计。</p>
          <div class="assembly-review">
            <a href="../cad/beni_assembly.FCStd" download>装配源文件 · FreeCAD ↗</a>
            <a href="../blender/beni_video1_teardown.blend" download>材质与拆解 · Blender ↗</a>
            <a href="assets/models/parts_manifest.json" target="_blank">零件与工艺清单 ↗</a>
            <a href="../docs/SPEC-002-产品规格书.html" target="_blank">SPEC-002 产品规格书 ↗</a>
          </div>
          <button class="btn" style="width:100%;margin-top:8px" onclick="switchTab('spec');setTimeout(()=>scrollToMod('fem'),40)">旧版 BOM 与静力报告 ↗</button>
        </div>
        <div class="sec-block">
          <div class="sec-head"><span class="sec-label">08 / 整机与模组 · 短片和图片</span></div>
          <div class="assembly-review" id="assembly-films">
            {film_link}>{film_caption}
            <div class="media-pair"><a href="../deliveries/modules/08-assembly.mp4" target="_blank" data-film="整机拆解与剖视 · 独立短片"><span aria-hidden="true">▷</span> 整机拆解与剖视 · 独立短片</a><a href="../deliveries/modules/08-assembly.jpg" aria-label="整机拆解与剖视对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/01-transmission.mp4" target="_blank" data-film="轮腿传动"><span aria-hidden="true">▷</span> 轮腿传动</a><a href="../deliveries/modules/01-transmission.jpg" aria-label="轮腿传动对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/02-leg.mp4" target="_blank" data-film="轮毂与快拆"><span aria-hidden="true">▷</span> 轮毂与快拆</a><a href="../deliveries/modules/02-leg.jpg" aria-label="轮毂与快拆对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/02-flex.mp4" target="_blank" data-film="线束随动"><span aria-hidden="true">▷</span> 线束随动</a><a href="../deliveries/modules/02-drive-board.jpg" aria-label="线束随动驱动板图" target="_blank" rel="noopener">驱动板图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/03-battery.mp4" target="_blank" data-film="电池与卡扣"><span aria-hidden="true">▷</span> 电池与卡扣</a><a href="../deliveries/modules/03-battery.jpg" aria-label="电池与卡扣对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/04-body.mp4" target="_blank" data-film="主架与电源"><span aria-hidden="true">▷</span> 主架与电源</a><a href="../deliveries/modules/04-body.jpg" aria-label="主架与电源对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/05-boards.mp4" target="_blank" data-film="板卡与线束"><span aria-hidden="true">▷</span> 板卡与线束</a><a href="../deliveries/modules/05-boards.jpg" aria-label="板卡与线束对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/06-head.mp4" target="_blank" data-film="头部云台"><span aria-hidden="true">▷</span> 头部云台</a><a href="../deliveries/modules/06-head.jpg" aria-label="头部云台对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <div class="media-pair"><a href="../deliveries/modules/07-motion.mp4" target="_blank" data-film="整机动作"><span aria-hidden="true">▷</span> 整机动作</a><a href="../deliveries/modules/07-motion.jpg" aria-label="整机动作对照图" target="_blank" rel="noopener">对照图 ↗</a></div>
            <details><summary>局部细节与源文件画面</summary>
              <a href="../deliveries/modules/02-leg-native.jpg" target="_blank" rel="noopener">轮腿原件 ↗</a>
              <a href="../deliveries/modules/02-wheel.jpg" target="_blank" rel="noopener">轮胎快拆 ↗</a>
              <a href="../deliveries/modules/02-hub.jpg" target="_blank" rel="noopener">轮毂电机 ↗</a>
              <a href="../deliveries/modules/06-audio.jpg" target="_blank" rel="noopener">收音 ↗</a>
              <a href="../deliveries/modules/06-optics.jpg" target="_blank" rel="noopener">光学 ↗</a>
              <a href="../deliveries/modules/06-yaw.jpg" target="_blank" rel="noopener">偏航 ↗</a>
              <a href="../deliveries/modules/08-sources.jpg" target="_blank" rel="noopener">FreeCAD 与 Blender · 实机画面 ↗</a>
            </details>
          </div>
        </div>
      </div>


      <div class="sidebar-panel" id="panel-spec">
        <div class="search-wrap">
          <input class="search-box" id="spec-search" type="text" placeholder="FILTER: 芯片 / 天线 / 螺母 / 扭矩..." oninput="filterSpec(this.value)" />
        </div>
        <div class="mod-nav-list">
          {"".join(mod_nav_html)}
        </div>
        <div class="spec-colophon">
          <strong>ENGINEERING DOSSIER</strong><br/>
          MODULES ...... <strong>{len(data["modules"]):02d}</strong><br/>
          SPEC ITEMS ... <strong>{row_count:02d}</strong><br/>
          BOM LINES .... <strong>{len(bom_data["items"]):02d} ({bom_data["summary"]["std_total_pieces"]} PCS)</strong><br/>
          FEM CASES .... <strong>{lint_fem_pass}/{lint_fem_tot} PASS</strong><br/>
          EVIDENCE ..... <strong>{media_count} FIGS / GIFS</strong>
        </div>
      </div>
    </div>
  </aside>

  <main class="main">

    <section class="view active" id="view-3d">
      <div id="viewport-3d">
        <canvas id="canvas-3d"></canvas>

        <div class="loading-overlay" id="loading-overlay">
        <div style="font-family:var(--font-sans);font-size:20px;font-weight:700;">Beni 4K · FreeCAD Assembly</div>
        <div class="load-bar"></div>
        <div style="font:12px var(--font-mono);color:var(--ink-2)" id="load-status">正在载入装配与工程材质</div>
        </div>

        <div class="vp-badge">
        <div class="vb-k">FIG 01 · FREECAD ASSEMBLY</div>
        <div class="vb-t" id="vp-title">Beni · 整机装配</div>
        <div class="vb-s">左键旋转 · 滚轮缩放 · 右键平移 · 点选零件查看工艺</div>
        </div>


        <div class="iso-banner" id="iso-banner">
          <div>
            <div class="ib-txt" id="iso-banner-title">单件内腔检视</div>
            <div class="ib-meta" id="iso-banner-meta">单实体 · CAD 工程边线已开启 · 可 360° 翻转查看内筋与柱脚肋</div>
          </div>
          <button class="ib-exit" onclick="exitIsolate()">退出返回整机</button>
        </div>


        <div class="fem-legend" id="fem-legend">
          <div class="fl-k">CALCULIX CCX 3D TETRAHEDRAL FEM</div>
          <div class="fl-t" id="fl-title">2.5G 落地冲击 · von Mises 应力云图</div>
          <div class="fl-bar"></div>
          <div class="fl-ticks">
            <span>0.0 MPa</span>
            <span id="fl-mid">5.0 MPa</span>
            <span id="fl-max">10.0+ MPa</span>
          </div>
          <div class="fl-list" id="fl-list"></div>
        </div>


        <div class="pip-frame" id="pip-frame">
          <div class="pip-top-bar">
            <span class="pip-rec"><span class="pip-dot"></span>主摄取景 · 模拟</span>
            <span id="pip-zoom-lbl">1.0× · 裁切</span>
          </div>
          <div class="pip-reticle"></div>
          <div class="pip-bot-bar">
            <span id="pip-yaw">YAW 0° · H 185mm</span>
            <span class="pip-stab-pill" id="pip-stab-lbl">STABILIZED</span>
          </div>
        </div>


        <div class="part-popup" id="part-popup">
          <div class="pp-head">
            <div>
              <div class="pp-sub" id="pp-sub">SUBSYSTEM</div>
              <div class="pp-title" id="pp-title">零件名称</div>
              <div class="pp-id" id="pp-id">Part_ID</div>
            </div>
            <button class="pp-close" onclick="closePartPopup()" title="关闭">×</button>
          </div>
          <div class="pp-grid">
            <div class="pp-kv"><div class="k">ENVELOPE (MM)</div><div class="v" id="pp-dims">—</div></div>
            <div class="pp-kv"><div class="k">EST. MASS</div><div class="v" id="pp-mass">—</div></div>
          </div>
          <div class="pp-cmf">
            <span class="pp-swatch" id="pp-swatch"></span>
            <span id="pp-cmf-text">CMF 材质</span>
          </div>
          <div class="pp-eng" id="pp-eng-text">工程材料 / 工艺</div>
          <div class="pp-mount"><strong>装配固联：</strong><span id="pp-mount-text">—</span></div>
          <div class="pp-actions">
            <button class="pp-iso" onclick="isolateSelectedPart()">孤立检视内腔</button>
            <button class="pp-jump" id="pp-jump-btn" onclick="jumpToSpecFromPart()">查看规格证据 ↗</button>
          </div>
        </div>


        <div class="hud-bar" id="hud-bar">
          <div class="hud-item accent">
            <div class="hk">线速度 / VELOCITY</div>
            <div class="hv" id="hud-speed">0.0 m/s · 0.0 km/h</div>
          </div>
          <div class="hud-item">
          <div class="hk">轮胎离地 / CLEARANCE</div>
          <div class="hv" id="hud-height">0 mm</div>
          </div>
          <div class="hud-item">
            <div class="hk">关节角度 / HIP · KNEE · YAW</div>
            <div class="hv" id="hud-joints">17° / 29° / 0°</div>
          </div>
        </div>
      </div>
    </section>


    <section class="view" id="view-spec">
      <header class="spec-header">
        <div>
          <div class="spec-kicker">ENGINEERING PROTOTYPE DOSSIER · MODEL LZA5211 / PLATFORM LZ100</div>
            <h1>Beni 系统构成与历史工程资料</h1>
            <p><a href="../docs/SPEC-002-产品规格书.html">SPEC-002 产品规格书 ↗</a>　下表保留上一版 BOM 与静力算例，当前装配以三维视图内的零件清单为准。</p>
        </div>
        <div class="meta-grid">
          <div class="meta-cell"><div class="mk">DIMENSIONS</div><div class="mv">166 × 215 × 218 mm</div></div>
          <div class="meta-cell"><div class="mk">BOM MASS / PCS</div><div class="mv">{bom_data["summary"]["std_total_mass_g"]} g · {bom_data["summary"]["std_total_pieces"]} pcs</div></div>
          <div class="meta-cell"><div class="mk">FASTENER STD</div><div class="mv">M2.5 / M2 / M1.6 / M4</div></div>
          <div class="meta-cell"><div class="mk">FEM / LINT GATE</div><div class="mv">{lint_fem_pass}/{lint_fem_tot} PASS · 0 浮空 0 干涉</div></div>
        </div>
      </header>

      <div class="spec-scroll" id="spec-scroll">
        <table class="spec-table">
          <thead>
            <tr>
              <th class="th-mod">模块 / MODULE</th>
              <th class="th-item">子模块 / 部件</th>
              <th class="th-spec">规格参数 · 功能 · 量化指标 · 技术方案</th>
              <th class="th-ev">多源数据链接与原比例内嵌证据</th>
            </tr>
          </thead>
          <tbody id="spec-tbody">
            {"".join(table_rows_html)}
          </tbody>
        </table>


        <section class="dossier-sec" id="mod-bom">
          <div class="dossier-head">
            <div>
              <div class="mod-num" style="color:var(--terracotta);">SECTION 11 · COMPLETE ENGINEERING BOM</div>
              <h2>旧版工程零件明细表（{len(bom_data["items"])} 项 · 标配 {bom_data["summary"]["std_total_pieces"]} 件 · {bom_data["summary"]["std_total_mass_g"]} g）</h2>
              <div class="dossier-sub">旧版物料估算 · 相对官方 1800 g 偏差 {bom_data["summary"]["delta_pct"]:+.2f}%</div>
            </div>
            <div class="bom-filter-bar" id="bom-filter-bar">
              <button class="bom-filter-btn active" onclick="filterBom('all', this)">全部 ({len(bom_data["items"])})</button>
              <button class="bom-filter-btn" onclick="filterBom('print3d', this)">3D打印 SLA/SLS/FDM</button>
              <button class="bom-filter-btn" onclick="filterBom('cnc', this)">CNC 铝合金/机加</button>
              <button class="bom-filter-btn" onclick="filterBom('pcba', this)">SMT PCBA / FPC</button>
              <button class="bom-filter-btn" onclick="filterBom('ots', this)">标准外购 / 紧固件</button>
            </div>
          </div>
          <table class="eng-table">
            <thead>
              <tr>
                <th style="width:92px;">料号</th>
                <th style="width:26%;">零件名称与关键规格</th>
                <th style="width:52px;text-align:right;">数量</th>
                <th style="width:21%;">工程材料与工艺</th>
                <th style="width:76px;text-align:right;">合计质量</th>
                <th>装配紧固接口与实证来源</th>
              </tr>
            </thead>
            <tbody id="bom-tbody">
              {"".join(bom_rows_html)}
            </tbody>
          </table>
        </section>


        <section class="dossier-sec" id="mod-fem">
          <div class="dossier-head">
            <div>
              <div class="mod-num" style="color:var(--forest);">SECTION 12 · FREECAD LINT &amp; CALCULIX 3D FEM</div>
              <h2>旧版工程样机 · 1G / 2.5G 静力计算</h2>
              <div class="dossier-sub">旧版 {lint_part_cnt} 件装配 · Gmsh 四面体网格 · CalculiX 线性静力分析</div>
            </div>
          </div>
          <div class="fem-kpi-grid">
            <div class="fem-kpi">
              <div class="fk">B-REP &amp; 生产单实体</div>
              <div class="fv">{lint_part_cnt}/{lint_part_cnt} · {lint_mfg_ok}/{lint_mfg_tot}</div>
              <div class="fs">100% 封闭实体 · 12 件生产件全单实体</div>
            </div>
            <div class="fem-kpi">
              <div class="fk">装配连通图 (防浮空)</div>
              <div class="fv">{conn_info.get("connected_count", 78)} / {conn_info.get("std_parts_checked", 78)} 连通</div>
              <div class="fs">{lint_float_cnt} 悬空孤立件 · {conn_info.get("contact_edges", 0)} 接触边</div>
            </div>
            <div class="fem-kpi">
              <div class="fk">装配干涉布尔矩阵</div>
              <div class="fv">{lint_intf_tot - lint_intf_fail} / {lint_intf_tot} 零冲突</div>
              <div class="fs">全部 {lint_intf_tot} 组关键配合副 0.000 mm³</div>
            </div>
            <div class="fem-kpi">
              <div class="fk">CalculiX 3D 静力学</div>
              <div class="fv">最低 SF {lint_min_sf:.1f}×</div>
              <div class="fs">1G 最大位移 {lint_max_d1:.4f} mm · 2.5G {lint_max_d25:.4f} mm</div>
            </div>
          </div>
          <table class="eng-table">
            <thead>
              <tr>
                <th>算例名称</th>
                <th>工程材料 (E / σy)</th>
                <th style="text-align:right;">重力</th>
                <th style="text-align:right;">四面体单元</th>
                <th>边界载荷</th>
                <th style="text-align:right;">最大位移</th>
                <th style="text-align:right;">p99 应力</th>
                <th style="text-align:right;">安全系数</th>
                <th>判定</th>
              </tr>
            </thead>
            <tbody id="fem-tbody">
              {"".join(fem_rows_html)}
            </tbody>
          </table>
        </section>
      </div>
    </section>
  </main>
</div>

<dialog id="film-viewer" aria-labelledby="film-name">
  <div class="film-top"><strong id="film-name"></strong><select id="film-chapters" aria-label="跳转到影片章节" hidden disabled>{chapter_menu}</select><a id="film-file" target="_blank" rel="noopener">打开原片 ↗</a><button type="button" id="film-close" aria-label="关闭影片">×</button></div>
  <video id="film-video" controls playsinline preload="none"></video>
  <p id="film-error" hidden role="alert">当前浏览器无法播放，请打开原片。</p>
</dialog>

<div class="lightbox" id="lightbox" onclick="closeLightbox()">
  <img id="lb-img" src="" alt="" />
  <div class="lightbox-cap" id="lb-cap"></div>
</div>


<script src="assets/vendor/three.min.js"></script>
<script src="assets/vendor/OrbitControls.js"></script>
<script src="assets/vendor/GLTFLoader.js"></script>
<script src="assets/vendor/meshopt_decoder.js"></script>
<script src="assets/models/models_bundle.js"></script>
<script src="assets/models/scenes_bundle.js"></script>
<script src="assets/models/fem_heatmap_bundle.js"></script>
<script src="assets/assembly.js"></script>

<script>
// ===================== GLOBAL TAB & FAST SPEC NAV =====================
let activeTab = '3d';
const filmViewer=document.getElementById('film-viewer');
const film=document.getElementById('film-video');
const filmError=document.getElementById('film-error');
const filmChapters=document.getElementById('film-chapters');
const filmStarts=Array.from(filmChapters.options,option=>Number(option.value));
film.addEventListener('loadedmetadata',()=>{{
  if(!filmChapters.hidden)filmChapters.disabled=false;
}});
film.addEventListener('timeupdate',()=>{{
  if(filmChapters.hidden||film.seeking||document.activeElement===filmChapters)return;
  let i=0;
  while(i+1<filmStarts.length && filmStarts[i+1]<=film.currentTime+0.00001)i++;
  if(filmChapters.selectedIndex!==i)filmChapters.selectedIndex=i;
}});
filmChapters.addEventListener('change',()=>{{
  if(filmChapters.hidden||filmChapters.disabled)return;
  film.currentTime=Number(filmChapters.value)+.45/{FILM_RATE};
  film.focus();
}});
document.addEventListener('click',event=>{{
  const item=event.target.closest('#assembly-films a[href$=".mp4"],a[data-film]');
  if(!item||!filmViewer.showModal||event.defaultPrevented||event.button!==0||event.shiftKey||event.ctrlKey||event.metaKey||event.altKey)return;
  event.preventDefault();
  filmError.hidden=true;
  document.getElementById('film-name').textContent=item.dataset.film||item.textContent.replace('↗','').trim();
  document.getElementById('film-file').href=item.href;
  filmChapters.hidden=!item.hasAttribute('data-feature');
  filmChapters.disabled=true;
  filmChapters.selectedIndex=0;
  film.src=item.href;
  filmViewer.showModal();
  film.play().catch(err=>{{if(err.name==='NotSupportedError')filmError.hidden=false}});
}});
film.addEventListener('error',()=>{{if(filmViewer.open)filmError.hidden=false}});
document.getElementById('film-close').addEventListener('click',()=>filmViewer.close());
filmViewer.addEventListener('click',e=>{{
  if(e.target!==filmViewer)return;
  const b=filmViewer.getBoundingClientRect();
  if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)filmViewer.close();
}});
filmViewer.addEventListener('close',()=>{{
  film.pause();
  filmChapters.hidden=filmChapters.disabled=true;
  film.removeAttribute('src');
  film.load();
  if(activeTab==='3d')Assembly.touch();
}});
let selectedSpecAnchor = 'chassis';

function switchTab(tab) {{
  activeTab = tab;
  document.getElementById('btn-tab-3d').classList.toggle('active', tab === '3d');
  document.getElementById('btn-tab-spec').classList.toggle('active', tab === 'spec');
  document.getElementById('panel-3d').classList.toggle('active', tab === '3d');
  document.getElementById('panel-spec').classList.toggle('active', tab === 'spec');
  document.getElementById('view-3d').classList.toggle('active', tab === '3d');
  document.getElementById('view-spec').classList.toggle('active', tab === 'spec');
  if (tab === '3d') onResize();
}}

let scrollAnimId = null;
function scrollToMod(modId) {{
  const container = document.getElementById('spec-scroll');
  const el = document.getElementById('mod-' + modId);
  if (!container || !el) return;

  document.querySelectorAll('.mod-nav-item').forEach(a => {{
    a.classList.toggle('active', a.dataset.targetMod === modId);
  }});

  if (scrollAnimId) cancelAnimationFrame(scrollAnimId);
  const cRect = container.getBoundingClientRect();
  const eRect = el.getBoundingClientRect();
  const targetTop = Math.max(0, container.scrollTop + (eRect.top - cRect.top) - 48);
  const startTop = container.scrollTop;
  const dist = targetTop - startTop;
  const duration = 95;
  const t0 = performance.now();

  function step(now) {{
    const u = Math.min(1, (now - t0) / duration);
    const ease = 1 - Math.pow(1 - u, 3);
    container.scrollTop = startTop + dist * ease;
    if (u < 1) {{
      scrollAnimId = requestAnimationFrame(step);
    }} else {{
      container.scrollTop = targetTop;
      scrollAnimId = null;
      el.classList.add('flash-row');
      setTimeout(() => el.classList.remove('flash-row'), 700);
    }}
  }}
  scrollAnimId = requestAnimationFrame(step);
}}

function jumpToSpecFromPart() {{
  switchTab('spec');
  setTimeout(() => scrollToMod(selectedSpecAnchor || 'chassis'), 30);
}}

function openLightbox(src, cap) {{
  document.getElementById('lb-img').src = src;
  document.getElementById('lb-cap').textContent = cap || '';
  document.getElementById('lightbox').classList.add('open');
}}
function closeLightbox() {{ document.getElementById('lightbox').classList.remove('open'); }}
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') {{ closeLightbox(); closePartPopup(); }} }});

function filterSpec(q) {{
  const term = (q || '').trim().toLowerCase();
  const rows = document.querySelectorAll('#spec-tbody tr');
  if (!term) {{ rows.forEach(r => r.style.display = ''); return; }}
  const matchedMods = new Set();
  rows.forEach(r => {{ if ((r.dataset.search || '').includes(term)) matchedMods.add(r.dataset.mod); }});
  rows.forEach(r => {{ r.style.display = matchedMods.has(r.dataset.mod) ? '' : 'none'; }});
}}

function filterBom(cat, btn) {{
  document.querySelectorAll('.bom-filter-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.querySelectorAll('#bom-tbody tr').forEach(tr => {{
    tr.style.display = (cat === 'all' || tr.dataset.pcat === cat) ? '' : 'none';
  }});
}}

// ===================== 3D ENGINE, 5 OFFICIAL FREECAD SCENES & HYBRIDFLOW 3.0 =====================
const SUBSYS_LABELS = {{
  outer_shell: '外覆件与防撞护甲',
  inner_frame: 'PA6-GF30 承力骨架与压盖',
  drivetrain: '7-DOF 双轮足电机传动链',
  electronics: '主控/电调 PCB 与走线束',
  power: '4S 智能电池与 BMS 供电',
  rf: '4 路射频天线 (Wi-Fi6/BLE/UWB)',
  vision: '4K 镜头、云台与双目避障',
  interaction: 'RGBW 表情眼、音频与扩展接口',
  fasteners: '标准紧固件与滚花热熔铜螺母',
  wheel_std: '快拆标准静音轮 (Ø80mm)',
  wheel_offroad: '快拆越野钉胎轮 (Ø100mm)'
}};

const ENV_META = {{
  studio:  {{ label: '工程检视台', title: 'Mondo Robotics Beni · 工程检视台', bg: 0x0E1013, fog: [14, 46], keyCol: 0xFFFBF2, keyInt: 1.48, keyPos: [3.8, 6.8, 4.2], hemiSky: 0xDFE6EE, hemiGnd: 0x090A0C, hemiInt: 0.65 }},
  street:  {{ label: '街景',       title: 'Mondo Robotics Beni · FreeCAD 都市街景', bg: 0xD2D9DE, fog: [32, 95], keyCol: 0xFFF7E8, keyInt: 1.30, keyPos: [7.0, 11.0, 6.0], hemiSky: 0xEEF4F8, hemiGnd: 0x6B665D, hemiInt: 0.88 }},
  coastal: {{ label: '滨海滑板',   title: 'Mondo Robotics Beni · 滨海落日滑板跟拍', bg: 0xE8B98D, fog: [36, 118], keyCol: 0xFFB870, keyInt: 1.65, keyPos: [10.0, 5.2, 18.0], hemiSky: 0xFFD9AE, hemiGnd: 0x5B585C, hemiInt: 0.95 }},
  park:    {{ label: '草地运动',   title: 'Mondo Robotics Beni · 公园草地运动跟拍', bg: 0xD4E2DC, fog: [34, 105], keyCol: 0xFFFCEB, keyInt: 1.38, keyPos: [8.0, 12.0, 7.0], hemiSky: 0xEAF6F2, hemiGnd: 0x5C6E48, hemiInt: 0.94 }},
  court:   {{ label: '球馆打球',   title: 'Mondo Robotics Beni · 网球场动态锁拍',   bg: 0xCFD8DC, fog: [34, 102], keyCol: 0xFFFDF6, keyInt: 1.35, keyPos: [6.0, 13.0, 8.0], hemiSky: 0xF2F7FA, hemiGnd: 0x6A6459, hemiInt: 0.90 }},
  dance:   {{ label: '街舞舞台',   title: 'Mondo Robotics Beni · 街舞舞台 360° 环绕跟拍', bg: 0x262422, fog: [24, 72], keyCol: 0xFFE5BD, keyInt: 1.55, keyPos: [2.5, 6.5, 4.0], hemiSky: 0x9C8A76, hemiGnd: 0x3A3027, hemiInt: 0.78 }},
}};

// Architectural PBR materials for all 5 FreeCAD scenes + 4 FreeCAD articulated actors
const SCENE_MATS = {{
  // 1. Urban Street (Deep dark charcoal asphalt!)
  Street_Asphalt_Dark:      {{ color: 0x0C0D0F, roughness: 0.96, metalness: 0.02, cast: false }},
  Street_Markings:          {{ color: 0xE0DACB, roughness: 0.75, metalness: 0.01, cast: false }},
  Street_Sidewalks:         {{ color: 0x9E988B, roughness: 0.88, metalness: 0.02, cast: false }},
  Street_Drain_Grates:      {{ color: 0x2F3134, roughness: 0.45, metalness: 0.74, cast: false }},
  Street_Buildings_Warm:    {{ color: 0xC8B297, roughness: 0.86, metalness: 0.02 }},
  Street_Buildings_Cool:    {{ color: 0x9BA2A8, roughness: 0.84, metalness: 0.03 }},
  Street_Window_Glass:      {{ color: 0x293740, roughness: 0.16, metalness: 0.48 }},
  Street_Tree_Planters:     {{ color: 0x7A746C, roughness: 0.88, metalness: 0.02 }},
  Street_Tree_Trunks:       {{ color: 0x5A4333, roughness: 0.92, metalness: 0.01 }},
  Street_Tree_Canopies:     {{ color: 0x3E5A38, roughness: 0.90, metalness: 0.01 }},
  Street_Lamps_Metal:       {{ color: 0x2B2E32, roughness: 0.36, metalness: 0.76 }},
  Street_Lamps_Glow:        {{ color: 0xFFF1CC, roughness: 0.20, metalness: 0.0, emissive: 0xFFD990, emInt: 1.1 }},
  Street_Speed_Bumps:       {{ color: 0xB8872C, roughness: 0.68, metalness: 0.06 }},
  Street_Granite_Stairs:    {{ color: 0x8C867B, roughness: 0.84, metalness: 0.04 }},
  Street_Stone_Barrier_200mm:{{ color: 0xA6523B, roughness: 0.62, metalness: 0.06 }},

  // 2. Coastal Sunset Skate Highway
  Coastal_Asphalt_Dark:     {{ color: 0x101215, roughness: 0.95, metalness: 0.02, cast: false }},
  Coastal_Lane_White:       {{ color: 0xEAE2D2, roughness: 0.75, metalness: 0.01, cast: false }},
  Coastal_Lane_Amber:       {{ color: 0xDC943A, roughness: 0.72, metalness: 0.02, cast: false }},
  Coastal_Seawall:          {{ color: 0xB8AD9B, roughness: 0.86, metalness: 0.02 }},
  Coastal_Guardrail:        {{ color: 0x5D4A3D, roughness: 0.72, metalness: 0.25 }},
  Coastal_Ocean_Water:      {{ color: 0x2B6278, roughness: 0.18, metalness: 0.38, cast: false }},
  Coastal_Ocean_Foam:       {{ color: 0xF5E6D3, roughness: 0.75, metalness: 0.02, cast: false }},
  Coastal_Sunset_Orb:       {{ color: 0xFFB066, roughness: 0.10, metalness: 0.0, emissive: 0xFF7B33, emInt: 1.5, cast: false }},
  Coastal_Left_Walkway:     {{ color: 0xC4B69E, roughness: 0.86, metalness: 0.02, cast: false }},
  Coastal_Sandstone_Cliffs: {{ color: 0xA8825E, roughness: 0.92, metalness: 0.02 }},
  Coastal_Palm_Trunks:      {{ color: 0x6E533E, roughness: 0.90, metalness: 0.01 }},
  Coastal_Palm_Fronds:      {{ color: 0x3D6238, roughness: 0.86, metalness: 0.02 }},

  // 3. Grass Park Run
  Park_Grass_Field:         {{ color: 0x4F703D, roughness: 0.95, metalness: 0.01, cast: false }},
  Park_Running_Track:       {{ color: 0xA85741, roughness: 0.88, metalness: 0.02, cast: false }},
  Park_Track_Curbs:         {{ color: 0xCCC5B6, roughness: 0.84, metalness: 0.02, cast: false }},
  Park_Grass_Mounds:        {{ color: 0x476836, roughness: 0.95, metalness: 0.01 }},
  Park_Wood_Fence:          {{ color: 0x7A593E, roughness: 0.84, metalness: 0.04 }},
  Park_Bench_Wood:          {{ color: 0x8F6540, roughness: 0.80, metalness: 0.04 }},
  Park_Bench_Iron:          {{ color: 0x2D3033, roughness: 0.42, metalness: 0.72 }},
  Park_Tree_Trunks:         {{ color: 0x5C4330, roughness: 0.92, metalness: 0.01 }},
  Park_Tree_Canopies:       {{ color: 0x375C32, roughness: 0.90, metalness: 0.01 }},
  Park_Bushes:              {{ color: 0x3E6437, roughness: 0.92, metalness: 0.01 }},
  Park_Bollard_Metal:       {{ color: 0x35383B, roughness: 0.40, metalness: 0.68 }},
  Park_Bollard_Glow:        {{ color: 0xFFEBC2, roughness: 0.20, metalness: 0.0, emissive: 0xFFD280, emInt: 0.9 }},

  // 4. Sports Tennis Court
  Court_Outer_Apron:        {{ color: 0xB25A42, roughness: 0.88, metalness: 0.02, cast: false }},
  Court_Inner_Green:        {{ color: 0x2B5744, roughness: 0.86, metalness: 0.02, cast: false }},
  Court_White_Lines:        {{ color: 0xF5F2EB, roughness: 0.72, metalness: 0.01, cast: false }},
  Court_Net_Posts:          {{ color: 0x282B2E, roughness: 0.35, metalness: 0.78 }},
  Court_Net_Headband:       {{ color: 0xF5F2EB, roughness: 0.78, metalness: 0.02 }},
  Court_Net_Mesh:           {{ color: 0x303338, roughness: 0.82, metalness: 0.15 }},
  Court_Fence_Steel:        {{ color: 0x3C4145, roughness: 0.42, metalness: 0.72 }},
  Court_Windscreen:         {{ color: 0x1E382C, roughness: 0.90, metalness: 0.02 }},
  Court_Bleachers_Wood:     {{ color: 0x9C754D, roughness: 0.80, metalness: 0.04 }},
  Court_Light_Masts:        {{ color: 0x474B4F, roughness: 0.38, metalness: 0.74 }},
  Court_Light_Panels:       {{ color: 0xFFF9E8, roughness: 0.20, metalness: 0.0, emissive: 0xFFF3D4, emInt: 1.0 }},

  // 5. Dance Stage Studio
  Dance_Wood_Floor:         {{ color: 0x9E7449, roughness: 0.56, metalness: 0.06, cast: false }},
  Dance_Stage_Ring:         {{ color: 0xB84A32, roughness: 0.48, metalness: 0.12, cast: false }},
  Dance_Back_Wall:          {{ color: 0x3B3834, roughness: 0.88, metalness: 0.04 }},
  Dance_Mirror_Glass:       {{ color: 0x6E7E87, roughness: 0.08, metalness: 0.88 }},
  Dance_Mirror_Frame:       {{ color: 0x22211F, roughness: 0.36, metalness: 0.74 }},
  Dance_Practice_Barre:     {{ color: 0xB88F61, roughness: 0.62, metalness: 0.08 }},
  Dance_Acoustic_Slats:     {{ color: 0x7D5836, roughness: 0.76, metalness: 0.04 }},
  Dance_Speakers_Cabinet:   {{ color: 0x232528, roughness: 0.70, metalness: 0.18 }},
  Dance_Speakers_Cones:     {{ color: 0x45484E, roughness: 0.55, metalness: 0.35 }},
  Dance_Truss_Aluminum:     {{ color: 0xB6BCC2, roughness: 0.32, metalness: 0.84 }},
  Dance_Spotlight_Cans:     {{ color: 0x222428, roughness: 0.38, metalness: 0.72 }},
  Dance_Spotlight_Glow:     {{ color: 0xFFE8BE, roughness: 0.15, metalness: 0.0, emissive: 0xFFD998, emInt: 1.4 }},

  // Actors (Skater, Runner, Player, Dancer)
  Skater_Board_Deck:        {{ color: 0xC78D52, roughness: 0.65, metalness: 0.05 }},
  Skater_Board_Trucks:      {{ color: 0xC2C6CA, roughness: 0.28, metalness: 0.86 }},
  Skater_Board_Wheels:      {{ color: 0xC95134, roughness: 0.55, metalness: 0.04 }},
  Skater_Hoodie_Torso:      {{ color: 0x24473A, roughness: 0.82, metalness: 0.02 }},
  Skater_Head:              {{ color: 0xD9B396, roughness: 0.75, metalness: 0.01 }},
  Skater_Cap:               {{ color: 0xB84A32, roughness: 0.78, metalness: 0.02 }},
  Skater_Front_Leg_Mesh:    {{ color: 0x2F3640, roughness: 0.84, metalness: 0.02 }},
  Skater_Push_Leg_Mesh:     {{ color: 0x2F3640, roughness: 0.84, metalness: 0.02 }},
  Skater_Front_Shoe:        {{ color: 0xEAE4D7, roughness: 0.74, metalness: 0.02 }},
  Skater_Push_Shoe:         {{ color: 0xEAE4D7, roughness: 0.74, metalness: 0.02 }},
  Skater_Arm_Front_Mesh:    {{ color: 0x24473A, roughness: 0.82, metalness: 0.02 }},
  Skater_Arm_Rear_Mesh:     {{ color: 0x24473A, roughness: 0.82, metalness: 0.02 }},

  Runner_Jersey_Torso:      {{ color: 0xC25236, roughness: 0.80, metalness: 0.02 }},
  Runner_Shorts_Pelvis:     {{ color: 0x262B30, roughness: 0.84, metalness: 0.02 }},
  Runner_Head:              {{ color: 0xDBB597, roughness: 0.74, metalness: 0.01 }},
  Runner_Headband:          {{ color: 0xF2EDE1, roughness: 0.78, metalness: 0.01 }},
  Runner_Leg_L_Skin:        {{ color: 0xDBB597, roughness: 0.76, metalness: 0.01 }},
  Runner_Leg_R_Skin:        {{ color: 0xDBB597, roughness: 0.76, metalness: 0.01 }},
  Runner_Shoe_L:            {{ color: 0xF0EAD9, roughness: 0.72, metalness: 0.02 }},
  Runner_Shoe_R:            {{ color: 0xF0EAD9, roughness: 0.72, metalness: 0.02 }},
  Runner_Arm_L_Mesh:        {{ color: 0xDBB597, roughness: 0.76, metalness: 0.01 }},
  Runner_Arm_R_Mesh:        {{ color: 0xDBB597, roughness: 0.76, metalness: 0.01 }},

  Player_Polo_Torso:        {{ color: 0xF0ECE1, roughness: 0.80, metalness: 0.02 }},
  Player_Shorts:            {{ color: 0x26384A, roughness: 0.84, metalness: 0.02 }},
  Player_Head:              {{ color: 0xD9B396, roughness: 0.75, metalness: 0.01 }},
  Player_Visor:             {{ color: 0xB84A32, roughness: 0.72, metalness: 0.02 }},
  Player_Leg_L_Mesh:        {{ color: 0xD9B396, roughness: 0.76, metalness: 0.01 }},
  Player_Leg_R_Mesh:        {{ color: 0xD9B396, roughness: 0.76, metalness: 0.01 }},
  Player_Shoe_L:            {{ color: 0xF2EDE1, roughness: 0.72, metalness: 0.02 }},
  Player_Shoe_R:            {{ color: 0xF2EDE1, roughness: 0.72, metalness: 0.02 }},
  Player_Arm_L_Mesh:        {{ color: 0xD9B396, roughness: 0.76, metalness: 0.01 }},
  Player_Arm_R_Mesh:        {{ color: 0xD9B396, roughness: 0.76, metalness: 0.01 }},
  Player_Racket_Frame:      {{ color: 0x282B30, roughness: 0.36, metalness: 0.65 }},
  Court_Tennis_Ball:        {{ color: 0xD8E838, roughness: 0.60, metalness: 0.0, emissive: 0xB8CC1E, emInt: 0.35 }},

  Dancer_Street_Jacket:     {{ color: 0xC45637, roughness: 0.78, metalness: 0.02 }},
  Dancer_Cargo_Pelvis:      {{ color: 0x30343A, roughness: 0.85, metalness: 0.02 }},
  Dancer_Head:              {{ color: 0xD9B396, roughness: 0.75, metalness: 0.01 }},
  Dancer_Beanie:            {{ color: 0x24473A, roughness: 0.86, metalness: 0.02 }},
  Dancer_Pants_L:           {{ color: 0x30343A, roughness: 0.85, metalness: 0.02 }},
  Dancer_Pants_R:           {{ color: 0x30343A, roughness: 0.85, metalness: 0.02 }},
  Dancer_Sneaker_L:         {{ color: 0xF2ECE0, roughness: 0.72, metalness: 0.02 }},
  Dancer_Sneaker_R:         {{ color: 0xF2ECE0, roughness: 0.72, metalness: 0.02 }},
  Dancer_Arm_L_Mesh:        {{ color: 0xC45637, roughness: 0.78, metalness: 0.02 }},
  Dancer_Arm_R_Mesh:        {{ color: 0xC45637, roughness: 0.78, metalness: 0.02 }},
}};

let scene, camera, pipCamera, renderer, controls, hemiLight, keyLight, fillLight;
let gltfLoader;
let studioGroup, beniContainer, beniRoot, lensAnchor;
const envGroups = {{}};
const envLoaded = {{ studio: true }};
const actorState = {{
  skater: {{ root: null, parts: {{}}, x: 0.0, z: 0.25, vx: 4.6, t: 0 }},
  runner: {{ root: null, parts: {{}}, x: 0.0, z: 0.0, vx: 3.4, t: 0 }},
  player: {{ root: null, parts: {{}}, x: -3.4, z: 0.0, t: 0 }},
  dancer: {{ root: null, parts: {{}}, x: 0.0, z: 0.0, t: 0 }},
}};

let joints = {{ head: null, l1: null, l2: null, lw: null, r1: null, r2: null, rw: null }};
let fovCone = null;
let fovConeVisible = false;
let camZoom = 1.0;
let stabOn = true;
let autoYaw = true;
let manualYawDeg = 0;

let partMap = new Map();
let partNodes = new Map();
let pickables = [];
let selectedPartId = null;
let xrayMode = false;
let shellOpacity = 1.0;
let explodeFactor = 0.0;
let wheelType = 'std';
let envMode = 'studio';
let eyeMats = [];

// Engineering CAD Inspection Modes: Technical Edges, Single-Part Cavity Isolation, Real-Time 3-Axis Slicer, CalculiX 3D FEM Heatmap
let cadEdgesOn = false;
let cadEdgesBuilt = false;
let cadEdgeMat = null;
let isolateMode = 'all';
let isolatePartIds = null;
let sliceAxis = 'off';
let sliceMm = 0;
let activeClipPlanes = [];
let sliceGuideMesh = null;
let femMode = 'off';
const femOverlays = {{ '1g': [], '25g': [] }};
const femPartSets = {{ '1g': new Set(), '25g': new Set() }};

// HybridFlow 3.0 Camera Stabilization State
const CAM_STAB = {{
  initialized: false,
  pos: new THREE.Vector3(0.05, 0.19, 0),
  quat: new THREE.Quaternion(),
  rawPitchDeg: 0,
  stabPitchDeg: 0,
  landingShock: 0,
  wasGrounded: true,
}};

const PHYS = {{
  action: 'idle',
  t: 0,
  sceneT: 0,
  demoPhase: 0,
  phaseT: 0,
  x: 0, y: 0.113, z: 0,
  prevX: 0, prevY: 0.113, prevZ: 0,
  vx: 0, vy: 0, vz: 0,
  pitch: 0, roll: 0, yaw: 0,
  l1: BENI_RIG.drive.hip, l2: BENI_RIG.drive.knee, clearance: 0,
  wheelAngle: 0,
  headYaw: 0,
  grounded: true,
  jumpCooldown: 0,
}};

function b64ToArrayBuffer(b64) {{
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(b64).buffer;
  const size = 524288;
  const bytes = new Uint8Array(3*b64.length/4-(b64.endsWith('==')?2:b64.endsWith('=')?1:0));
  let at = 0;
  for (let i = 0; i < b64.length; i += size) {{
    const segment=atob(b64.slice(i,i+size));
    for (let j=0;j<segment.length;j++) bytes[at++]=segment.charCodeAt(j);
  }}
  if (at!==bytes.length) throw Error('Incomplete data');
  return bytes.buffer;
}}

function applySceneMaterials(rootObj) {{
  rootObj.traverse((obj) => {{
    const cfg = SCENE_MATS[obj.name];
    if (cfg) {{
      const m = new THREE.MeshStandardMaterial({{
        color: cfg.color,
        roughness: cfg.roughness,
        metalness: cfg.metalness,
      }});
      if (cfg.emissive) {{
        m.emissive = new THREE.Color(cfg.emissive);
        m.emissiveIntensity = cfg.emInt || 1.0;
      }}
      obj.traverse((ch) => {{
        if (ch.isMesh) {{
          ch.material = m;
          ch.receiveShadow = true;
          ch.castShadow = cfg.cast !== false;
        }}
      }});
    }}
  }});
}}

function ensureSceneLoaded(key) {{
  if (envLoaded[key]) return Promise.resolve();
  envLoaded[key] = 'loading';
  return new Promise((resolve) => {{
    const grp = envGroups[key];
    const b64 = window.SCENES_GLB_B64 && window.SCENES_GLB_B64[key];
    if (!b64 || !grp) {{ envLoaded[key] = true; resolve(); return; }}
    const buf = b64ToArrayBuffer(b64);
    gltfLoader.parse(buf, '', (gltf) => {{
      applySceneMaterials(gltf.scene);
      grp.add(gltf.scene);

      // Load paired articulated FreeCAD actor if applicable
      const actorMap = {{ coastal: 'skater', park: 'runner', court: 'player', dance: 'dancer' }};
      const aKey = actorMap[key];
      if (aKey && window.ACTORS_GLB_B64 && window.ACTORS_GLB_B64[aKey]) {{
        const aBuf = b64ToArrayBuffer(window.ACTORS_GLB_B64[aKey]);
        gltfLoader.parse(aBuf, '', (aGltf) => {{
          applySceneMaterials(aGltf.scene);
          const st = actorState[aKey];
          st.root = aGltf.scene;
          aGltf.scene.traverse((o) => {{
            if (o.name) st.parts[o.name] = o;
          }});
          grp.add(aGltf.scene);
          envLoaded[key] = true;
          resolve();
        }}, () => {{ envLoaded[key] = true; resolve(); }});
      }} else {{
        envLoaded[key] = true;
        resolve();
      }}
    }}, (err) => {{ console.error('Scene load err', key, err); envLoaded[key] = true; resolve(); }});
  }});
}}

function terrainHeightAt(x, z) {{
  if (envMode !== 'street') return 0.0;
  const cols = window.SCENE_STREET_COLLIDERS || window.STREET_COLLIDERS;
  if (!cols || !cols.features) return 0.0;
  let h = 0.0;
  for (const f of cols.features) {{
    if (x >= f.x0 && x <= f.x1 && z >= f.y0 && z <= f.y1) {{
      if (f.type === 'bump') {{
        const mid = (f.x0 + f.x1) * 0.5;
        const half = (f.x1 - f.x0) * 0.5;
        const u = Math.max(0, 1 - Math.abs(x - mid) / half);
        h = Math.max(h, f.h * Math.min(1, u * 1.8));
      }} else if (f.type === 'step' || f.type === 'obstacle') {{
        h = Math.max(h, f.h);
      }} else if (f.type === 'ramp') {{
        const u = (x - f.x0) / Math.max(1e-4, f.x1 - f.x0);
        h = Math.max(h, f.h0 + (f.h1 - f.h0) * u);
      }}
    }}
  }}
  return h;
}}

function wheelRadiusM() {{ return wheelType === 'offroad' ? 0.050 : 0.040; }}

function legVerticalDrop(l1, l2) {{
  const y_knee = -0.070 * Math.sin(l1);
  const y_wheel = y_knee - 0.075 * Math.cos(l1 + l2);
  return -y_wheel + wheelRadiusM() + (wheelType==='std'?.000002337:.000002974);
}}

function enforceCameraBounds() {{
  if (!camera || !controls) return;
  if (envMode !== 'studio') {{
    const minCamY = terrainHeightAt(camera.position.x, camera.position.z) + 0.09;
    if (camera.position.y < minCamY) camera.position.y = minCamY;
  }}
  if (!Number.isFinite(camera.position.x) || !Number.isFinite(camera.position.y)) {{
    resetCamera();
  }}
}}

function frameCameraOnBeni() {{
  if (!camera || !controls) return;
  const gh = terrainHeightAt(PHYS.x, PHYS.z);
  Assembly.projection();
  if (envMode === 'street') {{
    camera.position.set(PHYS.x - 1.15, gh + 0.72, PHYS.z + 1.48);
    controls.target.set(PHYS.x + 0.20, gh + 0.16, PHYS.z);
  }} else if (envMode === 'coastal') {{
    // Inside palm line (z=-3.35) framing Skater + Beni + Ocean + Sunset together!
    camera.position.set(PHYS.x - 2.95, 1.48, -1.72);
    controls.target.set(PHYS.x - 0.55, 0.65, 0.35);
  }} else if (envMode === 'park') {{
    // Inside bench line (z=+2.4) framing Runner + Beni (off-road wheels) + Track cleanly!
    camera.position.set(PHYS.x - 2.45, 1.46, 1.95);
    controls.target.set(PHYS.x - 0.45, 0.62, 0.38);
  }} else if (envMode === 'court') {{
    // Wide stadium angle framing Player + Net + Bouncing Ball + Sideline Beni in frustum!
    camera.position.set(0.85, 2.85, 6.45);
    controls.target.set(-1.35, 0.55, 0.85);
  }} else if (envMode === 'dance') {{
    camera.position.set(0.0, 1.95, 4.45);
    controls.target.set(0.0, 0.75, 0.0);
  }}
  controls.update();
  enforceCameraBounds();
}}

function init3D() {{
  const container = document.getElementById('viewport-3d');
  const canvas = document.getElementById('canvas-3d');

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0E1013);
  scene.fog = new THREE.Fog(0x0E1013, 14, 46);

  camera = new THREE.PerspectiveCamera(23.5, container.clientWidth / container.clientHeight, .0012, 180);
  camera.position.set(.63, .248, .384);

  // Real OV50H Main Camera (16:9, default 1.0x = 78° vertical / ~155° ultra-wide feel)
  pipCamera = new THREE.PerspectiveCamera(78, 16 / 9, 0.02, 160);

  renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, powerPreference: 'high-performance' }});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.localClippingEnabled = true;

  // Translucent cutting-plane frame indicator for Real-Time X/Y/Z Cross-Section Slicer
  const sgGeo = new THREE.PlaneGeometry(0.26, 0.26);
  const sgMat = new THREE.MeshBasicMaterial({{ color: 0xB84A32, transparent: true, opacity: 0.08, side: THREE.DoubleSide, depthWrite: false }});
  sliceGuideMesh = new THREE.Mesh(sgGeo, sgMat);
  sliceGuideMesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(sgGeo), new THREE.LineBasicMaterial({{ color: 0xB84A32, transparent: true, opacity: 0.65 }})));
  sliceGuideMesh.visible = false;
  scene.add(sliceGuideMesh);

  controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.maxPolarAngle = Math.PI * 0.48;
  controls.minDistance = 0.14;
  controls.maxDistance = 24.0;
  controls.target.set(0, 0.12, 0);

  hemiLight = new THREE.HemisphereLight(0xFFFDF7, 0xA89F8D, 0.92);
  scene.add(hemiLight);

  keyLight = new THREE.DirectionalLight(0xFFF9EE, 1.25);
  keyLight.position.set(4.0, 7.5, 4.5);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 0.2;
  keyLight.shadow.camera.far = 45;
  const d = 14.0;
  keyLight.shadow.camera.left = -d; keyLight.shadow.camera.right = d;
  keyLight.shadow.camera.top = d; keyLight.shadow.camera.bottom = -d;
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  fillLight = new THREE.DirectionalLight(0xDDE5EC, 0.45);
  fillLight.position.set(-5.0, 3.5, -4.5);
  scene.add(fillLight);

  Assembly.setup();

  // Create groups for all 5 FreeCAD official scenes (loaded lazily & cached)
  for (const k of ['street', 'coastal', 'park', 'court', 'dance']) {{
    const g = new THREE.Group();
    g.visible = false;
    scene.add(g);
    envGroups[k] = g;
  }}

  beniContainer = new THREE.Group();
  scene.add(beniContainer);

  for (const p of window.BENI_MANIFEST.parts) partMap.set(p.id, p);

  gltfLoader = new THREE.GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const beniBuf = b64ToArrayBuffer(window.BENI_GLB_B64);

  gltfLoader.parse(beniBuf, '', (gltf) => {{
    beniRoot = gltf.scene;
    beniContainer.add(beniRoot);

    beniRoot.traverse((obj) => {{
      if (obj.name === 'Head_Yaw_Group' || (!joints.head && obj.name === 'Mod_05_Head_Gimbal_Module')) joints.head = obj;
      if (obj.name === 'Left_Thigh_L1') joints.l1 = obj;
      if (obj.name === 'Left_Shin_L2') joints.l2 = obj;
      if (obj.name === 'Left_Wheel_LW') joints.lw = obj;
      if (obj.name === 'Right_Thigh_R1') joints.r1 = obj;
      if (obj.name === 'Right_Shin_R2') joints.r2 = obj;
      if (obj.name === 'Right_Wheel_RW') joints.rw = obj;

      Assembly.register(obj);
    }});

    buildFemOverlays();

    if (joints.head) {{
      // Exact OV50H 4K lens optical anchor bound directly to FreeCAD Head_Yaw_Group!
      lensAnchor = new THREE.Object3D();
      lensAnchor.position.set(0.0561, 0.06875, 0);
      // Orient +Z backward so Three.js camera (-Z) looks strictly along +X (head forward!)
      lensAnchor.rotation.y = -Math.PI / 2;
      joints.head.add(lensAnchor);

      const coneLen = .082;
      const coneRad = Math.tan(THREE.MathUtils.degToRad(77.5)) * coneLen;
      const coneGeo = new THREE.ConeGeometry(coneRad, coneLen, 4, 1, true);
      coneGeo.rotateZ(Math.PI / 2);
      coneGeo.translate(coneLen / 2, 0, 0);
      const coneMat = new THREE.MeshBasicMaterial({{
        color: 0xB84A32, transparent: true, opacity: 0.12, side: THREE.DoubleSide, depthWrite: false
      }});
      fovCone = new THREE.Mesh(coneGeo, coneMat);
      fovCone.position.copy(lensAnchor.position);
      fovCone.visible = false;
      const wire = new THREE.LineSegments(new THREE.EdgesGeometry(coneGeo), new THREE.LineBasicMaterial({{ color: 0xB84A32, transparent: true, opacity: 0.65 }}));
      fovCone.add(wire);
      joints.head.add(fovCone);
    }}

    PHYS.y = legVerticalDrop(PHYS.l1, PHYS.l2);
    beniContainer.position.set(0, PHYS.y, 0);
    setWheelType('std');
    Assembly.configure();
    document.getElementById('loading-overlay').style.display = 'none';
    animate();
  }}, (err) => {{
    document.getElementById('load-status').textContent = '装配载入失败 · ' + err.message;
    console.error(err);
  }});

  let downPos = {{ x: 0, y: 0 }};
  canvas.addEventListener('pointerdown', (e) => {{ downPos = {{ x: e.clientX, y: e.clientY }}; }});
  canvas.addEventListener('pointerup', (e) => {{
    if (Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) > 5) return;
    pickPart(e);
  }});
  window.addEventListener('resize', onResize);
}}

function pickPart(e) {{
  const rect = renderer.domElement.getBoundingClientRect();
  const mouse = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  const raycaster = new THREE.Raycaster();
  raycaster.setFromCamera(mouse, camera);
  const visiblePickables = pickables.filter(m => {{
    let p = m;
    while (p) {{ if (!p.visible) return false; p = p.parent; }}
    const rec = partNodes.get(m.userData.partId);
    if (rec && rec.meta.is_outer_shell && shellOpacity < 0.08) return false;
    return true;
  }});
  const hits = raycaster.intersectObjects(visiblePickables, false).filter(h=>activeClipPlanes.every(p=>p.distanceToPoint(h.point)>=0));
  if (hits.length > 0) selectPart(hits[0].object.userData.partId);
  else closePartPopup();
}}

function selectPart(partId) {{
  Assembly.refresh();
  if (selectedPartId && partNodes.has(selectedPartId)) {{
    const prev=partNodes.get(selectedPartId);
    prev.mat.emissive.copy(prev.initialColor);
    prev.mat.emissiveIntensity=prev.emission;
  }}
  selectedPartId = partId;
  const rec = partNodes.get(partId);
  if (!rec) return;
  if (!rec.meta.cmf.emissive && isolateMode==='all') {{
    rec.mat.emissive.setHex(0xB84A32);
    rec.mat.emissiveIntensity = 0.45;
  }}

  const m = rec.meta;
  selectedSpecAnchor = m.spec_anchor;
  document.getElementById('pp-sub').textContent = SUBSYS_LABELS[m.subsystem] || m.subsystem;
  document.getElementById('pp-title').textContent = m.zh_name;
  document.getElementById('pp-id').textContent=m.id;
  document.getElementById('pp-dims').textContent=m.dims_mm.map(v=>+v.toFixed(3)).join(' × ');
  document.getElementById('pp-mass').textContent=Assembly.weight(m.mass_g);
  document.getElementById('pp-swatch').style.background = m.cmf.hex;
  document.getElementById('pp-cmf-text').textContent=m.surface_finish||m.cmf.label;
  const engEl=document.getElementById('pp-eng-text');
  const tech=m.identification||{{}};
  const mark=[tech.designator,tech.part,tech.package].filter(Boolean).filter((v,i,a)=>a.indexOf(v)===i).join('  ');
  engEl.textContent=[mark,m.material_std||m.material_key,m.mfg_process,m.protection].filter(Boolean).join('\\n');
  document.getElementById('pp-mount-text').textContent = m.mount;
  document.getElementById('part-popup').classList.add('open');
}}

function closePartPopup() {{
  document.getElementById('part-popup').classList.remove('open');
  if (selectedPartId && partNodes.has(selectedPartId)) {{
    const prev = partNodes.get(selectedPartId);
    prev.mat.emissive.copy(prev.initialColor);
    prev.mat.emissiveIntensity=prev.emission;
  }}
  selectedPartId = null;
  Assembly.refresh();
}}

// ===================== ENVIRONMENT SWITCHING & CONTROLS =====================
function setEnv(mode) {{
  if (!beniRoot) return;
  Assembly.stop();
  if (explodeFactor) setExplode(0);
  if (mode !== 'studio') {{
    if (isolateMode !== 'all') exitIsolate(true);
    if (sliceAxis !== 'off') setSliceAxis('off');
    if (femMode !== 'off') setFemMode('off');
  }}
  envMode = mode;
  for (const k of Object.keys(ENV_META)) {{
    const b = document.getElementById('env-' + k);
    if (b) b.classList.toggle('active', k === mode);
    if (envGroups[k]) envGroups[k].visible = (k === mode);
  }}
  const meta = ENV_META[mode] || ENV_META.studio;
  document.getElementById('val-env').textContent = meta.label;
  document.getElementById('vp-title').textContent = meta.title;
  const pipEl = document.getElementById('pip-frame');
  if (pipEl) pipEl.classList.toggle('visible', mode !== 'studio');

  scene.background = new THREE.Color(meta.bg);
  scene.fog = new THREE.Fog(meta.bg, meta.fog[0], meta.fog[1]);
  keyLight.color.setHex(meta.keyCol);
  keyLight.intensity = meta.keyInt;
  keyLight.position.set(...meta.keyPos);
  hemiLight.color.setHex(meta.hemiSky);
  hemiLight.groundColor.setHex(meta.hemiGnd);
  hemiLight.intensity = meta.hemiInt;
  PHYS.sceneT=PHYS.t=PHYS.wheelAngle=0;
  PHYS.l1=BENI_RIG.drive.hip;
  PHYS.l2=BENI_RIG.drive.knee;
  PHYS.vx = 0; PHYS.vy = 0; PHYS.vz = 0;
  PHYS.pitch = 0; PHYS.roll = 0; PHYS.yaw = 0;
  PHYS.grounded = true;
  CAM_STAB.initialized = false;

  if (mode === 'studio') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    PHYS.x = 0; PHYS.z = 0;
    setWheelType('std');
  }} else if (mode === 'street') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    PHYS.x = 0; PHYS.z = 0;
    setWheelType('std');
  }} else if (mode === 'coastal') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    autoYaw = true; document.getElementById('btn-track').classList.add('active');
    actorState.skater.x = 0.0; actorState.skater.z = 0.45; actorState.skater.t = 0;
    PHYS.x = 1.35; PHYS.z = -1.05;
    setWheelType('std');
  }} else if (mode === 'park') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    autoYaw = true; document.getElementById('btn-track').classList.add('active');
    actorState.runner.x = 0.0; actorState.runner.z = 0.0; actorState.runner.t = 0;
    PHYS.x = 1.25; PHYS.z = 1.36;
    setWheelType('offroad'); // Auto-equip Ø100mm off-road wheels on grass park!
  }} else if (mode === 'court') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    autoYaw = true; document.getElementById('btn-track').classList.add('active');
    actorState.player.x = -3.4; actorState.player.z = 0.0; actorState.player.t = 0;
    PHYS.x = -1.35; PHYS.z = 3.15;
    setWheelType('std');
  }} else if (mode === 'dance') {{
    PHYS.action = 'idle'; highlightActionBtn('idle');
    autoYaw = true; document.getElementById('btn-track').classList.add('active');
    actorState.dancer.x = 0.0; actorState.dancer.z = 0.0; actorState.dancer.t = 0;
    PHYS.x = 2.05; PHYS.z = 0.0;
    setWheelType('std');
  }}

  PHYS.prevX = PHYS.x;
  PHYS.prevZ = PHYS.z;
  PHYS.y = terrainHeightAt(PHYS.x, PHYS.z) + legVerticalDrop(PHYS.l1, PHYS.l2);
  PHYS.prevY = PHYS.y;
  Assembly.lighting();
  frameCameraOnBeni();
  ensureSceneLoaded(mode);
}}

function setShellOpacity(val) {{
  shellOpacity = Number(val) / 100.0;
  document.getElementById('rng-opacity').value = val;
  document.getElementById('val-opacity').textContent = val + '%';
  ['op-100', 'op-25', 'op-0'].forEach(id => document.getElementById(id).classList.remove('active'));
  if (Number(val) === 100) document.getElementById('op-100').classList.add('active');
  if (Number(val) === 25) document.getElementById('op-25').classList.add('active');
  if (Number(val) === 0) document.getElementById('op-0').classList.add('active');

  Assembly.visibility();
}}

function presetOpacity(val) {{
  if (xrayMode) toggleXray();
  setShellOpacity(val);
}}

function toggleXray() {{
  xrayMode = !xrayMode;
  document.getElementById('op-xray').classList.toggle('active', xrayMode);
  Assembly.visibility();
}}

function setExplode(val) {{ Assembly.explode(val); }}
function setWheelType(type) {{ Assembly.wheel(type); }}
function toggleSubsys(sub, visible) {{ Assembly.toggleFamily(sub,visible); }}

function setCadEdges(on) {{
  cadEdgesOn = !!on;
  Assembly.visibility();
  document.getElementById('btn-cad-edges').classList.toggle('active',cadEdgesOn);
}}

function toggleCadEdges() {{ setCadEdges(!cadEdgesOn); }}

const ISOLATE_PRESETS = {{
  front:{{label:'前壳与内侧结合面',parts:['Front_Torso_Shell'],camOffset:[-1,.36,.41]}},
  rear:{{label:'底部检修盖',parts:['Rear_Service_Cover'],camOffset:[.01,1,.32]}},
  frame:{{label:'主架与髋座',parts:['Main_Structural_Frame','Hip_Bearing_Clamp_Left','Hip_Bearing_Clamp_Right','PDB_Cradle'],camOffset:[.7,.92,.33]}},
  head:{{label:'头部上下壳',parts:['Head_Cowl_Dorsal','Head_Cowl_Ventral'],offsets:{{Head_Cowl_Dorsal:[0,.046,0],Head_Cowl_Ventral:[0,-.008,0]}},camOffset:[-.74,.55,.85]}},
  thigh:{{label:'左大腿与圆形髋罩',filter:m=>m.id.startsWith('Thigh_')&&m.id.endsWith('_Left'),offsets:{{Thigh_Service_Hatch_Left:[0,.022,-.012],Thigh_Return_Shell_Left:[0,0,.043]}},camOffset:[-.18,.36,-1.]}},
  shin:{{label:'左小腿连杆与线盖',parts:['Shin_Metal_Link_Left','Shin_Wire_Lid_Left'],offsets:{{Shin_Wire_Lid_Left:[0,0,.018]}},camOffset:[-.25,.24,-1.]}},
  hub:{{label:'轮毂电机与轴承',filter:m=>/^Wheel_(Hub_|Power_|Star_)/.test(m.id)&&m.id.endsWith('_Left')&&!/Cowl|Back_Cap/.test(m.id),camOffset:[.42,.32,-1.]}},
  cpu:{{label:'推理与通信 · X5 工程布局',filter:m=>m.card==='CPU'||m.motion==='card_CPU',camOffset:[.21,1.,-.1]}},
  isp:{{label:'图像处理 · A350 工程布局',filter:m=>m.card==='ISP'||m.motion==='card_ISP',camOffset:[.21,1.,-.1]}},
  esc:{{label:'左髋驱动板 · 六层工程布局',filter:m=>m.id.startsWith('Hip_ESC_')&&m.id.endsWith('_Left')&&!m.id.includes('Saddle'),camOffset:[.21,.29,1]}},
  lens:{{label:'主摄光路与镜筒',filter:m=>m.id.startsWith('Head_Prime_')&&!/Barrel|Window|Bright|FaceSeat|Escutcheon|Shroud/.test(m.id),camOffset:[.66,.34,1]}},
  battery:{{label:'电池 · 保护层与管理板',filter:m=>m.top_module.startsWith('Mod_02')&&!m.is_outer_shell,camOffset:[-.96,.43,.41]}}
}};

function applyIsolateHighlightBtns(key) {{
  ['all', ...Object.keys(ISOLATE_PRESETS)].forEach((k) => {{
    const b = document.getElementById('iso-' + k);
    if (b) b.classList.toggle('active', k === key);
  }});
}}

function isolatePreset(key, customParts) {{ Assembly.focus(key,customParts); }}

function isolateSelectedPart() {{
  if (!selectedPartId) return;
  const pid = selectedPartId;
  closePartPopup();
  isolatePreset('custom_' + pid, [pid]);
}}

function exitIsolate(silent) {{ Assembly.overview(silent); }}

function updateClippingPlane() {{
  if (sliceAxis === 'off') {{
    activeClipPlanes = [];
    if (sliceGuideMesh) sliceGuideMesh.visible = false;
  }} else {{
    const posM = sliceMm * 0.001;
    const bx = beniContainer ? beniContainer.position.x : 0;
    const by = beniContainer ? beniContainer.position.y : 0.113;
    const bz = beniContainer ? beniContainer.position.z : 0;
    let plane;
    if (sliceAxis === 'x') {{
      plane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), bx + posM);
      if (sliceGuideMesh) {{ sliceGuideMesh.position.set(bx + posM, by + 0.02, bz); sliceGuideMesh.rotation.set(0, Math.PI / 2, 0); }}
    }} else if (sliceAxis === 'y') {{
      // Robot Y (left/right) maps to glTF -Z
      plane = new THREE.Plane(new THREE.Vector3(0, 0, -1), bz - posM);
      if (sliceGuideMesh) {{ sliceGuideMesh.position.set(bx, by + 0.02, bz - posM); sliceGuideMesh.rotation.set(0, 0, 0); }}
    }} else {{
      // Robot Z (up/down) maps to glTF +Y
      plane = new THREE.Plane(new THREE.Vector3(0, -1, 0), by + posM);
      if (sliceGuideMesh) {{ sliceGuideMesh.position.set(bx, by + posM, bz); sliceGuideMesh.rotation.set(Math.PI / 2, 0, 0); }}
    }}
    activeClipPlanes = [plane];
    if (sliceGuideMesh) sliceGuideMesh.visible = true;
  }}
  partNodes.forEach((rec) => {{
    rec.mat.clippingPlanes = activeClipPlanes;
    rec.mat.needsUpdate = true;
  }});
  if (cadEdgeMat) {{
    cadEdgeMat.clippingPlanes = activeClipPlanes;
    cadEdgeMat.needsUpdate = true;
  }}
  ['1g', '25g'].forEach((k) => {{
    femOverlays[k].forEach((m) => {{ m.material.clippingPlanes = activeClipPlanes; }});
  }});
}}

function setSliceAxis(axis) {{
  if (axis !== 'off' && envMode !== 'studio') setEnv('studio');
  if (axis!=='off'&&femMode!=='off')setFemMode('off');
  sliceAxis = axis;
  ['off', 'x', 'y', 'z'].forEach((a) => {{
    const b = document.getElementById('slc-' + a);
    if (b) b.classList.toggle('active', a === axis);
  }});
  const rng = document.getElementById('rng-slice');
  if (rng) rng.disabled = (axis === 'off');
  if (axis === 'off') {{
    document.getElementById('val-slice').textContent = '关闭';
  }} else {{
    sliceMm = Number(rng ? rng.value : 0);
    document.getElementById('val-slice').textContent = `${{axis.toUpperCase()}} = ${{sliceMm >= 0 ? '+' : ''}}${{sliceMm}} mm`;
  }}
  Assembly.visibility();
  updateClippingPlane();
}}

function setSlicePos(mm) {{
  Assembly.refresh();
  sliceMm = Number(mm);
  const rng = document.getElementById('rng-slice');
  if (rng) rng.value = sliceMm;
  if (sliceAxis !== 'off') {{
    document.getElementById('val-slice').textContent = `${{sliceAxis.toUpperCase()}} = ${{sliceMm >= 0 ? '+' : ''}}${{sliceMm}} mm`;
    updateClippingPlane();
  }}
}}

function turboStressRGB(t) {{
  // Clean 5-stop scientific engineering stress ramp: Deep Navy -> Teal -> Emerald -> Amber -> Vermilion
  const x = Math.max(0, Math.min(1, t));
  const stops = [
    [0.00, 0.12, 0.23, 0.54],
    [0.25, 0.05, 0.65, 0.64],
    [0.50, 0.18, 0.55, 0.34],
    [0.75, 0.92, 0.70, 0.03],
    [1.00, 0.86, 0.15, 0.15],
  ];
  for (let i = 0; i < stops.length - 1; i++) {{
    if (x <= stops[i + 1][0]) {{
      const u = (x - stops[i][0]) / (stops[i + 1][0] - stops[i][0]);
      return [
        stops[i][1] + (stops[i + 1][1] - stops[i][1]) * u,
        stops[i][2] + (stops[i + 1][2] - stops[i][2]) * u,
        stops[i][3] + (stops[i + 1][3] - stops[i][3]) * u,
      ];
    }}
  }}
  return [0.86, 0.15, 0.15];
}}

function buildFemOverlays() {{
  const data = window.BENI_FEM_HEATMAP;
  if (!data || !data.cases || !beniRoot) return;

  const caseBuckets = {{
    '1g':  ['MainFrame_1G_Gravity', 'ThighCore_1G_Gravity', 'ShinCNC_1G_Gravity', 'FrontShell_1G_Handling'],
    '25g': ['MainFrame_2p5G_Landing', 'ThighCore_2p5G_JumpLoad', 'ShinCNC_2p5G_Landing'],
  }};
  const parentMap = {{
    base: beniRoot,
    l1: joints.l1,
    l2: joints.l2,
    r1: joints.r1,
    r2: joints.r2,
  }};

  ['1g', '25g'].forEach((bucketKey) => {{
    const names = caseBuckets[bucketKey].filter((n) => !!data.cases[n]);
    const scaleMax = Math.max(0.25, ...names.map((n) => data.cases[n].p99_MPa || 0.1)) * 1.05;
    names.forEach((cname) => {{
      const c = data.cases[cname];
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(c.verts, 3));
      geo.setIndex(c.tris);
      const colors = new Float32Array(c.vm.length * 3);
      for (let i = 0; i < c.vm.length; i++) {{
        // Monotonic log-stretched global MPa mapping so BOTH primary load paths & subtle frame stress paths stay readable!
        const t = Math.log1p(Math.max(0, c.vm[i]) * 10.0) / Math.log1p(scaleMax * 10.0);
        const rgb = turboStressRGB(t);
        colors[i * 3] = rgb[0];
        colors[i * 3 + 1] = rgb[1];
        colors[i * 3 + 2] = rgb[2];
      }}
      geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
      geo.computeVertexNormals();

      const mat = new THREE.MeshStandardMaterial({{
        vertexColors: true, roughness: 0.44, metalness: 0.06,
        side: THREE.DoubleSide, clippingPlanes: activeClipPlanes
      }});
      const parentObj = parentMap[c.parent_joint] || beniRoot;
      const mesh = new THREE.Mesh(geo, mat);
      mesh.visible = false;
      mesh.userData.femCase = cname;
      parentObj.add(mesh);
      femOverlays[bucketKey].push(mesh);
      femPartSets[bucketKey].add(c.part_id);

      // Symmetrically mirror left-leg CalculiX stress field onto right leg (FreeCAD Y -> -Y = glTF Z -> -Z)!
      if (c.mirror_joint && parentMap[c.mirror_joint]) {{
        const mirrorMesh = new THREE.Mesh(geo, mat);
        mirrorMesh.scale.set(1, 1, -1);
        mirrorMesh.visible = false;
        mirrorMesh.userData.femCase = cname + '_Mirror';
        parentMap[c.mirror_joint].add(mirrorMesh);
        femOverlays[bucketKey].push(mirrorMesh);
        femPartSets[bucketKey].add(c.part_id.replace('_Left', '_Right'));
      }}
    }});
  }});
}}

function setFemMode(mode) {{
  if (mode !== 'off' && envMode !== 'studio') setEnv('studio');
  if (mode !== 'off' && isolateMode !== 'all') exitIsolate(true);
  if (mode !== 'off') resetBeni();
  femMode=mode;
  Assembly.visibility();

  ['off', '1g', '25g'].forEach((k) => {{
    const b = document.getElementById('fem-' + k);
    if (b) b.classList.toggle('active', k === mode);
    femOverlays[k] && femOverlays[k].forEach((m) => {{ m.visible = (k === mode); }});
  }});

  const legEl = document.getElementById('fem-legend');
  if (mode === 'off') {{
    document.getElementById('val-fem-mode').textContent = '关闭';
    if (legEl) legEl.classList.remove('visible');
    Assembly.visibility();
    frameCameraOnBeni();
    return;
  }}
  setCadEdges(false);
  Assembly.visibility();

  // Populate editorial scientific MPa legend
  const data = window.BENI_FEM_HEATMAP;
  const caseKeys = mode === '1g'
    ? ['MainFrame_1G_Gravity', 'ThighCore_1G_Gravity', 'ShinCNC_1G_Gravity', 'FrontShell_1G_Handling']
    : ['MainFrame_2p5G_Landing', 'ThighCore_2p5G_JumpLoad', 'ShinCNC_2p5G_Landing'];
  const loadedCases = (data && data.cases) ? caseKeys.map((k) => data.cases[k]).filter(Boolean) : [];
  const maxP99 = Math.max(0.25, ...loadedCases.map((c) => c.p99_MPa || 0.1)) * 1.05;
  document.getElementById('val-fem-mode').textContent = mode === '1g' ? '旧版 1G' : '旧版 2.5G';
  document.getElementById('fl-title').textContent = mode === '1g' ? '旧版主架与壳体 · 1G' : '旧版主架与传动 · 2.5G';
  document.getElementById('fl-mid').textContent = (maxP99 * 0.25).toFixed(2) + ' MPa';
  document.getElementById('fl-max').textContent = maxP99.toFixed(2) + ' MPa';
  const rowsHtml = loadedCases.map((c) =>
    `<div class="fl-row"><span>${{c.part_id.replace('_Left', '')}}</span><span>${{c.p99_MPa.toFixed(3)}} MPa · SF ${{c.sf_p99.toFixed(0)}}×</span></div>`
  ).join('');
  document.getElementById('fl-list').innerHTML = rowsHtml;
  if (legEl) legEl.classList.add('visible');

  // Frame 3/4 side-rear engineering view showing Main_Structural_Frame + Thigh + Shin stress chains together!
  camera.position.set(.525,.265,-.637);
  controls.target.set(-.02,.1,0.);
  controls.update();
}}

function setCamZoom(z) {{
  camZoom = z;
  document.getElementById('zoom-1').classList.toggle('active', z === 1.0);
  document.getElementById('zoom-15').classList.toggle('active', z === 1.5);
  document.getElementById('zoom-2').classList.toggle('active', z === 2.0);
  const fovMap = {{ 1.0: 78, 1.5: 56, 2.0: 42 }};
  const lblMap = {{ 1.0: '1.0× · 裁切', 1.5: '1.5× · 裁切', 2.0: '2.0× · 裁切' }};
  if (pipCamera) {{
    pipCamera.fov = fovMap[z] || 78;
    pipCamera.updateProjectionMatrix();
  }}
  document.getElementById('pip-zoom-lbl').textContent = lblMap[z] || '1.0×';
}}

function toggleStabilization() {{
  stabOn = !stabOn;
  document.getElementById('btn-stab').classList.toggle('active', stabOn);
  const lbl = document.getElementById('pip-stab-lbl');
  lbl.textContent = stabOn ? 'STABILIZED' : 'BODY VIEW';
  lbl.classList.toggle('raw', !stabOn);
}}

function toggleFovCone() {{
  fovConeVisible = !fovConeVisible;
  document.getElementById('btn-fov').classList.toggle('active', fovConeVisible);
  if (fovCone) fovCone.visible = fovConeVisible;
}}

function toggleAutoYaw() {{
  autoYaw = !autoYaw;
  document.getElementById('btn-track').classList.toggle('active', autoYaw);
}}

function setManualYaw(deg) {{
  if(explodeFactor) setExplode(0);
  Assembly.refresh();
  deg = manualYawDeg = THREE.MathUtils.clamp(Number(deg), -270, 270);
  autoYaw = false;
  document.getElementById('btn-track').classList.remove('active');
  document.getElementById('rng-yaw').value = deg;
  document.getElementById('val-yaw').textContent = deg + '°';
}}

function resetBeni() {{
  Assembly.stop();
  setExplode(0);
  manualYawDeg = 0;
  document.getElementById('rng-yaw').value = 0;
  document.getElementById('val-yaw').textContent = '0°';
  autoYaw = (envMode === 'coastal' || envMode === 'park' || envMode === 'court' || envMode === 'dance');
  document.getElementById('btn-track').classList.toggle('active', autoYaw);

  PHYS.action = 'idle';
  PHYS.t = 0;
  if (envMode === 'studio' || envMode === 'street') {{
    PHYS.x = 0; PHYS.z = 0; PHYS.prevX = 0; PHYS.prevZ = 0;
  }}
  PHYS.vx = 0; PHYS.vy = 0; PHYS.vz = 0;
  PHYS.pitch = 0; PHYS.roll = 0; PHYS.yaw = 0;
  PHYS.l1=BENI_RIG.drive.hip;
  PHYS.l2=BENI_RIG.drive.knee;
  PHYS.headYaw=PHYS.wheelAngle=0;
  PHYS.grounded=true;
  PHYS.y=terrainHeightAt(PHYS.x,PHYS.z)+legVerticalDrop(PHYS.l1,PHYS.l2);
  PHYS.prevY = PHYS.y;
  CAM_STAB.initialized = false;
  highlightActionBtn('idle');
  frameCameraOnBeni();
}}

function resetCamera() {{
  frameCameraOnBeni();
}}

const ACTION_NAMES = {{
  idle:'待机自平衡', full_demo:'整机运动', sprint:'8 m/s 冲刺', jump:'25 cm 跳跃',
  eco:'20 cm 低跳', unfold:'起身展开', fold:'折叠回放',
  stairs: '翻越 15cm 台阶', obstacle: '飞跃 20cm 障碍墩',
  bounce: '减速带弹跳', reverse: '普通倒退', reverse_head: '扭头 180° 倒退',
  recover: '倒地自主翻身', tour: '街景全巡演'
}};

function highlightActionBtn(act) {{
  document.querySelectorAll('.action-btn').forEach(b => b.classList.remove('active'));
  const fdBtn = document.getElementById('act-full_demo');
  if (fdBtn) fdBtn.classList.toggle('active', act === 'full_demo');
  const btn = document.getElementById('act-' + act);
  if (btn) btn.classList.add('active');
  document.getElementById('val-act').textContent = ACTION_NAMES[act] || act;
}}

function finishActionToIdle() {{
  PHYS.action = 'idle';
  PHYS.t = 0;
  PHYS.vx = 0; PHYS.vy = 0; PHYS.vz = 0;
  PHYS.pitch = 0; PHYS.roll = 0; PHYS.yaw = 0;
  PHYS.grounded = true;
  manualYawDeg = 0;
  document.getElementById('rng-yaw').value = 0;
  document.getElementById('val-yaw').textContent = '0°';
  highlightActionBtn('idle');
}}

function setAction(act) {{
  if (!beniRoot||Assembly.start(act))return;
  Assembly.stop();
  const streetActions = ['stairs', 'obstacle', 'bounce', 'reverse', 'reverse_head', 'tour'];
  if (streetActions.includes(act) && envMode !== 'street') {{
    setEnv('street');
  }}
  PHYS.action = act;
  PHYS.t = 0;
  PHYS.demoPhase = 0;
  PHYS.phaseT = 0;
  PHYS.vx = 0; PHYS.vy = 0; PHYS.vz = 0;
  PHYS.pitch = 0; PHYS.roll = 0; PHYS.yaw = 0;
  PHYS.grounded = true;
  PHYS.jumpCooldown = 0;
  highlightActionBtn(act);

  if (envMode === 'street') {{
    PHYS.z = 0;
    if (act === 'full_demo')    {{ PHYS.x = -3.05; }}
    if (act === 'sprint')       {{ PHYS.x = -2.1; }}
    if (act === 'bounce')       {{ PHYS.x = 1.65; }}
    if (act === 'stairs')       {{ PHYS.x = 3.55; }}
    if (act === 'obstacle')     {{ PHYS.x = 6.65; }}
    if (act === 'reverse')      {{ PHYS.x = 1.40; }}
    if (act === 'reverse_head') {{ PHYS.x = 1.50; }}
    if (act === 'tour')         {{ PHYS.x = -2.1; }}
  }} else if (act === 'jump' || act === 'recover') {{
    PHYS.vx = 0;
  }}

  PHYS.prevX = PHYS.x;
  PHYS.prevZ = PHYS.z;
  PHYS.y = terrainHeightAt(PHYS.x, PHYS.z) + legVerticalDrop(0.30, 0.50);
  PHYS.prevY = PHYS.y;
  frameCameraOnBeni();
}}

// ===================== DYNAMIC OFFICIAL SCENE CHOREOGRAPHY =====================
function stepOfficialSceneActors(dt) {{
  PHYS.sceneT += dt;
  const stT = PHYS.sceneT;

  if (envMode === 'coastal') {{
    // Skater pushes & carves smoothly down clean sunset coastal road (+X), Beni tracks on left lane!
    const sk = actorState.skater;
    const cycle = stT % 3.2;
    const pushing = cycle < 1.05;
    const targetV = pushing ? 5.1 : 4.25;
    sk.vx += (targetV - sk.vx) * Math.min(1, dt * 3.5);
    sk.x += sk.vx * dt;
    const carveZ = 0.45 + Math.sin(stT * 1.15) * 0.42;
    const prevSkZ = sk.z;
    sk.z = carveZ;

    // Seamless highway loop with synchronized camera carry
    if (sk.x > 16.5) {{
      const shift = -18.5;
      sk.x += shift;
      PHYS.x += shift;
      PHYS.prevX += shift;
      camera.position.x += shift;
      controls.target.x += shift;
      CAM_STAB.pos.x += shift;
    }}

    if (sk.root) {{
      const carveRoll = Math.cos(stT * 1.15) * 0.14;
      sk.root.position.set(sk.x, 0.0, sk.z);
      sk.root.rotation.y = Math.atan2(-(sk.z - prevSkZ) / Math.max(dt, 0.01), sk.vx) * 0.25;
      if (sk.parts.Skateboard_Group) sk.parts.Skateboard_Group.rotation.x = carveRoll;
      if (sk.parts.Skater_Body_Group) {{
        sk.parts.Skater_Body_Group.rotation.x = carveRoll * 1.1;
        sk.parts.Skater_Body_Group.rotation.z = pushing ? -0.18 : -0.05;
        sk.parts.Skater_Body_Group.position.y = 0.94 - (pushing ? 0.06 * Math.sin(cycle / 1.05 * Math.PI) : 0);
      }}
      if (sk.parts.Skater_Push_Leg) {{
        sk.parts.Skater_Push_Leg.rotation.z = pushing ? (-0.65 * Math.sin(cycle / 1.05 * Math.PI)) : 0.05;
      }}
      if (sk.parts.Skater_Arm_Front) sk.parts.Skater_Arm_Front.rotation.x = 0.20 + carveRoll * 1.6;
      if (sk.parts.Skater_Arm_Rear)  sk.parts.Skater_Arm_Rear.rotation.x  = -0.20 + carveRoll * 1.6;
    }}

    // Beni rides smoothly in front-left tracking lane, matching speed & aiming gimbal at skater
    PHYS.vx = sk.vx;
    PHYS.x = sk.x + 1.45;
    PHYS.z = -1.05 + Math.sin(stT * 0.8) * 0.18;
    PHYS.yaw = 0;
    PHYS.pitch = -0.08;
    return new THREE.Vector3(sk.x, 1.12, sk.z);
  }}

  if (envMode === 'park') {{
    // Jogger runs along red-clay park track, Beni tracks on lush grass verge with Ø100mm off-road wheels!
    const rn = actorState.runner;
    rn.vx = 3.5;
    rn.x += rn.vx * dt;
    if (rn.x > 16.0) {{
      const shift = -18.0;
      rn.x += shift;
      PHYS.x += shift;
      PHYS.prevX += shift;
      camera.position.x += shift;
      controls.target.x += shift;
      CAM_STAB.pos.x += shift;
    }}
    const stride = stT * 8.4;
    if (rn.root) {{
      rn.root.position.set(rn.x, Math.abs(Math.sin(stride)) * 0.07, 0.0);
      if (rn.parts.Runner_Body_Group) rn.parts.Runner_Body_Group.rotation.z = -0.14;
      if (rn.parts.Runner_Leg_L) rn.parts.Runner_Leg_L.rotation.z = Math.sin(stride) * 0.65;
      if (rn.parts.Runner_Leg_R) rn.parts.Runner_Leg_R.rotation.z = -Math.sin(stride) * 0.65;
      if (rn.parts.Runner_Arm_L) rn.parts.Runner_Arm_L.rotation.z = -Math.sin(stride) * 0.55;
      if (rn.parts.Runner_Arm_R) rn.parts.Runner_Arm_R.rotation.z = Math.sin(stride) * 0.55;
    }}

    PHYS.vx = rn.vx;
    PHYS.x = rn.x + 1.35;
    PHYS.z = 1.36 + Math.sin(stT * 1.4) * 0.10;
    PHYS.yaw = 0;
    PHYS.pitch = -0.06;
    return new THREE.Vector3(rn.x, 1.15, 0.0);
  }}

  if (envMode === 'court') {{
    // Tennis player strafes along baseline swinging racket while yellow ball arcs over net!
    const pl = actorState.player;
    const pz = Math.sin(stT * 1.25) * 2.05;
    const prevZ = pl.z;
    pl.z = pz;
    const swing = Math.sin(stT * 2.5);
    if (pl.root) {{
      pl.root.position.set(pl.x, 0.0, pl.z);
      const stepPh = stT * 6.5;
      if (pl.parts.Player_Leg_L) pl.parts.Player_Leg_L.rotation.z = Math.sin(stepPh) * 0.35;
      if (pl.parts.Player_Leg_R) pl.parts.Player_Leg_R.rotation.z = -Math.sin(stepPh) * 0.35;
      if (pl.parts.Player_Body_Group) pl.parts.Player_Body_Group.rotation.y = swing * 0.32;
      if (pl.parts.Player_Arm_R) {{
        pl.parts.Player_Arm_R.rotation.y = swing * 0.95;
        pl.parts.Player_Arm_R.rotation.z = 0.25 + Math.max(0, swing) * 0.55;
      }}
      // Independent bouncing tennis ball rally over net (x: -3.0 <-> +3.8)
      if (pl.parts.Court_Tennis_Ball_Group) {{
        const rally = (stT * 0.55) % 2.0;
        const u = rally < 1.0 ? rally : (2.0 - rally);
        const bx = -2.8 + u * 6.4 - pl.x;
        const bz = Math.sin(u * Math.PI) * 0.8 - pl.z * 0.5;
        const by = 0.08 + Math.abs(Math.sin(u * Math.PI * 1.5)) * 1.65;
        pl.parts.Court_Tennis_Ball_Group.position.set(bx, by, bz);
      }}
    }}

    // Beni glides smoothly along near sideline tracking rally
    const targetBx = -1.6 + Math.sin(stT * 0.85) * 1.35;
    PHYS.vx = (targetBx - PHYS.x) / Math.max(dt, 0.016);
    PHYS.x = targetBx;
    PHYS.z = 3.20;
    PHYS.yaw = 0;
    PHYS.pitch = -Math.max(-0.08, Math.min(0.08, PHYS.vx * 0.02));
    return new THREE.Vector3(pl.x + 0.3, 1.12, pl.z);
  }}

  if (envMode === 'dance') {{
    // Street dancer grooves at center stage while Beni performs 360° smooth orbit tracking!
    const dn = actorState.dancer;
    const beat = stT * 5.2;
    if (dn.root) {{
      dn.root.position.set(0, 0, 0);
      if (dn.parts.Dancer_Body_Group) {{
        dn.parts.Dancer_Body_Group.position.y = 0.92 + Math.abs(Math.sin(beat)) * 0.09 - 0.04;
        dn.parts.Dancer_Body_Group.rotation.y = Math.sin(beat * 0.5) * 0.55;
        dn.parts.Dancer_Body_Group.rotation.x = Math.cos(beat) * 0.10;
      }}
      if (dn.parts.Dancer_Arm_L) {{
        dn.parts.Dancer_Arm_L.rotation.x = -0.35 + Math.sin(beat) * 0.85;
        dn.parts.Dancer_Arm_L.rotation.z = Math.cos(beat * 0.5) * 0.65;
      }}
      if (dn.parts.Dancer_Arm_R) {{
        dn.parts.Dancer_Arm_R.rotation.x = 0.35 - Math.cos(beat) * 0.85;
        dn.parts.Dancer_Arm_R.rotation.z = -Math.sin(beat * 0.5) * 0.65;
      }}
      if (dn.parts.Dancer_Leg_L) dn.parts.Dancer_Leg_L.rotation.z = Math.sin(beat) * 0.25;
      if (dn.parts.Dancer_Leg_R) dn.parts.Dancer_Leg_R.rotation.z = -Math.sin(beat) * 0.25;
    }}

    // Beni 360° Circle Orbit around center stage (R = 2.05m)
    const omega = 0.58;
    const ang = stT * omega;
    const R = 2.05;
    PHYS.x = Math.cos(ang) * R;
    PHYS.z = Math.sin(ang) * R;
    PHYS.vx = omega * R;
    // Heading tangent along orbit circle
    PHYS.yaw = -ang - Math.PI / 2;
    PHYS.pitch = -0.05;
    return new THREE.Vector3(0.0, 1.12, 0.0);
  }}

  return null;
}}

// ===================== REAL-TIME PHYSICS + HYBRIDFLOW 3.0 ENGINE =====================
const clock = new THREE.Clock();
const _vRawPos = new THREE.Vector3();
const _qRaw = new THREE.Quaternion();
const _qTarget = new THREE.Quaternion();
const _mLook = new THREE.Matrix4();
const _vUp = new THREE.Vector3(0, 1, 0);
const _vFwd = new THREE.Vector3();
const _vLookPt = new THREE.Vector3();
const _eTmp = new THREE.Euler(0, 0, 0, 'YXZ');

function stepPhysics(dt) {{
  if (!(dt > 1e-6)) return;
  if(Assembly.update(dt))return;
  PHYS.t += dt;
  const g = 9.81;
  let targetL1 = 0.30, targetL2 = 0.50;
  let targetPitch = 0;
  let targetHeadYaw = THREE.MathUtils.degToRad(manualYawDeg);

  // If in one of the 4 official dynamic tracking scenes (and action is idle), run scene choreography!
  let trackTarget = null;
  if (envMode !== 'studio' && envMode !== 'street' && PHYS.action === 'idle') {{
    trackTarget = stepOfficialSceneActors(dt);
    const breath = Math.sin(PHYS.t * 3.0) * 0.015;
    targetL1 = 0.32 + breath;
    targetL2 = 0.48 - breath;
    targetPitch = PHYS.pitch;
  }}
  else if (PHYS.action === 'idle') {{
    PHYS.vx *= Math.pow(0.01, dt);
    const breath = Math.sin(PHYS.t * 2.2) * 0.016;
    targetL1 = 0.30 + breath;
    targetL2 = 0.50 - breath * 1.3;
    targetPitch = Math.sin(PHYS.t * 1.2) * 0.010;
  }}
  else if (PHYS.action === 'sprint') {{
    if (PHYS.x < 0.8) {{
      PHYS.vx = Math.min(8.0, PHYS.vx + 7.2 * dt);
      targetPitch = -Math.min(0.14, PHYS.vx * 0.017);
      targetL1 = 0.36; targetL2 = 0.44;
    }} else {{
      PHYS.vx = Math.max(0.0, PHYS.vx - 9.0 * dt);
      targetPitch = 0.06 * Math.min(1, PHYS.vx);
      if (PHYS.vx <= 0.08 && PHYS.t > 1.2) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'jump') {{
    PHYS.vx = 0;
    const hopPeriod = 1.45;
    const hopIdx = Math.floor(PHYS.t / hopPeriod);
    const cyc = PHYS.t % hopPeriod;
    if (hopIdx >= 2 && PHYS.grounded) {{
      finishActionToIdle();
    }} else if (cyc < 0.32) {{
      const u = cyc / 0.32;
      targetL1 = 0.30 + 0.40 * u;
      targetL2 = 0.50 - 0.60 * u;
      PHYS.vy = 0;
    }} else if (cyc < 0.38 && PHYS.grounded) {{
      PHYS.vy = Math.sqrt(2 * g * 0.250);
      PHYS.grounded = false;
      targetL1 = -0.16; targetL2 = 0.92;
    }} else if (!PHYS.grounded) {{
      targetL1 = -0.10; targetL2 = 0.85;
    }} else {{
      const landU = Math.min(1, (cyc - 0.86) / 0.35);
      const damp = Math.exp(-landU * 4.5) * Math.sin(landU * 10);
      targetL1 = 0.30 + damp * 0.22;
      targetL2 = 0.50 - damp * 0.30;
    }}
  }}
  else if (PHYS.action === 'bounce') {{
    // True active suspension compliance over 3x 42mm yellow speed bumps (NO fake jumping over bumps!)
    if (PHYS.x < 3.70) {{
      PHYS.vx = 2.15;
      const hG = terrainHeightAt(PHYS.x, 0);
      // Wheels stay planted on bump contour while legs compress & rebound actively to absorb 42mm bump!
      targetL1 = 0.30 + hG * 8.5;
      targetL2 = 0.50 - hG * 10.5;
      targetPitch = -0.04 + hG * 1.4;
    }} else {{
      PHYS.vx = Math.max(0, PHYS.vx - 7.0 * dt);
      if (PHYS.vx <= 0.05 && PHYS.grounded) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'stairs') {{
    // Climb 150 mm -> 300 mm granite stairs -> descend exit ramp smoothly with full camera follow!
    if (PHYS.x < 7.05) {{
      PHYS.vx = 1.70;
      if (((PHYS.x > 3.85 && PHYS.x <= 4.20 && terrainHeightAt(PHYS.x, 0) < 0.08) ||
           (PHYS.x > 4.62 && PHYS.x <= 4.95 && terrainHeightAt(PHYS.x, 0) < 0.22)) &&
          PHYS.grounded && PHYS.jumpCooldown <= 0) {{
        PHYS.vy = 2.25;
        PHYS.grounded = false;
        PHYS.jumpCooldown = 0.24;
      }}
      targetL1 = PHYS.grounded ? 0.32 : -0.10;
      targetL2 = PHYS.grounded ? 0.50 : 0.88;
      targetPitch = (PHYS.x > 6.0 && PHYS.x < 6.95) ? 0.22 : -0.05;
    }} else {{
      PHYS.vx = Math.max(0, PHYS.vx - 6.0 * dt);
      if (PHYS.vx <= 0.05 && PHYS.grounded) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'obstacle') {{
    if (PHYS.x < 8.45) {{
      PHYS.vx = 3.0;
      if (PHYS.x > 7.22 && PHYS.x < 7.45 && PHYS.grounded && PHYS.jumpCooldown <= 0) {{
        PHYS.vy = Math.sqrt(2 * g * 0.250);
        PHYS.grounded = false;
        PHYS.jumpCooldown = 0.55;
      }}
      targetL1 = PHYS.grounded ? 0.35 : -0.22;
      targetL2 = PHYS.grounded ? 0.45 : 0.96;
      targetPitch = PHYS.grounded ? -0.07 : -0.14;
    }} else {{
      PHYS.vx = Math.max(0, PHYS.vx - 8.5 * dt);
      if (PHYS.vx <= 0.05 && PHYS.grounded) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'reverse') {{
    targetHeadYaw = 0;
    if (PHYS.x > -0.85) {{
      PHYS.vx = Math.max(-2.4, PHYS.vx - 4.5 * dt);
      targetPitch = 0.07;
      targetL1 = 0.26; targetL2 = 0.54;
    }} else {{
      PHYS.vx = Math.min(0, PHYS.vx + 7.5 * dt);
      targetPitch = 0;
      if (Math.abs(PHYS.vx) <= 0.05 && PHYS.t > 0.6) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'reverse_head') {{
    if (PHYS.t < 0.65) {{
      PHYS.vx = 0;
      targetHeadYaw = Math.PI;
    }} else if (PHYS.x > -0.95) {{
      targetHeadYaw = Math.PI;
      PHYS.vx = Math.max(-3.2, PHYS.vx - 5.5 * dt);
      targetPitch = 0.09;
      targetL1 = 0.26; targetL2 = 0.54;
    }} else if (Math.abs(PHYS.vx) > 0.06) {{
      targetHeadYaw = Math.PI;
      PHYS.vx = Math.min(0, PHYS.vx + 8.5 * dt);
      targetPitch = 0;
    }} else {{
      targetHeadYaw = 0;
      PHYS.vx = 0;
      if (Math.abs(PHYS.headYaw) < 0.08) finishActionToIdle();
    }}
    PHYS.x += PHYS.vx * dt;
  }}
  else if (PHYS.action === 'recover') {{
    PHYS.vx = 0;
    if (PHYS.t < 0.75) {{
      const u = PHYS.t / 0.75;
      targetPitch = 1.45 * Math.sin(u * Math.PI * 0.5);
      targetL1 = 0.30 + 0.55 * u; targetL2 = 0.50;
    }} else if (PHYS.t < 1.35) {{
      targetPitch = 1.45;
      targetL1 = 1.80; targetL2 = -0.35;
    }} else if (PHYS.t < 2.35) {{
      const u = (PHYS.t - 1.35) / 1.0;
      targetPitch = 1.45 * (1 - u);
      targetL1 = 1.80 - 1.50 * u;
      targetL2 = -0.35 + 0.85 * u;
    }} else if (PHYS.t < 2.95) {{
      targetPitch = 0; targetL1 = 0.30; targetL2 = 0.50;
    }} else {{
      finishActionToIdle();
    }}
  }}
  else if (PHYS.action === 'tour') {{
    // Full street tour with smooth weaving turn + speed bumps + stairs up/down + barrier leap
    let tv = 4.2;
    if (PHYS.x < 1.4)       tv = 7.4;
    else if (PHYS.x < 3.7)  tv = 2.6;
    else if (PHYS.x < 6.95) tv = 1.75;
    else if (PHYS.x < 8.65) tv = 3.1;
    else                    tv = 0.0;

    PHYS.vx += (tv - PHYS.vx) * Math.min(1, dt * (tv === 0 ? 7.5 : 3.2));
    PHYS.x += PHYS.vx * dt;
    // Gentle S-curve turn on open asphalt segment (-2.0 .. 1.6), straight through stairs/barriers
    if (PHYS.x < 1.8) {{
      const targetZ = Math.sin((PHYS.x + 2.1) * 1.1) * 0.42;
      const dz = targetZ - PHYS.z;
      PHYS.z = targetZ;
      PHYS.yaw = -Math.atan2(dz, Math.max(0.05, PHYS.vx * dt)) * 0.45;
    }} else {{
      PHYS.z *= Math.pow(0.02, dt);
      PHYS.yaw *= Math.pow(0.02, dt);
    }}

    const hG = terrainHeightAt(PHYS.x, PHYS.z);
    if (PHYS.grounded && PHYS.jumpCooldown <= 0) {{
      if ((PHYS.x > 3.85 && PHYS.x <= 4.20 && hG < 0.08) || (PHYS.x > 4.62 && PHYS.x <= 4.95 && hG < 0.22)) {{ PHYS.vy = 2.25; PHYS.grounded = false; PHYS.jumpCooldown = 0.24; }}
      else if (PHYS.x > 7.20 && PHYS.x <= 7.55) {{ PHYS.vy = Math.sqrt(2 * g * 0.250); PHYS.grounded = false; PHYS.jumpCooldown = 0.55; }}
    }}
    const onBump = (PHYS.x > 2.05 && PHYS.x < 3.65);
    targetL1 = PHYS.grounded ? (onBump ? 0.30 + hG * 8.5 : 0.33) : -0.16;
    targetL2 = PHYS.grounded ? (onBump ? 0.50 - hG * 10.5 : 0.48) : 0.90;
    targetPitch = (PHYS.x > 6.0 && PHYS.x < 6.95) ? 0.22 : -Math.min(0.14, PHYS.vx * 0.017);

    if (PHYS.x >= 8.65 && PHYS.vx <= 0.12 && PHYS.grounded) {{
      finishActionToIdle();
    }}
  }}
  else if (PHYS.action === 'full_demo') {{
    // Seamless 1-Take Continuous Parkour Demo (Zero Teleports, Zero Clipping, Real Suspension on Bumps!):
    // P0: 8.0 m/s Sprint on open asphalt + controlled 254mm jump BEFORE bumps -> P1: 3x Yellow Speed Bumps (wheels planted, active leg absorption!)
    // -> P2: 150/300mm Granite Stairs & Ramp -> P3: Crouch & 254mm Leap over 200mm Stone Barrier -> cruise to open far street (x=11.4m)
    // -> P4: Standard Reverse on clear open asphalt (11.4->9.55m, >1.5m clear of barrier!) -> P5: Forward Mini-Sprint (9.55->11.85m)
    // -> P6: First Turn Head 180° in place -> 180° Head-Turned Reverse + Mid-Reverse 254mm Jump (11.85->9.35m, >1.3m clear!)
    // -> P7: Topple & Self-Recovery on clear open asphalt -> Auto-Idle!
    PHYS.phaseT += dt;
    const hG = terrainHeightAt(PHYS.x, PHYS.z);

    if (PHYS.demoPhase === 0) {{
      // Phase 0: Sprint up to 8.0 m/s on open asphalt (-3.05 -> -0.5), slow slightly & execute controlled 254mm hop landing cleanly BEFORE speed bumps!
      document.getElementById('val-act').textContent = '1/7 极速冲刺 + 跳跃';
      if (PHYS.x < -0.55) {{
        PHYS.vx = Math.min(8.0, PHYS.vx + 11.5 * dt);
      }} else if (PHYS.x < 0.20) {{
        PHYS.vx = Math.max(2.6, PHYS.vx - 11.0 * dt);
      }} else {{
        PHYS.vx += (2.3 - PHYS.vx) * Math.min(1, dt * 6.0);
      }}
      PHYS.x += PHYS.vx * dt;
      if (PHYS.x > 0.15 && PHYS.x < 0.55 && PHYS.grounded && PHYS.jumpCooldown <= 0) {{
        PHYS.vy = Math.sqrt(2 * g * 0.250);
        PHYS.grounded = false;
        PHYS.jumpCooldown = 0.85;
      }}
      targetL1 = PHYS.grounded ? 0.35 : -0.18;
      targetL2 = PHYS.grounded ? 0.45 : 0.94;
      targetPitch = -Math.min(0.14, PHYS.vx * 0.017);
      targetHeadYaw = 0;
      if (PHYS.x >= 1.85 && PHYS.grounded) {{ PHYS.demoPhase = 1; PHYS.phaseT = 0; }}
    }}
    else if (PHYS.demoPhase === 1) {{
      // Phase 1: 3x 42mm Yellow Speed Bumps — REAL wheel-on-ground active leg suspension compliance (ZERO fake jumping!)
      document.getElementById('val-act').textContent = '2/7 减速带悬架碾压';
      PHYS.vx += (2.15 - PHYS.vx) * Math.min(1, dt * 6.0);
      PHYS.x += PHYS.vx * dt;
      targetL1 = 0.30 + hG * 8.5;
      targetL2 = 0.50 - hG * 10.5;
      targetPitch = -0.04 + hG * 1.4;
      targetHeadYaw = 0;
      if (PHYS.x >= 3.85) {{ PHYS.demoPhase = 2; PHYS.phaseT = 0; }}
    }}
    else if (PHYS.demoPhase === 2) {{
      // Phase 2: Climb 150mm -> 300mm Granite Stairs (roll on each tread) + Smoothly Roll Down Exit Ramp
      document.getElementById('val-act').textContent = '3/7 翻越二级台阶';
      PHYS.vx += (1.75 - PHYS.vx) * Math.min(1, dt * 6.0);
      PHYS.x += PHYS.vx * dt;
      // Launch generously BEFORE Step 1 (4.30) & Step 2 (5.05) so robot is well above riser height before crossing!
      if (((PHYS.x > 3.72 && PHYS.x <= 4.16 && terrainHeightAt(PHYS.x, 0) < 0.08) ||
           (PHYS.x > 4.54 && PHYS.x <= 4.92 && terrainHeightAt(PHYS.x, 0) < 0.22)) &&
          PHYS.grounded && PHYS.jumpCooldown <= 0) {{
        PHYS.vy = 2.35; PHYS.vx = 1.75; PHYS.grounded = false; PHYS.jumpCooldown = 0.22;
      }}
      // Tuck legs cleanly while airborne (real Beni jump kinematics -> +30mm extra wheel clearance!)
      targetL1 = PHYS.grounded ? 0.32 : 0.52;
      targetL2 = PHYS.grounded ? 0.50 : 0.16;
      targetPitch = (PHYS.x > 6.0 && PHYS.x < 6.95) ? 0.22 : -0.05;
      targetHeadYaw = 0;
      if (PHYS.x >= 7.00 && PHYS.grounded) {{ PHYS.demoPhase = 3; PHYS.phaseT = 0; }}
    }}
    else if (PHYS.demoPhase === 3) {{
      // Phase 3: Crouch & 254mm Leap over 200mm Stone Barrier (7.65..7.92) -> cruise onto wide open far asphalt (x=11.45m)!
      document.getElementById('val-act').textContent = '4/7 蓄力飞跃 20cm 石墩';
      const tv = PHYS.x < 11.15 ? (PHYS.x < 8.30 ? 2.65 : 4.4) : 0.0;
      PHYS.vx += (tv - PHYS.vx) * Math.min(1, dt * (tv === 0 ? 8.0 : 5.5));
      PHYS.x += PHYS.vx * dt;
      const crouching = (PHYS.x > 6.96 && PHYS.x < 7.12 && PHYS.grounded);
      if (PHYS.x >= 7.12 && PHYS.x <= 7.42 && PHYS.grounded && PHYS.jumpCooldown <= 0) {{
        PHYS.vy = Math.sqrt(2 * g * 0.250); PHYS.vx = 2.65; PHYS.grounded = false; PHYS.jumpCooldown = 0.55;
      }}
      targetL1 = crouching ? 0.62 : (PHYS.grounded ? 0.34 : 0.56);
      targetL2 = crouching ? 0.08 : (PHYS.grounded ? 0.46 : 0.12);
      targetPitch = PHYS.grounded ? -0.06 : -0.10;
      targetHeadYaw = 0;
      if (PHYS.x >= 11.15 && Math.abs(PHYS.vx) <= 0.10 && PHYS.grounded) {{
        PHYS.vx = 0; PHYS.demoPhase = 4; PHYS.phaseT = 0;
      }}
    }}
    else if (PHYS.demoPhase === 4) {{
      // Phase 4: Standard Reverse (Head 0° Forward) on wide clear asphalt (11.4 -> 9.65m, strictly > 1.6m clear of barrier!)
      document.getElementById('val-act').textContent = '5/7 普通倒退';
      targetHeadYaw = 0;
      if (PHYS.x > 9.75) {{
        PHYS.vx = Math.max(-2.4, PHYS.vx - 5.5 * dt);
        targetPitch = 0.07;
        targetL1 = 0.26; targetL2 = 0.54;
      }} else {{
        PHYS.vx = Math.min(0, PHYS.vx + 9.0 * dt);
        targetPitch = 0;
        if (Math.abs(PHYS.vx) <= 0.08) {{ PHYS.vx = 0; PHYS.demoPhase = 5; PHYS.phaseT = 0; }}
      }}
      PHYS.x += PHYS.vx * dt;
    }}
    else if (PHYS.demoPhase === 5) {{
      // Phase 5: Forward Mini-Sprint burst (9.6 -> 11.85m) to set up 180° Head-Turned Reverse + Jump!
      document.getElementById('val-act').textContent = '6/7 前冲衔接';
      targetHeadYaw = 0;
      if (PHYS.x < 11.65) {{
        PHYS.vx = Math.min(4.6, PHYS.vx + 7.5 * dt);
        targetPitch = -0.10;
        targetL1 = 0.35; targetL2 = 0.45;
      }} else {{
        PHYS.vx = Math.max(0, PHYS.vx - 10.0 * dt);
        targetPitch = 0.04;
        if (PHYS.vx <= 0.08) {{ PHYS.vx = 0; PHYS.demoPhase = 6; PHYS.phaseT = 0; }}
      }}
      PHYS.x += PHYS.vx * dt;
    }}
    else if (PHYS.demoPhase === 6) {{
      // Phase 6: FIRST rotate head 180° completely in place -> THEN High-Speed 180° Reverse + Mid-Reverse 254mm Jump (strictly > 1.3m clear of barrier!)
      document.getElementById('val-act').textContent = '6/7 扭头180°倒退跳';
      if (PHYS.phaseT < 0.62) {{
        PHYS.vx = 0;
        targetHeadYaw = Math.PI;
      }} else if (PHYS.x > 9.55) {{
        targetHeadYaw = Math.PI;
        PHYS.vx = Math.max(-3.2, PHYS.vx - 6.8 * dt);
        if (PHYS.x < 10.95 && PHYS.x > 10.45 && PHYS.grounded && PHYS.jumpCooldown <= 0) {{
          PHYS.vy = Math.sqrt(2 * g * 0.250);
          PHYS.grounded = false;
          PHYS.jumpCooldown = 0.85;
        }}
        targetPitch = PHYS.grounded ? 0.08 : 0.13;
        targetL1 = PHYS.grounded ? 0.26 : -0.18;
        targetL2 = PHYS.grounded ? 0.54 : 0.94;
      }} else if (Math.abs(PHYS.vx) > 0.08 || !PHYS.grounded) {{
        targetHeadYaw = Math.PI;
        PHYS.vx = Math.min(0, PHYS.vx + 9.5 * dt);
        targetPitch = 0;
      }} else {{
        targetHeadYaw = 0;
        PHYS.vx = 0;
        if (Math.abs(PHYS.headYaw) < 0.10) {{ PHYS.demoPhase = 7; PHYS.phaseT = 0; }}
      }}
      PHYS.x += PHYS.vx * dt;
    }}
    else if (PHYS.demoPhase === 7) {{
      // Phase 7: Topple & Self-Recovery on completely clear asphalt (x ≈ 9.35m, >1.4m from barrier) -> Auto-Idle!
      document.getElementById('val-act').textContent = '7/7 倒地自主复原';
      PHYS.vx = 0;
      targetHeadYaw = 0;
      if (PHYS.phaseT < 0.70) {{
        const u = PHYS.phaseT / 0.70;
        targetPitch = 1.45 * Math.sin(u * Math.PI * 0.5);
        targetL1 = 0.30 + 0.55 * u; targetL2 = 0.50;
      }} else if (PHYS.phaseT < 1.25) {{
        targetPitch = 1.45; targetL1 = 1.80; targetL2 = -0.35;
      }} else if (PHYS.phaseT < 2.20) {{
        const u = (PHYS.phaseT - 1.25) / 0.95;
        targetPitch = 1.45 * (1 - u);
        targetL1 = 1.80 - 1.50 * u;
        targetL2 = -0.35 + 0.85 * u;
      }} else if (PHYS.phaseT < 2.75) {{
        targetPitch = 0; targetL1 = 0.30; targetL2 = 0.50;
      }} else {{
        finishActionToIdle();
      }}
    }}
  }}

  // World guardrails (horizontal collision guard runs AFTER vertical integration below!)
  if (envMode === 'street') {{
    PHYS.x = Math.max(-3.3, Math.min(12.6, PHYS.x));
  }} else if (envMode === 'studio') {{
    PHYS.x = Math.max(-0.9, Math.min(0.9, PHYS.x));
  }}

  // Auto-Aim Head Gimbal toward active scene actor!
  if (trackTarget && autoYaw && PHYS.action !== 'reverse_head') {{
    const worldAngle = Math.atan2(-(trackTarget.z - PHYS.z), trackTarget.x - PHYS.x);
    let rel = worldAngle - PHYS.yaw;
    while (rel > Math.PI) rel -= Math.PI * 2;
    while (rel < -Math.PI) rel += Math.PI * 2;
    targetHeadYaw = [rel,rel+2*Math.PI,rel-2*Math.PI].filter(v=>Math.abs(v)<=1.5*Math.PI).sort((a,b)=>Math.abs(a-PHYS.headYaw)-Math.abs(b-PHYS.headYaw))[0];
  }} else if (autoYaw && envMode === 'street' && PHYS.action === 'idle') {{
    targetHeadYaw = Math.sin(PHYS.t * 0.7) * 0.32;
  }}

  PHYS.jumpCooldown = Math.max(0, PHYS.jumpCooldown - dt);
  PHYS.l1 += (targetL1 - PHYS.l1) * Math.min(1, dt * 14);
  PHYS.l2 += (targetL2 - PHYS.l2) * Math.min(1, dt * 14);
  PHYS.pitch += (targetPitch - PHYS.pitch) * Math.min(1, dt * 11);

  const dyaw = THREE.MathUtils.clamp(targetHeadYaw,-1.5*Math.PI,1.5*Math.PI) - PHYS.headYaw;
  PHYS.headYaw += THREE.MathUtils.clamp(dyaw * Math.min(1, dt * 10), -5*dt, 5*dt);

  // 1) FIRST integrate vertical gravity & airborne jump trajectory so wheelBottomY reflects current-frame altitude!
  const legDrop = legVerticalDrop(PHYS.l1, PHYS.l2);
  if (!PHYS.grounded) {{
    PHYS.vy -= g * dt;
    PHYS.y += PHYS.vy * dt;
  }}

  // 2) THEN enforce HARD 3D Rigid-Body Horizontal Anti-Clipping Guard against tall barriers & risers!
  if (envMode === 'street') {{
    const cols = window.SCENE_STREET_COLLIDERS || window.STREET_COLLIDERS;
    const wheelBottomY = PHYS.y - legDrop;
    const halfLen = 0.115;
    if (cols && cols.features) {{
      for (const f of cols.features) {{
        if ((f.type === 'obstacle' || f.type === 'step') && f.h > 0.08 && PHYS.z >= f.y0 && PHYS.z <= f.y1) {{
          if (wheelBottomY < f.h - 0.03) {{
            if (PHYS.prevX <= f.x0 - halfLen + 0.01 && PHYS.x > f.x0 - halfLen) {{
              PHYS.x = f.x0 - halfLen;
              PHYS.vx = Math.min(0, PHYS.vx);
            }} else if (PHYS.prevX >= f.x1 + halfLen - 0.01 && PHYS.x < f.x1 + halfLen) {{
              PHYS.x = f.x1 + halfLen;
              PHYS.vx = Math.max(0, PHYS.vx);
            }}
          }}
        }}
      }}
    }}
  }}

  // 3) FINALLY resolve vertical landing contact at collision-resolved (PHYS.x, PHYS.z)!
  const groundH = terrainHeightAt(PHYS.x, PHYS.z);
  const minCenterY = groundH + legDrop * Math.max(0.35, Math.cos(PHYS.pitch));
  if (!PHYS.grounded) {{
    if (PHYS.y <= minCenterY) {{
      const impactV = Math.abs(PHYS.vy);
      if (impactV > 1.2) CAM_STAB.landingShock = Math.min(1.0, impactV * 0.35);
      PHYS.y = minCenterY;
      PHYS.vy = 0;
      PHYS.grounded = true;
    }}
  }} else {{
    PHYS.y = minCenterY;
  }}
  CAM_STAB.landingShock *= Math.pow(0.008, dt);

  // Wheel rolling kinematics
  PHYS.wheelAngle -= (PHYS.vx * dt) / wheelRadiusM();

  // Apply to articulated FreeCAD hierarchy
  if (beniContainer) {{
    beniContainer.position.set(PHYS.x, PHYS.y, PHYS.z);
    beniContainer.rotation.set(PHYS.roll, PHYS.yaw, PHYS.pitch);
  }}
  Assembly.articulate();
  Assembly.refresh();

  // Full-time smooth external camera tracking across X, Y (stairs up/down!), and Z (turns!)
  const dx = PHYS.x - PHYS.prevX;
  const dz = PHYS.z - PHYS.prevZ;
  const dy = (groundH + legDrop) - PHYS.prevY;
  if (envMode === 'street' || envMode === 'coastal' || envMode === 'park') {{
    if (Math.abs(dx) > 1e-6) {{
      camera.position.x += dx;
      controls.target.x += dx;
    }}
    if (envMode === 'street' && Math.abs(dz) > 1e-6) {{
      camera.position.z += dz * 0.65;
      controls.target.z += dz;
    }}
    if (envMode === 'street' && Math.abs(dy) > 1e-6) {{
      const sDy = dy * Math.min(1, dt * 6.5);
      camera.position.y += sDy;
      controls.target.y += sDy;
      PHYS.prevY += sDy;
    }} else {{
      PHYS.prevY = groundH + legDrop;
    }}
  }} else {{
    PHYS.prevY = groundH + legDrop;
  }}
  PHYS.prevX = PHYS.x;
  PHYS.prevZ = PHYS.z;

  // ==================== REAL UNDERLYING MAIN CAMERA LINK + HYBRIDFLOW 3.0 ====================
  if (lensAnchor && pipCamera) {{
    beniContainer.updateMatrixWorld(true);
    lensAnchor.getWorldPosition(_vRawPos);
    lensAnchor.getWorldQuaternion(_qRaw);

    // Extract raw chassis-coupled pitch for verification comparison
    _eTmp.setFromQuaternion(_qRaw, 'YXZ');
    CAM_STAB.rawPitchDeg = THREE.MathUtils.radToDeg(_eTmp.x);

    if (!CAM_STAB.initialized) {{
      CAM_STAB.pos.copy(_vRawPos);
      CAM_STAB.quat.copy(_qRaw);
      CAM_STAB.initialized = true;
    }}

    // Compute desired stabilized target orientation (horizon-leveled, smooth gimbal look-at!)
    if (trackTarget && autoYaw) {{
      _mLook.lookAt(_vRawPos, trackTarget, _vUp);
      _qTarget.setFromRotationMatrix(_mLook);
    }} else {{
      // Horizon-leveled forward vector along exact Head_Yaw_Group world heading (+gentle +6° upward tilt like real low-height Beni camera!)
      const worldHeadYaw = PHYS.yaw + PHYS.headYaw;
      _vFwd.set(Math.cos(worldHeadYaw), 0.11, -Math.sin(worldHeadYaw)).normalize();
      _vLookPt.copy(_vRawPos).add(_vFwd);
      _mLook.lookAt(_vRawPos, _vLookPt, _vUp);
      _qTarget.setFromRotationMatrix(_mLook);
    }}

    // Authentic Fall / Impact Shock blending: normal motion is buttery-smooth; real falls tilt the camera!
    const fallBlend = Math.max(0, Math.min(1, (Math.abs(PHYS.pitch) - 0.32) / 0.75));
    if (fallBlend > 0.01) {{
      _qTarget.slerp(_qRaw, fallBlend * 0.92);
    }}

    if (stabOn) {{
      // HybridFlow 3.0 EIS: eliminate micro-bounce/breathing vertically while following true jumps/stairs
      const yAlpha = 1 - Math.exp(-dt * (PHYS.grounded ? 4.2 : 12.0));
      CAM_STAB.pos.x = _vRawPos.x;
      CAM_STAB.pos.z = _vRawPos.z;
      CAM_STAB.pos.y += (_vRawPos.y - CAM_STAB.pos.y) * yAlpha;
      // Add subtle authentic landing shock thump on hard drop
      const shockY = -CAM_STAB.landingShock * 0.018 * Math.sin(PHYS.t * 42);
      pipCamera.position.set(CAM_STAB.pos.x, CAM_STAB.pos.y + shockY, CAM_STAB.pos.z);

      const qAlpha = 1 - Math.exp(-dt * (fallBlend > 0.1 ? 12.0 : 7.5));
      CAM_STAB.quat.slerp(_qTarget, qAlpha);
      const extra = Math.max(0, THREE.MathUtils.degToRad(77.5)-Math.atan(Math.tan(THREE.MathUtils.degToRad(pipCamera.fov/2))*Math.hypot(pipCamera.aspect,1)));
      pipCamera.quaternion.copy(_qRaw).rotateTowards(CAM_STAB.quat, Math.min(extra, THREE.MathUtils.degToRad(20)));
    }} else {{
      // RAW unstabilized chassis-mounted camera (directly exposes every pitch/breath/bump oscillation)
      pipCamera.position.copy(_vRawPos);
      pipCamera.quaternion.copy(_qRaw);
      CAM_STAB.pos.copy(_vRawPos);
      CAM_STAB.quat.copy(_qRaw);
    }}

    _eTmp.setFromQuaternion(pipCamera.quaternion, 'YXZ');
    CAM_STAB.stabPitchDeg = THREE.MathUtils.radToDeg(_eTmp.x);
  }}

  // Subtle neutral eye breathing
  eyeMats.forEach(m=>{{m.emissiveIntensity=.42;}});

  // Update Simplified Bottom-Left Telemetry HUD & Top-Right Main Cam Readout
  const spd = Math.abs(PHYS.vx);
  const signStr = PHYS.vx < -0.05 ? '-' : '';
  const kmh = (spd * 3.6).toFixed(1);
  const yawDeg = Math.round(THREE.MathUtils.radToDeg(PHYS.headYaw));
  document.getElementById('hud-speed').textContent = `${{signStr}}${{spd.toFixed(1)}} m/s · ${{signStr}}${{kmh}} km/h`;
  document.getElementById('hud-height').textContent=Math.round(Math.max(0,PHYS.y-minCenterY)*1000)+' mm';
  document.getElementById('hud-joints').textContent = `${{Math.round(THREE.MathUtils.radToDeg(PHYS.l1))}}° / ${{Math.round(THREE.MathUtils.radToDeg(PHYS.l2))}}° / ${{yawDeg}}°`;
  if (autoYaw || PHYS.action === 'reverse_head') {{
    document.getElementById('val-yaw').textContent = yawDeg + '°';
  }}
  document.getElementById('pip-yaw').textContent = `YAW ${{yawDeg}}° · H ${{Math.round((pipCamera ? pipCamera.position.y : 0.18) * 1000)}}mm`;
}}

function renderFrameOnly() {{
  if (activeTab !== '3d' || !renderer || !scene || !camera) return;
  const canvas = renderer.domElement;
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  Assembly.touch();
  renderer.setScissorTest(false);
  renderer.setViewport(0, 0, w, h);
  renderer.render(scene, camera);
  Assembly.rendered();

  // Live Top-Right Real OV50H Main Camera Scissor Pass (active in all 5 real scenes; hidden in pure CAD studio!)
  const pipEl = document.getElementById('pip-frame');
  if (envMode !== 'studio' && pipEl && pipEl.classList.contains('visible') && pipCamera && lensAnchor) {{
    const cRect = canvas.getBoundingClientRect();
    const pRect = pipEl.getBoundingClientRect();
    if (pRect.width > 10 && pRect.height > 10) {{
      const px = Math.round(pRect.left - cRect.left) + 2;
      const pw = Math.round(pRect.width) - 4;
      const ph = Math.round(pRect.height) - 4;
      const py = Math.round(cRect.bottom - pRect.bottom) + 2; // WebGL Y is bottom-up!

      if (Math.abs(pipCamera.aspect - pw / ph) > 0.01) {{
        pipCamera.aspect = pw / ph;
        pipCamera.updateProjectionMatrix();
      }}
      if (fovCone) fovCone.visible = false;
      renderer.setScissorTest(true);
      renderer.setScissor(px, py, pw, ph);
      renderer.setViewport(px, py, pw, ph);
      renderer.clearDepth();
      const wasVisible=beniContainer.visible;
      beniContainer.visible=false;
      try {{renderer.render(scene,pipCamera)}} finally {{beniContainer.visible=wasVisible}}
      renderer.setScissorTest(false);
      if (fovCone) fovCone.visible = fovConeVisible;
    }}
  }}
}}

function animate() {{
  requestAnimationFrame(animate);
  if (activeTab !== '3d') return;

  if(filmViewer.open){{clock.getDelta();return;}}
  const dt=Math.min(.13,clock.getDelta());
  stepPhysics(dt);
  controls.update();
  enforceCameraBounds();
  if(Assembly.wantsFrame())renderFrameOnly();
}}

function onResize() {{
  if (!renderer || !camera) return;
  const c = document.getElementById('viewport-3d');
  if (!c || c.clientWidth === 0) return;
  camera.aspect = c.clientWidth / c.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(c.clientWidth,c.clientHeight);
  Assembly.refresh();
}}

// Read-only Formal Verification & Demo Scripting Probe
window.__BENI_VERIFY__ = {{
  getState: () => {{
    const isLoaded = document.getElementById('loading-overlay').style.display === 'none';
    if (!isLoaded || !camera || !controls) return {{ loaded: false }};
    camera.updateMatrixWorld();
    const pos = new THREE.Vector3(PHYS.x, PHYS.y, PHYS.z);
    const ndc = pos.clone().project(camera);
    const camGroundH = terrainHeightAt(camera.position.x, camera.position.z);
    const dist = camera.position.distanceTo(pos);
    const pipRect = document.getElementById('pip-frame').getBoundingClientRect();
    const vpRect = document.getElementById('viewport-3d').getBoundingClientRect();
    const activeEnvGrp = envGroups[envMode];
    // Mathematical rigid-body obstacle clipping probe (checks stone barrier & vertical stair faces!)
    let clippingObstacle = false;
    if (envMode === 'street') {{
      const cols = window.SCENE_STREET_COLLIDERS || window.STREET_COLLIDERS;
      const wBot = PHYS.y - legVerticalDrop(PHYS.l1, PHYS.l2);
      if (cols && cols.features) {{
        for (const f of cols.features) {{
          if (f.type === 'obstacle' && PHYS.x + 0.08 > f.x0 && PHYS.x - 0.08 < f.x1 && wBot < f.h - 0.03) {{
            clippingObstacle = true;
          }}
        }}
      }}
    }}
    return {{
      loaded: isLoaded,
      envReady: envLoaded[envMode] === true,
      activeTab, envMode, wheelType, shellOpacity, xrayMode, camZoom, stabOn,
      cadEdgesOn, isolateMode, sliceAxis, sliceMm, femMode,
      femMeshCount: (femOverlays['1g'].length + femOverlays['25g'].length),
      clippingObstacle,
      partCount: partNodes.size,
      jointsReady: Object.fromEntries(Object.entries(joints).map(([k, v]) => [k, !!v])),
      activeEnvMeshCount: activeEnvGrp ? activeEnvGrp.children.length : 0,
      streetVisible: envGroups.street ? envGroups.street.visible : false,
      streetMeshCount: envGroups.street ? envGroups.street.children.length : 0,
      pip: {{
        visible: pipRect.width > 100 && pipRect.height > 60,
        top: Math.round(pipRect.top),
        rightGap: Math.round(vpRect.right - pipRect.right),
        width: Math.round(pipRect.width),
        height: Math.round(pipRect.height),
        vpAreaPct: +((pipRect.width * pipRect.height) / Math.max(1, vpRect.width * vpRect.height) * 100).toFixed(2),
        rawPitchDeg: +CAM_STAB.rawPitchDeg.toFixed(3),
        stabPitchDeg: +CAM_STAB.stabPitchDeg.toFixed(3),
        camY: +(pipCamera ? pipCamera.position.y : 0).toFixed(3),
      }},
      phys: {{ action: PHYS.action, t: +PHYS.t.toFixed(3), x: +PHYS.x.toFixed(3), y: +PHYS.y.toFixed(3), z: +PHYS.z.toFixed(3), vx: +PHYS.vx.toFixed(3), pitchDeg: +(PHYS.pitch * 180 / Math.PI).toFixed(2), headYawDeg: +(PHYS.headYaw * 180 / Math.PI).toFixed(1), grounded: PHYS.grounded }},
      camera: {{ x: +camera.position.x.toFixed(3), y: +camera.position.y.toFixed(3), z: +camera.position.z.toFixed(3), dist: +dist.toFixed(3), aboveGround: +(camera.position.y - camGroundH).toFixed(3) }},
      ndc: {{ x: +ndc.x.toFixed(3), y: +ndc.y.toFixed(3), z: +ndc.z.toFixed(3) }},
      inFrustum: Math.abs(ndc.x) <= 0.96 && Math.abs(ndc.y) <= 0.96 && ndc.z >= -1.0 && ndc.z <= 1.0 && dist >= 0.12 && dist <= 22.0
    }};
  }},
  stepSim: (dtSec, steps) => {{
    for (let i = 0; i < steps; i++) {{
      stepPhysics(dtSec);
      controls.update();
      enforceCameraBounds();
    }}
  }},
  setOrbitPose: (camX, camY, camZ, tgtX, tgtY, tgtZ) => {{
    camera.position.set(camX, camY, camZ);
    controls.target.set(tgtX, tgtY, tgtZ);
    controls.update();
    enforceCameraBounds();
  }},
  setCadEdges: (on) => {{ setCadEdges(on); return cadEdgesOn; }},
  isolatePreset: (k) => {{ isolatePreset(k); return isolateMode; }},
  exitIsolate: () => {{ exitIsolate(); return isolateMode; }},
  setSlice: (axis, mm) => {{ setSliceAxis(axis); if (axis !== 'off' && mm !== undefined) setSlicePos(mm); return {{ sliceAxis, sliceMm }}; }},
  setFemMode: (m) => {{ setFemMode(m); return femMode; }},
  renderNow: () => {{
    renderFrameOnly();
    return true;
  }}
}};

window.addEventListener('DOMContentLoaded', init3D);
</script>
</body>
</html>
"""

with open(OUT_HTML, "w", encoding="utf-8") as f:
    f.write(html_doc)

print(f"BUILT_FULL_APP_V3_OK: {OUT_HTML} ({os.path.getsize(OUT_HTML)} bytes, {len(data['modules'])} modules, {row_count} rows, {media_count} media)")
