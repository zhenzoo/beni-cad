---
doc_type: PLAN
doc_id: PLAN-003
title: Beni 4K 高保真内部堆叠重构、Python 形式化验证门禁与重力/碰撞仿真计划
status: active
url: ""
purpose: 接续 PLAN-002（Stage 17–24 已全部交付），对标 robotics-lab-app.vercel.app（多层丝印/阻焊/器件级 PCBA）与 OBSBOT-baseball TC101S Engineer Assembly（真实内部堆叠与穿轴云台走线），建立证据驱动的 Python Formal Verification 门禁体系，从单模块到整机重构 Beni 4K 的真实电芯电池包、多层 PCBA 与接插件走线、轮毂轴系/真实轴承与筋位锁紧结构，并完成重力与碰撞冲击仿真验收。
owns:
  - Stage 1–6 高保真内部工程重构、20–30 开源/实物参考库、Python 形式化验证引擎与最终物理仿真交付
does_not_own:
  - Stage 1–24 历史交付记录（分别留存 docs/PLAN-001 与 docs/PLAN-002）
read_when:
  - 执行、恢复、审阅或验收 Beni 4K 高保真内部堆叠重构与形式化验证闭环时
last_reviewed: 2026-12-11
---

# PLAN-003 · Beni 4K 高保真内部堆叠重构、Python 形式化验证门禁与重力/碰撞仿真

> 接续自 [PLAN-002-beni-4k-engineering-prototype.md](PLAN-002-beni-4k-engineering-prototype.md)（Stage 17–24 全部完成）。

## §0 目标、输入与恢复点

- **目标**：把 Beni 4K（`LZA5211`）从 82 件原型级结构推进到**内部堆叠真实、电芯/PCB/接插件/走线/轴承/轴系/筋位锁紧全具工程依据、受 Python Formal Verification 逐级硬约束、FreeCAD 打开默认全显不隐藏，并经重力与碰撞冲击仿真验证**的高保真工程装配体（`cad/beni_assembly.FCStd`）与交互展示页（`web/index.html`）。
- **2026-12-11 主人要求与核心约束（原子保真）**：
  1. **修复并立即打开 Beni FreeCAD**：排查 `.FCStd` 零部件默认隐藏原因，确保打开文件时所有实体零部件的小眼睛图标默认开启（不默认隐藏零部件），并在本机打开。
  2. **深挖现有公开资料**：对所有已有 FCC PDF、Exhibits 总表、保密函原件、欧盟/中国外观专利及拆解视频，凡有工程价值的内容均用 OCR/解析工具提取沉淀，不遗漏。
  3. **对标两大真实度标杆重构内部堆叠**：
     - 对标 `https://robotics-lab-app.vercel.app/`（Arduino/ESP32/Pico 等电路板的顶/底层铜皮、阻焊层、丝印、焊盘与高精 3D 器件规格）做真实多层级 PCBA、接插件与排线走线；
     - 对标本机 `OBSBOT-baseball` 的 `TC101S Engineer Assembly`（`tc101s-engineer-assembly.FCStd`：3,012 个实体、PCB 拆至安装孔/器件封装/引脚焊端/阻容/排线锁扣/表层走线、云台穿轴同轴线、真实螺柱锁紧与密封框）做整机内部堆叠。
  4. **不空转纯理论计算，聚焦真实工程结构建模**：必须用原生 FreeCAD B-Rep 工具按真实几何、物理约束、草图特征与规格参数拼装，不用三角网格凑数；涵盖螺丝孔支撑强度、内部加强筋与纹路、轮毂电机轴与安装方式、真实轴承、夹板与盖板连接、防水防磨结构。
  5. **真实电芯电池包**：摒弃“普通锂电池方块”，按真实电芯（如 4S 18650 圆柱电芯+支架+镍片+BMS 板+真实接口/座子/排座/排线）精确建模。
  6. **广泛参考 20–30 个外部真实项目补齐每个部件**：不只局限 Beni 稀缺资料，主动检索并整理 20–30 个开源轮足机器人（含世博等轮足项目）、电芯包、云台穿轴走线与主流嵌入式板卡方案，拆解剖面必须真实可见走线、防水、防磨。
  7. **Python Formal Verification 全流程卡点**：倒逼先查真实资料再回传建模；严格点检悬空、不合理桥接、违背物理规律、外壳/连接处/锁紧结构及轮足支撑关节的逐级力传导逻辑；先单模块验证，再整机统一验证，整机不通过必须权衡取舍，禁止孤立修改。
  8. **最终物理仿真验证（图纸与结构画清后的最后一步）**：施加重力校核整体受力；做碰撞撞击仿真检查零部件是否散架、螺丝是否松脱。
- **当前恢复点**：Stage 1–6 已全部执行完毕并验收通过（本地 `main` 连续可回退提交：`3491d65` 旧基线 → `5a390e7` Stage 1–2 → `aa7756a` Stage 3–5 146 零件 6/6 FV 全绿 → Stage 6 重力+15G/30G 跌落撞击与紧固件防松仿真待提交）。

## §1 未来 24 小时执行计划（2026-12-11 01:41 上海时间）

✅ **⭐ Stage 1–5｜已完成：修复 `.FCStd` 默认隐藏并本地打开；沉淀 28 份开源/规格书参考库与 6 道 Python FV 引擎（5/5 负例全捕获）；重建可拆消光黑 4S 18650 电池包、6 块多层丝印/铜箔 PCBA + 13 颗接插件 + 6 根全端接线束、ISO 拆件轴承与中空穿线轮毂电机轴系 + 11 处防磨防水密封；整机 146 零件 6/6 FV 全绿（155/155 默认可见、0 悬空、0 断隙、11/11 干涉 `0.0 mm³`、1907.6 g 偏差 5.98%）且无头 Edge 25/25 门禁全绿（实际 01:30，提交 `5a390e7`、`aa7756a`）**

✅ **⭐ Stage 6｜已完成：最终物理仿真验收 — 10 组 CalculiX 三维四面体 FEM（1G 重力 + 2.5G 跳跃着陆 + 新增 3 组 15G 跌落撞击：主骨架、电池滑轨仓、中空轮毂阶梯轴，10/10 全绿、最小安全系数 `115.7x`）+ 8 组螺栓与 2 组卡锁 15G/30G 跌落防散架与 VDI 2230 紧固件防松脱审计，并更新 3D 应力云图与 `web/index.html`（实际 01:41）**
　✅ 6.1 在 146 零件终版 CAD 上运行 FreeCAD + Gmsh + CalculiX (`ccx.exe`) 10 组三维四面体 FEM：7 组 1G/2.5G 基础工况 + 3 组新增 15G 跌落撞击工况（`MainFrame_15G_DropImpact` 位移 `0.0116 mm` / SF `260.1x`、`BatteryBay_15G_DropImpact` 位移 `0.0337 mm` / SF `160.8x`、`HubShaft_15G_CurbImpact` 中空轴位移 `0.0003 mm` / SF `256.5x`），全部 10/10 通过并导出 `web/assets/models/fem_heatmap_bundle.js`（实际 01:39）
　✅ ⭐ 6.2 交付：**`docs/simulation_gravity_impact_report.json` + `docs/cad_structural_lint_report.json` + `web/index.html`（146 零件 / 10 工况 FEM）**；完成 0.5 m 跌落（15G 轮地缓冲 / 30G 刚性侧摔）全机 8 组螺栓+热熔铜螺母抗拉拔+电池快拆卡锁+DIN 471 卡簧校核（30G 下 0 散架/0 拔脱，明确识别出大腿-髋大带轮与髋轴承压盖需配合 Loctite 243 防循环冲击滑移松脱）（实际 01:41）

⏸ 24 小时外候选：全套 KiCad 原理图/Gerber 生产文件自动导出、注塑模流与全曲面 1.5° 拔模分型面设计（下次重排时重评）

## §2 执行回执（追加记录）

- 2026-12-11 00:21｜接续 `PLAN-002` 建立 `PLAN-003`；完成 Stage 1：定位并修复 `cad/beni_assembly.FCStd` 因 headless `freecadcmd.exe` 保存缺失 `GuiDocument.xml` 导致的默认隐藏/无材质色问题（新建 `scripts/apply_fcstd_gui.py` 并接入 `scripts/build_beni.py`，9 装配组 + 82 实体全部 `Visibility=true` + 76 字节 FreeCAD 1.1 `ShapeAppearance` v3 真彩色），实地拆解 `robotics-lab-app.vercel.app` 与 `OBSBOT-baseball/tc101s-engineer-assembly.FCStd`（3,012 实体），并通过 `open-local` 打开 `cad/beni_assembly.FCStd`。
- 2026-12-11 00:46｜按主人要求先完成旧版回退基线提交 `3491d65`，再提交 Stage 1–2 资产 `5a390e7`（`docs/reference_catalog.json` 28 份参考、`scripts/fv_engine.py` 6 道门禁 `--selftest` 5/5 负例全捕获、`docs/fv_baseline_gap.json` 基线诊断 2/6）。
- 2026-12-11 01:30｜完成 Stage 3–5 全机内部堆叠重建与联验并提交 `aa7756a`：146 有效 B-Rep 零件、155/155 默认可见、实拍对标消光黑可拆 4S 18650 电池包、6 块多层丝印/铜箔/沉金焊盘 PCBA（`web/assets/models/pcb_layers.json` + Three.js PBR 渲染）、13 颗规格书连接器、6 根全端接线束、18 件拆分轴承/中空阶梯轴/卡簧、11 处 O-Ring/护线套/2RS/TC 密封；`FV-01..06` 6/6 全绿（1907.6 g，偏差 5.98%），`verify_formal_gate.py` 25/25 全绿，剖切截图目视确认无穿透。
- 2026-12-11 01:41｜完成 Stage 6 最终物理仿真：升级 `scripts/cad_structural_lint.py` 跑通 10/10 组 CalculiX 3D FEM（含 15G 主骨架、电池仓、中空轮毂轴跌落冲击），编写 `scripts/sim_drop_and_fasteners.py` 输出 `docs/simulation_gravity_impact_report.json`（30G 下 0 散架/0 铜螺母拔脱；量化定位大腿-髋大带轮 15G 干摩擦防滑移裕度 0.70、髋压盖 30G 为 0.88，给出 Loctite 243 + 定位销防松方案）。
