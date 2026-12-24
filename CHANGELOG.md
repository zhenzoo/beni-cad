---
doc_type: CHANGELOG
doc_id: CHANGELOG
title: Beni 4K 版本记录
status: active
url: ""
purpose: 记录已交付版本、适用范围和迁移条件。
owns:
  - 仓库版本变更与迁移记录
does_not_own:
  - 执行进度与未发布计划
read_when:
  - 对照装配、影片、规格书或切换版本时
last_reviewed: 2026-12-24
---

# Changelog

本文件按语义化版本记录本仓的架构、仿真验证与演示管线里程碑。顶部最新版本号与仓库 Git tag 一致。

## 未发布 · 工程复验与影片

### 2026-12-24 · Beni 智能跟拍机器人

- [中文首页](README.md#films)与[英文首页](README.en.md#films)移除内部抬头，封面链接指向文件页。原片保留。
- [规格书](docs/SPEC-002-产品规格书.html)与[器件依据](sources/README.md#chips)区分手册标称、固件分析和重建选型。麦克风料号与扬声器供应商仍待实物核对。

### 2026-12-22 · 双语拆解与源文件

- [中文首页](README.md)与[英文首页](README.en.md)按整机、八组模块、标称规格、源文件与物料排列。原片保留 MP4，[来源索引](sources/README.md)区分实拍、手册与重建器件。
- [FreeCAD 对象树](sources/freecad-tree.csv)按原生对象名连接装配与零件。首页可单独下载[八个模块](cad/modules/)。[导出工具](scripts/export_beni_part.py)可按名称提取整机坐标下的几何。
- [Blender 子场景](blender/modules/)新增传动、膝部剖视、电池装配与场景演示。更新后执行 `git lfs pull` 取得源文件。
- 原创程序采用 [MIT](LICENSE)，原创机械和电路设计采用 [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt)。[第三方许可](sources/README.md#licenses)单列。

### 2026-12-17 · 头部三板与跨机复验

- [电路评审](docs/RESEARCH-020-beni-eda.html)把 JF27 工具试板与主控、影像、主摄三份可编辑工程分开。实拍、旧模型和新板图可对照。主摄候选重新布线后接入信号分析、固定孔、排线端点和供电复查。主控与影像仍有未布通的连接，禁止按此版投产。
- [工程规程](docs/SOP-010-beni-engineering-replay.html#start)按选择安装 Windows x64 工具。[能力地图](docs/ARCH-010-beni-engineering-map.html#cases)可选 17 项机电检查，另有从源码重画、试装和独立影片复查。换机先运行原版，旧运行目录留给同版恢复。
- [A13 从模型到电路](deliveries/modules/A13-from-model-to-circuit.mp4)演示从拆机取证到画板及仿真。合片与十集正文逐包核对，A11 至 A13 另外核验。旧片与原版工具试板均保留。

### 影片运镜与播放入口

- **位置**。视频一迁至 [modules](deliveries/modules/beni_video1_teardown.mp4)，和 9 条模组短片共用 Mondo Robotics 字标、妙动科技及 Beni。打开原网页可按新版时码跳转 12 章。旧版在 v1.1.0。
- **镜头**。视频一保留原 33 个镜头顺序，补拍跨部位的相机轨迹，给主摄、双目、板卡、电池、轮腿和紧固件留出阅读时间。新片共 3,108 帧，时长 129.50 秒。五次脚步、驱动和落地声音按动作重新定位。
- **模组**。04 绕背看卡扣再抽电池，05 沿同一块板从视觉计算芯片移到内存，06 对照正向取景与感光面倒像并沿声孔进出。01、02 Flex、03 与 08 保留原动作和音轨。02 Leg 增加轮端与快拆停留。
- **越野**。07 换轮后连续通过草地、泥沙和直线起伏草坪，跃上 80 mm 路沿后前行、触墙、倒地和复位。轨迹来自装配质量和运动解，未实测路面性能与碰撞安全。视频二、16 张模组图与硬件规格书沿用原版。

## v1.1.0 — 2026-12-13 · Beni 装配、模组拆解与规格书

- **装配**。按实物拆解与公开资料细化八个模组。FreeCAD、Blender 和网页共用 2,298 个对象与 113 类材料。标准轮装配的模型估算质量为 1.906 kg，产品标称为 1.8 kg。
- **仿真**。板级互连、时序、镜头光路、三路拾音、轮腿载荷与供电工况分别记录。旧版静力结果只适用于当时的装配。25 cm 跳跃仿真中电流超过 15 A 累计 99.8 ms，尚无实机满载放行结论。
- **影像**。重拍视频一《从感知到运动》，共 2,120 帧。原网页接入 12 个章节、9 条模组短片和 16 张图。按首帧净空收紧图文间距，电池片后 348 帧与原音轨保持一致。视频二沿用原版。
- **规格**。原 SPEC-002 增补整机核心、型号与供应商和典型功耗。右列直接展示装配位置和轮腿运动。32 GB 存储的参考料号按容量表核正，实际供应商待核。
- **取用**。这一版开始用 Git LFS 保存整机 FCStd、拆解工程与视频一。切换到本版后运行 `git lfs pull`，再按 [README](README.md) 验读。复查旧装配时使用 v1.0.1 的整套模型和网页。

## v1.0.1 — 2026-12-12 · 离线 HTML 同步至 v1.0.0 172 件 8 模块、补齐双视频并解除跨机路径硬编码

### 交互 HTML 与离线 3D 包（fix / build）

- **同步 `web/index.html` 至 v1.0.0 172 零件 8 大模块总成**：从 `v1.0.0` 原版 `cad/beni_assembly.FCStd` 导出 172 零件 `beni_full.glb`（19.37 MB）并打包离线 `web/assets/models/models_bundle.js`（26.70 MB），随 5 场景/4 角色包 `web/assets/models/scenes_bundle.js`（42.68 MB）一并入库，解除 `.gitignore` 对这两份离线包的拦截，使仓库克隆后双击 `web/index.html` 即可离线加载完整 3D 模型与 6 套场景。
- **修复头部关节与 OV50H 主摄绑定**：`scripts/build_full_app.py` 兼容 `Mod_05_Head_Gimbal_Module` 节点名，恢复 8 模块版头部偏航跟踪、180° 扭头倒退与右上角实机 OV50H 画中画；同步刷入 `v1.0.0` 172 零件与 10/10 CalculiX FEM 数据，通过 `scripts/verify_formal_gate.py` 无头浏览器 25/25 项全绿验证（零 `.glb` 存在条件下独立通过）。

### 跨机演示与 Blender 现场重构（chore / fix）

- **纳入两支成片演示视频**：`.gitignore` 精确放行 `deliveries/beni_video1_teardown.mp4`（37.29 MB）与 `deliveries/beni_video2_capabilities.mp4`（16.49 MB），其余中间/预览视频与 `.blend` 仍保持忽略；全仓单文件均低于 50 MB，无需额外配置 Git LFS 即可直接 `git clone`。
- **解除硬编码本地路径与自动解包 GLB**：将 `scripts/build_beni.py`、`apply_fcstd_gui.py`、`pack_models_bundle.py`、`pack_scenes_bundle.py`、`build_full_app.py`、`verify_formal_gate.py`、`blender/beni_rig.py` 与 `compose_videos.py` 中的绝对路径改为按脚本位置动态定位仓库根；`blender/beni_rig.py` 增加 `models_bundle.js` 自动解包恢复 `beni_full.glb` 与 Blender 4.5/5.x EEVEE 引擎回退，实测 Blender 4.5.9 LTS 执行 `--mode save_only` 可零报错直接重构 `blender/beni_video1_teardown.blend`。

## v1.0.0 — 2026-12-12 · FreeCAD 8 大独立模块、电/动/光物理仿真闭环与双视频 EEVEE Next 交付

### 重构与建模（refactor / feat）

- **FreeCAD 8 大独立可拆装模块总成**：消除旧版 `Base_Body` 扁平堆砌，将 `cad/beni_assembly.FCStd` 重构为 `Beni_Root` 下 8 个独立 `App::Part` 模块（`Mod_01_Main_Housing_Shells` 至 `Mod_08_Right_Leg_Assembly`，共 172 零件、0 散件、12/12 制造件严格单实体、22/22 关键配合与 23/23 结构 Lint 均为 0.0 mm³ 干涉）。一键隐藏 `Mod_02_Battery_Pack` 残留 0 项并露出 PDB 9-Pin 公座；展开后仅隐藏 `Battery_Pack_Housing` 露出 4 颗 18650 电芯、镍带、BMS 与 9-Pin 母座引出结构。
- **全机血管级电气通路**：补齐电池内 BMS 至 9-Pin 母座铜排/采样线与 9 针母弹片（接触间隙 0.0 mm、啮合深 2.4 mm），拉通 PDB 至左右同轴膝电机、中空轮毂绕组焊盘、颈部云台电机、底部充电触点及头部 OV50H-A350-X5 共 15 条内部线束；21/21 用电节点全可达，零外露走线，同步带至线缆最小净空 2.74 mm，总线峰值压降 2.04%。
- **机械传动与防滑移物理自循环优化**：中置双髋电机支架前移至 `X=39.0, Z=-12.0`（中心距 40.80 mm，径向净空 8.0 mm，小带轮包角 148.1°，2.5G 齿剪安全系数 2.50×）；构建同轴膝电机穿心轴 + CNC 曲柄 + 藏弹簧推杆 + 小腿摇臂耳片（含避让窗）闭合四连杆（传力角 46.8°–88.7°、推杆屈曲安全系数 113.2×、小腿弯矩挠度 0.0132 mm）；修正轮毂电机左右 Y 向 0.5–1.0 mm 偏心（39/39 左右零件镜像对称）；在髋大带轮-大腿与髋压盖接合面增设 8 颗 Ø3.0×8.0 mm DIN 6325 硬化钢定位销，将 30G 抗滑移安全系数分别由 0.47× / 0.88× 提升至 6.24× / 10.39×。
- **光学成像与云台限位实体**：新增 OV50H 1/1.3" CMOS 晶片（9.83×7.37 mm，155° DFOV / 120° HFOV）、MIPI CSI-2 排线、A350-X5 USB 3.0 板间对插（间隙 0.0 mm）与 ±298° 颈部中空轴机械硬限位（光轴同心偏差 0.0 mm，15G 抗倾覆安全系数 38.44×）。

### 验证与仿真门禁（verify）

- **10 闸 CAD 形式化验证与负例自检**：`scripts/fv_engine.py` 扩展至 `FV-01`..`FV-10` 并在真实 172 零件 B-Rep 上 10/10 全绿，9/9 真实故障注入 `--selftest` 全部拦截。
- **10 工况 CalculiX 三维有限元**：`scripts/cad_structural_lint.py` 全量通过（最小 p99 安全系数 116.2×，15G 跌落主骨架最大变形 0.0404 mm），联动 `scripts/sim_drop_and_fasteners.py` 与 `scripts/sim_physics_optimization_loop.py` 产出全套实测报告与 3D 应力热力包。

### 双视频 EEVEE Next 快速渲染与对齐验证（video）

- **视频一（Microduck 风格模块拆解）**：全面切换至 Blender 4.5.9 EEVEE Next 快速 GPU 渲染，交付 1920×1080 24fps 36.0 s 成片（39.10 MB），包含暖纸棚拍、高亮模块实体/其余淡化技术线稿、衬线标题与细引出线、全零件与双排螺丝平铺、6 块多层 PCB 图鉴及电气血管接线图，通过 `verify_videos_fv.py --video1`。
- **视频二（纯净曲面空间官方宣传片复刻）**：清除旧版树、草与粗糙方块人（绿草占比 ≤0.03%），以极简曲面建筑空间、雕塑灰模舞者、流光绕障带与右上角实时 OV50H 视角交付 1920×1080 24fps 38.0 s 成片（17.29 MB），解析相机投影对齐官方发布会宣传片 `rBETwu7ssVw` 8 镜头（最大位置差 0.038、最大高度差 0.025），8/8 对齐 FV 与 4/4 视频负例自检全绿。

### 规格书与计划文档（docs）

- `docs/SPEC-002-产品规格书.html` 原位增补 M11 验收章并通过 `text_lint.py --review` 零错检验。
- 闭环 `docs/PLAN-005-beni-modular-cad-physics-loop-and-ref-videos.md` 全部 Stage 1–5 实测回执。
