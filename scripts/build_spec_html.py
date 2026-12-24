import json
import os
import html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_JSON = os.path.join(ROOT, "reference", "beni_spec_ssot.json")
OUT_HTML = os.path.join(ROOT, "web", "index.html")

with open(SPEC_JSON, "r", encoding="utf-8") as f:
    data = json.load(f)

# Verify every referenced local media file exists
missing = []
media_count = 0
row_count = 0
for mod in data["modules"]:
    for row in mod["rows"]:
        row_count += 1
        for m in row.get("media", []):
            media_count += 1
            p = os.path.join(ROOT, "web", m["src"].replace("/", os.sep))
            if not os.path.exists(p):
                missing.append(m["src"])

if missing:
    raise FileNotFoundError(f"Missing embedded media files: {missing}")

# Build sidebar quick-nav for spec modules
mod_nav_html = []
for idx, mod in enumerate(data["modules"], 1):
    mod_nav_html.append(
        f'<a class="mod-nav-item" href="#mod-{mod["id"]}" data-mod="{mod["id"]}">'
        f'<span class="mod-dot" style="background:{mod["accent"]}"></span>'
        f'<span>{idx}. {html.escape(mod["name"])}</span>'
        f'<span class="mod-count">{len(mod["rows"])}</span>'
        f'</a>'
    )

# Build 4-column spec table with rowspan merged Module cells
table_rows_html = []
for m_idx, mod in enumerate(data["modules"], 1):
    rows = mod["rows"]
    span = len(rows)
    accent = mod["accent"]
    for r_idx, row in enumerate(rows):
        tr_attrs = f' id="mod-{mod["id"]}"' if r_idx == 0 else ""
        tr_cls = "mod-start-row" if r_idx == 0 else "mod-cont-row"
        parts = [f'<tr class="{tr_cls}" data-mod="{mod["id"]}" data-search="{html.escape((mod["name"]+" "+row["item"]+" "+row["spec"]).lower())}"{tr_attrs}>']

        if r_idx == 0:
            parts.append(
                f'<td class="col-module" rowspan="{span}" style="border-left:5px solid {accent};">'
                f'<div class="mod-sticky">'
                f'<div class="mod-badge" style="background:{accent}18;color:{accent};border:1px solid {accent}40;">0{m_idx}</div>'
                f'<div class="mod-title">{html.escape(mod["name"])}</div>'
                f'<div class="mod-sub">{html.escape(mod["subtitle"])}</div>'
                f'</div></td>'
            )

        parts.append(f'<td class="col-item">{html.escape(row["item"])}</td>')

        spec_txt = row["spec"].strip()
        if spec_txt:
            parts.append(f'<td class="col-spec">{html.escape(spec_txt)}</td>')
        else:
            # User rule: leave completely blank if genuinely unverified
            parts.append('<td class="col-spec col-empty"></td>')

        # Column 4: clickable links + embedded evidence stills/GIFs
        src_links = []
        for s in row.get("sources", []):
            src_links.append(
                f'<a class="src-link" href="{html.escape(s["url"])}" target="_blank" rel="noopener noreferrer">'
                f'<span class="src-icon">↗</span>{html.escape(s["label"])}</a>'
            )
        media_cards = []
        for m in row.get("media", []):
            is_gif = m["type"] == "gif"
            badge = '<span class="media-badge gif">GIF 动图</span>' if is_gif else '<span class="media-badge">实证图</span>'
            media_cards.append(
                f'<figure class="ev-card" onclick="openLightbox(\'{html.escape(m["src"])}\', \'{html.escape(m["caption"])}\')">'
                f'{badge}'
                f'<img src="{html.escape(m["src"])}" alt="{html.escape(m["caption"])}" loading="lazy" />'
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

html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Mondo Robotics Beni 4K (LZA5211) — FreeCAD 1:1 装配与模块规格书</title>
<style>
  :root {{
    --bg: #f4f6f9;
    --surface: #ffffff;
    --surface-2: #f8fafc;
    --sidebar: #0f172a;
    --sidebar-2: #1e293b;
    --border: #dde3ec;
    --text: #0f172a;
    --text-muted: #475569;
    --accent: #2563eb;
    --accent-soft: #eff6ff;
    --radius: 10px;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ height: 100%; font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", system-ui, sans-serif; background: var(--bg); color: var(--text); overflow: hidden; }}

  .app {{ display: flex; height: 100vh; width: 100vw; }}

  /* Left Sidebar */
  .sidebar {{
    width: 300px; min-width: 280px; background: var(--sidebar); color: #e2e8f0;
    display: flex; flex-direction: column; border-right: 1px solid #1e293b; z-index: 20;
  }}
  .brand {{ padding: 18px 18px 14px; border-bottom: 1px solid #1e293b; }}
  .brand-kicker {{ font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: #38bdf8; font-weight: 700; }}
  .brand-title {{ font-size: 18px; font-weight: 700; color: #fff; margin-top: 4px; }}
  .brand-meta {{ font-size: 12px; color: #94a3b8; margin-top: 4px; }}

  /* Top-left 2-Tab Switcher (User Requirement) */
  .tab-bar {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 6px; padding: 12px 14px;
    background: #0b1222; border-bottom: 1px solid #1e293b;
  }}
  .tab-btn {{
    appearance: none; border: 1px solid #334155; background: #1e293b; color: #cbd5e1;
    padding: 10px 8px; border-radius: 8px; font-size: 13px; font-weight: 600;
    cursor: pointer; transition: all .15s ease; text-align: center;
  }}
  .tab-btn:hover {{ background: #293548; color: #fff; }}
  .tab-btn.active {{
    background: #2563eb; border-color: #3b82f6; color: #fff;
    box-shadow: 0 4px 14px rgba(37,99,235,.35);
  }}

  .sidebar-body {{ flex: 1; overflow-y: auto; padding: 14px; }}
  .sidebar-panel {{ display: none; }}
  .sidebar-panel.active {{ display: block; }}

  .sec-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: .08em; color: #64748b; font-weight: 700; margin: 12px 0 8px; }}
  .sec-label:first-child {{ margin-top: 2px; }}

  .search-box {{
    width: 100%; padding: 9px 12px; border-radius: 8px; border: 1px solid #334155;
    background: #1e293b; color: #f8fafc; font-size: 13px; outline: none; margin-bottom: 10px;
  }}
  .search-box:focus {{ border-color: #38bdf8; }}

  .mod-nav-item {{
    display: flex; align-items: center; gap: 9px; padding: 9px 10px; border-radius: 8px;
    color: #cbd5e1; text-decoration: none; font-size: 13px; font-weight: 500; margin-bottom: 4px;
    transition: background .12s;
  }}
  .mod-nav-item:hover {{ background: #1e293b; color: #fff; }}
  .mod-dot {{ width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }}
  .mod-count {{ margin-left: auto; font-size: 11px; color: #94a3b8; background: #1e293b; padding: 1px 7px; border-radius: 10px; }}

  .summary-card {{
    background: #162033; border: 1px solid #26344b; border-radius: 8px; padding: 12px; margin-top: 14px; font-size: 12.5px; line-height: 1.65; color: #cbd5e1;
  }}
  .summary-card strong {{ color: #f8fafc; }}

  /* Main Area */
  .main {{ flex: 1; height: 100vh; overflow: hidden; position: relative; display: flex; flex-direction: column; }}
  .view {{ display: none; flex: 1; height: 100%; overflow: hidden; }}
  .view.active {{ display: flex; flex-direction: column; }}

  /* Page 2: Spec Sheet */
  .spec-header {{
    background: var(--surface); border-bottom: 1px solid var(--border);
    padding: 18px 28px; display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-shrink: 0;
  }}
  .spec-header h1 {{ font-size: 22px; font-weight: 800; color: #0f172a; letter-spacing: -0.01em; }}
  .spec-header p {{ font-size: 13.5px; color: var(--text-muted); margin-top: 3px; }}
  .spec-pills {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .pill {{ font-size: 12.5px; font-weight: 600; padding: 5px 11px; border-radius: 999px; background: #eef2ff; color: #1d4ed8; border: 1px solid #c7d2fe; }}

  .spec-scroll {{ flex: 1; overflow-y: auto; padding: 22px 28px 60px; }}

  table.spec-table {{
    width: 100%; border-collapse: separate; border-spacing: 0; background: var(--surface);
    border: 1px solid var(--border); border-radius: 12px; overflow: hidden;
    box-shadow: 0 2px 12px rgba(15,23,42,.05);
  }}
  .spec-table thead th {{
    position: sticky; top: 0; z-index: 10; background: #0f172a; color: #f8fafc;
    font-size: 14px; font-weight: 700; text-align: left; padding: 14px 16px;
    border-bottom: 2px solid #334155; letter-spacing: .02em;
  }}
  .spec-table th.th-mod {{ width: 15%; min-width: 165px; }}
  .spec-table th.th-item {{ width: 17%; min-width: 180px; }}
  .spec-table th.th-spec {{ width: 32%; min-width: 280px; }}
  .spec-table th.th-ev {{ width: 36%; min-width: 320px; }}

  .spec-table td {{
    padding: 15px 16px; vertical-align: top; border-bottom: 1px solid var(--border);
    border-right: 1px solid #edf1f7; font-size: 14.5px; line-height: 1.65;
  }}
  .spec-table td:last-child {{ border-right: none; }}
  .spec-table tr.mod-start-row td {{ border-top: 2px solid #cbd5e1; }}
  .spec-table tbody tr:first-child td {{ border-top: none; }}
  .spec-table tbody tr:hover td:not(.col-module) {{ background: #f8fafc; }}

  .col-module {{ background: #fbfcfe; }}
  .mod-sticky {{ position: sticky; top: 64px; }}
  .mod-badge {{ display: inline-block; font-size: 12px; font-weight: 800; padding: 2px 8px; border-radius: 6px; margin-bottom: 8px; }}
  .mod-title {{ font-size: 16.5px; font-weight: 800; color: #0f172a; line-height: 1.35; }}
  .mod-sub {{ font-size: 12px; color: #64748b; margin-top: 4px; font-weight: 500; }}

  .col-item {{ font-weight: 700; color: #1e293b; font-size: 14.5px; }}
  .col-spec {{ color: #0f172a; font-weight: 500; font-size: 14.5px; font-variant-numeric: tabular-nums; }}
  .col-empty {{ background: #fafbfd; }}

  .src-list {{ display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }}
  .src-link {{
    display: inline-flex; align-items: center; gap: 6px; color: #1d4ed8; text-decoration: none;
    font-size: 13.5px; font-weight: 600; line-height: 1.4;
  }}
  .src-link:hover {{ text-decoration: underline; color: #1e40af; }}
  .src-icon {{ font-size: 12px; opacity: .75; }}

  .ev-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(185px, 1fr)); gap: 10px; margin-top: 4px; }}
  .ev-card {{
    position: relative; border: 1px solid #dbe2ec; border-radius: 8px; overflow: hidden;
    background: #0f172a; cursor: zoom-in; transition: transform .14s, box-shadow .14s;
  }}
  .ev-card:hover {{ transform: translateY(-2px); box-shadow: 0 6px 18px rgba(15,23,42,.16); }}
  .ev-card img {{ width: 100%; height: 126px; object-fit: cover; display: block; background: #1e293b; }}
  .ev-card figcaption {{
    background: #ffffff; color: #334155; font-size: 12px; font-weight: 500;
    padding: 6px 8px; line-height: 1.35; border-top: 1px solid #e2e8f0;
  }}
  .media-badge {{
    position: absolute; top: 6px; left: 6px; font-size: 10.5px; font-weight: 700;
    padding: 2px 7px; border-radius: 4px; background: rgba(15,23,42,.78); color: #f8fafc; backdrop-filter: blur(4px);
  }}
  .media-badge.gif {{ background: #dc2626; color: #fff; }}

  /* Page 1: 3D Placeholder Banner (Stage 2-4 populates full FreeCAD assembly) */
  .stage3d-wrap {{
    flex: 1; display: flex; align-items: center; justify-content: center; padding: 32px;
    background: radial-gradient(circle at 30% 25%, #1e293b, #0b1120 75%); color: #e2e8f0;
  }}
  .stage3d-card {{
    max-width: 680px; background: rgba(15,23,42,.88); border: 1px solid #334155; border-radius: 16px;
    padding: 28px 32px; box-shadow: 0 20px 50px rgba(0,0,0,.45);
  }}
  .stage3d-card h2 {{ font-size: 21px; color: #fff; margin-bottom: 10px; }}
  .stage3d-card p {{ font-size: 14.5px; line-height: 1.7; color: #cbd5e1; margin-bottom: 14px; }}
  .stage3d-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }}
  .stage3d-stat {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 12px; }}
  .stage3d-stat .k {{ font-size: 12px; color: #94a3b8; }}
  .stage3d-stat .v {{ font-size: 16px; font-weight: 700; color: #38bdf8; margin-top: 3px; }}

  /* Lightbox */
  .lightbox {{
    display: none; position: fixed; inset: 0; background: rgba(2,6,23,.88); z-index: 100;
    align-items: center; justify-content: center; flex-direction: column; padding: 24px; cursor: zoom-out;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox img {{ max-width: 92vw; max-height: 82vh; border-radius: 10px; box-shadow: 0 18px 60px rgba(0,0,0,.6); background: #fff; }}
  .lightbox-cap {{ color: #f8fafc; font-size: 15px; font-weight: 600; margin-top: 14px; text-align: center; }}
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-kicker">Mondo Robotics · LZA5211</div>
      <div class="brand-title">Beni 4K Camera Robot</div>
      <div class="brand-meta">FreeCAD 1:1 SSOT &amp; 证据闭环规格书</div>
    </div>

    <nav class="tab-bar" aria-label="主页面切换">
      <button class="tab-btn" id="btn-tab-3d" onclick="switchTab('3d')">整机装配 3D</button>
      <button class="tab-btn active" id="btn-tab-spec" onclick="switchTab('spec')">模块规格书</button>
    </nav>

    <div class="sidebar-body">
      <div class="sidebar-panel" id="panel-3d">
        <div class="sec-label">3D 装配与物理仿真控制</div>
        <div class="summary-card">
          <strong>Stage 2–4 即将挂载</strong><br/>
          正在基于右侧已实证规格书与官方 URDF / 拆解数据，在 FreeCAD 1.1.4 中构建 1:1 整机内外结构与街景模型。<br/><br/>
          完成后将在此侧边栏激活：<br/>
          • 外壳透明度 / X-Ray / 爆炸视图<br/>
          • 子系统显隐 / 静音轮与越野轮切换<br/>
          • 跳跃 / 翻台阶 / 8 m/s 行走 / 过障 / 倒地自复原 / 拍摄与状态灯控制
        </div>
      </div>

      <div class="sidebar-panel active" id="panel-spec">
        <div class="sec-label">快速检索</div>
        <input class="search-box" id="spec-search" type="text" placeholder="搜模块、芯片、天线、尺寸..." oninput="filterSpec(this.value)" />

        <div class="sec-label">模块导航（{len(data["modules"])} 大系统）</div>
        {"".join(mod_nav_html)}

        <div class="summary-card">
          <strong>当前规格真源统计</strong><br/>
          • 模块分组：<strong>{len(data["modules"])} 大模块</strong><br/>
          • 规格与功能条目：<strong>{row_count} 项</strong><br/>
          • 内嵌实证图 / GIF：<strong>{media_count} 份</strong><br/>
          • 提示：点击任意图片或 GIF 可全屏放大查看细节。
        </div>
      </div>
    </div>
  </aside>

  <main class="main">
    <!-- TAB 1: 3D Assembly -->
    <section class="view" id="view-3d">
      <div class="stage3d-wrap">
        <div class="stage3d-card">
          <h2>整机 3D 装配与物理仿真页（Stage 2–4 构建中）</h2>
          <p>Stage 1 全源取证与规格书真源已冻结。下一步立即在 FreeCAD 1.1.4 中按 1:1 精确坐标（大腿 70 mm / 小腿 75 mm / 双目基线 60.07 mm / 4S 电池 63×51×75 mm / INPAQ 天线与同步带双轮足内构）完成整机与街景建模，并直接导入本页。</p>
          <div class="stage3d-grid">
            <div class="stage3d-stat"><div class="k">FreeCAD 内核</div><div class="v">1.1.4 无头已实测</div></div>
            <div class="stage3d-stat"><div class="k">整机运动链</div><div class="v">7 DOF · 8.0 m/s · 25.4 cm 跳</div></div>
            <div class="stage3d-stat"><div class="k">内部电子实证</div><div class="v">X5 + A350 + 7×ESC + IP2369</div></div>
            <div class="stage3d-stat"><div class="k">射频天线实证</div><div class="v">2×Wi-Fi FPC + BT + UWB 铜柱</div></div>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 2: Module Specification Table -->
    <section class="view active" id="view-spec">
      <header class="spec-header">
        <div>
          <h1>Mondo Robotics Beni（LZA5211）模块规格书</h1>
          <p>按硬件与功能系统分块汇总 · 每项直给确切参数/功能结论 · 右栏附可跳转原始链接与内嵌实拆帧 / FCC 工程图 / 实景 GIF 闭环</p>
        </div>
        <div class="spec-pills">
          <span class="pill">166 × 215 × 218 mm</span>
          <span class="pill">1.8 kg · 7 DOF</span>
          <span class="pill">28.8 km/h (8.0 m/s)</span>
          <span class="pill">FCC 2BXIE-LZA5211</span>
        </div>
      </header>

      <div class="spec-scroll" id="spec-scroll">
        <table class="spec-table">
          <thead>
            <tr>
              <th class="th-mod">模块</th>
              <th class="th-item">参数 / 功能点</th>
              <th class="th-spec">规格参数 / 功能定义</th>
              <th class="th-ev">数据来源与内嵌证据（点击图片放大）</th>
            </tr>
          </thead>
          <tbody id="spec-tbody">
            {"".join(table_rows_html)}
          </tbody>
        </table>
      </div>
    </section>
  </main>
</div>

<div class="lightbox" id="lightbox" onclick="closeLightbox()">
  <img id="lb-img" src="" alt="" />
  <div class="lightbox-cap" id="lb-cap"></div>
</div>

<script>
  function switchTab(tab) {{
    document.getElementById('btn-tab-3d').classList.toggle('active', tab === '3d');
    document.getElementById('btn-tab-spec').classList.toggle('active', tab === 'spec');
    document.getElementById('panel-3d').classList.toggle('active', tab === '3d');
    document.getElementById('panel-spec').classList.toggle('active', tab === 'spec');
    document.getElementById('view-3d').classList.toggle('active', tab === '3d');
    document.getElementById('view-spec').classList.toggle('active', tab === 'spec');
  }}

  function openLightbox(src, cap) {{
    document.getElementById('lb-img').src = src;
    document.getElementById('lb-cap').textContent = cap || '';
    document.getElementById('lightbox').classList.add('open');
  }}

  function closeLightbox() {{
    document.getElementById('lightbox').classList.remove('open');
  }}

  document.addEventListener('keydown', (e) => {{
    if (e.key === 'Escape') closeLightbox();
  }});

  function filterSpec(q) {{
    const term = (q || '').trim().toLowerCase();
    const rows = document.querySelectorAll('#spec-tbody tr');
    if (!term) {{
      rows.forEach(r => r.style.display = '');
      return;
    }}
    // Show entire module if any row matches to preserve rowspan integrity cleanly
    const matchedMods = new Set();
    rows.forEach(r => {{
      if ((r.dataset.search || '').includes(term)) matchedMods.add(r.dataset.mod);
    }});
    rows.forEach(r => {{
      r.style.display = matchedMods.has(r.dataset.mod) ? '' : 'none';
    }});
  }}
</script>
</body>
</html>
"""

with open(OUT_HTML, "w", encoding="utf-8") as f:
    f.write(html_doc)

print(f"BUILT_HTML_OK: {OUT_HTML} ({os.path.getsize(OUT_HTML)} bytes, {len(data['modules'])} modules, {row_count} rows, {media_count} embedded media)")
