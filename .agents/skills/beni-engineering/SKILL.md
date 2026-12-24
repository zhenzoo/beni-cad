---
name: beni-engineering
description: 在 Beni 4K 仓库续作实物取证、可编辑装配、物理或互连复验、原理图、三板布局、局部阻抗、排线试装、跨机部署、连续拆解片、发布文案与规格书。用于选择现有脚本，重放有证据的工况，或由失败回执恢复。
---

# Beni 工程复验

先找仓库根部的 [README](../../../README.md) 和当前 [PLAN](../../../docs/PLAN-021-beni-circuit-film.md) 的恢复点。以最新的用户纠正为准。原片在 deliveries/modules，原照片和试算分开保留。保留未提交的早期 STEP，不能把它们混进当前 FCStd。

- 证据与适用范围看 [能力地图](../../../docs/ARCH-010-beni-engineering-map.html)。历史缺陷与本次注入分开。先锁定同一个版本、轮型、负载、单位和坐标系再比较。
- 先按 [SOP-010 初装](../../../docs/SOP-010-beni-engineering-replay.html#start)在仓库根目录执行 `powershell.exe -NoProfile -NonInteractive -File .\scripts\engineering_setup.ps1 -Suite bench`。记录实际工作目录。只需复算时选 core，单独验试板选 eda，查头板选 head，原片和规格书选 full。Install 与 Check 不执行工程案例。
- 选单项时先按规程设置 `$py` 和同版外部工具，用 `& $py -X utf8 scripts/engineering_loop.py --list` 查看前置关系。用 `--only` 选案例。读 status.json 和 attempts 下的 record.json、payload/values.json 与实际产物。对照 [两轮记录](../../../docs/assets/engineering/replay-bench.json)的范围、反例与差异。
- 查标准件时从原机型号、丝印和剖面确定证据级别。用制造商图纸和封装 STEP 核板边、第一脚、开口与插拔空间。参考件、同类方案与原机材料分别标识。正反例见 [两种 Type-C 和压板螺钉](../../../docs/SOP-010-beni-engineering-replay.html#run)。
- [头板复验](../../../docs/SOP-010-beni-engineering-replay.html#headReplay)按 head_review、head_routing、head_signal、head_fit 回读三板、主摄铜层、波形和固定。重画用 `-Mode Build -Suite head`，在新目录核 comparison.json、各板的原生文件和未完成布线。双排主摄触点、JF27 试板及 JI 与 JX 的 28 芯候选不得混用。
- 先从[工具实测](../../../docs/RESEARCH-020-beni-eda.html#authoring)选入口。KiCad 写原生板图，LibrePCB 独立复建试板，ngspice 计算电路，FreeCAD 核装配。DRC、原理图一致性、原厂针位、同版制造层与实物验收各自留证。
- 改模型或做视频前看 [造型与镜头](../../../docs/TASTE-010-beni-design-and-film.html)。可编辑实体从 FreeCAD 产生。用相同部件 ID 和变换把网格交给 Blender，重开工程后检查运动、遮挡和真实像素。
- 复查[实机取证](../../../docs/RESEARCH-030-beni-evidence.html)时运行 `python scripts/product_evidence.py --selftest`，从 reference/beni-product-research 和固定版 OpenBeni 重算。缺本机原件时 `--snapshot --selftest` 只核快照和旧 JF。图 28 的双排触点未定针序，不能沿用旧 JF27、旧线宽或旧信号。
- 比较 JF27 软件试板的制造输出时，按[复跑试板](../../../docs/SOP-010-beni-engineering-replay.html#eda)用 `--suite eda`，另存两次运行。看[针序和板厚](../../../docs/RESEARCH-020-beni-eda.html)，独立对照焊盘、网络与叠层。真实物料、针脚和板厂约束另行取证。
- 第二轮用[试装总成](../../../deliveries/prototype/mechanics/BeniStudy.FCStd)和[样机复查](../../../docs/SOP-010-beni-engineering-replay.html#prototype)。先运行 `python scripts/pilot_release.py` 核对交付件和图表，再针对变更重开实体或重导 KiCad。核查旧版次、错层、反序、误差跨限时的拒绝理由。程序成功仅表示复验一致。
- [实物记录](../../../docs/RESEARCH-030-beni-evidence.html#pilotReadout)另存副本。按[首件复核](../../../docs/SOP-010-beni-engineering-replay.html#measure18)把断电矩阵和逐脚电阻原数接回同批首件表。无实测保持待测。不得把独立载板接线套用到 Beni。
- 飞书关联原件用 feishu 的 docio 验读。应用授权按 Link16 的 link16-browser-auth 流程自行完成，用原应用和原身份复读。文档访问权与应用授权分开判断。缺共享时保留原件缺口，不重复索取扫码。
- 旧装配和 A11 的中间态按[迁移复查](../../../docs/SOP-010-beni-engineering-replay.html#archive)定位。用 `python cad/engineering_paths.py --selftest` 和 `--verify-archive` 读原件。归档只读，新任务单独输出，禁止重用旧任务名。
- 用 `-Mode Film -Suite full` 单独安装影片依赖并复核 A00 至 A13。查 [A00 至 A10](../../../docs/ARCH-010-beni-engineering-map.html#film) 时，用[复验命令](../../../docs/SOP-010-beni-engineering-replay.html#series)从片段追溯参数和同版输入。写帖子用[十组双语稿的开场规则](../../../docs/TASTE-010-beni-design-and-film.html#posts)。
- [A11 幕后短片](../../../deliveries/modules/A11-behind-the-frames.mp4)单独播放，沿用[中英文发布稿与验收数据](../../../docs/assets/engineering/A11.json)。总片仍按原有 12 章核验。
- [A12 电池仓与主摄](../../../docs/RESEARCH-030-beni-evidence.html#reel12)按[同版复验步骤](../../../docs/SOP-010-beni-engineering-replay.html#reelReplay)还原四组前后对照。历版成片不改写。
- [A13 从模型到电路](../../../docs/RESEARCH-020-beni-eda.html#reel13)按[重拍与验收](../../../docs/SOP-010-beni-engineering-replay.html#circuitReplay)从本机原件取数。区分双排触点候选、JF27 工具试板和三套独立试验。原机引脚、接触电阻与通电结论须另行实测。
- 复原历史依据用 [七张卡](../../../docs/RESEARCH-010-beni-engineering-loops.md)。补充外部资料需保留原件、出处和测量基准。找不到输入要保留缺项，不推测原厂料号。
- 断点优先用同一套件的 `-Mode Resume -Suite bench -RunDir $run`，按本轮套件替换 bench。单项用 `& $py -X utf8 scripts/engineering_loop.py --resume $run`。Build 在新目录单独重建。工具未启动、输入变更和判据拒绝分开记录。修改后只复用依赖和输出均一致的记录。
- 接到新的失败时先保留触发样本。用独立依据定位第一个偏差，修改责任参数，复测旧案和相邻工况，再读回成品。模型验证不外推为实物寿命、器件认证、固件或控制实测。

本技能不包含上电、向硬件写入、提交制造或对外发送的授权。
