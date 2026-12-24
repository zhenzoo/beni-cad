---
doc_type: PLAN
doc_id: PLAN-002
title: Beni 4K 工程样机级全模块规格书/BOM、可制造 FreeCAD SSOT 重构与静力学 FEM 体检计划
status: superseded
url: ""
purpose: 接续 PLAN-001（Stage 1–16 已全部交付），将 Mondo Robotics Beni（LZA5211）从视觉展示模型推进至可 3D 打印/CNC 制造与真实装调的工程样机级 FreeCAD SSOT、全模块产品规格书+BOM 及 CalculiX 3D 静力学/连通性体检闭环。（已于 2026-12-11 接续至 docs/PLAN-003-beni-4k-internal-stacking-and-fv.md）
owns:
  - Stage 17–20 工程样机深化全流程、DFM/DFA 规范、CalculiX FEM 静力学门禁与双标签 HTML 升级
does_not_own:
  - Stage 1–16 历史交付记录（留存 docs/PLAN-001-beni-4k-cad-and-spec-html.md）
read_when:
  - 执行、恢复、审阅或验收 Beni 工程样机化 Stage 17–20 时
last_reviewed: 2026-11-29
---

# PLAN-002 · Beni 4K 工程样机级规格书/BOM、可制造 FreeCAD 重构与静力学 FEM 体检

> 接续自 [PLAN-001-beni-4k-cad-and-spec-html.md](PLAN-001-beni-4k-cad-and-spec-html.md)（Stage 1–16 全部完成）。

## §0 目标、输入与恢复点

- **目标**：把 Beni 4K Camera Robot（`LZA5211` / `LZ100`）推进到**可制造（SLA/FDM/CNC）、真实紧固零悬空、带真实工程材料密度且通过 3D 静力学重力/冲击 FEM 验收**的工程样机级 FreeCAD SSOT，并同步交付含**全模块「规格参数→功能→功能指标→技术方案」与完整零件明细表（BOM）**及**工程样机结构体检看板**的双标签离线 HTML。
- **2026-11-29 主人要求与已定工程决策（原子保真）**：
  1. **全模块产品规格书与完整 BOM**：覆盖整机**全部模块**（不遗漏辅件/传感器/线束/标准件），每模块按「产品属性（规格参数 → 功能 → 功能指标）→ 技术方案 → 零件明细表 BOM」分层表述，风格简洁完整如 `text-links`，多源链接完整可点，真实未知项留空不编造。
  2. **按真实拆解与工程壳体范式逆推堆叠/走线/装联**：吸收 `kpopRC` 拆解视频与 `open_ineb`/`Open-Beni`/FCC 证据，并直接对标参考工程壳体 `底壳_1112.stp` 与 `上盖_1112.stp` 的工业结构做法——壁厚 `2.0–2.5 mm`、壳间止口（`1.0×1.8 mm`，`0.20 mm` 装配间隙）、网格加强筋（`1.2–1.5 mm`）、拉螺栓柱+外沉头孔+导角、滚花热熔铜螺母嵌件、实体螺钉锁固、PCB 铜柱/定位销、轴承压座与线槽卡扣。
  3. **紧固件标准化选型（主人授权自主拍板并记录）**：
     - **主承力/传动结构**：`M2.5` 304 不锈钢内六角螺钉（ISO 4762/7380）+ `M2.5×4.5×OD3.8 mm` 滚花热熔铜螺母（柱外径 `Ø6.8 mm`、沉头 `Ø5.2 mm`）。
     - **外壳合模与主电路板**：`M2` 螺钉 + `M2×4.0×OD3.2 mm` 滚花热熔铜螺母（对标 `底壳_1112.stp` 实测 9 颗 `Ø3.2×4.8 mm` 嵌件；柱外径 `Ø5.6–6.0 mm`、沉头 `Ø4.4 mm`）。
     - **微型光学/灯板/腿部电调板**：`M1.6` 螺钉 + `Ø1.36 mm` 底孔/微型铜螺母（对标参考壳体实测 `Ø1.36 mm` 柱孔）。
     - **头部外设耳座**：`M4×6×OD6.0 mm` 滚花热熔铜螺母（完全兼容 MakerWorld 开源替换耳与运动相机挂架）。
  4. **FreeCAD 材料属性、全量实体连通性/干涉检查与 1G/2.5G 静力学 FEM 仿真**：
     - 每个 FreeCAD 零件绑定真实工程材料（`PC+ABS`、`PA6-GF30`、`6061-T6 Al`、`304 SS`、`H59 Brass`、`FR-4`、`NMC 18650`、`Silicone/TPU`、`Optical Glass`）的密度、弹性模量 $E$、屈服强度 $\sigma_y$、泊松比 $\nu$ 与工艺。
     - 运行全自动 `scripts/cad_structural_lint.py`：① B-Rep 封闭有效性 + N×N 实体非预期干涉校验；② 地面→轮组→小腿→大腿→主骨架→电路/电池/外壳→云台头部 **100% 连通图校验（0 悬空件）**；③ 质量与质心对照 `Open-Beni` URDF `1.8 kg` 复核；④ 调用 FreeCAD 1.1.4 内置 **Gmsh + CalculiX (`ccx.exe`)** 跑真实 3D 实体 1G 静置重力 + 2.5G 跳跃落地静力学 FEM，输出最大位移、峰值 von Mises 应力与最低安全系数（目标 `SF >= 2.0`），若存在薄弱区即回改 CAD 加强筋/壁厚直至全绿。
  5. **交付物**：工程样机级 FreeCAD SSOT（`cad/beni_assembly.FCStd`、`.step`、可制造分件 STEP）+ 升级版双标签 HTML（`web/index.html`，保留已认可平面杂志极简风、纯黑哑光工程台与 5 大实景 15% 实时主摄，升级高清高保真样机模型、全模块规格书/BOM 与结构 FEM 体检报告）。
- **当前恢复点**：Stage 17–24 全部验收通过并交付（82 件有效单实体 FreeCAD SSOT + 12/12 生产件 `solids==1` + 0 浮空 + 22/22 零干涉 + 7/7 CalculiX 3D FEM 与 1.85 MB 真实应力云图网格 + 25/25 机械验证闸与 3/3 `--selftest` 全绿）；等待主人审阅新版 `web/index.html` 实机效果并确认是否提交本轮升级至 `main`。

## §1 未来 24 小时执行计划（2026-12-03 00:06 上海时间）

✅ Stage 17–20｜已完成：参考壳体测绘与四级紧固标准化、10 模块规格书与 54 项 1816.0 g 工程 BOM、79 件初版可制造 FreeCAD SSOT、7/7 CalculiX 3D FEM 全绿与 24/24 验证闸通过（实际 2026-11-29 12:12）

✅ **⭐ Stage 21｜已完成：对标 `底壳_1112.stp` 工业密度的 6 大单实体结构件精雕与 82 件 FreeCAD SSOT 重建（满腔筋格、柱脚四向三角肋、弹性卡扣、电池快拆锁扣、髋部偏心张紧惰轮、三角桁架减重窗、关键圆角倒角与 12/12 `solids==1`）（实际 2026-12-02 23:44）**

✅ **⭐ Stage 22｜已完成：强门禁 CAD Lint（12/12 生产件强制 `solids==1`、0 浮空、22/22 零干涉、7/7 CalculiX 3D FEM `SF >= 120.8×`）与 7 组真实四面体表面应力云图网格导出（`web/assets/models/fem_heatmap_bundle.js`，1.85 MB）（实际 2026-12-02 23:49）**

✅ **⭐ Stage 23｜已完成：`web/index.html` 3D 工程检视全面升级（CAD 工程边线 + 6 大单件内腔孤立检视与任意零件孤立 + 实时 X/Y/Z 剖切面滑块 + 1G/2.5G CalculiX 3D von Mises 应力云图与科学色标图例）（实际 2026-12-03 00:05）**

✅ **⭐ Stage 24｜已完成：25/25 Formal Verification 机械验证闸（新增 `G14_cad_engineering_viewer_modes` 与 `G13` 单实体门禁）+ 3/3 `--selftest` 负例全捕获 + 6 张实拍内腔/剖切/3D云图截图目视复核与 3 处细节打磨收口（实际 2026-12-03 00:06）**

⏸ 24 小时外候选：注塑拔模角 1.5° 全曲面模具分型分析与电子原理图 KiCad 工程生成（下次重排时重评）

## §2 执行回执（追加记录）

- 2026-11-29 11:29｜建立接续计划 `PLAN-002`；完成 `底壳_1112.stp` / `上盖_1112.stp` 全量特征测绘、FreeCAD `gmsh` + `ccx` 有限元环境确认及 M2.5/M2/M1.6/M4 样机紧固标准拍板，启动 Stage 18。
- 2026-11-29 11:47｜按主人要求初始化 `beni-4k-cad` Git 仓库（`main` 分支，`zhenzoo` 身份）并以 4 笔逻辑 commit 完成现有文件快照（`723d71c`..`2958c85`，未推送）。
- 2026-11-29 12:12｜Stage 18–20 全部验收交付：79 件工程样机 FreeCAD SSOT（0 浮空、20/20 零干涉）、12 份制造分件 STEP、10 模块规格书 + 54 项 1816.0 g 工程 BOM、7/7 CalculiX 3D 静力学 FEM 全绿与 24/24 Formal Verification 机械闸 + 3/3 `--selftest` 全部通过。
- 2026-12-02 23:20｜主人批准 1+2 深度工业化升级方案，扩编 Stage 21–24 并正式启动 Stage 21。
- 2026-12-03 00:06｜Stage 21–24 全部收口交付（提前 59 分钟）：新建 `cad/dfm_lib.py`，将 6 大核心结构件精雕至 `Front_Torso_Shell` 735 面、`Head_Lower_Shell` 602 面、`Main_Structural_Frame` 586 面、`Head_Upper_Shell` 485 面、`Rear_Service_Cover` 407 面、`Thigh_Outer_Shell_Left` 229 面、`Thigh_Service_Cover_Left` 210 面，并新增 `Battery_QuickRelease_Latch` 与 `Hip_Belt_Tensioner_Left/Right`（总零件 79→82 件）；12/12 生产件全单实体（`solids==1`）、0 无效、0 浮空、22/22 干涉 0.000 mm³、7/7 CalculiX 3D FEM 通过并导出 `fem_heatmap_bundle.js`（1.85 MB）；`web/index.html` 上线 CAD 工程边线、单件内腔检视、实时三轴剖切与 CalculiX 3D 应力云图，25/25 机械闸 + 3/3 `--selftest` + 实拍目视复核全绿。
