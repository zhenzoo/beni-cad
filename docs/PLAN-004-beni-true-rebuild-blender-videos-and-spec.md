---
doc_type: PLAN
doc_id: PLAN-004
title: Beni 4K 真机架构彻底还原、Blender+MCP 打通、双渲染视频与《产品规格书》交付计划
status: active
url: ""
purpose: 接续 PLAN-003（Stage 1–6 已全部验收交付），基于 4 篇小红书图文/视频与评论区实机拆解纠正、6 张京东官方实拍图、《Beni嵌入式架构分析》框图、《认真的，我拆了妙动Beni》8 张量产拆解图及 Open-Beni 官方模型/URDF，完成真机结构彻底还原、Blender 4.5 LTS+MCP+CLI 集成、双 Blender 渲染视频（分步模块化拆解 + 真实质感整机能力与右上角主摄跟拍）以及按模块核准的《产品规格书》。
owns:
  - Stage 1–6 全量资料摄取与 OCR、Blender+MCP 集成、FreeCAD 真机结构重构、双 Blender 渲染视频交付与《产品规格书》
does_not_own:
  - PLAN-001/002/003 历史阶段交付记录
read_when:
  - 执行、恢复、审阅或验收 Beni 4K 真机重构、Blender 渲染双视频与《产品规格书》时
last_reviewed: 2026-12-12
---

# PLAN-004 · Beni 4K 真机架构彻底还原、Blender+MCP 打通、双渲染视频与《产品规格书》

> 接续自 [PLAN-003-beni-4k-internal-stacking-and-fv.md](PLAN-003-beni-4k-internal-stacking-and-fv.md)（Stage 1–6 全部完成）。

## §0 目标、输入与恢复点

- **目标**：以最高视觉质感与 100% 真机还原度，交付 Blender 渲染的两支核心成片（视频 1：模块化分步拆解；视频 2：折叠态展开+人物跟随右上角主摄跟拍+跳台阶+草地越野+碰撞翻倒自动恢复）与核准版《产品规格书》，同时打通 FreeCAD → Blender + Blender MCP + 桌面快捷方式并按真机实证修订 FreeCAD 内部结构。
- **2026-12-12 主人要求与核心约束（原子保真）**：
  1. **全量摄取小红书 4 篇帖子 + 评论区 + 嵌入式架构图 + 6 张官方商品图**：下载并强制 OCR/多模态解析全部图片与评论区实机拆解纠正（如 X5 实装在头部、电池为白色双侧按压卡扣+顶盖檐、轮毂星形多齿快拆盘等）。
  2. **安装 Blender 并打通生态**：安装 Blender 便携版/正式版、在桌面建快捷方式供主人调用，并集成 Blender CLI 与 Blender MCP 工具链（FreeCAD 继续保留作精确几何真源，打通导入 Blender）。
  3. **严格按 Beni 真机还原外观与内部结构 + 折叠态**：修正电池为哑光白色+左右按压卡扣+顶部 9-Pin 接口+后仓顶盖檐；X5 主控板+HPU3501+散热风扇+A350+OV50H+4 孔麦阵+扬声器+WiFi/UWB 全移入头部；躯干前部双髋电机+16:88 同步带+88 齿大带轮+同轴 6 辐膝电机+白色藏弹簧推杆+膝曲柄螺母；躯干后部垂直 PDB（顶部 USB-C+9-Pin+底部双宽黑 FPC 沿底腹通双目板与机身 IMU 板+底部预留充电基站触点）；轮毂 10 齿星形快拆驱动盘+3 颗端面螺钉+轮内旋锁；结合 `Open-Beni` 官方外壳与 URDF/MJCF 还原标准折叠态。
  4. **核心交付物 — 视频 1（Blender 分步模块化拆解视频 `deliveries/beni_video1_teardown.mp4`）**：复刻小红书 Fable 腿部拆解的干净棚拍质感与节奏：折叠态展开 → 本体淡出，分步展示左腿/右腿结构（视角切换展示髋电机、16:88 减速器、膝电机、弹簧推杆、轮毂）→ 展示中间舱、前部双目板与电源板/FPC 指令传输 → 展示白色可拆电池及 4S 电芯充放电结构 → 展示头部（主摄画面、X5/A350/麦阵/扬声器）及头部底下封闭外壳与转头电机 → 整体合装展示。
  5. **核心交付物 — 视频 2（Blender 真实质感整机能力与动作仿真视频 `deliveries/beni_video2_capabilities.mp4`）**：摒弃杂乱 HTML，以真实 Blender 渲染质感呈现 `kpopRC` 全部演示能力并**在右上角实时合成 Beni 主摄拍摄视角画面**：折叠态展开站起 → 人物跟随与 AI 跟拍（右上角主摄同步构图）→ 跳上台阶 → 草地越野行驶 → 碰撞翻倒后自动恢复爬起。
  6. **《产品规格书》（严格命名为《产品规格书》，不叫模块规格书）**：按模块分组，不靠猜，逐颗查对并补全芯片型号、供应商（地平线/爱科微/马卡鲁/凌鸥/中微/英集芯/豪威/思特威/艾为/TDK/Qorvo/普冉等）、CPU/BPU/ISP 指标与功率功耗。
- **当前恢复点**：Stage 1、Stage 2（Blender 4.5.9 LTS + 桌面快捷方式 + GPU OptiX + Blender MCP）、Stage 3（151 项真机重构 + 6/6 FV 全绿 + 11/11 零干涉，提交 `e4f5025`）与 Stage 6（《产品规格书》`docs/SPEC-002-产品规格书.html` 零告警验收并在 Chrome 前台打开）已全部完成；当前正在进行 Stage 4（视频 1）与 Stage 5（视频 2）的终版预览验收与全量 GPU 渲染。

## §1 未来 24 小时执行计划（2026-12-12 02:16 上海时间）

✅ **⭐ Stage 1–3｜已完成：全量摄取小红书/评论/官方实拍/kpopRC 字幕稿并完成 OCR 核实；安装 Blender 4.5.9 LTS + 桌面快捷方式 `Blender.lnk` + `blender-mcp`；完成 151 项真机 FreeCAD 重构（6/6 FV 全绿、11/11 关键干涉 0.0 mm³）并提交 `main@e4f5025`（实际 01:19）**

🔄 **⭐ Stage 4｜交付：核心视频 1 — Blender 棚拍级分步模块化拆解渲染视频（`deliveries/beni_video1_teardown.mp4`，1080p 24fps 30s，本地打开验收）（ETA 03:45）**
　✅ 4.1 搭建 Blender 无缝曲面棚拍主工程（`blender/build_video1_teardown.py` + `blender/beni_rig.py`），导入 151 项真机 FreeCAD 总成并完成首轮 9 帧预览复核与 4 处细节修正（折叠态姿态角、发光双眼、无缝棚拍背景、橙耳随上盖同升与机位构图）（实际 02:16）
　🔄 4.2 终版 9 帧 OptiX 预览复核通过后，正在 GTX 1060 OptiX GPU 全量渲染 720 帧 5 幕拆解序列并经 FFmpeg 合成 1080p 成片；因 151 项实体约 50 万三角面逐帧更新 OptiX BVH，实测约 7.3 s/帧，已完成 164/720 帧且抽检 `frame_0150.png` 质感达标、显卡稳定 62°C（已用 20 分钟，ETA 03:42）
　⏳ ⭐ 4.3 交付：**`deliveries/beni_video1_teardown.mp4`**；抽 3×3 网格图视觉终验无穿模/黑屏，用 `open-local` 本地打开展示（ETA 03:45）

⏳ **⭐ Stage 5｜交付：核心视频 2 — Blender 真实质感整机能力与动作仿真视频（`deliveries/beni_video2_capabilities.mp4`，1080p 24fps 30s，右上角同步渲染主摄 OV50H POV，本地打开验收）（ETA 04:45）**
　✅ 5.1 搭建 Blender 户外四区物理写实工程（`blender/build_video2_capabilities.py`）：Nishita 晨光天空 + 石板广场 + 3 级 14 cm 台阶 + 3200 簇 3D 真实草坪 + 碰撞自恢复露台 + 行走人物角色 + `Open-Beni` 官方 PBR 纹理机壳与头部 `OV50H` 同步副相机（实际 02:16）
　⏳ 5.2 终版 6 组主/副预览复核通过后，全量渲染 720 帧主视角 + 720 帧 `OV50H` 主摄视角（覆盖折叠态展开、人物跟拍、跳台阶、草地越野与撞击翻倒自恢复）并经 FFmpeg 合成右上角画中画成片（ETA 04:40）
　⏳ ⭐ 5.3 交付：**`deliveries/beni_video2_capabilities.mp4`**；抽 3×3 网格图核验每段动作与右上角画中画同步，用 `open-local` 本地打开展示并提交最终仓库检查点（ETA 04:45）

✅ **⭐ Stage 6｜已完成：按 10 大硬件模块核准芯片原厂规格、供应商、算力/频率与功率功耗，交付正式 HTML《产品规格书》（`docs/SPEC-002-产品规格书.html`），通过 `text_lint.py` 零告警验证并在桌面 Chrome 前台打开确认（实际 01:17）**

⏸ 24 小时外候选：MuJoCo 实时 RL 策略闭环导轨训练重训（当前优先用 Open-Beni 官方轨迹 + Blender 写实渲染保证双视频最高质感）

## §2 执行回执（追加记录）

- 2026-12-12 00:46｜接续 `PLAN-003` 建立 `PLAN-004`；完成 Stage 1 全量资料摄取与 OCR/多模态核实，修正多项核心真机结构认知（X5/A350 装在头部、白色双侧按压卡扣电池、10 齿星形快拆轮毂、16:88 前置双髋电机、底部双宽 FPC 接双目与机身 IMU、底部基站充电触点、AIC8800D40/MK8000/LKS32MC07x/CMS32C030/IP2369/ACT88760/ICM-42670/AW88166/PY32F002B 全套芯片型号）。
