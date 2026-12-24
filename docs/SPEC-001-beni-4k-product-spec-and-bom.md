---
doc_type: SPEC
doc_id: SPEC-001
title: Mondo Robotics Beni 4K (LZA5211) 工程样机全模块产品规格书与完整 BOM
status: active
url: ""
purpose: 定义 Beni 4K 从视觉模型推进至可 3D 打印/CNC 制造工程样机的全部 10 大模块产品属性（规格参数→功能→功能指标→技术方案）与零件明细表（BOM）。
owns:
  - Beni 4K 工程样机全模块产品规格书与 BOM 文本审阅稿
does_not_own:
  - 机读 JSON 真源（见 reference/beni_spec_ssot.json 与 reference/beni_bom_ssot.json）
read_when:
  - 审阅全模块规格、核对 BOM 采购/加工清单或对齐 FreeCAD 装配基准时
last_reviewed: 2026-11-29
---

# Mondo Robotics Beni 4K (`LZA5211` / `LZ100`) 全模块产品规格书与工程 BOM

- **定位**：可直接用于 SLA/MJF/FDM 3D 打印、CNC 6061-T6 加工与手工装调的工程样机规格真源。
- **总计**：**10 大模块** / **54 项 BOM 明细** / 标配实体 **201 件** / 核算整机总重 **1816.0 g**（对照官方 **1800.0 g**，偏差 **+0.89%**）。
- **紧固标准化**：主承力 **M2.5** + 壳体/主板 **M2** 滚花热熔铜螺母（对标 `底壳_1112.stp` / `上盖_1112.stp`）+ 微光学/灯板 **M1.6** + 头部耳座 **M4**（兼容 MakerWorld）。
- **证据原则**：所有关键几何、传感器与总线指标均锚定原始多源链接；社区与实拆尚未测得的条目（主镜头螺纹、IMU 与 Wi-Fi/BLE 芯片具体型号）明确留空，不臆造。

## 一、全模块产品属性与技术方案（规格参数 → 功能 → 量化指标 → 技术方案）

### MOD-01 · 外覆壳体与防撞护甲（Outer Enclosures, Lip-Groove & Protective Armor）

- **整机包络、质量与环境边界**
  - 规格参数：站立三围 166×215×218 mm；整机质量 1.80 kg（FCC 含配件实称 1.90 kg）；有效载荷 300 g（头部挂架 ≤200 g）；无防水 IP 等级；工作温度 0~40 °C（FCC 认证 -10~+45 °C）
  - 功能：定义整机空间边界、质量惯量上限与安全运行气候窗口，约束内部堆叠与气动散热空间。
  - 功能指标：整机总重 ≤1.85 kg；站立质心高度 110±5 mm；单壳跌落 1.0 m 不影响内部电气功能
  - 技术方案：躯干 150.6×78.6×77.6 mm（URDF 608.4 g）+ 头部 110.2×121.8×85.4 mm（227.1 g）+ 左右轮足（单侧 420.9 g）；外观面采用细腻磨砂白微橘皮咬花。
  - 依据来源：[Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details) · [FCC 5G WLAN 报告 CN26BMHD 004](https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-5G-WLAN-9694832) · [Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf) · [FCC UWB WBT 报告 CN26BMHD 005](https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-WBT-9696732)
- **躯干前壳与后背检修罩**
  - 规格参数：主壁厚 2.2 mm；壳间止口 1.0×1.8 mm（装配间隙 0.20 mm）；内壁加强筋厚 1.2 mm；6 处 M2 拉螺栓柱（沉头 Ø4.4 mm / 过孔 Ø2.3 mm）与底壳 4×M2 检修孔
  - 功能：包覆电子栈与双髋同步带传动腔，防尘防碎石飞溅，并支持 4 颗底/背螺钉快速开盖维护。
  - 功能指标：合模段差 ≤0.25 mm；无悬空悬臂；壳体静态 1G/2.5G 载荷安全系数 SF ≥2.5
  - 技术方案：样机阶段采用 PC-Like 韧性树脂 SLA 或 PA12-MJF 制造（量产 PC+ABS 注塑），对标底壳_1112/上盖_1112 阶梯止口与沉头拉栓柱，与中壳承力骨架 M2×4 热熔铜螺母刚性锁固。
  - 依据来源：[kpopRC 拆解 05:55 (底壳 4 颗螺钉开盖)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s) · [Open-Beni 官方材质贴图 (textures)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/textures) · [Mondo-Robotics/Open-Beni 外形基准 (meshes)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes)
- **前胸可拆防撞护甲与品牌铭牌**
  - 规格参数：炭黑前胸护甲壁厚 2.2 mm，双目护圈高出 2.2 mm（内孔 Ø14.8 mm 避让 150° 鱼眼）；Mondo 橙红铭牌 13.5×4.6×2.2 mm
  - 功能：作为牺牲件吸收高速撞击马路牙子、台阶跌落时的正面冲击，保护下缘双目避障镜头组。
  - 功能指标：免工具卡扣快拆更换时间 ≤15 s；双目视场遮挡率 0%
  - 技术方案：官方开源护甲 STL（支持 FDM 打印 ABS/PETG/TPU 替换），通过弹性扣位卡合于前躯干壳定位槽，撞碎后仅换护甲不伤主体。
  - 依据来源：[kpopRC 拆解 01:35 (前胸护甲与双目窗)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=95s) · [Mondo Robotics 支持中心 FAQ](https://www.mondorobotics.com/pages/support/product-tutorials) · [MakerWorld Beni Parts 官方/社区配件合集](https://makerworld.com/en/collections/37985353-beni-parts)

### MOD-02 · 内部承力骨架与走线结构（Load-Bearing Core Skeleton, Bearing Seats & Routing）

- **中壳一体化承力主骨架**
  - 规格参数：主侧墙厚 4.5 mm，顶/底承力板厚 2.5–3.0 mm，纵横加强筋 1.5 mm；两侧同轴髋轴承座 Ø52.0 H7；4×M2 主板铜柱 + 3×M2 PDB 减震柱 + 8×M2.5 轴承压盖螺孔
  - 功能：承担全机结构基准：将双轮足跳跃落地冲击、髋电机反作用力矩与头部惯性载荷闭环传递，避免外壳与 PCB 受力变形。
  - 功能指标：2.5G 落地冲击峰值位移 ≤0.40 mm；最小静力学安全系数 SF ≥2.0；左右髋轴同轴度 ≤0.10 mm
  - 技术方案：样机采用 PA6-GF30（30% 玻纤增强尼龙，E=8500 MPa，σy=130 MPa）SLS/CNC 或高刚度碳纤增强尼龙制造，预埋 M2.5/M2 滚花热熔铜螺母并集成背面双宽 FPC 防磨凹槽与左右四芯线卡扣。
  - 依据来源：[kpopRC 拆解 06:55 (双宽 FPC 槽与线卡)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=415s) · [kpopRC 拆解 07:55 (中置髋电机与主动小带轮)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=475s) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s) · [Mondo-Robotics/Open-Beni 外形基准 (meshes)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes)
- **中置双髋电机刚性支架**
  - 规格参数：三墙框式支架 36×58×32 mm，底板厚 4.0 mm，双电机同轴孔 X=0 / Z=-13.5 mm；4×M2.5 螺栓固联骨架底板
  - 功能：高刚度固定左/右两颗髋部驱动电机，维持同步带 18 mm 中心距与齿形啮合张力，防止急加速跳齿。
  - 功能指标：满载 ±1.375 N·m 扭矩下电机轴偏摆 ≤0.05 mm
  - 技术方案：采用 PA6-GF30 或 CNC 6061-T6 加工，双电机端面各 4×M2.5 法兰锁固，底部经 4×M2.5 螺栓穿过底板旋入主骨架铜嵌件。
  - 依据来源：[kpopRC 拆解 07:55 (中置髋电机与主动小带轮)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=475s) · [kpopRC 拆解 08:02 (齿形同步带 104/105)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=482s) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s)
- **后置电池滑轨仓与散热导流**
  - 规格参数：仓体净空 52.5×64.5×76.5 mm；左右导向滑轨厚 2.5 mm；内壁预留 60.2×36.4 mm FCC 铭牌贴装区；X5 SoC 配 6 鳍片阳极氧化铝散热器 + 铜箔/导热垫
  - 功能：实现 4S 电池盲插导向、防反插与底部弹性锁止，同时将 Sunrise X5 10 TOPS 满载功耗导出机身。
  - 功能指标：电池插拔寿命 ≥500 次不松脱；4K60 连续跟拍 SoC 结温 ≤85 °C
  - 技术方案：电池滑轨与中壳后隔板通过 4×M2 螺钉及定位止口一体化装配；SoC 顶部压接 6061-T6 鳍片散热器并贴附 EMI 铜屏蔽箔。
  - 依据来源：[FCC ID 标签与仓位实拍 (2BXIE-LZA5211)](https://fccid.io/2BXIE-LZA5211/Label/ID-Label-and-Location-9694879) · [kpopRC 拆解 06:27 (BC-2 载板丝印与点胶)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=387s) · [kpopRC 拆解 08:50 (9 针镀金刀片电池座)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=530s)

### MOD-03 · 7-DOF 轮足传动与主动悬架（Hip Belt Drive, Coaxial Knee, Spring Suspension & Wheels）

- **整机运动学构型与动力指标**
  - 规格参数：7 DOF 反关节双轮足（2髋+2膝+2轮+1头）；轮距 186 mm；站立质心高 110 mm（可调 100–120 mm）；最高速度 8.0 m/s（28.8 km/h）；转向 ±5.0 rad/s
  - 功能：实现全地形自平衡高速巡航、254 mm 原地垂直起跳、100–200 mm 台阶攀爬、越障及倒地自主翻身。
  - 功能指标：最大垂直起跳 ≥254 mm；越障高度 ≥200 mm；倒地自复原成功率 ≥95%
  - 技术方案：严格对齐 Open-Beni URDF 关节坐标（髋 Y=±48 mm、大腿长 70.0 mm 偏置 Y=±24 mm、小腿长 75.0 mm 偏置 Y=±8 mm），端侧运行 MNN/ONNX 强化学习策略（rnn_3in1/jump_auto/recover）。
  - 依据来源：[Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf) · [Open-Beni RL 运动环境 (mdp.py)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/python/beni_rl/mdp.py) · [Open-Beni 跳跃策略 (jump.py)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/python/beni_rl/jump.py) · [open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md) · [kpopRC 实测 01:40 (桌面垂直起跳)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=100s) · [kpopRC 实测 09:55 (连续木台阶跳跃)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=595s)
- **髋关节同步带减速模组（L1/R1）**
  - 规格参数：中置无刷电机 Ø28×24 mm + 16T 金属小带轮（Ø12 mm）+ 闭环齿形同步带（印号 104/105，宽 8.5 mm）+ 白色 6 辐外齿大从动轮（Ø56×12 mm，丝印 M2）+ 大直径薄壁轴承（Ø52×Ø38×9 mm）；力矩 ±1.375 N·m；行程 -145°~+395°
  - 功能：将髋驱动质量集中于躯干质心附近降低腿部转动惯量，实现无背隙、耐冲击的一级减速传动。
  - 功能指标：峰值髋扭矩 ≥1.375 N·m；最大角速度 209 rad/s；传动背隙 ≤0.3°
  - 技术方案：大带轮通过 6×M2.5 螺栓与大腿承力壳刚性连接，外圈压装 Ø52 mm 薄壁交叉滚子/深沟球轴承，轴承由 4×M2.5 压盖法兰锁紧在中壳主骨架上。
  - 依据来源：[kpopRC 拆解 07:55 (中置髋电机与主动小带轮)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=475s) · [kpopRC 拆解 08:02 (齿形同步带 104/105)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=482s) · [Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf)
- **膝关节同轴外转子电机与弹簧悬架（L2/R2）**
  - 规格参数：同轴嵌装 Ø46×16 mm 12 槽高扭矩外转子无刷电机；大腿壳（主承力壳+外检修盖，6×M2 锁固，连杆距 70.0 mm）；内置螺旋储能弹簧推杆（线径 Ø2.1 mm）；力矩 ±3.60 N·m；行程 -45°~+65°
  - 功能：同轴封装爆发力膝驱电机并并联弹簧连杆，落地压缩蓄能缓冲、起跳瞬间叠加释放助推 254 mm 腾空。
  - 功能指标：峰值膝扭矩 ≥3.60 N·m；最大角速度 149 rad/s；大腿壳 2.5G 落地 SF ≥2.2
  - 技术方案：膝电机定子锁固于大腿内部同轴座，外转子经连杆驱动后膝销轴；大腿改为可制造的「PA6-GF30 主承力骨架壳 + PC/ABS 外侧检修盖（带止口与 6×M2 螺柱）」，内置弹簧推杆双耳铰链销轴。
  - 依据来源：[kpopRC 拆解 08:05 (弹簧推杆与金属小腿)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=485s) · [kpopRC 拆解 08:37 (同轴膝电机定子与大轴承)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=517s) · [Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf)
- **CNC 金属小腿连杆与快拆双轮组（LW/RW）**
  - 规格参数：小腿连杆长 75.0 mm（6061-T6 铝合金，质量 82.9 g）；轮毂无刷电机座 Ø44×20 mm（URDF 包络 Ø50×20 mm），力矩 ±0.60 N·m；标准静音轮 Ø80×21.8 mm（52 g）；越野大钉轮 Ø100×26.0 mm（72 g）
  - 功能：传递高速滚动驱动力与抗扭弯矩，支持室内低噪巡航与草地/碎石非铺装越野路面免工具秒换轮。
  - 功能指标：单轮最大转速 400 rad/s；小腿 CNC 连杆 2.5G 冲击 SF ≥4.0；换轮耗时 ≤10 s
  - 技术方案：小腿采用 6061-T6 CNC 工字加强筋结构，上端压装双微型球轴承套接膝轴，下端集成轮毂定子座与三叶旋锁快拆卡口，轮胎采用高耐磨硅橡胶模压胎纹。
  - 依据来源：[Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details) · [Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [Open-Beni 官方 3D 网格 (meshes)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes) · [kpopRC 拆解 02:22 (静音胎 vs 越野胎)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=142s)

### MOD-04 · 4K 主相机与头部云台系统（OV50H 4K60 Camera, HybridFlow 3.0 & Yaw/Roll Gimbal）

- **主相机传感器与超广角光学模组**
  - 规格参数：OmniVision OV50H（1/1.3" 50 MP CMOS）；光圈 f/2.8；超广角 155° FOV；ISO 100–25600；快门最慢帧率至 1/8000 s；内嵌 20×18 mm 矩形黑框无外置平面玻璃；镜头安装螺纹规格：
  - 功能：采集高动态范围 4K60 运动跟拍影像，低照度下依靠 1/1.3 英寸大底控制噪点与运动模糊。
  - 功能指标：4K60 HDR 10-bit HEVC 连续录制无掉帧；支持 3K 9:16 竖拍与 1080p120 慢动作
  - 技术方案：采用动作相机级 1/1.3" OV50H 模组通过 4×M1.6 螺钉固定于头部前桥架金属/高刚度支座，MIPI-CSI 短距直连头部 A350 ISP 副板。（注：原厂镜头螺纹 M12/M14/M16 或 AA 胶合待实物卡尺拆测，留空不臆造。）
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details) · [kpopRC 拆解 09:10 (头部主摄矩形框)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=550s) · [open_ineb 社区待拆解测量项](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#5-community-teardown-wish-list-prs-welcome)
- **头部双圆筒上下合模外壳与云台机构**
  - 规格参数：颈部无刷云台电机 Ø42×16 mm（ESC 0x023F，主板标 GIM，4×M2.5 锁固于 Z=+36.9 mm 颈座）；Yaw 行程 ±298°（±5.20 rad，±0.1 N·m）；Roll 微稳 ±2.86°；头壳拆分为上/下壳（壁厚 2.2 mm + 止口 + 4×M2 拉栓柱）；总重 227.1 g
  - 功能：提供 ±298° 大角度水平追拍（含向后转头倒退跟拍）与 HybridFlow 3.0 机械+电子联合增稳。
  - 功能指标：云台最大角速度 400 rad/s；8 m/s 路面跟拍地平线抖动 ≤0.5°；内部 FPC 过颈轴旋转 ≥50,000 次无断丝
  - 技术方案：颈部采用中空轴无刷云台电机（内孔 Ø12 mm 穿行头部屏蔽 FPC 排线），配合头部独立 6 轴 IMU 与 A350 硬件 GDC/EIS（distortion_mode: 3）构成 HybridFlow 3.0 闭环；头部上/下壳采用阶梯止口 + 4×M2 热熔铜螺母合模。
  - 依据来源：[Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf) · [open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [kpopRC 拆解 09:12 (顶盖 7 孔蜂窝扬声器与散热栅)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=552s) · [Mondo-Robotics/Open-Beni 外形基准 (meshes)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes)

### MOD-05 · 双目避障与空间感知系统（Dual Global-Shutter Stereo Vision & Dual 6-Axis IMU）

- **前下置双目全局快门避障总成**
  - 规格参数：2× SmartSens SC035HGS（1/6" 640×480 全局快门 CMOS）；150° 鱼眼等距畸变镜头；Kalibr 实测精确基线 60.07 mm；坐标 X=+67 / Z=-16 mm；黑色刚性一体化横梁（74×11×14 mm）
  - 功能：实时输出稠密深度图与视觉惯性里程计（VIO），实现障碍物规避、悬崖/台阶边缘防跌落保护与自主导航。
  - 功能指标：有效避障测距 0.2–6.5 m；全局快门消除高速果冻畸变；双目横梁装配基线漂移 ≤0.05 mm
  - 技术方案：双目传感器固定于高刚度一体化铝合金/碳纤增强尼龙横梁上，通过 2×M2 定位销 + 2×M2 螺钉锁固于主骨架前端底板，14 mm 宽屏蔽 FPC 直连 X5 主板，端侧运行 stereo_resunet_480x640 BPU 模型。
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s)
- **机身与头部双 6 轴 IMU 惯性传感**
  - 规格参数：机身主 IMU（base_link 原点 imu_site）+ 头部独立 IMU（head_imu_site）；出厂 Kalibr 联合标定 cam-imu 时延偏移约 4.45 ms；具体芯片型号：
  - 功能：机身 IMU 提供高频姿态角/角速度/线加速度支撑轮足倒立摆自平衡与翻身；头部 IMU 独立服务 HybridFlow 3.0 EIS 防抖与 UWB 因子图融合。
  - 功能指标：机身自平衡闭环频率 ≥200 Hz；UWB+IMU 融合位姿输出 50 Hz
  - 技术方案：两颗 6 轴 MEMS IMU 分别刚性贴焊于机身 X5 主板近质心处与头部 A350 副板上，避免悬臂振动干扰。（注：具体 IMU 丝印型号待实板显微核验，留空。）
  - 依据来源：[Open-Beni 官方 MuJoCo (beni.xml)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml) · [open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [open_ineb UWB 链路解析](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#41-motion-tracker-uwb-link)

### MOD-06 · 双 SoC 算力、7 路电调与内部线束（Sunrise X5 + A350 ISP, BC-2 PDB, 7×FOC ESCs & Harnesses）

- **主控计算板（Sunrise X5 10 TOPS）**
  - 规格参数：Horizon / D-Robotics Sunrise X5（8 核 ARM Cortex-A55 + 10 TOPS BPU，ARM64 Linux 6.1.83）；32 GB eMMC（A/B 双分区 + 17 GB 媒体区）+ microSD（最高 1 TB exFAT）；6 层沉金 FR-4 板（58×66×1.6 mm）；4×M2 铜柱固定
  - 功能：承担全机端侧 AI（人/宠检测、DogReID、手势识别、双目深度）、强化学习步态/跳跃控制、UWB 融合定位与 Zenoh-over-UCP 通信调度。
  - 功能指标：100% 端侧本地 AI 推理（零云依赖）；A/B 无缝 OTA；18 个常驻服务并发稳定运行
  - 技术方案：主板集成 Sunrise X5、LPDDR5、eMMC、中控 PMU（0x0503，UART /dev/ttyS6 @ 460800）、Injoinic IP2369 45 W PD 芯片、射频屏蔽罩与 USB-C/SD 座，通过 Iceoryx2/FastDDS 共享内存片内通信。
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md) · [open_ineb 固件包清单 (firmware_architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/firmware_architecture.md) · [Mondo-Robotics/Open-Beni 官方仓库](https://github.com/Mondo-Robotics/Open-Beni)
- **头部影像副板（lz110_a350 ISP）**
  - 规格参数：lz110_a350（A3 嵌入式 Linux + DSP + LPDDR5 + 256/512 MB SPI-NAND）；6 层 FR-4（26×68×1.6 mm）；4×M1.6 螺钉固定于头腔内柱
  - 功能：独立承担 OV50H 4K60 10-bit RAW ISP、硬件畸变校正、H.265 编码与音频功放驱动，经 xchip:// 总线向 X5 回传编码流。
  - 功能指标：4K60 HEVC 实时硬编码；支持 X5 经 USB/GPIO fastboot 跨芯片升级
  - 技术方案：布置于头部双圆筒后腔，集成 A350 SoC、头部 6 轴 IMU 与艾为 AW88166 功放芯片，通过 9 mm 屏蔽 FPC 穿过中空颈轴连接躯干。
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [open_ineb 固件包清单 (firmware_architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/firmware_architecture.md) · [open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md)
- **主电源配电与电机载板（BC-2 E466435）**
  - 规格参数：黑色沉金厚铜多层 PCB（60×52×1.6 mm，丝印 BC-2 E466435 UL 94V-0）；3 颗橡胶减震 M2 螺钉孔；4 块镀镍导电泡棉；丝印接口 R/L-HIP、R/L-KNEE、GIM、F-CAM；底部直焊 9 针镀金刀片电池座
  - 功能：作为电池大电流配电母排与各关节线束汇流中枢，分配 4S 动力电至 7 路电机电调并屏蔽 EMI 干扰。
  - 功能指标：瞬时峰值承载电流 ≥30 A（双膝起跳峰值）；高冲击跳跃下连接器零脱扣
  - 技术方案：垂直锁固于中壳后隔板（电池仓正前方），大电流硅胶线焊盘与 FPC 座全部点涂防震硅胶/热熔胶加固，4 块导电泡棉贴合外壳实现屏蔽接地。
  - 依据来源：[kpopRC 拆解 06:27 (BC-2 载板丝印与点胶)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=387s) · [kpopRC 拆解 08:50 (9 针镀金刀片电池座)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=530s) · [kpopRC 拆解 08:55 (配电载板脱壳全貌)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=535s) · [open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md)
- **7 路分布式 FOC 电调与机内线束**
  - 规格参数：7× ARM Cortex-M FOC 电调（左腿 0x0200/01/02 走 ttyS3 @ 3 Mbps；右腿 0x0200/01/02 走 ttyS2 @ 3 Mbps；云台 0x023F 走 ttyS4 @ 3 Mbps）；双宽黑色屏蔽 FPC（12 mm + 9 mm）+ 双目 FPC（14 mm）+ 18 AWG 硅胶动力线 + 4 芯绞合 UART 信号线
  - 功能：就近驱动每路无刷电机闭环力矩/速度控制，缩短三相大电流走线并隔离高频信号干扰。
  - 功能指标：3 Mbps 串行总线低延迟闭环通信；线束在全关节行程内无拉扯、无磨破
  - 技术方案：每条大腿内槽各集成一块 3 路 FOC 电调板（26×16×2.0 mm，3×M1.6 锁固）；所有 FPC 沿中壳防磨凹槽走线并热熔胶防脱，信号线卡入注塑线卡并用醋酸布胶带压线。
  - 依据来源：[open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md) · [kpopRC 拆解 06:55 (双宽 FPC 槽与线卡)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=415s) · [kpopRC 拆解 06:27 (BC-2 载板丝印与点胶)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=387s)

### MOD-07 · 4S 智能电池与电源管理系统（Hot-Swap 4S Pack, NB401 STM32 BMS & IP2369 45W PD）

- **可热插拔 4S 智能电池包与 NB401 BMS**
  - 规格参数：4S 串联 18650 锂电芯（标称 14.4 V / 满电 16.8 V / 2210 mAh / 31.83 Wh）；三围 63×51×75 mm；重量 267 g；NB401 BMS（STM32 MCU 0x0A00，I2C 0x16）；4 颗白光电量 LED + 查电/UWB 配对按键；9 针镀金刀片母座
  - 功能：提供高倍率动力放电与智能电量/均衡/过温保护，支持 5 秒快换电池与长按 5 秒触发 UWB 追踪器配对。
  - 功能指标：单电连续跟拍续航 90 min（1080p30）；单电快充时间 ≤60 min；支持在线 I2C BMS 固件升级
  - 技术方案：2×2 紧凑排布 4 颗 18650 动力电芯（约 184 g）+ 顶部 NB401 BMS 板封装于 1.8 mm 壁厚 PC/ABS 阻燃壳体，前端开 9 针防呆插口与 BC-2 载板直插。
  - 依据来源：[Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details) · [FCC ID 标签与仓位实拍 (2BXIE-LZA5211)](https://fccid.io/2BXIE-LZA5211/Label/ID-Label-and-Location-9694879) · [open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [kpopRC 拆解 08:50 (9 针镀金刀片电池座)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=530s) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s)
- **USB-C PD 充放电与三合一充电管家**
  - 规格参数：机内充放电 IC：Injoinic IP2369（0x0504，4S 45 W USB-C PD 3.0，铭牌最大输入 20 V / 3 A = 60 W）；外置双电池+追踪器三合一充电管家（MCU 0x0500）
  - 功能：支持机身 USB-C 直充、底座触点充电与外置双槽顺序快充，兼顾户外移动电源补能。
  - 功能指标：最高 45 W PD 充电功率；0–100% 充电时间 60 min
  - 技术方案：机身主板集成英集芯 IP2369 双向升降压快充芯片，通过尾部 USB-C 口与底部触点双路受电。
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [open_ineb 固件包清单 (firmware_architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/firmware_architecture.md) · [FCC ID 标签与仓位实拍 (2BXIE-LZA5211)](https://fccid.io/2BXIE-LZA5211/Label/ID-Label-and-Location-9694879) · [Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details)

### MOD-08 · 射频、4 路天线与 UWB 追踪器（Wi-Fi 6 MIMO, BLE 5.4, MKSemi UWB & Motion Tracker）

- **Wi-Fi 6（2×2 MIMO）与 BLE 5.4 射频天线**
  - 规格参数：Wi-Fi 6（802.11ax 2.4G/5G 2Tx2Rx，Max EIRP 27.0/28.5 dBm）：2× INPAQ WA-F-LB-02-403 黑色 FPC 天线（30.1×10.1×0.13 mm，3M467 背胶 + 65 mm RF1.13 同轴线，增益 2.5/3.4 dBi）；BLE 5.4（Max EIRP 10.0 dBm）：板载 FR-4 走线天线（14.40×5.21 mm，1.2 dBi）；Wi-Fi/BLE 芯片丝印型号：
  - 功能：BLE 负责免密配网发现（ProtocolV0 FFF0-FFF3）；Wi-Fi 6 负责本地 AP（192.168.7.1）低延迟 H.265 图传、Zenoh-over-UCP 遥控与高速素材导出。
  - 功能指标：2×2 MIMO 双频吞吐支撑 4K 预览流不卡顿；天线净空区远离金属支架与电池电芯
  - 技术方案：2 片 Wi-Fi FPC 天线对称贴装于前躯干内壁高净空区，经 65 mm 同轴线接主板射频罩 IPEX 座；BLE 天线蚀刻于主板最前端净空缘。（注：Wi-Fi/BLE 具体射频芯片型号待揭屏蔽罩确认，留空。）
  - 依据来源：[FCC Wi-Fi FPC 天线原厂图纸 (WA-F-LB-02-403)](https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-Bluetooth-WiFi-9694820) · [FCC 5G WLAN 报告 CN26BMHD 004](https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-5G-WLAN-9694832) · [FCC 蓝牙板载天线图纸与 S11](https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-9683546) · [FCC BLE/2.4G 报告 CN26BMHD 003](https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-BLE-2-4G-WLAN-9694792) · [FCC RF Exposure 功率评估报告](https://fccid.io/2BXIE-LZA5211/RF-Exposure-Info/RF-Exposure-Info-9694878) · [open_ineb 系统架构 (architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/architecture.md) · [open_ineb 社区待拆解测量项](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#5-community-teardown-wish-list-prs-welcome)
- **UWB 定位模组与腕戴 Motion Tracker（MTA9100）**
  - 规格参数：机载 MKSemi UWB SoC（UART /dev/ttyS7 @ 921600，6489.6 MHz，PDoA 测向+测距，Max EIRP -20 dBm）+ INPAQ WAG-M-UWB-00-001 黄铜立柱天线（高 7.00 mm / 杆 Ø2.00 / 法兰 Ø2.50，-4.5 dBi）；腕戴追踪器 MTA9100（47×36×22 mm / 43 g，MKSemi UWB + Cortex-M0 辅控 + SPI IMU + ADC 摇杆 + 震动马达）；选配 LTE 模组（SIMCom SIM7600G-M11，0x0800）
  - 功能：不依赖手机或视觉，直接以 UWB 测距+测角引导 Beni 穿障寻人、摇杆手控与一键切模式，并兼容 UWB 零食发射器（0x0900）。
  - 功能指标：空旷有效控距 ≥30 m；50 Hz 因子图融合位姿输出；支持绑定 4 枚追踪器；追踪器续航 10 h
  - 技术方案：黄铜立柱天线通孔直焊于主板顶部 UWB 焊盘垂直出射；追踪器直连机载 UWB 模块，X5 端 `md_uwb_loc` 将距离/方位/俯仰角与头部 IMU 融合。
  - 依据来源：[FCC UWB 黄铜柱天线图纸 (WAG-M-UWB-00-001)](https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-WBT-9694877) · [FCC UWB WBT 报告 CN26BMHD 005](https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-WBT-9696732) · [FCC Motion Tracker 档案 (2BXIE-MTA9100)](https://fccid.io/2BXIE-MTA9100) · [open_ineb UWB 链路解析](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#41-motion-tracker-uwb-link) · [open_ineb 固件包清单 (firmware_architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/firmware_architecture.md) · [Mondo Robotics 官方规格页](https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details)

### MOD-09 · 交互声光、音频与扩展接口（RGBW LED Eyes, Audio Intercom, USB-C & MakerWorld Mounts）

- **双圆 RGBW 表情眼与声学交互系统**
  - 规格参数：2× Ø40.6 mm 乳白柔光 PC 扩散罩 + 2× Ø37 mm 环形 RGBW LED 灯板（各 3×M1.6 锁固，距罩 6.5 mm）；3/6 通道麦克风阵列 + Awinic AW88166 智能功放（I2C 0x35）+ 1 W 8 Ω MD20N 腔体扬声器（顶壳 7 孔蜂窝出音口）
  - 功能：以拟人化眼神动画传达跟踪、录制、低电与情绪状态；支持 48 kHz 20 ms Opus 实时双向语音对讲与交互音效。
  - 功能指标：眼神发光均匀无明显灯珠热点；语音对讲端到端延迟 ≤80 ms
  - 技术方案：LED 灯板通过头壳内部定位柱精确定位 6.5 mm 混光腔距；MD20N 扬声器带密封泡棉贴合头顶 7 孔蜂窝音孔，周边设左右 8 条散热栅。
  - 依据来源：[open_ineb 硬件逆向 (hardware.md)](https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md) · [open_ineb 系统架构 (architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/architecture.md) · [Open-Beni 官方材质贴图 (textures)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/textures) · [kpopRC 实拍 05:00 (侧面比例与发光眼)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=300s) · [kpopRC 拆解 09:12 (顶盖 7 孔蜂窝扬声器与散热栅)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=552s)
- **有线接口与 MakerWorld 头部扩展生态**
  - 规格参数：尾部 USB Type-C（PD 3.0 45 W + USB 2.0 MSD/RNDIS 192.168.123.1/ADB）；顶后部头部触点；底部充电触点；头部左右预埋 2× M4×6×OD6.0 mm 黄铜热熔嵌件 + 防转凹槽 + 橙红手拧耳/200 g 运动相机挂架
  - 功能：满足有线高速导片/调试/快充，并开放标准化机械挂载接口让用户自印替换耳、防撞面罩或挂载外部运动相机。
  - 功能指标：头部 M4 嵌件抗拉拔力 ≥400 N；外挂运动相机负载 ≤200 g 不影响云台稳定
  - 技术方案：头部双侧加强凸台预埋 M4 滚花热熔铜螺母，外部配防转扁槽，完全兼容官方运动相机支架与 MakerWorld 全系社区 3D 打印配件。
  - 依据来源：[open_ineb 系统架构 (architecture.md)](https://github.com/k5njm/open_ineb/blob/main/docs/architecture.md) · [open_ineb X5 OS 与总线 (x5_os_and_services.md)](https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md) · [MakerWorld Beni Parts 官方/社区配件合集](https://makerworld.com/en/collections/37985353-beni-parts) · [MakerWorld 头部金属嵌件手拧螺栓模型](https://makerworld.com/en/models/3499819-beni-the-robot-head-bolt-and-thumb-bolt) · [MakerWorld 镂空替换耳模型](https://makerworld.com/en/models/3452394-beni-robot-open-frame-ear-mondo-robotics) · [Mondo Robotics 支持中心 FAQ](https://www.mondorobotics.com/pages/support/product-tutorials)

### MOD-10 · 工程样机标准紧固与装配体系（Standardized M2.5/M2/M1.6/M4 Fasteners, Brass Inserts & DFM）

- **四级紧固件与滚花热熔铜螺母规范**
  - 规格参数：① 主承力/传动：M2.5 304 不锈钢内六角螺钉（ISO 4762）+ M2.5×4.5×OD3.8 铜螺母（柱外径 Ø6.8 mm / 沉头 Ø5.2 mm）；② 壳体合模与主板：M2 盘头/圆柱头螺钉 + M2×4.0×OD3.2 铜螺母（柱外径 Ø5.6–6.0 mm / 沉头 Ø4.4 mm）；③ 微型电路/光学：M1.6×4 螺钉 + Ø1.36 底孔/微嵌件；④ 头部耳座：M4×6×OD6.0 铜螺母
  - 功能：替代原厂难以手工拆装的极细微自攻螺钉，使 3D 打印（SLA/MJF/FDM）与 CNC 工程样机支持数十次反复拆装不滑丝、不断柱。
  - 功能指标：全机紧固件仅 4 种标准规格（18×M2.5、31×M2、20×M1.6、2×M4 嵌件）；热熔铜螺母反复拧紧 ≥30 次保持预紧力；所有螺柱壁厚 ≥1.2 mm 并带根部加强筋
  - 技术方案：直接对标参考工程壳体底壳_1112.stp（实测 9 颗 Ø3.2×4.8 mm M2 铜嵌件、4 颗 M2.5 嵌件、51 处拉螺栓柱）与上盖_1112.stp（22 处对位螺柱），在 FreeCAD SSOT 中将所有螺柱、沉头孔、止口、铜螺母与螺钉全部实模建出并做零干涉/全连通体检。
  - 依据来源：[Mondo-Robotics/Open-Beni 外形基准 (meshes)](https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes) · [kpopRC 拆解 05:55 (底壳 4 颗螺钉开盖)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s) · [MakerWorld 头部金属嵌件手拧螺栓模型](https://makerworld.com/en/models/3499819-beni-the-robot-head-bolt-and-thumb-bolt)
- **整机分层装调顺序（逆推自拆解）**
  - 规格参数：Layer 0 中壳主骨架预埋热熔铜螺母 → Layer 1 中置髋电机支架+双髋电机+同步带 → Layer 2 两侧大腿骨架/大轴承/同轴膝电机/弹簧推杆/电调板/小腿/快拆轮 → Layer 3 双目横梁+X5 主控板+4 路天线+BC-2 配电载板+线束点胶 → Layer 4 颈部云台电机+头部下壳/A350/OV50H/LED眼/扬声器/头上壳/红耳 → Layer 5 前躯干壳+后背罩止口合模锁钉+前胸护甲+4S 电池推入
  - 功能：确保 FreeCAD 中每个实体都有真实支撑面、装配方向与防呆定位基准，从下至上顺序可装可拆，无死角封闭干涉。
  - 功能指标：全机 100% 零件与承力骨架形成闭合连接图（0 悬空孤立件）；整机单人手工总装时间 ≤45 min
  - 技术方案：FreeCAD 装配树按 `Base_Body`、`Head_Yaw_Group`、`Left/Right_Thigh`、`Left/Right_Shin`、`Left/Right_Wheel` 刚体层级组织，与 Open-Beni URDF 运动树完全一致。
  - 依据来源：[kpopRC 拆解 05:55 (底壳 4 颗螺钉开盖)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s) · [kpopRC 拆解 06:55 (双宽 FPC 槽与线卡)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=415s) · [kpopRC 拆解 08:05 (弹簧推杆与金属小腿)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=485s) · [kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s) · [Open-Beni 官方 URDF (beni.urdf)](https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf)

## 二、完整工程零件明细表（BOM）

| 料号 | 模块 | 零件名称 | 核心规格 | 数量 | 工程材料 | 制造工艺 | 合计质量(g) | 装配与紧固方式 |
| :--- | :--- | :--- | :--- | ---: | :--- | :--- | ---: | :--- |
| `BN-SH-01` | `outer_shell` | 前躯干主外壳（带止口/加强筋/拉栓柱） | 壁厚 2.2mm · 止口 1.0×1.8mm · 双目/颈座开孔 | 1 | PC+ABS (样机 SLA韧性树脂/PA12) | SLA/MJF 3D打印 · 量产注塑 | 56.0 | 阶梯止口 + 4×M2×8 沉头螺钉锁入主骨架铜螺母 |
| `BN-SH-02` | `outer_shell` | 后背主板与电池仓护罩（带止口/检修孔） | 壁厚 2.2mm · 电池窗 64.5×76.5mm · 4×M2 沉头孔 | 1 | PC+ABS (样机 SLA韧性树脂/PA12) | SLA/MJF 3D打印 · 量产注塑 | 30.0 | 与前壳止口对接 + 4×M2×8 锁入主骨架后柱 |
| `BN-SH-03` | `outer_shell` | 前胸可拆防撞护甲 | 壁厚 2.2mm · 双目防撞护圈 Ø14.8mm | 1 | PA12 / ABS 炭黑高韧 | FDM/MJF 打印 · 官方开源STL | 18.0 | 4 处弹性卡扣快拆扣合于前躯干外壳 |
| `BN-SH-04` | `outer_shell` | Mondo 品牌橙红铭牌 | 13.5×4.6×2.2mm | 1 | PC+ABS 活力橙红 | SLA 喷漆 / 注塑 | 0.4 | 前壳右上定位槽 3M 背胶嵌装 |
| `BN-FR-01` | `inner_frame` | 中壳一体化承力主骨架（含筋格/FPC槽/轴承座） | 侧壁 4.5mm · 髋轴承座 Ø52H7 · 网格加强筋 1.5mm | 1 | PA6-GF30 (30%玻纤尼龙) | SLS PA12-GF / CNC POM / 注塑 | 102.0 | 全机主结构基准，预埋 20 颗 M2.5/M2 热熔铜螺母 |
| `BN-FR-02` | `inner_frame` | 中置双髋电机刚性支架 | 36×58×32mm · 底厚 4.0mm · 轴孔 Ø15mm | 1 | PA6-GF30 / 6061-T6 Al | SLS PA12-GF / CNC | 22.0 | 4×M2.5×8 锁固于主骨架底板铜螺母 |
| `BN-FR-03` | `inner_frame` | 后置电池滑轨仓与止挡锁扣 | 适配 63×51×75mm 电池 · 导轨厚 2.5mm | 1 | PA6-GF30 / PC+ABS | SLS / SLA 打印 | 18.0 | 4×M2×6 螺钉固联主骨架后隔板 |
| `BN-FR-04` | `inner_frame` | 左/右髋主轴承压盖法兰环 | OD Ø60mm / ID Ø46mm / 厚 3.0mm | 2 | 6061-T6 铝合金 | CNC 铣削阳极氧化 | 15.0 | 每侧 4×M2.5×8 螺栓压紧 Ø52 薄壁轴承外圈 |
| `BN-FR-05` | `inner_frame` | 电池仓 FCC 认证铭牌贴片 | 60.2×36.4×0.3mm · 2BXIE-LZA5211 | 1 | 耐高温阻燃 PET 铭牌 | 丝印背胶 | 0.8 | 贴装于电池仓前隔板内壁 |
| `BN-DR-01` | `locomotion` | 左/右髋关节无刷电机与 16T 金属主动带轮 | Ø28×24mm 电机 + Ø12mm 16T 钢/铝小带轮 · ±1.375 N·m | 2 | 硅钢/紫铜/7075带轮 | 标准外购 OTS + 定制轴 | 92.0 | 每颗 4×M2.5×6 端面螺栓锁固于中置支架 |
| `BN-DR-02` | `locomotion` | 左/右髋闭环齿形同步带 (104/105) | 宽 8.5mm · 厚 2.0mm · 玻纤绳芯氯丁橡胶 | 2 | 氯丁橡胶 + 玻纤芯 | 标准外购 OTS | 10.0 | 张紧啮合于 16T 主动轮与 36T 从动大轮 |
| `BN-DR-03` | `locomotion` | 左/右髋 6 辐外齿大从动带轮 (丝印 M2) | Ø56×12mm · 36T · 6 辐加强筋 | 2 | POM / PA6-GF30 高耐磨 | CNC POM / SLS / 注塑 | 44.0 | 6×M2.5×10 螺栓与大腿承力壳刚性同轴固联 |
| `BN-DR-04` | `locomotion` | 左/右髋大直径薄壁主轴承 | Ø52×Ø38×9mm (6808 / 交叉滚子类) | 2 | GCr15 高碳轴承钢 | 标准外购 OTS | 56.0 | 外圈压装于主骨架轴承座+压盖，内圈配大带轮轴颈 |
| `BN-DR-05` | `locomotion` | 左/右膝同轴高扭矩外转子无刷电机壳 | Ø46×16mm · 峰值力矩 ±3.60 N·m | 2 | 6061-T6 铝壳 + NdFeB 磁钢 | 定制外购电机 | 96.0 | 同轴嵌装于髋部从动轮内腔，输出端连杆驱动后膝 |
| `BN-DR-06` | `locomotion` | 左/右膝电机 12 槽紫铜绕组定子 | Ø39×11mm · 12 槽高槽满率绕组 | 2 | 硅钢叠片 + 漆包紫铜 | 定制外购电机 | 88.0 | 4×M2 螺钉锁固于大腿内部同轴定子座 |
| `BN-DR-07` | `locomotion` | 左/右大腿承力主结构壳（含悬架腔与加强筋） | 连杆中心距 70.0mm · 壁厚 2.8mm · 内筋 1.5mm | 2 | PA6-GF30 高刚度尼龙 | SLS PA12-GF / CNC / 注塑 | 92.0 | 前端 6×M2.5 接髋大轮，后端双耳铰接小腿膝销轴 |
| `BN-DR-08` | `locomotion` | 左/右大腿外侧检修护盖（带止口） | 壁厚 2.0mm · 止口 0.9×1.5mm · 4×M2 沉头孔 | 2 | PC+ABS 磨砂白 | SLA/MJF 3D打印 · 量产注塑 | 30.0 | 阶梯止口 + 4×M2×6 螺钉锁入大腿主壳铜螺母 |
| `BN-DR-09` | `locomotion` | 左/右膝弹簧储能推杆与高强铰链销轴 | 推杆筒 Ø13mm · 弹簧丝径 Ø2.1mm · 膝轴 Ø8mm | 2 | 65Mn 弹簧钢 + 304 销轴 + 6061 筒 | CNC 车铣 + 定制弹簧 | 48.0 | 推杆两端球头/双耳销轴连接大腿腔与后膝摇臂 |
| `BN-DR-10` | `locomotion` | 左/右小腿 CNC 金属工字连杆与轮端电机座 | 中心距 75.0mm · 工字减重筋 · 轮座 Ø44×20mm | 2 | 6061-T6 阳极氧化铝合金 | CNC 3/5 轴精密加工 | 89.8 | 上端双轴承铰接膝轴，下端 3×M2.5 锁固轮毂定子 |
| `BN-DR-11` | `locomotion` | 左/右轮毂无刷驱动电机定子组件 | Ø32×12mm · 峰值力矩 ±0.60 N·m · 400 rad/s | 2 | 硅钢 + 漆包紫铜 + 霍尔编码器 | 定制外购电机 | 76.0 | 压装并 3×M2 螺钉锁固于小腿轮端电机座 |
| `BN-DR-12` | `locomotion` | 标准静音快拆轮组（三辐轮毂+硅胶胎，配对） | Ø80×21.8mm · 32 格静音胎纹 · 单轮 52g（含快拆轴总成 ~77g） | 2 | 高耐磨硅橡胶 + PC/ABS 轮毂 | 双色包胶注塑 / 样机TPU+SLA | 154.0 | 三叶旋锁快拆卡口直装轮毂电机输出法兰 |
| `BN-DR-13` | `locomotion` | 越野大钉快拆轮组（选配互换）（选配） | Ø100×26.0mm · 24×3 排深钉 · 单轮 72g（不计入标配总重） | 2 | 高抓地硅橡胶 + PA12 轮毂 | 包胶注塑 / 样机TPU+MJF | 144.0 | 免工具旋锁互换 |
| `BN-OP-01` | `gimbal_cam` | 颈部中空轴无刷云台电机 (GIM 0x023F) | Ø42×16mm · 中空过线孔 Ø12mm · ±298° / ±0.1 N·m | 1 | 6061-T6 铝壳 + 铜绕组 + 磁编码器 | 定制外购云台电机 | 52.0 | 下法兰 4×M2.5 锁主骨架顶座，上法兰 4×M2.5 锁头部下壳 |
| `BN-OP-02` | `gimbal_cam` | 头部双圆筒上壳（含 7 孔蜂窝音口+散热栅+止口） | 壁厚 2.2mm · 止口 1.0×1.6mm · 7孔扬声器口+8条散热栅 | 1 | PC+ABS 磨砂白 | SLA/MJF 3D打印 · 量产注塑 | 42.0 | 阶梯止口 + 4×M2×8 拉栓柱锁入头部下壳铜螺母 |
| `BN-OP-03` | `gimbal_cam` | 头部双圆筒下壳（含颈座法兰/电路柱/M4耳座） | 壁厚 2.2mm · 内置 A350/LED/镜头柱 · 双侧 M4 嵌件凸台 | 1 | PC+ABS / PA12-GF | SLA/MJF 3D打印 · 量产注塑 | 44.0 | 底面 4×M2.5 锁固于颈部云台电机上法兰 |
| `BN-OP-04` | `gimbal_cam` | 4K 主相机模组 (OmniVision OV50H 1/1.3") | 50MP 1/1.3" CMOS · 20×18mm 矩形框 · 4K60 HDR | 1 | 铝合金镜座 + FR-4 传感器板 | 外购定制模组 | 22.0 | 4×M1.6×4 螺钉锁固于头部前桥架定位柱 |
| `BN-OP-05` | `gimbal_cam` | 主相机 155° f/2.8 超广角光学镜组 | 多片镀膜玻璃 · 曲面前镜无外平面保护片 | 1 | 多层 AR 镀膜光学玻璃 | 光学冷加工 + AA 主动对准 | 11.0 | 主动对准胶合/旋入 OV50H 镜筒 |
| `BN-OP-06` | `stereo_vision` | 前双目避障一体刚性横梁 (2×SC035HGS) | 74×11×14mm · 精确基线 60.07mm · 640×480 全局快门 | 1 | 6061-T6 铝合金/碳纤尼龙 + PCBA | CNC 支架 + SMT 模组 | 20.0 | 2×Ø2.0 定位销 + 2×M2×6 螺钉锁固于主骨架前下基准座 |
| `BN-OP-07` | `stereo_vision` | 双目 150° 鱼眼避障光学镜组 | 2× Ø12.6mm 等距畸变鱼眼镜组 | 2 | 光学玻璃 + 金属镜筒 | 光学外购 + Kalibr 出厂标定 | 8.0 | AA 对准固联于双目横梁传感器座 |
| `BN-EL-01` | `compute_elec` | 主控计算板 (Sunrise X5 + 32GB eMMC + IP2369 + PMU + IMU) | 58×66×1.6mm · 8 层 HDI 沉金 · USB-C / microSD / 射频罩 | 1 | FR-4 (Tg170) + 电子元器件 | SMT 8层 HDI 沉金 PCBA | 38.0 | 4×M2×5 螺钉锁固于主骨架 4 处 Ø5.6mm 铜柱 |
| `BN-EL-02` | `compute_elec` | Sunrise X5 铝合金 6 鳍片散热器与导热硅脂垫 | 22×22×6.5mm · 6 鳍片阳极氧化 + 导热垫 | 1 | 6061-T6 铝合金 + 6 W/mK 导热垫 | CNC 铣削 / 型材挤压 | 12.0 | 导热背胶/弹性压片贴合于 Sunrise X5 SoC 顶面 |
| `BN-EL-03` | `compute_elec` | 头部 A350 影像副板 (ISP + 头部 IMU + AW88166 功放) | 26×68×1.6mm · 6 层沉金 · SPI-NAND + LPDDR5 | 1 | FR-4 + 电子元器件 | SMT 6层沉金 PCBA | 16.0 | 4×M1.6×4 螺钉锁固于头部下壳定位柱 |
| `BN-EL-04` | `compute_elec` | 主电源配电与电机载板 (BC-2 E466435) | 60×52×1.6mm · 2oz 厚铜 · 4 块导电泡棉 + 6 路接口 | 1 | FR-4 2oz 厚铜 + 镀镍泡棉 | SMT 4层厚铜 PCBA | 24.0 | 3×M2×6 橡胶减震螺钉锁入主骨架后隔板铜螺母 |
| `BN-EL-05` | `compute_elec` | 左/右腿 3 路分布式 FOC 电调板 (0x0200/01/02) | 26×16×2.0mm · 3×ARM Cortex-M · 3Mbps UART | 2 | FR-4 2oz 厚铜 + MOSFET | SMT 4层厚铜 PCBA | 19.0 | 每板 3×M1.6×4 螺钉锁固于大腿主壳内壁柱 |
| `BN-EL-06` | `compute_elec` | 主控/云台/双目屏蔽 FPC 排线组（3 条） | 12mm 主干 FPC + 9mm 过颈部 FPC + 14mm 双目 FPC | 3 | 聚酰亚胺 PI + 黑色 EMI 屏蔽膜 | 双层/四层挠性 FPC 加工 | 10.5 | 沿中壳防磨凹槽走线，ZIF/BTB 插接后点涂热熔胶防脱 |
| `BN-EL-07` | `compute_elec` | 电机大电流红黑硅胶电源线束 | 18 AWG 超软硅胶线 · 焊盘点涂防震硅胶 | 1 | 镀锡无氧铜 + 硅胶外皮 | 定制线束加工 | 16.0 | 焊接于 BC-2 载板大电流焊盘，醋酸布胶带压线 |
| `BN-EL-08` | `compute_elec` | 四芯绞合编码器 / 3Mbps UART 信号线束 | 28 AWG 4 芯绞合（红/绿/蓝/黑）+ GH1.25 端子 | 1 | 镀锡铜 + PVC/硅胶 | 定制线束加工 | 8.0 | 卡入中壳左右两侧注塑线卡槽 |
| `BN-PW-01` | `power_bms` | 4S 智能电池包阻燃外盒（含查电按键/锁扣） | 63×51×75mm · 壁厚 1.8mm · 9 针母口防呆槽 | 1 | PC+ABS UL94 V-0 阻燃白 | SLA阻燃树脂 / 注塑超声焊 | 48.0 | 沿电池仓滑轨插入并由底部弹性锁扣锁紧 |
| `BN-PW-02` | `power_bms` | 4S 2210mAh 18650 动力串联电芯组 | 4× Ø18×65mm · 14.4V / 31.83Wh · 镍片点焊 | 4 | NMC 18650 锂离子电芯 | 电芯分容配对 + 镍片点焊 | 186.0 | 2×2 电芯支架固定于电池盒内腔 |
| `BN-PW-03` | `power_bms` | 智能电池 BMS 保护板 (NB401 STM32) | 42×52×1.6mm · STM32 0x0A00 · I2C 0x16 · 4 LED | 1 | FR-4 + 保护 MOS + 镍片 | SMT PCBA | 15.0 | 2×M1.6 螺钉固定于电芯顶支架，点焊连接电芯总正负与均衡线 |
| `BN-PW-04` | `power_bms` | 9 针镀金刀片式防呆电池连接器 | 9× 镀金紫铜/黄铜刀片 + LCP 高温塑壳 | 1 | 镀金黄铜 + LCP 塑胶 | 标准外购 OTS | 7.0 | 直焊于 BC-2 配电载板底缘，盲插对接电池包 |
| `BN-RF-01` | `rf_uwb` | Wi-Fi 6 FPC 天线 (INPAQ WA-F-LB-02-403) | 30.1×10.1×0.13mm + 65mm RF1.13 同轴线 + IPEX | 2 | 聚酰亚胺 FPC + RF1.13 同轴 | 标准外购天线 | 3.2 | 3M467 背胶贴于前躯干左右内壁高净空区，IPEX 扣接主板 |
| `BN-RF-02` | `rf_uwb` | 蓝牙 BLE 5.4 板载 FR-4 走线天线 | 14.40×5.21mm · 50Ω · 1.2 dBi（蚀刻于主板） | 1 | PCB 覆铜蚀刻（含于主板） | 随主控 PCB 一体蚀刻 | 0.1 | 主控板前缘射频净空区一体成型 |
| `BN-RF-03` | `rf_uwb` | UWB 黄铜立柱天线 (INPAQ WAG-M-UWB-00-001) | 总高 7.00mm · 杆 Ø2.00 · 法兰 Ø2.50×0.50 · 6489.6 MHz | 1 | H59 黄铜镀黑镍 | 精密车削外购 | 0.4 | 通孔直焊于主控板 UWB 射频焊盘 |
| `BN-IN-01` | `interaction` | 左/右眼 RGBW 乳白柔光扩散罩 | Ø40.6×3.0mm · 高雾度透光 PC | 2 | 乳白光学扩散 PC | 光学注塑 / 磨砂光敏树脂 | 10.0 | 卡扣嵌装于头部前圆筒阶梯槽 |
| `BN-IN-02` | `interaction` | 左/右眼环形 RGBW LED 驱动灯板 | Ø37×1.4mm · 距扩散罩 6.5mm | 2 | 白色阻焊 FR-4 + RGBW LED | SMT PCBA | 8.4 | 每板 3×M1.6×4 螺钉锁固于眼筒内部定位柱 |
| `BN-IN-03` | `interaction` | 1W 8Ω 腔体扬声器 (MD20N) | Ø20×5.5mm · 密封泡棉环 | 1 | NdFeB 磁路 + PC 音腔 | 标准外购 OTS | 7.5 | 压装贴合于头部上壳 7 孔蜂窝出音口正下方 |
| `BN-IN-04` | `interaction` | 头部左/右橙红可换耳朵与一字手拧栓 | 18×9.5×42mm · M4 螺纹防转定位槽 | 2 | PC+ABS 橙红 + 304 M4 螺柱 | SLA/FDM 打印 · MakerWorld 兼容 | 17.0 | 手拧旋入头部双侧 M4 黄铜热熔嵌件 |
| `BN-HW-01` | `fasteners` | M2.5×8 304 不锈钢内六角圆柱头螺钉 (ISO 4762) | M2.5×8mm · 承力骨架/髋轴承压盖/电机架/颈云台座 | 24 | 304 不锈钢 (A2-70) | 标准外购 OTS | 10.1 | 旋入 M2.5×4.5 滚花热熔铜螺母或 6061 螺纹孔 |
| `BN-HW-02` | `fasteners` | M2.5×4.5×OD3.8 mm 滚花热熔黄铜螺母 | ID M2.5 / OD Ø3.8mm / L 4.5mm（底孔 Ø3.5mm） | 20 | H59 环保黄铜 | 标准外购 OTS（热熔预埋） | 5.6 | 220°C 恒温烙铁垂直压入主骨架与大腿主壳 Ø3.5mm 预留孔 |
| `BN-HW-03` | `fasteners` | M2×6 / M2×8 304 不锈钢内六角盘头螺钉 (ISO 7380) | M2×6/8mm · 外壳合模/X5主板/PDB减震/双目/腿盖/头壳 | 32 | 304 不锈钢 (A2-70) | 标准外购 OTS | 7.7 | 穿过外沉头 Ø4.4mm 过孔旋入 M2×4 铜螺母 |
| `BN-HW-04` | `fasteners` | M2×4.0×OD3.2 mm 滚花热熔黄铜螺母 | ID M2 / OD Ø3.2mm / L 4.0mm（对标底壳_1112 实测 Ø3.2 嵌件） | 32 | H59 环保黄铜 | 标准外购 OTS（热熔预埋） | 5.4 | 热熔预埋于主骨架、头下壳、大腿主壳 Ø3.0mm 预留孔 |
| `BN-HW-05` | `fasteners` | M1.6×4 304 不锈钢微型螺钉 | M1.6×4mm · A350副板/OV50H镜头/LED眼板/腿电调板 | 20 | 304 不锈钢 | 标准外购 OTS | 2.2 | 旋入 Ø1.36mm 微柱底孔（对标参考壳体实测 Ø1.36 孔） |
| `BN-HW-06` | `fasteners` | M4×6×OD6.0 mm 头部外设滚花热熔黄铜螺母 | ID M4 / OD Ø6.0mm / L 6.0mm · MakerWorld 兼容 | 2 | H59 黄铜 | 标准外购 OTS（热熔预埋） | 1.9 | 热熔预埋于头部双侧耳座加强凸台 |
