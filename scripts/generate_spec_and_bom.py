# -*- coding: utf-8 -*-
"""
Generate Engineering-Prototype Grade Product Specification SSOT (10 Complete Modules:
Specs -> Functions -> Quantitative Metrics -> Technical Solution -> Multi-Source Links)
AND Complete Engineering BOM SSOT (all physical parts, materials, processes, fasteners, mass budget).

Outputs:
  - reference/beni_spec_ssot.json  (Upgraded 10-module spec SSOT, backwards-compatible with Tab 2)
  - reference/beni_bom_ssot.json   (Complete engineering BOM SSOT mapped 1:1 to FreeCAD parts)
  - docs/SPEC-001-beni-4k-product-spec-and-bom.md (Concise text-links style review document)
"""
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(ROOT, "reference")
DOCS_DIR = os.path.join(ROOT, "docs")
os.makedirs(DOCS_DIR, exist_ok=True)

# Reusable verified source links
S = {
    "fcc_label": {"label": "FCC ID 标签与仓位实拍 (2BXIE-LZA5211)", "url": "https://fccid.io/2BXIE-LZA5211/Label/ID-Label-and-Location-9694879"},
    "fcc_5g": {"label": "FCC 5G WLAN 报告 CN26BMHD 004", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-5G-WLAN-9694832"},
    "fcc_ble": {"label": "FCC BLE/2.4G 报告 CN26BMHD 003", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-BLE-2-4G-WLAN-9694792"},
    "fcc_wbt": {"label": "FCC UWB WBT 报告 CN26BMHD 005", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-WBT-9696732"},
    "fcc_rf_exp": {"label": "FCC RF Exposure 功率评估报告", "url": "https://fccid.io/2BXIE-LZA5211/RF-Exposure-Info/RF-Exposure-Info-9694878"},
    "fcc_ant_wifi": {"label": "FCC Wi-Fi FPC 天线原厂图纸 (WA-F-LB-02-403)", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-Bluetooth-WiFi-9694820"},
    "fcc_ant_ble": {"label": "FCC 蓝牙板载天线图纸与 S11", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-9683546"},
    "fcc_ant_uwb": {"label": "FCC UWB 黄铜柱天线图纸 (WAG-M-UWB-00-001)", "url": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-WBT-9694877"},
    "fcc_tracker": {"label": "FCC Motion Tracker 档案 (2BXIE-MTA9100)", "url": "https://fccid.io/2BXIE-MTA9100"},
    "official_spec": {"label": "Mondo Robotics 官方规格页", "url": "https://www.mondorobotics.com/products/beni-camera-robot#yg-product-details"},
    "official_faq": {"label": "Mondo Robotics 支持中心 FAQ", "url": "https://www.mondorobotics.com/pages/support/product-tutorials"},
    "openbeni_repo": {"label": "Mondo-Robotics/Open-Beni 官方仓库", "url": "https://github.com/Mondo-Robotics/Open-Beni"},
    "openbeni_urdf": {"label": "Open-Beni 官方 URDF (beni.urdf)", "url": "https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/urdf/beni.urdf"},
    "openbeni_xml": {"label": "Open-Beni 官方 MuJoCo (beni.xml)", "url": "https://github.com/Mondo-Robotics/Open-Beni/blob/main/assets/beni_base/mjcf/beni.xml"},
    "openbeni_meshes": {"label": "Open-Beni 官方 3D 网格 (meshes)", "url": "https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes"},
    "openbeni_tex": {"label": "Open-Beni 官方材质贴图 (textures)", "url": "https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/textures"},
    "openbeni_mdp": {"label": "Open-Beni RL 运动环境 (mdp.py)", "url": "https://github.com/Mondo-Robotics/Open-Beni/blob/main/python/beni_rl/mdp.py"},
    "openbeni_jump": {"label": "Open-Beni 跳跃策略 (jump.py)", "url": "https://github.com/Mondo-Robotics/Open-Beni/blob/main/python/beni_rl/jump.py"},
    "ineb_hw": {"label": "open_ineb 硬件逆向 (hardware.md)", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md"},
    "ineb_arch": {"label": "open_ineb 系统架构 (architecture.md)", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/architecture.md"},
    "ineb_x5": {"label": "open_ineb X5 OS 与总线 (x5_os_and_services.md)", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/x5_os_and_services.md"},
    "ineb_fw": {"label": "open_ineb 固件包清单 (firmware_architecture.md)", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/firmware_architecture.md"},
    "ineb_uwb": {"label": "open_ineb UWB 链路解析", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#41-motion-tracker-uwb-link"},
    "ineb_wish": {"label": "open_ineb 社区待拆解测量项", "url": "https://github.com/k5njm/open_ineb/blob/main/docs/hardware.md#5-community-teardown-wish-list-prs-welcome"},
    "yt_0135": {"label": "kpopRC 拆解 01:35 (前胸护甲与双目窗)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=95s"},
    "yt_0140": {"label": "kpopRC 实测 01:40 (桌面垂直起跳)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=100s"},
    "yt_0222": {"label": "kpopRC 拆解 02:22 (静音胎 vs 越野胎)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=142s"},
    "yt_0250": {"label": "kpopRC 实测 02:50 (高速沥青跟拍)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=170s"},
    "yt_0500": {"label": "kpopRC 实拍 05:00 (侧面比例与发光眼)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=300s"},
    "yt_0555": {"label": "kpopRC 拆解 05:55 (底壳 4 颗螺钉开盖)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s"},
    "yt_0627": {"label": "kpopRC 拆解 06:27 (BC-2 载板丝印与点胶)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=387s"},
    "yt_0655": {"label": "kpopRC 拆解 06:55 (双宽 FPC 槽与线卡)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=415s"},
    "yt_0755": {"label": "kpopRC 拆解 07:55 (中置髋电机与主动小带轮)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=475s"},
    "yt_0802": {"label": "kpopRC 拆解 08:02 (齿形同步带 104/105)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=482s"},
    "yt_0805": {"label": "kpopRC 拆解 08:05 (弹簧推杆与金属小腿)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=485s"},
    "yt_0837": {"label": "kpopRC 拆解 08:37 (同轴膝电机定子与大轴承)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=517s"},
    "yt_0850": {"label": "kpopRC 拆解 08:50 (9 针镀金刀片电池座)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=530s"},
    "yt_0855": {"label": "kpopRC 拆解 08:55 (配电载板脱壳全貌)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=535s"},
    "yt_0910": {"label": "kpopRC 拆解 09:10 (头部主摄矩形框)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=550s"},
    "yt_0912": {"label": "kpopRC 拆解 09:12 (顶盖 7 孔蜂窝扬声器与散热栅)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=552s"},
    "yt_0920": {"label": "kpopRC 拆解 09:20 (全机 Knolling 爆炸平铺)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=560s"},
    "yt_0955": {"label": "kpopRC 实测 09:55 (连续木台阶跳跃)", "url": "https://www.youtube.com/watch?v=Ds3sKpndzTA&t=595s"},
    "mw_col": {"label": "MakerWorld Beni Parts 官方/社区配件合集", "url": "https://makerworld.com/en/collections/37985353-beni-parts"},
    "mw_bolt": {"label": "MakerWorld 头部金属嵌件手拧螺栓模型", "url": "https://makerworld.com/en/models/3499819-beni-the-robot-head-bolt-and-thumb-bolt"},
    "mw_ear": {"label": "MakerWorld 镂空替换耳模型", "url": "https://makerworld.com/en/models/3452394-beni-robot-open-frame-ear-mondo-robotics"},
    "ref_step": {"label": "Mondo-Robotics/Open-Beni 外形基准 (meshes)", "url": "https://github.com/Mondo-Robotics/Open-Beni/tree/main/assets/beni_base/meshes"},
}

SPEC_SSOT = {
    "product": {
        "name": "Mondo Robotics Beni 4K Camera Robot",
        "model": "LZA5211",
        "codename": "LZ100 / LZ110",
        "manufacturer": "Shenzhen Mondo Technology Co., Ltd. (妙动科技)",
        "fcc_id": "2BXIE-LZA5211",
        "tracker_fcc_id": "2BXIE-MTA9100",
        "ic_id": "36011-LZA5211",
        "prototype_standard": "SLA/MJF 3D打印 + CNC 6061-T6 + ISO M2.5/M2/M1.6/M4 滚花热熔铜螺母体系",
    },
    "modules": [
        # 1. 外覆壳体与防撞护甲
        {
            "id": "outer_shell",
            "code": "MOD-01",
            "name": "外覆壳体与防撞护甲",
            "subtitle": "Outer Enclosures, Lip-Groove & Protective Armor",
            "accent": "#2d5a47",
            "rows": [
                {
                    "item": "整机包络、质量与环境边界",
                    "spec": "站立三围 166×215×218 mm；整机质量 1.80 kg（FCC 含配件实称 1.90 kg）；有效载荷 300 g（头部挂架 ≤200 g）；无防水 IP 等级；工作温度 0~40 °C（FCC 认证 -10~+45 °C）",
                    "function": "定义整机空间边界、质量惯量上限与安全运行气候窗口，约束内部堆叠与气动散热空间。",
                    "metrics": "整机总重 ≤1.85 kg；站立质心高度 110±5 mm；单壳跌落 1.0 m 不影响内部电气功能",
                    "tech_solution": "躯干 150.6×78.6×77.6 mm（URDF 608.4 g）+ 头部 110.2×121.8×85.4 mm（227.1 g）+ 左右轮足（单侧 420.9 g）；外观面采用细腻磨砂白微橘皮咬花。",
                    "sources": [S["official_spec"], S["fcc_5g"], S["openbeni_urdf"], S["fcc_wbt"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/official/beni_hero.png", "caption": "官方整机三视图造型"},
                        {"type": "img", "src": "assets/evidence/fcc/id_label_p1.png", "caption": "FCC 标签 60.2×36.4 mm 及电池仓实贴位"},
                    ],
                },
                {
                    "item": "躯干前壳与后背检修罩",
                    "spec": "主壁厚 2.2 mm；壳间止口 1.0×1.8 mm（装配间隙 0.20 mm）；内壁加强筋厚 1.2 mm；6 处 M2 拉螺栓柱（沉头 Ø4.4 mm / 过孔 Ø2.3 mm）与底壳 4×M2 检修孔",
                    "function": "包覆电子栈与双髋同步带传动腔，防尘防碎石飞溅，并支持 4 颗底/背螺钉快速开盖维护。",
                    "metrics": "合模段差 ≤0.25 mm；无悬空悬臂；壳体静态 1G/2.5G 载荷安全系数 SF ≥2.5",
                    "tech_solution": "样机阶段采用 PC-Like 韧性树脂 SLA 或 PA12-MJF 制造（量产 PC+ABS 注塑），对标底壳_1112/上盖_1112 阶梯止口与沉头拉栓柱，与中壳承力骨架 M2×4 热熔铜螺母刚性锁固。",
                    "sources": [S["yt_0555"], S["yt_0920"], S["openbeni_tex"], S["ref_step"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/16_full_knolling_0920.jpg", "caption": "09:20 整机全零件 Knolling 爆炸平铺"},
                        {"type": "img", "src": "assets/evidence/teardown/04_head_eyes_lens_0500.jpg", "caption": "05:00 真机侧面比例与分型线"},
                    ],
                },
                {
                    "item": "前胸可拆防撞护甲与品牌铭牌",
                    "spec": "炭黑前胸护甲壁厚 2.2 mm，双目护圈高出 2.2 mm（内孔 Ø14.8 mm 避让 150° 鱼眼）；Mondo 橙红铭牌 13.5×4.6×2.2 mm",
                    "function": "作为牺牲件吸收高速撞击马路牙子、台阶跌落时的正面冲击，保护下缘双目避障镜头组。",
                    "metrics": "免工具卡扣快拆更换时间 ≤15 s；双目视场遮挡率 0%",
                    "tech_solution": "官方开源护甲 STL（支持 FDM 打印 ABS/PETG/TPU 替换），通过弹性扣位卡合于前躯干壳定位槽，撞碎后仅换护甲不伤主体。",
                    "sources": [S["yt_0135"], S["official_faq"], S["mw_col"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/01_front_battery_0135.jpg", "caption": "01:35 前胸可拆炭黑防撞护甲"},
                        {"type": "img", "src": "assets/evidence/official/chest_plate.png", "caption": "官方快拆前胸防撞护甲（支持自印）"},
                    ],
                },
            ],
        },
        # 2. 内部承力骨架与热管理
        {
            "id": "inner_frame",
            "code": "MOD-02",
            "name": "内部承力骨架与走线结构",
            "subtitle": "Load-Bearing Core Skeleton, Bearing Seats & Routing",
            "accent": "#3f6212",
            "rows": [
                {
                    "item": "中壳一体化承力主骨架",
                    "spec": "主侧墙厚 4.5 mm，顶/底承力板厚 2.5–3.0 mm，纵横加强筋 1.5 mm；两侧同轴髋轴承座 Ø52.0 H7；4×M2 主板铜柱 + 3×M2 PDB 减震柱 + 8×M2.5 轴承压盖螺孔",
                    "function": "承担全机结构基准：将双轮足跳跃落地冲击、髋电机反作用力矩与头部惯性载荷闭环传递，避免外壳与 PCB 受力变形。",
                    "metrics": "2.5G 落地冲击峰值位移 ≤0.40 mm；最小静力学安全系数 SF ≥2.0；左右髋轴同轴度 ≤0.10 mm",
                    "tech_solution": "样机采用 PA6-GF30（30% 玻纤增强尼龙，E=8500 MPa，σy=130 MPa）SLS/CNC 或高刚度碳纤增强尼龙制造，预埋 M2.5/M2 滚花热熔铜螺母并集成背面双宽 FPC 防磨凹槽与左右四芯线卡扣。",
                    "sources": [S["yt_0655"], S["yt_0755"], S["yt_0920"], S["ref_step"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/07_fpc_routing_0655.jpg", "caption": "06:55 中壳背面双宽 FPC 防磨凹槽与左右线卡"},
                    ],
                },
                {
                    "item": "中置双髋电机刚性支架",
                    "spec": "三墙框式支架 36×58×32 mm，底板厚 4.0 mm，双电机同轴孔 X=0 / Z=-13.5 mm；4×M2.5 螺栓固联骨架底板",
                    "function": "高刚度固定左/右两颗髋部驱动电机，维持同步带 18 mm 中心距与齿形啮合张力，防止急加速跳齿。",
                    "metrics": "满载 ±1.375 N·m 扭矩下电机轴偏摆 ≤0.05 mm",
                    "tech_solution": "采用 PA6-GF30 或 CNC 6061-T6 加工，双电机端面各 4×M2.5 法兰锁固，底部经 4×M2.5 螺栓穿过底板旋入主骨架铜嵌件。",
                    "sources": [S["yt_0755"], S["yt_0802"], S["yt_0920"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/08_dual_motors_cavity_0755.jpg", "caption": "07:55 机身内腔中置电机与金属主动齿轴"},
                    ],
                },
                {
                    "item": "后置电池滑轨仓与散热导流",
                    "spec": "仓体净空 52.5×64.5×76.5 mm；左右导向滑轨厚 2.5 mm；内壁预留 60.2×36.4 mm FCC 铭牌贴装区；X5 SoC 配 6 鳍片阳极氧化铝散热器 + 铜箔/导热垫",
                    "function": "实现 4S 电池盲插导向、防反插与底部弹性锁止，同时将 Sunrise X5 10 TOPS 满载功耗导出机身。",
                    "metrics": "电池插拔寿命 ≥500 次不松脱；4K60 连续跟拍 SoC 结温 ≤85 °C",
                    "tech_solution": "电池滑轨与中壳后隔板通过 4×M2 螺钉及定位止口一体化装配；SoC 顶部压接 6061-T6 鳍片散热器并贴附 EMI 铜屏蔽箔。",
                    "sources": [S["fcc_label"], S["yt_0627"], S["yt_0850"]],
                    "media": [],
                },
            ],
        },
        # 3. 7-DOF 轮足传动与主动悬架
        {
            "id": "locomotion",
            "code": "MOD-03",
            "name": "7-DOF 轮足传动与主动悬架",
            "subtitle": "Hip Belt Drive, Coaxial Knee, Spring Suspension & Wheels",
            "accent": "#0e7490",
            "rows": [
                {
                    "item": "整机运动学构型与动力指标",
                    "spec": "7 DOF 反关节双轮足（2髋+2膝+2轮+1头）；轮距 186 mm；站立质心高 110 mm（可调 100–120 mm）；最高速度 8.0 m/s（28.8 km/h）；转向 ±5.0 rad/s",
                    "function": "实现全地形自平衡高速巡航、254 mm 原地垂直起跳、100–200 mm 台阶攀爬、越障及倒地自主翻身。",
                    "metrics": "最大垂直起跳 ≥254 mm；越障高度 ≥200 mm；倒地自复原成功率 ≥95%",
                    "tech_solution": "严格对齐 Open-Beni URDF 关节坐标（髋 Y=±48 mm、大腿长 70.0 mm 偏置 Y=±24 mm、小腿长 75.0 mm 偏置 Y=±8 mm），端侧运行 MNN/ONNX 强化学习策略（rnn_3in1/jump_auto/recover）。",
                    "sources": [S["openbeni_urdf"], S["openbeni_mdp"], S["openbeni_jump"], S["ineb_x5"], S["yt_0140"], S["yt_0955"]],
                    "media": [
                        {"type": "gif", "src": "assets/evidence/teardown/clip_highspeed.gif", "caption": "02:49 沥青路面 8 m/s 高速跟拍"},
                        {"type": "gif", "src": "assets/evidence/teardown/clip_jump.gif", "caption": "01:38 桌面原地垂直起跳"},
                        {"type": "gif", "src": "assets/evidence/teardown/clip_stairs.gif", "caption": "09:53 户外连续多级台阶跳跃"},
                    ],
                },
                {
                    "item": "髋关节同步带减速模组（L1/R1）",
                    "spec": "中置无刷电机 Ø28×24 mm + 16T 金属小带轮（Ø12 mm）+ 闭环齿形同步带（印号 104/105，宽 8.5 mm）+ 白色 6 辐外齿大从动轮（Ø56×12 mm，丝印 M2）+ 大直径薄壁轴承（Ø52×Ø38×9 mm）；力矩 ±1.375 N·m；行程 -145°~+395°",
                    "function": "将髋驱动质量集中于躯干质心附近降低腿部转动惯量，实现无背隙、耐冲击的一级减速传动。",
                    "metrics": "峰值髋扭矩 ≥1.375 N·m；最大角速度 209 rad/s；传动背隙 ≤0.3°",
                    "tech_solution": "大带轮通过 6×M2.5 螺栓与大腿承力壳刚性连接，外圈压装 Ø52 mm 薄壁交叉滚子/深沟球轴承，轴承由 4×M2.5 压盖法兰锁紧在中壳主骨架上。",
                    "sources": [S["yt_0755"], S["yt_0802"], S["openbeni_xml"], S["openbeni_urdf"]],
                    "media": [
                        {"type": "gif", "src": "assets/evidence/teardown/clip_motors_internal.gif", "caption": "07:54 拆开机身显露双同步带髋驱与同轴膝电机"},
                        {"type": "img", "src": "assets/evidence/teardown/20_dual_motor_top_482s.jpg", "caption": "08:02 中置小带轮与 104/105 齿形同步带"},
                    ],
                },
                {
                    "item": "膝关节同轴外转子电机与弹簧悬架（L2/R2）",
                    "spec": "同轴嵌装 Ø46×16 mm 12 槽高扭矩外转子无刷电机；大腿壳（主承力壳+外检修盖，6×M2 锁固，连杆距 70.0 mm）；内置螺旋储能弹簧推杆（线径 Ø2.1 mm）；力矩 ±3.60 N·m；行程 -45°~+65°",
                    "function": "同轴封装爆发力膝驱电机并并联弹簧连杆，落地压缩蓄能缓冲、起跳瞬间叠加释放助推 254 mm 腾空。",
                    "metrics": "峰值膝扭矩 ≥3.60 N·m；最大角速度 149 rad/s；大腿壳 2.5G 落地 SF ≥2.2",
                    "tech_solution": "膝电机定子锁固于大腿内部同轴座，外转子经连杆驱动后膝销轴；大腿改为可制造的「PA6-GF30 主承力骨架壳 + PC/ABS 外侧检修盖（带止口与 6×M2 螺柱）」，内置弹簧推杆双耳铰链销轴。",
                    "sources": [S["yt_0805"], S["yt_0837"], S["openbeni_xml"], S["openbeni_urdf"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/21_motor_stator_closeup_517s.jpg", "caption": "08:37 同轴膝电机 12 槽铜绕组、外齿圈与薄壁大轴承"},
                        {"type": "img", "src": "assets/evidence/teardown/10_dual_motors_wiring_0805.jpg", "caption": "08:05 大腿壳内弹簧储能推杆与金属小腿"},
                    ],
                },
                {
                    "item": "CNC 金属小腿连杆与快拆双轮组（LW/RW）",
                    "spec": "小腿连杆长 75.0 mm（6061-T6 铝合金，质量 82.9 g）；轮毂无刷电机座 Ø44×20 mm（URDF 包络 Ø50×20 mm），力矩 ±0.60 N·m；标准静音轮 Ø80×21.8 mm（52 g）；越野大钉轮 Ø100×26.0 mm（72 g）",
                    "function": "传递高速滚动驱动力与抗扭弯矩，支持室内低噪巡航与草地/碎石非铺装越野路面免工具秒换轮。",
                    "metrics": "单轮最大转速 400 rad/s；小腿 CNC 连杆 2.5G 冲击 SF ≥4.0；换轮耗时 ≤10 s",
                    "tech_solution": "小腿采用 6061-T6 CNC 工字加强筋结构，上端压装双微型球轴承套接膝轴，下端集成轮毂定子座与三叶旋锁快拆卡口，轮胎采用高耐磨硅橡胶模压胎纹。",
                    "sources": [S["official_spec"], S["openbeni_xml"], S["openbeni_meshes"], S["yt_0222"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/18_wheels_tread_142s.jpg", "caption": "02:22 标准细格静音胎 vs 越野三排大钉胎"},
                        {"type": "img", "src": "assets/evidence/official/offroad_wheels.png", "caption": "官方越野轮套件（Ø100 mm / 72 g）"},
                    ],
                },
            ],
        },
        # 4. 4K 主相机与头部云台系统
        {
            "id": "gimbal_cam",
            "code": "MOD-04",
            "name": "4K 主相机与头部云台系统",
            "subtitle": "OV50H 4K60 Camera, HybridFlow 3.0 & Yaw/Roll Gimbal",
            "accent": "#6d28d9",
            "rows": [
                {
                    "item": "主相机传感器与超广角光学模组",
                    "spec": "OmniVision OV50H（1/1.3\" 50 MP CMOS）；光圈 f/2.8；超广角 155° FOV；ISO 100–25600；快门最慢帧率至 1/8000 s；内嵌 20×18 mm 矩形黑框无外置平面玻璃；镜头安装螺纹规格：",
                    "function": "采集高动态范围 4K60 运动跟拍影像，低照度下依靠 1/1.3 英寸大底控制噪点与运动模糊。",
                    "metrics": "4K60 HDR 10-bit HEVC 连续录制无掉帧；支持 3K 9:16 竖拍与 1080p120 慢动作",
                    "tech_solution": "采用动作相机级 1/1.3\" OV50H 模组通过 4×M1.6 螺钉固定于头部前桥架金属/高刚度支座，MIPI-CSI 短距直连头部 A350 ISP 副板。（注：原厂镜头螺纹 M12/M14/M16 或 AA 胶合待实物卡尺拆测，留空不臆造。）",
                    "sources": [S["ineb_hw"], S["official_spec"], S["yt_0910"], S["ineb_wish"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/15_head_top_vents_0910.jpg", "caption": "09:10 双眼居中矩形黑框 4K 镜头"},
                    ],
                },
                {
                    "item": "头部双圆筒上下合模外壳与云台机构",
                    "spec": "颈部无刷云台电机 Ø42×16 mm（ESC 0x023F，主板标 GIM，4×M2.5 锁固于 Z=+36.9 mm 颈座）；Yaw 行程 ±298°（±5.20 rad，±0.1 N·m）；Roll 微稳 ±2.86°；头壳拆分为上/下壳（壁厚 2.2 mm + 止口 + 4×M2 拉栓柱）；总重 227.1 g",
                    "function": "提供 ±298° 大角度水平追拍（含向后转头倒退跟拍）与 HybridFlow 3.0 机械+电子联合增稳。",
                    "metrics": "云台最大角速度 400 rad/s；8 m/s 路面跟拍地平线抖动 ≤0.5°；内部 FPC 过颈轴旋转 ≥50,000 次无断丝",
                    "tech_solution": "颈部采用中空轴无刷云台电机（内孔 Ø12 mm 穿行头部屏蔽 FPC 排线），配合头部独立 6 轴 IMU 与 A350 硬件 GDC/EIS（distortion_mode: 3）构成 HybridFlow 3.0 闭环；头部上/下壳采用阶梯止口 + 4×M2 热熔铜螺母合模。",
                    "sources": [S["openbeni_xml"], S["openbeni_urdf"], S["ineb_hw"], S["yt_0912"], S["ref_step"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/22_head_vents_552s.jpg", "caption": "09:12 头部顶部 7 孔蜂窝扬声器口、散热栅与颈部转座"},
                    ],
                },
            ],
        },
        # 5. 双目避障与空间感知系统
        {
            "id": "stereo_vision",
            "code": "MOD-05",
            "name": "双目避障与空间感知系统",
            "subtitle": "Dual Global-Shutter Stereo Vision & Dual 6-Axis IMU",
            "accent": "#0369a1",
            "rows": [
                {
                    "item": "前下置双目全局快门避障总成",
                    "spec": "2× SmartSens SC035HGS（1/6\" 640×480 全局快门 CMOS）；150° 鱼眼等距畸变镜头；Kalibr 实测精确基线 60.07 mm；坐标 X=+67 / Z=-16 mm；黑色刚性一体化横梁（74×11×14 mm）",
                    "function": "实时输出稠密深度图与视觉惯性里程计（VIO），实现障碍物规避、悬崖/台阶边缘防跌落保护与自主导航。",
                    "metrics": "有效避障测距 0.2–6.5 m；全局快门消除高速果冻畸变；双目横梁装配基线漂移 ≤0.05 mm",
                    "tech_solution": "双目传感器固定于高刚度一体化铝合金/碳纤增强尼龙横梁上，通过 2×M2 定位销 + 2×M2 螺钉锁固于主骨架前端底板，14 mm 宽屏蔽 FPC 直连 X5 主板，端侧运行 stereo_resunet_480x640 BPU 模型。",
                    "sources": [S["ineb_hw"], S["openbeni_xml"], S["ineb_x5"], S["yt_0920"]],
                    "media": [],
                },
                {
                    "item": "机身与头部双 6 轴 IMU 惯性传感",
                    "spec": "机身主 IMU（base_link 原点 imu_site）+ 头部独立 IMU（head_imu_site）；出厂 Kalibr 联合标定 cam-imu 时延偏移约 4.45 ms；具体芯片型号：",
                    "function": "机身 IMU 提供高频姿态角/角速度/线加速度支撑轮足倒立摆自平衡与翻身；头部 IMU 独立服务 HybridFlow 3.0 EIS 防抖与 UWB 因子图融合。",
                    "metrics": "机身自平衡闭环频率 ≥200 Hz；UWB+IMU 融合位姿输出 50 Hz",
                    "tech_solution": "两颗 6 轴 MEMS IMU 分别刚性贴焊于机身 X5 主板近质心处与头部 A350 副板上，避免悬臂振动干扰。（注：具体 IMU 丝印型号待实板显微核验，留空。）",
                    "sources": [S["openbeni_xml"], S["ineb_hw"], S["ineb_uwb"]],
                    "media": [],
                },
            ],
        },
        # 6. 双 SoC 算力、电调与内部电路系统
        {
            "id": "compute_elec",
            "code": "MOD-06",
            "name": "双 SoC 算力、7 路电调与内部线束",
            "subtitle": "Sunrise X5 + A350 ISP, BC-2 PDB, 7×FOC ESCs & Harnesses",
            "accent": "#c2410c",
            "rows": [
                {
                    "item": "主控计算板（Sunrise X5 10 TOPS）",
                    "spec": "Horizon / D-Robotics Sunrise X5（8 核 ARM Cortex-A55 + 10 TOPS BPU，ARM64 Linux 6.1.83）；32 GB eMMC（A/B 双分区 + 17 GB 媒体区）+ microSD（最高 1 TB exFAT）；6 层沉金 FR-4 板（58×66×1.6 mm）；4×M2 铜柱固定",
                    "function": "承担全机端侧 AI（人/宠检测、DogReID、手势识别、双目深度）、强化学习步态/跳跃控制、UWB 融合定位与 Zenoh-over-UCP 通信调度。",
                    "metrics": "100% 端侧本地 AI 推理（零云依赖）；A/B 无缝 OTA；18 个常驻服务并发稳定运行",
                    "tech_solution": "主板集成 Sunrise X5、LPDDR5、eMMC、中控 PMU（0x0503，UART /dev/ttyS6 @ 460800）、Injoinic IP2369 45 W PD 芯片、射频屏蔽罩与 USB-C/SD 座，通过 Iceoryx2/FastDDS 共享内存片内通信。",
                    "sources": [S["ineb_hw"], S["ineb_x5"], S["ineb_fw"], S["openbeni_repo"]],
                    "media": [],
                },
                {
                    "item": "头部影像副板（lz110_a350 ISP）",
                    "spec": "lz110_a350（A3 嵌入式 Linux + DSP + LPDDR5 + 256/512 MB SPI-NAND）；6 层 FR-4（26×68×1.6 mm）；4×M1.6 螺钉固定于头腔内柱",
                    "function": "独立承担 OV50H 4K60 10-bit RAW ISP、硬件畸变校正、H.265 编码与音频功放驱动，经 xchip:// 总线向 X5 回传编码流。",
                    "metrics": "4K60 HEVC 实时硬编码；支持 X5 经 USB/GPIO fastboot 跨芯片升级",
                    "tech_solution": "布置于头部双圆筒后腔，集成 A350 SoC、头部 6 轴 IMU 与艾为 AW88166 功放芯片，通过 9 mm 屏蔽 FPC 穿过中空颈轴连接躯干。",
                    "sources": [S["ineb_hw"], S["ineb_fw"], S["ineb_x5"]],
                    "media": [],
                },
                {
                    "item": "主电源配电与电机载板（BC-2 E466435）",
                    "spec": "黑色沉金厚铜多层 PCB（60×52×1.6 mm，丝印 BC-2 E466435 UL 94V-0）；3 颗橡胶减震 M2 螺钉孔；4 块镀镍导电泡棉；丝印接口 R/L-HIP、R/L-KNEE、GIM、F-CAM；底部直焊 9 针镀金刀片电池座",
                    "function": "作为电池大电流配电母排与各关节线束汇流中枢，分配 4S 动力电至 7 路电机电调并屏蔽 EMI 干扰。",
                    "metrics": "瞬时峰值承载电流 ≥30 A（双膝起跳峰值）；高冲击跳跃下连接器零脱扣",
                    "tech_solution": "垂直锁固于中壳后隔板（电池仓正前方），大电流硅胶线焊盘与 FPC 座全部点涂防震硅胶/热熔胶加固，4 块导电泡棉贴合外壳实现屏蔽接地。",
                    "sources": [S["yt_0627"], S["yt_0850"], S["yt_0855"], S["ineb_hw"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/19_main_pcb_closeup_387s.jpg", "caption": "06:27 BC-2 E466435 载板丝印、导电泡棉与防震点胶"},
                        {"type": "img", "src": "assets/evidence/teardown/14_head_neck_camera_0855.jpg", "caption": "08:55 拆离后的配电载板全貌"},
                    ],
                },
                {
                    "item": "7 路分布式 FOC 电调与机内线束",
                    "spec": "7× ARM Cortex-M FOC 电调（左腿 0x0200/01/02 走 ttyS3 @ 3 Mbps；右腿 0x0200/01/02 走 ttyS2 @ 3 Mbps；云台 0x023F 走 ttyS4 @ 3 Mbps）；双宽黑色屏蔽 FPC（12 mm + 9 mm）+ 双目 FPC（14 mm）+ 18 AWG 硅胶动力线 + 4 芯绞合 UART 信号线",
                    "function": "就近驱动每路无刷电机闭环力矩/速度控制，缩短三相大电流走线并隔离高频信号干扰。",
                    "metrics": "3 Mbps 串行总线低延迟闭环通信；线束在全关节行程内无拉扯、无磨破",
                    "tech_solution": "每条大腿内槽各集成一块 3 路 FOC 电调板（26×16×2.0 mm，3×M1.6 锁固）；所有 FPC 沿中壳防磨凹槽走线并热熔胶防脱，信号线卡入注塑线卡并用醋酸布胶带压线。",
                    "sources": [S["ineb_x5"], S["yt_0655"], S["yt_0627"]],
                    "media": [],
                },
            ],
        },
        # 7. 电池与电源管理系统
        {
            "id": "power_bms",
            "code": "MOD-07",
            "name": "4S 智能电池与电源管理系统",
            "subtitle": "Hot-Swap 4S Pack, NB401 STM32 BMS & IP2369 45W PD",
            "accent": "#15803d",
            "rows": [
                {
                    "item": "可热插拔 4S 智能电池包与 NB401 BMS",
                    "spec": "4S 串联 18650 锂电芯（标称 14.4 V / 满电 16.8 V / 2210 mAh / 31.83 Wh）；三围 63×51×75 mm；重量 267 g；NB401 BMS（STM32 MCU 0x0A00，I2C 0x16）；4 颗白光电量 LED + 查电/UWB 配对按键；9 针镀金刀片母座",
                    "function": "提供高倍率动力放电与智能电量/均衡/过温保护，支持 5 秒快换电池与长按 5 秒触发 UWB 追踪器配对。",
                    "metrics": "单电连续跟拍续航 90 min（1080p30）；单电快充时间 ≤60 min；支持在线 I2C BMS 固件升级",
                    "tech_solution": "2×2 紧凑排布 4 颗 18650 动力电芯（约 184 g）+ 顶部 NB401 BMS 板封装于 1.8 mm 壁厚 PC/ABS 阻燃壳体，前端开 9 针防呆插口与 BC-2 载板直插。",
                    "sources": [S["official_spec"], S["fcc_label"], S["ineb_hw"], S["yt_0850"], S["yt_0920"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/official/battery.png", "caption": "官方 4S 智能电池包（63×51×75 mm / 267 g）"},
                        {"type": "img", "src": "assets/evidence/teardown/13_driver_pcb_0850.jpg", "caption": "08:50 9 针镀金刀片电池连接器实拍"},
                    ],
                },
                {
                    "item": "USB-C PD 充放电与三合一充电管家",
                    "spec": "机内充放电 IC：Injoinic IP2369（0x0504，4S 45 W USB-C PD 3.0，铭牌最大输入 20 V / 3 A = 60 W）；外置双电池+追踪器三合一充电管家（MCU 0x0500）",
                    "function": "支持机身 USB-C 直充、底座触点充电与外置双槽顺序快充，兼顾户外移动电源补能。",
                    "metrics": "最高 45 W PD 充电功率；0–100% 充电时间 60 min",
                    "tech_solution": "机身主板集成英集芯 IP2369 双向升降压快充芯片，通过尾部 USB-C 口与底部触点双路受电。",
                    "sources": [S["ineb_hw"], S["ineb_fw"], S["fcc_label"], S["official_spec"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/official/charging_hub.png", "caption": "双电池+手环三合一充电管家"},
                    ],
                },
            ],
        },
        # 8. 射频、4 天线与 UWB 追踪器系统
        {
            "id": "rf_uwb",
            "code": "MOD-08",
            "name": "射频、4 路天线与 UWB 追踪器",
            "subtitle": "Wi-Fi 6 MIMO, BLE 5.4, MKSemi UWB & Motion Tracker",
            "accent": "#be185d",
            "rows": [
                {
                    "item": "Wi-Fi 6（2×2 MIMO）与 BLE 5.4 射频天线",
                    "spec": "Wi-Fi 6（802.11ax 2.4G/5G 2Tx2Rx，Max EIRP 27.0/28.5 dBm）：2× INPAQ WA-F-LB-02-403 黑色 FPC 天线（30.1×10.1×0.13 mm，3M467 背胶 + 65 mm RF1.13 同轴线，增益 2.5/3.4 dBi）；BLE 5.4（Max EIRP 10.0 dBm）：板载 FR-4 走线天线（14.40×5.21 mm，1.2 dBi）；Wi-Fi/BLE 芯片丝印型号：",
                    "function": "BLE 负责免密配网发现（ProtocolV0 FFF0-FFF3）；Wi-Fi 6 负责本地 AP（192.168.7.1）低延迟 H.265 图传、Zenoh-over-UCP 遥控与高速素材导出。",
                    "metrics": "2×2 MIMO 双频吞吐支撑 4K 预览流不卡顿；天线净空区远离金属支架与电池电芯",
                    "tech_solution": "2 片 Wi-Fi FPC 天线对称贴装于前躯干内壁高净空区，经 65 mm 同轴线接主板射频罩 IPEX 座；BLE 天线蚀刻于主板最前端净空缘。（注：Wi-Fi/BLE 具体射频芯片型号待揭屏蔽罩确认，留空。）",
                    "sources": [S["fcc_ant_wifi"], S["fcc_5g"], S["fcc_ant_ble"], S["fcc_ble"], S["fcc_rf_exp"], S["ineb_arch"], S["ineb_wish"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/fcc/ant_gain_bt_wifi_p2.png", "caption": "INPAQ WA-F-LB-02-403 Wi-Fi FPC 天线原厂图纸"},
                        {"type": "img", "src": "assets/evidence/fcc/ant_gain_1_p2.png", "caption": "BLE 14.40×5.21 mm 板载天线与 S11 实测"},
                    ],
                },
                {
                    "item": "UWB 定位模组与腕戴 Motion Tracker（MTA9100）",
                    "spec": "机载 MKSemi UWB SoC（UART /dev/ttyS7 @ 921600，6489.6 MHz，PDoA 测向+测距，Max EIRP -20 dBm）+ INPAQ WAG-M-UWB-00-001 黄铜立柱天线（高 7.00 mm / 杆 Ø2.00 / 法兰 Ø2.50，-4.5 dBi）；腕戴追踪器 MTA9100（47×36×22 mm / 43 g，MKSemi UWB + Cortex-M0 辅控 + SPI IMU + ADC 摇杆 + 震动马达）；选配 LTE 模组（SIMCom SIM7600G-M11，0x0800）",
                    "function": "不依赖手机或视觉，直接以 UWB 测距+测角引导 Beni 穿障寻人、摇杆手控与一键切模式，并兼容 UWB 零食发射器（0x0900）。",
                    "metrics": "空旷有效控距 ≥30 m；50 Hz 因子图融合位姿输出；支持绑定 4 枚追踪器；追踪器续航 10 h",
                    "tech_solution": "黄铜立柱天线通孔直焊于主板顶部 UWB 焊盘垂直出射；追踪器直连机载 UWB 模块，X5 端 `md_uwb_loc` 将距离/方位/俯仰角与头部 IMU 融合。",
                    "sources": [S["fcc_ant_uwb"], S["fcc_wbt"], S["fcc_tracker"], S["ineb_uwb"], S["ineb_fw"], S["official_spec"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/fcc/ant_gain_wbt_p2.png", "caption": "INPAQ WAG-M-UWB-00-001 黄铜柱 UWB 天线图纸"},
                        {"type": "img", "src": "assets/evidence/official/motion_tracker.png", "caption": "腕戴 UWB Motion Tracker（47×36×22 mm / 43 g）"},
                    ],
                },
            ],
        },
        # 9. 交互声光、接口与开源扩展生态
        {
            "id": "interaction",
            "code": "MOD-09",
            "name": "交互声光、音频与扩展接口",
            "subtitle": "RGBW LED Eyes, Audio Intercom, USB-C & MakerWorld Mounts",
            "accent": "#0f766e",
            "rows": [
                {
                    "item": "双圆 RGBW 表情眼与声学交互系统",
                    "spec": "2× Ø40.6 mm 乳白柔光 PC 扩散罩 + 2× Ø37 mm 环形 RGBW LED 灯板（各 3×M1.6 锁固，距罩 6.5 mm）；3/6 通道麦克风阵列 + Awinic AW88166 智能功放（I2C 0x35）+ 1 W 8 Ω MD20N 腔体扬声器（顶壳 7 孔蜂窝出音口）",
                    "function": "以拟人化眼神动画传达跟踪、录制、低电与情绪状态；支持 48 kHz 20 ms Opus 实时双向语音对讲与交互音效。",
                    "metrics": "眼神发光均匀无明显灯珠热点；语音对讲端到端延迟 ≤80 ms",
                    "tech_solution": "LED 灯板通过头壳内部定位柱精确定位 6.5 mm 混光腔距；MD20N 扬声器带密封泡棉贴合头顶 7 孔蜂窝音孔，周边设左右 8 条散热栅。",
                    "sources": [S["ineb_hw"], S["ineb_arch"], S["openbeni_tex"], S["yt_0500"], S["yt_0912"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/teardown/04_head_eyes_lens_0500.jpg", "caption": "05:00 双圆乳白 RGBW 表情眼点亮实拍"},
                    ],
                },
                {
                    "item": "有线接口与 MakerWorld 头部扩展生态",
                    "spec": "尾部 USB Type-C（PD 3.0 45 W + USB 2.0 MSD/RNDIS 192.168.123.1/ADB）；顶后部头部触点；底部充电触点；头部左右预埋 2× M4×6×OD6.0 mm 黄铜热熔嵌件 + 防转凹槽 + 橙红手拧耳/200 g 运动相机挂架",
                    "function": "满足有线高速导片/调试/快充，并开放标准化机械挂载接口让用户自印替换耳、防撞面罩或挂载外部运动相机。",
                    "metrics": "头部 M4 嵌件抗拉拔力 ≥400 N；外挂运动相机负载 ≤200 g 不影响云台稳定",
                    "tech_solution": "头部双侧加强凸台预埋 M4 滚花热熔铜螺母，外部配防转扁槽，完全兼容官方运动相机支架与 MakerWorld 全系社区 3D 打印配件。",
                    "sources": [S["ineb_arch"], S["ineb_x5"], S["mw_col"], S["mw_bolt"], S["mw_ear"], S["official_faq"]],
                    "media": [
                        {"type": "img", "src": "assets/evidence/official/action_mount.png", "caption": "头部运动相机扩展挂架（限重 200 g）"},
                    ],
                },
            ],
        },
        # 10. 工程样机标准紧固件与热熔嵌件体系
        {
            "id": "fasteners",
            "code": "MOD-10",
            "name": "工程样机标准紧固与装配体系",
            "subtitle": "Standardized M2.5/M2/M1.6/M4 Fasteners, Brass Inserts & DFM",
            "accent": "#9a3412",
            "rows": [
                {
                    "item": "四级紧固件与滚花热熔铜螺母规范",
                    "spec": "① 主承力/传动：M2.5 304 不锈钢内六角螺钉（ISO 4762）+ M2.5×4.5×OD3.8 铜螺母（柱外径 Ø6.8 mm / 沉头 Ø5.2 mm）；② 壳体合模与主板：M2 盘头/圆柱头螺钉 + M2×4.0×OD3.2 铜螺母（柱外径 Ø5.6–6.0 mm / 沉头 Ø4.4 mm）；③ 微型电路/光学：M1.6×4 螺钉 + Ø1.36 底孔/微嵌件；④ 头部耳座：M4×6×OD6.0 铜螺母",
                    "function": "替代原厂难以手工拆装的极细微自攻螺钉，使 3D 打印（SLA/MJF/FDM）与 CNC 工程样机支持数十次反复拆装不滑丝、不断柱。",
                    "metrics": "全机紧固件仅 4 种标准规格（18×M2.5、31×M2、20×M1.6、2×M4 嵌件）；热熔铜螺母反复拧紧 ≥30 次保持预紧力；所有螺柱壁厚 ≥1.2 mm 并带根部加强筋",
                    "tech_solution": "直接对标参考工程壳体底壳_1112.stp（实测 9 颗 Ø3.2×4.8 mm M2 铜嵌件、4 颗 M2.5 嵌件、51 处拉螺栓柱）与上盖_1112.stp（22 处对位螺柱），在 FreeCAD SSOT 中将所有螺柱、沉头孔、止口、铜螺母与螺钉全部实模建出并做零干涉/全连通体检。",
                    "sources": [S["ref_step"], S["yt_0555"], S["mw_bolt"]],
                    "media": [],
                },
                {
                    "item": "整机分层装调顺序（逆推自拆解）",
                    "spec": "Layer 0 中壳主骨架预埋热熔铜螺母 → Layer 1 中置髋电机支架+双髋电机+同步带 → Layer 2 两侧大腿骨架/大轴承/同轴膝电机/弹簧推杆/电调板/小腿/快拆轮 → Layer 3 双目横梁+X5 主控板+4 路天线+BC-2 配电载板+线束点胶 → Layer 4 颈部云台电机+头部下壳/A350/OV50H/LED眼/扬声器/头上壳/红耳 → Layer 5 前躯干壳+后背罩止口合模锁钉+前胸护甲+4S 电池推入",
                    "function": "确保 FreeCAD 中每个实体都有真实支撑面、装配方向与防呆定位基准，从下至上顺序可装可拆，无死角封闭干涉。",
                    "metrics": "全机 100% 零件与承力骨架形成闭合连接图（0 悬空孤立件）；整机单人手工总装时间 ≤45 min",
                    "tech_solution": "FreeCAD 装配树按 `Base_Body`、`Head_Yaw_Group`、`Left/Right_Thigh`、`Left/Right_Shin`、`Left/Right_Wheel` 刚体层级组织，与 Open-Beni URDF 运动树完全一致。",
                    "sources": [S["yt_0555"], S["yt_0655"], S["yt_0805"], S["yt_0920"], S["openbeni_urdf"]],
                    "media": [],
                },
            ],
        },
    ],
}

# Complete Engineering BOM SSOT (aligned with FreeCAD CAD IDs & 1.8 kg official mass budget!)
BOM_ITEMS = [
    # MOD-01 Outer Shells
    {"part_no": "BN-SH-01", "cad_id": "Front_Torso_Shell", "module_id": "outer_shell", "name_zh": "前躯干主外壳（带止口/加强筋/拉栓柱）", "name_en": "Front Torso Outer Shell", "spec": "壁厚 2.2mm · 止口 1.0×1.8mm · 双目/颈座开孔", "qty": 1, "material": "PC+ABS (样机 SLA韧性树脂/PA12)", "density": 1.18, "process": "SLA/MJF 3D打印 · 量产注塑", "unit_g": 56.0, "fastening": "阶梯止口 + 4×M2×8 沉头螺钉锁入主骨架铜螺母", "evidence": "实拆+参考壳体DFM", "sources": [S["yt_0555"], S["ref_step"]]},
    {"part_no": "BN-SH-02", "cad_id": "Rear_Service_Cover", "module_id": "outer_shell", "name_zh": "后背主板与电池仓护罩（带止口/检修孔）", "name_en": "Rear Service Cover", "spec": "壁厚 2.2mm · 电池窗 64.5×76.5mm · 4×M2 沉头孔", "qty": 1, "material": "PC+ABS (样机 SLA韧性树脂/PA12)", "density": 1.18, "process": "SLA/MJF 3D打印 · 量产注塑", "unit_g": 30.0, "fastening": "与前壳止口对接 + 4×M2×8 锁入主骨架后柱", "evidence": "实拆+参考壳体DFM", "sources": [S["yt_0555"], S["ref_step"]]},
    {"part_no": "BN-SH-03", "cad_id": "Chest_Protection_Plate", "module_id": "outer_shell", "name_zh": "前胸可拆防撞护甲", "name_en": "Snap-on Chest Armor", "spec": "壁厚 2.2mm · 双目防撞护圈 Ø14.8mm", "qty": 1, "material": "PA12 / ABS 炭黑高韧", "density": 1.18, "process": "FDM/MJF 打印 · 官方开源STL", "unit_g": 18.0, "fastening": "4 处弹性卡扣快拆扣合于前躯干外壳", "evidence": "实拆+官方开源", "sources": [S["yt_0135"], S["official_faq"]]},
    {"part_no": "BN-SH-04", "cad_id": "Mondo_Brand_Badge", "module_id": "outer_shell", "name_zh": "Mondo 品牌橙红铭牌", "name_en": "Mondo Brand Badge", "spec": "13.5×4.6×2.2mm", "qty": 1, "material": "PC+ABS 活力橙红", "density": 1.18, "process": "SLA 喷漆 / 注塑", "unit_g": 0.4, "fastening": "前壳右上定位槽 3M 背胶嵌装", "evidence": "官方图实证", "sources": [S["official_spec"]]},

    # MOD-02 Inner Frame
    {"part_no": "BN-FR-01", "cad_id": "Main_Structural_Frame", "module_id": "inner_frame", "name_zh": "中壳一体化承力主骨架（含筋格/FPC槽/轴承座）", "name_en": "Main Load-Bearing Structural Frame", "spec": "侧壁 4.5mm · 髋轴承座 Ø52H7 · 网格加强筋 1.5mm", "qty": 1, "material": "PA6-GF30 (30%玻纤尼龙)", "density": 1.36, "process": "SLS PA12-GF / CNC POM / 注塑", "unit_g": 102.0, "fastening": "全机主结构基准，预埋 20 颗 M2.5/M2 热熔铜螺母", "evidence": "实拆+FEM验证", "sources": [S["yt_0655"], S["yt_0920"], S["ref_step"]]},
    {"part_no": "BN-FR-02", "cad_id": "Central_Hip_Motor_Bracket", "module_id": "inner_frame", "name_zh": "中置双髋电机刚性支架", "name_en": "Central Dual-Hip Motor Cradle", "spec": "36×58×32mm · 底厚 4.0mm · 轴孔 Ø15mm", "qty": 1, "material": "PA6-GF30 / 6061-T6 Al", "density": 1.36, "process": "SLS PA12-GF / CNC", "unit_g": 22.0, "fastening": "4×M2.5×8 锁固于主骨架底板铜螺母", "evidence": "实拆实证", "sources": [S["yt_0755"], S["yt_0920"]]},
    {"part_no": "BN-FR-03", "cad_id": "Battery_Bay_Housing", "module_id": "inner_frame", "name_zh": "后置电池滑轨仓与止挡锁扣", "name_en": "Battery Bay Guide Rails", "spec": "适配 63×51×75mm 电池 · 导轨厚 2.5mm", "qty": 1, "material": "PA6-GF30 / PC+ABS", "density": 1.36, "process": "SLS / SLA 打印", "unit_g": 18.0, "fastening": "4×M2×6 螺钉固联主骨架后隔板", "evidence": "实拆+FCC实证", "sources": [S["fcc_label"], S["yt_0850"]]},
    {"part_no": "BN-FR-04", "cad_id": "Hip_Bearing_Clamp_Left / Right", "module_id": "inner_frame", "name_zh": "左/右髋主轴承压盖法兰环", "name_en": "Hip Bearing Retention Flanges", "spec": "OD Ø60mm / ID Ø46mm / 厚 3.0mm", "qty": 2, "material": "6061-T6 铝合金", "density": 2.70, "process": "CNC 铣削阳极氧化", "unit_g": 7.5, "fastening": "每侧 4×M2.5×8 螺栓压紧 Ø52 薄壁轴承外圈", "evidence": "工程样机DFM规范", "sources": [S["yt_0837"], S["ref_step"]]},
    {"part_no": "BN-FR-05", "cad_id": "FCC_ID_Label_Plate", "module_id": "inner_frame", "name_zh": "电池仓 FCC 认证铭牌贴片", "name_en": "FCC ID Rating Label", "spec": "60.2×36.4×0.3mm · 2BXIE-LZA5211", "qty": 1, "material": "耐高温阻燃 PET 铭牌", "density": 1.38, "process": "丝印背胶", "unit_g": 0.8, "fastening": "贴装于电池仓前隔板内壁", "evidence": "FCC原厂图纸", "sources": [S["fcc_label"]]},

    # MOD-03 7-DOF Drivetrain
    {"part_no": "BN-DR-01", "cad_id": "Hip_Drive_Motor_Left / Right", "module_id": "locomotion", "name_zh": "左/右髋关节无刷电机与 16T 金属主动带轮", "name_en": "Hip Brushless Motor + 16T Pinion", "spec": "Ø28×24mm 电机 + Ø12mm 16T 钢/铝小带轮 · ±1.375 N·m", "qty": 2, "material": "硅钢/紫铜/7075带轮", "density": 6.20, "process": "标准外购 OTS + 定制轴", "unit_g": 46.0, "fastening": "每颗 4×M2.5×6 端面螺栓锁固于中置支架", "evidence": "实拆+URDF实证", "sources": [S["yt_0755"], S["openbeni_xml"]]},
    {"part_no": "BN-DR-02", "cad_id": "Hip_Timing_Belt_Left / Right", "module_id": "locomotion", "name_zh": "左/右髋闭环齿形同步带 (104/105)", "name_en": "Hip Closed-Loop Timing Belt", "spec": "宽 8.5mm · 厚 2.0mm · 玻纤绳芯氯丁橡胶", "qty": 2, "material": "氯丁橡胶 + 玻纤芯", "density": 1.20, "process": "标准外购 OTS", "unit_g": 5.0, "fastening": "张紧啮合于 16T 主动轮与 36T 从动大轮", "evidence": "实拆实证", "sources": [S["yt_0802"]]},
    {"part_no": "BN-DR-03", "cad_id": "Hip_Driven_Pulley_Left / Right", "module_id": "locomotion", "name_zh": "左/右髋 6 辐外齿大从动带轮 (丝印 M2)", "name_en": "Hip Driven Toothed Pulley (6-Spoke)", "spec": "Ø56×12mm · 36T · 6 辐加强筋", "qty": 2, "material": "POM / PA6-GF30 高耐磨", "density": 1.41, "process": "CNC POM / SLS / 注塑", "unit_g": 22.0, "fastening": "6×M2.5×10 螺栓与大腿承力壳刚性同轴固联", "evidence": "实拆实证", "sources": [S["yt_0837"], S["yt_0920"]]},
    {"part_no": "BN-DR-04", "cad_id": "Hip_Main_Bearing_Left / Right", "module_id": "locomotion", "name_zh": "左/右髋大直径薄壁主轴承", "name_en": "Thin-Section Hip Bearing", "spec": "Ø52×Ø38×9mm (6808 / 交叉滚子类)", "qty": 2, "material": "GCr15 高碳轴承钢", "density": 7.85, "process": "标准外购 OTS", "unit_g": 28.0, "fastening": "外圈压装于主骨架轴承座+压盖，内圈配大带轮轴颈", "evidence": "实拆实证", "sources": [S["yt_0805"], S["yt_0837"]]},
    {"part_no": "BN-DR-05", "cad_id": "Knee_Coaxial_Motor_Rotor_Left / Right", "module_id": "locomotion", "name_zh": "左/右膝同轴高扭矩外转子无刷电机壳", "name_en": "Coaxial Knee Outrunner Rotor", "spec": "Ø46×16mm · 峰值力矩 ±3.60 N·m", "qty": 2, "material": "6061-T6 铝壳 + NdFeB 磁钢", "density": 5.50, "process": "定制外购电机", "unit_g": 48.0, "fastening": "同轴嵌装于髋部从动轮内腔，输出端连杆驱动后膝", "evidence": "实拆+URDF实证", "sources": [S["yt_0837"], S["openbeni_xml"]]},
    {"part_no": "BN-DR-06", "cad_id": "Knee_Motor_Copper_Stator_Left / Right", "module_id": "locomotion", "name_zh": "左/右膝电机 12 槽紫铜绕组定子", "name_en": "Knee Motor 12-Slot Stator", "spec": "Ø39×11mm · 12 槽高槽满率绕组", "qty": 2, "material": "硅钢叠片 + 漆包紫铜", "density": 8.40, "process": "定制外购电机", "unit_g": 44.0, "fastening": "4×M2 螺钉锁固于大腿内部同轴定子座", "evidence": "实拆实证", "sources": [S["yt_0837"]]},
    {"part_no": "BN-DR-07", "cad_id": "Thigh_Outer_Shell_Left / Right", "module_id": "locomotion", "name_zh": "左/右大腿承力主结构壳（含悬架腔与加强筋）", "name_en": "Thigh Load-Bearing Core Shell", "spec": "连杆中心距 70.0mm · 壁厚 2.8mm · 内筋 1.5mm", "qty": 2, "material": "PA6-GF30 高刚度尼龙", "density": 1.36, "process": "SLS PA12-GF / CNC / 注塑", "unit_g": 46.0, "fastening": "前端 6×M2.5 接髋大轮，后端双耳铰接小腿膝销轴", "evidence": "实拆+URDF+FEM", "sources": [S["yt_0805"], S["openbeni_urdf"]]},
    {"part_no": "BN-DR-08", "cad_id": "Thigh_Service_Cover_Left / Right", "module_id": "locomotion", "name_zh": "左/右大腿外侧检修护盖（带止口）", "name_en": "Thigh Side Service Cover", "spec": "壁厚 2.0mm · 止口 0.9×1.5mm · 4×M2 沉头孔", "qty": 2, "material": "PC+ABS 磨砂白", "density": 1.18, "process": "SLA/MJF 3D打印 · 量产注塑", "unit_g": 15.0, "fastening": "阶梯止口 + 4×M2×6 螺钉锁入大腿主壳铜螺母", "evidence": "工程样机DFM规范", "sources": [S["yt_0805"], S["ref_step"]]},
    {"part_no": "BN-DR-09", "cad_id": "Knee_Spring_Suspension_Left / Right", "module_id": "locomotion", "name_zh": "左/右膝弹簧储能推杆与高强铰链销轴", "name_en": "Active Spring Strut & Knee Pin", "spec": "推杆筒 Ø13mm · 弹簧丝径 Ø2.1mm · 膝轴 Ø8mm", "qty": 2, "material": "65Mn 弹簧钢 + 304 销轴 + 6061 筒", "density": 5.20, "process": "CNC 车铣 + 定制弹簧", "unit_g": 24.0, "fastening": "推杆两端球头/双耳销轴连接大腿腔与后膝摇臂", "evidence": "实拆实证", "sources": [S["yt_0805"]]},
    {"part_no": "BN-DR-10", "cad_id": "Shin_Metal_Link_Left / Right", "module_id": "locomotion", "name_zh": "左/右小腿 CNC 金属工字连杆与轮端电机座", "name_en": "CNC Aluminum Shin Link & Hub Pod", "spec": "中心距 75.0mm · 工字减重筋 · 轮座 Ø44×20mm", "qty": 2, "material": "6061-T6 阳极氧化铝合金", "density": 2.70, "process": "CNC 3/5 轴精密加工", "unit_g": 44.9, "fastening": "上端双轴承铰接膝轴，下端 3×M2.5 锁固轮毂定子", "evidence": "实拆+URDF+FEM", "sources": [S["yt_0805"], S["openbeni_urdf"]]},
    {"part_no": "BN-DR-11", "cad_id": "Wheel_Hub_Motor_Core_Left / Right", "module_id": "locomotion", "name_zh": "左/右轮毂无刷驱动电机定子组件", "name_en": "Wheel Hub Brushless Motor Core", "spec": "Ø32×12mm · 峰值力矩 ±0.60 N·m · 400 rad/s", "qty": 2, "material": "硅钢 + 漆包紫铜 + 霍尔编码器", "density": 7.60, "process": "定制外购电机", "unit_g": 38.0, "fastening": "压装并 3×M2 螺钉锁固于小腿轮端电机座", "evidence": "URDF+实拆实证", "sources": [S["openbeni_xml"], S["yt_0805"]]},
    {"part_no": "BN-DR-12", "cad_id": "Wheel_Standard_Tire / Hub_Left / Right", "module_id": "locomotion", "name_zh": "标准静音快拆轮组（三辐轮毂+硅胶胎，配对）", "name_en": "Standard Quiet Quick-Release Wheel", "spec": "Ø80×21.8mm · 32 格静音胎纹 · 单轮 52g（含快拆轴总成 ~77g）", "qty": 2, "material": "高耐磨硅橡胶 + PC/ABS 轮毂", "density": 1.22, "process": "双色包胶注塑 / 样机TPU+SLA", "unit_g": 77.0, "fastening": "三叶旋锁快拆卡口直装轮毂电机输出法兰", "evidence": "官方+URDF+实拆", "sources": [S["official_spec"], S["openbeni_urdf"], S["yt_0222"]]},
    {"part_no": "BN-DR-13", "cad_id": "Wheel_OffRoad_Tire / Hub_Left / Right", "module_id": "locomotion", "name_zh": "越野大钉快拆轮组（选配互换）", "name_en": "Off-Road Knobby Wheel (Optional)", "spec": "Ø100×26.0mm · 24×3 排深钉 · 单轮 72g（不计入标配总重）", "qty": 2, "material": "高抓地硅橡胶 + PA12 轮毂", "density": 1.22, "process": "包胶注塑 / 样机TPU+MJF", "unit_g": 72.0, "fastening": "免工具旋锁互换", "evidence": "官方+实拆实证", "sources": [S["official_spec"], S["yt_0222"]], "optional": True},

    # MOD-04 Gimbal & Main 4K Camera
    {"part_no": "BN-OP-01", "cad_id": "Head_Neck_Gimbal_Motor", "module_id": "gimbal_cam", "name_zh": "颈部中空轴无刷云台电机 (GIM 0x023F)", "name_en": "Hollow-Shaft Neck Gimbal Motor", "spec": "Ø42×16mm · 中空过线孔 Ø12mm · ±298° / ±0.1 N·m", "qty": 1, "material": "6061-T6 铝壳 + 铜绕组 + 磁编码器", "density": 5.20, "process": "定制外购云台电机", "unit_g": 52.0, "fastening": "下法兰 4×M2.5 锁主骨架顶座，上法兰 4×M2.5 锁头部下壳", "evidence": "URDF+固件+实拆", "sources": [S["openbeni_urdf"], S["ineb_hw"], S["yt_0912"]]},
    {"part_no": "BN-OP-02", "cad_id": "Head_Upper_Shell", "module_id": "gimbal_cam", "name_zh": "头部双圆筒上壳（含 7 孔蜂窝音口+散热栅+止口）", "name_en": "Head Upper Shell", "spec": "壁厚 2.2mm · 止口 1.0×1.6mm · 7孔扬声器口+8条散热栅", "qty": 1, "material": "PC+ABS 磨砂白", "density": 1.18, "process": "SLA/MJF 3D打印 · 量产注塑", "unit_g": 42.0, "fastening": "阶梯止口 + 4×M2×8 拉栓柱锁入头部下壳铜螺母", "evidence": "实拆+参考壳体DFM", "sources": [S["yt_0912"], S["ref_step"]]},
    {"part_no": "BN-OP-03", "cad_id": "Head_Lower_Shell", "module_id": "gimbal_cam", "name_zh": "头部双圆筒下壳（含颈座法兰/电路柱/M4耳座）", "name_en": "Head Lower Shell", "spec": "壁厚 2.2mm · 内置 A350/LED/镜头柱 · 双侧 M4 嵌件凸台", "qty": 1, "material": "PC+ABS / PA12-GF", "density": 1.18, "process": "SLA/MJF 3D打印 · 量产注塑", "unit_g": 44.0, "fastening": "底面 4×M2.5 锁固于颈部云台电机上法兰", "evidence": "实拆+参考壳体DFM", "sources": [S["yt_0910"], S["ref_step"]]},
    {"part_no": "BN-OP-04", "cad_id": "Main_Camera_OV50H_Module", "module_id": "gimbal_cam", "name_zh": "4K 主相机模组 (OmniVision OV50H 1/1.3\")", "name_en": "Main 4K Camera Module (OV50H)", "spec": "50MP 1/1.3\" CMOS · 20×18mm 矩形框 · 4K60 HDR", "qty": 1, "material": "铝合金镜座 + FR-4 传感器板", "density": 2.40, "process": "外购定制模组", "unit_g": 22.0, "fastening": "4×M1.6×4 螺钉锁固于头部前桥架定位柱", "evidence": "固件+实拆实证", "sources": [S["ineb_hw"], S["yt_0910"]]},
    {"part_no": "BN-OP-05", "cad_id": "Main_Camera_Front_Optics", "module_id": "gimbal_cam", "name_zh": "主相机 155° f/2.8 超广角光学镜组", "name_en": "155° f/2.8 Wide-Angle Optics", "spec": "多片镀膜玻璃 · 曲面前镜无外平面保护片", "qty": 1, "material": "多层 AR 镀膜光学玻璃", "density": 2.50, "process": "光学冷加工 + AA 主动对准", "unit_g": 11.0, "fastening": "主动对准胶合/旋入 OV50H 镜筒", "evidence": "固件+官方实证", "sources": [S["ineb_hw"], S["official_spec"]]},

    # MOD-05 Stereo Vision
    {"part_no": "BN-OP-06", "cad_id": "Stereo_Vision_Bar", "module_id": "stereo_vision", "name_zh": "前双目避障一体刚性横梁 (2×SC035HGS)", "name_en": "Front Stereo Vision Bar", "spec": "74×11×14mm · 精确基线 60.07mm · 640×480 全局快门", "qty": 1, "material": "6061-T6 铝合金/碳纤尼龙 + PCBA", "density": 2.20, "process": "CNC 支架 + SMT 模组", "unit_g": 20.0, "fastening": "2×Ø2.0 定位销 + 2×M2×6 螺钉锁固于主骨架前下基准座", "evidence": "Kalibr+实拆实证", "sources": [S["ineb_hw"], S["yt_0920"]]},
    {"part_no": "BN-OP-07", "cad_id": "Stereo_Vision_Lenses", "module_id": "stereo_vision", "name_zh": "双目 150° 鱼眼避障光学镜组", "name_en": "Stereo Fisheye Lenses (Pair)", "spec": "2× Ø12.6mm 等距畸变鱼眼镜组", "qty": 2, "material": "光学玻璃 + 金属镜筒", "density": 2.50, "process": "光学外购 + Kalibr 出厂标定", "unit_g": 4.0, "fastening": "AA 对准固联于双目横梁传感器座", "evidence": "Kalibr实证", "sources": [S["ineb_hw"]]},

    # MOD-06 Compute & Electronics
    {"part_no": "BN-EL-01", "cad_id": "Compute_Mainboard_X5", "module_id": "compute_elec", "name_zh": "主控计算板 (Sunrise X5 + 32GB eMMC + IP2369 + PMU + IMU)", "name_en": "Main Compute PCBA (Sunrise X5)", "spec": "58×66×1.6mm · 8 层 HDI 沉金 · USB-C / microSD / 射频罩", "qty": 1, "material": "FR-4 (Tg170) + 电子元器件", "density": 2.30, "process": "SMT 8层 HDI 沉金 PCBA", "unit_g": 38.0, "fastening": "4×M2×5 螺钉锁固于主骨架 4 处 Ø5.6mm 铜柱", "evidence": "固件+实拆实证", "sources": [S["ineb_hw"], S["ineb_x5"]]},
    {"part_no": "BN-EL-02", "cad_id": "Sunrise_X5_SoC_Heatsink", "module_id": "compute_elec", "name_zh": "Sunrise X5 铝合金 6 鳍片散热器与导热硅脂垫", "name_en": "Sunrise X5 Finned Aluminum Heatsink", "spec": "22×22×6.5mm · 6 鳍片阳极氧化 + 导热垫", "qty": 1, "material": "6061-T6 铝合金 + 6 W/mK 导热垫", "density": 2.70, "process": "CNC 铣削 / 型材挤压", "unit_g": 12.0, "fastening": "导热背胶/弹性压片贴合于 Sunrise X5 SoC 顶面", "evidence": "实拆实证", "sources": [S["yt_0627"], S["ineb_hw"]]},
    {"part_no": "BN-EL-03", "cad_id": "Head_A350_ISP_Board", "module_id": "compute_elec", "name_zh": "头部 A350 影像副板 (ISP + 头部 IMU + AW88166 功放)", "name_en": "Head A350 Vision & Audio PCBA", "spec": "26×68×1.6mm · 6 层沉金 · SPI-NAND + LPDDR5", "qty": 1, "material": "FR-4 + 电子元器件", "density": 2.25, "process": "SMT 6层沉金 PCBA", "unit_g": 16.0, "fastening": "4×M1.6×4 螺钉锁固于头部下壳定位柱", "evidence": "固件+实拆实证", "sources": [S["ineb_hw"], S["ineb_fw"]]},
    {"part_no": "BN-EL-04", "cad_id": "PDB_Carrier_Board", "module_id": "compute_elec", "name_zh": "主电源配电与电机载板 (BC-2 E466435)", "name_en": "Power Distribution Board (BC-2)", "spec": "60×52×1.6mm · 2oz 厚铜 · 4 块导电泡棉 + 6 路接口", "qty": 1, "material": "FR-4 2oz 厚铜 + 镀镍泡棉", "density": 2.40, "process": "SMT 4层厚铜 PCBA", "unit_g": 24.0, "fastening": "3×M2×6 橡胶减震螺钉锁入主骨架后隔板铜螺母", "evidence": "实拆实证", "sources": [S["yt_0627"], S["yt_0855"]]},
    {"part_no": "BN-EL-05", "cad_id": "Leg_FOC_ESC_Board_Left / Right", "module_id": "compute_elec", "name_zh": "左/右腿 3 路分布式 FOC 电调板 (0x0200/01/02)", "name_en": "3-Axis Leg FOC ESC PCBA", "spec": "26×16×2.0mm · 3×ARM Cortex-M · 3Mbps UART", "qty": 2, "material": "FR-4 2oz 厚铜 + MOSFET", "density": 2.50, "process": "SMT 4层厚铜 PCBA", "unit_g": 9.5, "fastening": "每板 3×M1.6×4 螺钉锁固于大腿主壳内壁柱", "evidence": "固件+总线实证", "sources": [S["ineb_x5"]]},
    {"part_no": "BN-EL-06", "cad_id": "FPC_Bus_Cables", "module_id": "compute_elec", "name_zh": "主控/云台/双目屏蔽 FPC 排线组（3 条）", "name_en": "EMI-Shielded FPC Ribbon Harness", "spec": "12mm 主干 FPC + 9mm 过颈部 FPC + 14mm 双目 FPC", "qty": 3, "material": "聚酰亚胺 PI + 黑色 EMI 屏蔽膜", "density": 1.50, "process": "双层/四层挠性 FPC 加工", "unit_g": 3.5, "fastening": "沿中壳防磨凹槽走线，ZIF/BTB 插接后点涂热熔胶防脱", "evidence": "实拆实证", "sources": [S["yt_0655"]]},
    {"part_no": "BN-EL-07", "cad_id": "Wire_Harness_Motor_Power", "module_id": "compute_elec", "name_zh": "电机大电流红黑硅胶电源线束", "name_en": "High-Current Silicone Motor Harness", "spec": "18 AWG 超软硅胶线 · 焊盘点涂防震硅胶", "qty": 1, "material": "镀锡无氧铜 + 硅胶外皮", "density": 2.40, "process": "定制线束加工", "unit_g": 16.0, "fastening": "焊接于 BC-2 载板大电流焊盘，醋酸布胶带压线", "evidence": "实拆实证", "sources": [S["yt_0627"]]},
    {"part_no": "BN-EL-08", "cad_id": "Wire_Harness_Signal_UART", "module_id": "compute_elec", "name_zh": "四芯绞合编码器 / 3Mbps UART 信号线束", "name_en": "4-Wire Twisted UART Signal Harness", "spec": "28 AWG 4 芯绞合（红/绿/蓝/黑）+ GH1.25 端子", "qty": 1, "material": "镀锡铜 + PVC/硅胶", "density": 2.10, "process": "定制线束加工", "unit_g": 8.0, "fastening": "卡入中壳左右两侧注塑线卡槽", "evidence": "实拆实证", "sources": [S["yt_0655"]]},

    # MOD-07 Power & Battery
    {"part_no": "BN-PW-01", "cad_id": "Battery_Pack_Housing", "module_id": "power_bms", "name_zh": "4S 智能电池包阻燃外盒（含查电按键/锁扣）", "name_en": "4S Smart Battery Enclosure", "spec": "63×51×75mm · 壁厚 1.8mm · 9 针母口防呆槽", "qty": 1, "material": "PC+ABS UL94 V-0 阻燃白", "density": 1.20, "process": "SLA阻燃树脂 / 注塑超声焊", "unit_g": 48.0, "fastening": "沿电池仓滑轨插入并由底部弹性锁扣锁紧", "evidence": "官方+实拆实证", "sources": [S["official_spec"], S["yt_0920"]]},
    {"part_no": "BN-PW-02", "cad_id": "Battery_Cells_4S_18650", "module_id": "power_bms", "name_zh": "4S 2210mAh 18650 动力串联电芯组", "name_en": "4S 18650 Li-ion Cell Pack", "spec": "4× Ø18×65mm · 14.4V / 31.83Wh · 镍片点焊", "qty": 4, "material": "NMC 18650 锂离子电芯", "density": 2.65, "process": "电芯分容配对 + 镍片点焊", "unit_g": 46.5, "fastening": "2×2 电芯支架固定于电池盒内腔", "evidence": "官方+FCC实证", "sources": [S["official_spec"], S["fcc_label"]]},
    {"part_no": "BN-PW-03", "cad_id": "Battery_BMS_NB401", "module_id": "power_bms", "name_zh": "智能电池 BMS 保护板 (NB401 STM32)", "name_en": "Smart Battery BMS (NB401)", "spec": "42×52×1.6mm · STM32 0x0A00 · I2C 0x16 · 4 LED", "qty": 1, "material": "FR-4 + 保护 MOS + 镍片", "density": 2.20, "process": "SMT PCBA", "unit_g": 15.0, "fastening": "2×M1.6 螺钉固定于电芯顶支架，点焊连接电芯总正负与均衡线", "evidence": "固件实证", "sources": [S["ineb_hw"], S["ineb_fw"]]},
    {"part_no": "BN-PW-04", "cad_id": "Battery_9Pin_Blade_Contacts", "module_id": "power_bms", "name_zh": "9 针镀金刀片式防呆电池连接器", "name_en": "9-Pin Gold Blade Battery Connector", "spec": "9× 镀金紫铜/黄铜刀片 + LCP 高温塑壳", "qty": 1, "material": "镀金黄铜 + LCP 塑胶", "density": 6.50, "process": "标准外购 OTS", "unit_g": 7.0, "fastening": "直焊于 BC-2 配电载板底缘，盲插对接电池包", "evidence": "实拆+FCC实证", "sources": [S["yt_0850"], S["fcc_label"]]},

    # MOD-08 RF & Antennas
    {"part_no": "BN-RF-01", "cad_id": "Antenna_WiFi6_MIMO_1 / 2", "module_id": "rf_uwb", "name_zh": "Wi-Fi 6 FPC 天线 (INPAQ WA-F-LB-02-403)", "name_en": "Wi-Fi 6 MIMO FPC Antenna", "spec": "30.1×10.1×0.13mm + 65mm RF1.13 同轴线 + IPEX", "qty": 2, "material": "聚酰亚胺 FPC + RF1.13 同轴", "density": 1.60, "process": "标准外购天线", "unit_g": 1.6, "fastening": "3M467 背胶贴于前躯干左右内壁高净空区，IPEX 扣接主板", "evidence": "FCC原厂图纸", "sources": [S["fcc_ant_wifi"]]},
    {"part_no": "BN-RF-02", "cad_id": "Antenna_BLE_Trace", "module_id": "rf_uwb", "name_zh": "蓝牙 BLE 5.4 板载 FR-4 走线天线", "name_en": "BLE 5.4 PCB Trace Antenna", "spec": "14.40×5.21mm · 50Ω · 1.2 dBi（蚀刻于主板）", "qty": 1, "material": "PCB 覆铜蚀刻（含于主板）", "density": 8.96, "process": "随主控 PCB 一体蚀刻", "unit_g": 0.1, "fastening": "主控板前缘射频净空区一体成型", "evidence": "FCC原厂图纸", "sources": [S["fcc_ant_ble"]]},
    {"part_no": "BN-RF-03", "cad_id": "Antenna_UWB_Brass_Pin", "module_id": "rf_uwb", "name_zh": "UWB 黄铜立柱天线 (INPAQ WAG-M-UWB-00-001)", "name_en": "UWB Brass Monopole Antenna", "spec": "总高 7.00mm · 杆 Ø2.00 · 法兰 Ø2.50×0.50 · 6489.6 MHz", "qty": 1, "material": "H59 黄铜镀黑镍", "density": 8.50, "process": "精密车削外购", "unit_g": 0.4, "fastening": "通孔直焊于主控板 UWB 射频焊盘", "evidence": "FCC原厂图纸", "sources": [S["fcc_ant_uwb"]]},

    # MOD-09 Interaction & Audio
    {"part_no": "BN-IN-01", "cad_id": "Head_LED_Eye_Left / Right", "module_id": "interaction", "name_zh": "左/右眼 RGBW 乳白柔光扩散罩", "name_en": "RGBW LED Eye Diffuser Lens", "spec": "Ø40.6×3.0mm · 高雾度透光 PC", "qty": 2, "material": "乳白光学扩散 PC", "density": 1.20, "process": "光学注塑 / 磨砂光敏树脂", "unit_g": 5.0, "fastening": "卡扣嵌装于头部前圆筒阶梯槽", "evidence": "实拆实证", "sources": [S["yt_0500"]]},
    {"part_no": "BN-IN-02", "cad_id": "Head_LED_PCB_Left / Right", "module_id": "interaction", "name_zh": "左/右眼环形 RGBW LED 驱动灯板", "name_en": "RGBW LED Ring PCBA", "spec": "Ø37×1.4mm · 距扩散罩 6.5mm", "qty": 2, "material": "白色阻焊 FR-4 + RGBW LED", "density": 2.00, "process": "SMT PCBA", "unit_g": 4.2, "fastening": "每板 3×M1.6×4 螺钉锁固于眼筒内部定位柱", "evidence": "实拆实证", "sources": [S["yt_0500"], S["ineb_arch"]]},
    {"part_no": "BN-IN-03", "cad_id": "Head_Speaker_MD20N", "module_id": "interaction", "name_zh": "1W 8Ω 腔体扬声器 (MD20N)", "name_en": "1W 8Ω Cavity Speaker (MD20N)", "spec": "Ø20×5.5mm · 密封泡棉环", "qty": 1, "material": "NdFeB 磁路 + PC 音腔", "density": 2.40, "process": "标准外购 OTS", "unit_g": 7.5, "fastening": "压装贴合于头部上壳 7 孔蜂窝出音口正下方", "evidence": "固件+实拆实证", "sources": [S["ineb_hw"], S["yt_0912"]]},
    {"part_no": "BN-IN-04", "cad_id": "Head_Ear_Left / Right", "module_id": "interaction", "name_zh": "头部左/右橙红可换耳朵与一字手拧栓", "name_en": "Swappable Orange Ears & Thumb Bolts", "spec": "18×9.5×42mm · M4 螺纹防转定位槽", "qty": 2, "material": "PC+ABS 橙红 + 304 M4 螺柱", "density": 1.22, "process": "SLA/FDM 打印 · MakerWorld 兼容", "unit_g": 8.5, "fastening": "手拧旋入头部双侧 M4 黄铜热熔嵌件", "evidence": "官方+MakerWorld", "sources": [S["mw_bolt"], S["mw_ear"]]},

    # MOD-10 Standardized Fasteners & Brass Heat-Set Inserts
    {"part_no": "BN-HW-01", "cad_id": "Fasteners_M25_Structural", "module_id": "fasteners", "name_zh": "M2.5×8 304 不锈钢内六角圆柱头螺钉 (ISO 4762)", "name_en": "M2.5x8 304 SS SHCS", "spec": "M2.5×8mm · 承力骨架/髋轴承压盖/电机架/颈云台座", "qty": 24, "material": "304 不锈钢 (A2-70)", "density": 7.93, "process": "标准外购 OTS", "unit_g": 0.42, "fastening": "旋入 M2.5×4.5 滚花热熔铜螺母或 6061 螺纹孔", "evidence": "工程样机DFM规范", "sources": [S["ref_step"]]},
    {"part_no": "BN-HW-02", "cad_id": "Brass_Inserts_M25", "module_id": "fasteners", "name_zh": "M2.5×4.5×OD3.8 mm 滚花热熔黄铜螺母", "name_en": "M2.5x4.5 Brass Heat-Set Insert", "spec": "ID M2.5 / OD Ø3.8mm / L 4.5mm（底孔 Ø3.5mm）", "qty": 20, "material": "H59 环保黄铜", "density": 8.50, "process": "标准外购 OTS（热熔预埋）", "unit_g": 0.28, "fastening": "220°C 恒温烙铁垂直压入主骨架与大腿主壳 Ø3.5mm 预留孔", "evidence": "参考壳体实测对标", "sources": [S["ref_step"]]},
    {"part_no": "BN-HW-03", "cad_id": "Fasteners_M2_Enclosure", "module_id": "fasteners", "name_zh": "M2×6 / M2×8 304 不锈钢内六角盘头螺钉 (ISO 7380)", "name_en": "M2x6/8 304 SS BHCS", "spec": "M2×6/8mm · 外壳合模/X5主板/PDB减震/双目/腿盖/头壳", "qty": 32, "material": "304 不锈钢 (A2-70)", "density": 7.93, "process": "标准外购 OTS", "unit_g": 0.24, "fastening": "穿过外沉头 Ø4.4mm 过孔旋入 M2×4 铜螺母", "evidence": "参考壳体实测对标", "sources": [S["ref_step"], S["yt_0555"]]},
    {"part_no": "BN-HW-04", "cad_id": "Brass_Inserts_M2", "module_id": "fasteners", "name_zh": "M2×4.0×OD3.2 mm 滚花热熔黄铜螺母", "name_en": "M2x4.0 Brass Heat-Set Insert", "spec": "ID M2 / OD Ø3.2mm / L 4.0mm（对标底壳_1112 实测 Ø3.2 嵌件）", "qty": 32, "material": "H59 环保黄铜", "density": 8.50, "process": "标准外购 OTS（热熔预埋）", "unit_g": 0.17, "fastening": "热熔预埋于主骨架、头下壳、大腿主壳 Ø3.0mm 预留孔", "evidence": "参考壳体实测对标", "sources": [S["ref_step"]]},
    {"part_no": "BN-HW-05", "cad_id": "Fasteners_M16_Micro", "module_id": "fasteners", "name_zh": "M1.6×4 304 不锈钢微型螺钉", "name_en": "M1.6x4 Micro SS Screw", "spec": "M1.6×4mm · A350副板/OV50H镜头/LED眼板/腿电调板", "qty": 20, "material": "304 不锈钢", "density": 7.93, "process": "标准外购 OTS", "unit_g": 0.11, "fastening": "旋入 Ø1.36mm 微柱底孔（对标参考壳体实测 Ø1.36 孔）", "evidence": "参考壳体实测对标", "sources": [S["ref_step"]]},
    {"part_no": "BN-HW-06", "cad_id": "Head_Brass_Inserts", "module_id": "fasteners", "name_zh": "M4×6×OD6.0 mm 头部外设滚花热熔黄铜螺母", "name_en": "M4x6 Head Accessory Brass Insert", "spec": "ID M4 / OD Ø6.0mm / L 6.0mm · MakerWorld 兼容", "qty": 2, "material": "H59 黄铜", "density": 8.50, "process": "标准外购 OTS（热熔预埋）", "unit_g": 0.95, "fastening": "热熔预埋于头部双侧耳座加强凸台", "evidence": "实拆+MakerWorld", "sources": [S["mw_bolt"], S["yt_0500"]]},
]

# Compute exact totals
total_std_mass = 0.0
total_std_pcs = 0
for b in BOM_ITEMS:
    b["total_g"] = round(b["unit_g"] * b["qty"], 1)
    if not b.get("optional"):
        total_std_mass += b["total_g"]
        total_std_pcs += b["qty"]

BOM_SSOT = {
    "product": SPEC_SSOT["product"],
    "summary": {
        "line_items": len(BOM_ITEMS),
        "std_total_pieces": total_std_pcs,
        "std_total_mass_g": round(total_std_mass, 1),
        "official_mass_g": 1800.0,
        "delta_pct": round((total_std_mass - 1800.0) / 1800.0 * 100.0, 2),
        "fastener_standard": "M2.5 (主承力) / M2 (壳体主板) / M1.6 (微光学灯板) / M4 (头部社区外设)",
    },
    "items": BOM_ITEMS,
}

# Write JSON SSOTs
spec_path = os.path.join(REF_DIR, "beni_spec_ssot.json")
bom_path = os.path.join(REF_DIR, "beni_bom_ssot.json")
with open(spec_path, "w", encoding="utf-8") as f:
    json.dump(SPEC_SSOT, f, ensure_ascii=False, indent=2)
with open(bom_path, "w", encoding="utf-8") as f:
    json.dump(BOM_SSOT, f, ensure_ascii=False, indent=2)

# Generate concise text-links style Markdown SPEC-001 for direct reading & final review
md_lines = [
    "---",
    "doc_type: SPEC",
    "doc_id: SPEC-001",
    "title: Mondo Robotics Beni 4K (LZA5211) 工程样机全模块产品规格书与完整 BOM",
    "status: active",
    'url: ""',
    "purpose: 定义 Beni 4K 从视觉模型推进至可 3D 打印/CNC 制造工程样机的全部 10 大模块产品属性（规格参数→功能→功能指标→技术方案）与零件明细表（BOM）。",
    "owns:",
    "  - Beni 4K 工程样机全模块产品规格书与 BOM 文本审阅稿",
    "does_not_own:",
    "  - 机读 JSON 真源（见 reference/beni_spec_ssot.json 与 reference/beni_bom_ssot.json）",
    "read_when:",
    "  - 审阅全模块规格、核对 BOM 采购/加工清单或对齐 FreeCAD 装配基准时",
    "last_reviewed: 2026-11-29",
    "---",
    "",
    "# Mondo Robotics Beni 4K (`LZA5211` / `LZ100`) 全模块产品规格书与工程 BOM",
    "",
    f"- **定位**：可直接用于 SLA/MJF/FDM 3D 打印、CNC 6061-T6 加工与手工装调的工程样机规格真源。",
    f"- **总计**：**10 大模块** / **{len(BOM_ITEMS)} 项 BOM 明细** / 标配实体 **{total_std_pcs} 件** / 核算整机总重 **{total_std_mass:.1f} g**（对照官方 **1800.0 g**，偏差 **{BOM_SSOT['summary']['delta_pct']:+.2f}%**）。",
    f"- **紧固标准化**：主承力 **M2.5** + 壳体/主板 **M2** 滚花热熔铜螺母（对标 `底壳_1112.stp` / `上盖_1112.stp`）+ 微光学/灯板 **M1.6** + 头部耳座 **M4**（兼容 MakerWorld）。",
    f"- **证据原则**：所有关键几何、传感器与总线指标均锚定原始多源链接；社区与实拆尚未测得的条目（主镜头螺纹、IMU 与 Wi-Fi/BLE 芯片具体型号）明确留空，不臆造。",
    "",
    "## 一、全模块产品属性与技术方案（规格参数 → 功能 → 量化指标 → 技术方案）",
    "",
]

for mod in SPEC_SSOT["modules"]:
    md_lines.append(f"### {mod['code']} · {mod['name']}（{mod['subtitle']}）")
    md_lines.append("")
    for r in mod["rows"]:
        links_str = " · ".join(f"[{src['label']}]({src['url']})" for src in r["sources"])
        md_lines.append(f"- **{r['item']}**")
        md_lines.append(f"  - 规格参数：{r['spec'] if r['spec'] else '（待实物拆测，留空）'}")
        md_lines.append(f"  - 功能：{r['function']}")
        md_lines.append(f"  - 功能指标：{r['metrics']}")
        md_lines.append(f"  - 技术方案：{r['tech_solution']}")
        md_lines.append(f"  - 依据来源：{links_str}")
    md_lines.append("")

md_lines += [
    "## 二、完整工程零件明细表（BOM）",
    "",
    "| 料号 | 模块 | 零件名称 | 核心规格 | 数量 | 工程材料 | 制造工艺 | 合计质量(g) | 装配与紧固方式 |",
    "| :--- | :--- | :--- | :--- | ---: | :--- | :--- | ---: | :--- |",
]
for b in BOM_ITEMS:
    opt = "（选配）" if b.get("optional") else ""
    md_lines.append(
        f"| `{b['part_no']}` | `{b['module_id']}` | {b['name_zh']}{opt} | {b['spec']} | {b['qty']} | {b['material']} | {b['process']} | {b['total_g']:.1f} | {b['fastening']} |"
    )

md_path = os.path.join(DOCS_DIR, "SPEC-001-beni-4k-product-spec-and-bom.md")
with open(md_path, "w", encoding="utf-8") as f:
    f.write("\n".join(md_lines) + "\n")

print(json.dumps({
    "modules": len(SPEC_SSOT["modules"]),
    "spec_rows": sum(len(m["rows"]) for m in SPEC_SSOT["modules"]),
    "bom_lines": len(BOM_ITEMS),
    "std_pieces": total_std_pcs,
    "std_mass_g": round(total_std_mass, 1),
    "delta_pct": BOM_SSOT["summary"]["delta_pct"],
    "spec_md": md_path,
}, ensure_ascii=False))
