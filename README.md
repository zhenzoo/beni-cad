<a id="films"></a>

# Beni 智能跟拍机器人

[妙动科技 · MONDO Robotics](https://www.mondorobotics.com/zh-cn/pages/beni-camera-robot) · 独立逆向工程重建

[![FreeCAD](https://img.shields.io/badge/FreeCAD-FCStd-195baa)](cad/beni_assembly.FCStd) [![Blender](https://img.shields.io/badge/Blender-blend-d86625)](blender/beni_video1_teardown.blend) [![MIT](https://img.shields.io/badge/Code-MIT-24804d)](LICENSE) [![CERN-OHL-P-2.0](https://img.shields.io/badge/Hardware-CERN--OHL--P--2.0-426688)](LICENSES/CERN-OHL-P-2.0.txt)

**简体中文** · [English](README.en.md#films)

[![Beni 整机拆解](sources/frames/beni_video1_teardown.jpg)](deliveries/modules/watch/teardown/README.md)

**[▶ 整机拆解 · Tear Down](deliveries/modules/watch/teardown/README.md)** · 02:09.5 · [离线 3D 装配与 12 个章节](web/index.html)

在本地打开 `web/index.html`，可逐层拆开整机、按章节观看。

## 模块拆解

<table>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/01-transmission/README.md"><img src="sources/frames/01-transmission.jpg" alt="01 轮腿传动" width="100%"></a><br><strong><a href="deliveries/modules/watch/01-transmission/README.md">01 轮腿传动</a></strong><br>同步带、减速器与弹簧</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/02-leg/README.md"><img src="sources/frames/02-leg.jpg" alt="02 轮腿" width="100%"></a><br><strong><a href="deliveries/modules/watch/02-leg/README.md">02 轮腿</a> · <a href="deliveries/modules/watch/02-flex/README.md">跨膝柔板</a></strong><br>轮毂电机与跨膝走线</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/03-battery/README.md"><img src="sources/frames/03-battery.jpg" alt="03 电池模组" width="100%"></a><br><strong><a href="deliveries/modules/watch/03-battery/README.md">03 电池模组</a></strong><br>四串电芯与保护板</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/04-body/README.md"><img src="sources/frames/04-body.jpg" alt="04 机身与底盘" width="100%"></a><br><strong><a href="deliveries/modules/watch/04-body/README.md">04 机身与底盘</a></strong><br>双目、配电板与卡扣</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/05-boards/README.md"><img src="sources/frames/05-boards.jpg" alt="05 头部板卡堆叠" width="100%"></a><br><strong><a href="deliveries/modules/watch/05-boards/README.md">05 头部板卡堆叠</a></strong><br>主摄、影像与视觉计算</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/06-head/README.md"><img src="sources/frames/06-head.jpg" alt="06 主摄与云台" width="100%"></a><br><strong><a href="deliveries/modules/watch/06-head/README.md">06 主摄与云台</a></strong><br>镜组、三麦与偏航电机</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/07-motion/README.md"><img src="sources/frames/07-motion.jpg" alt="07 越野运动" width="100%"></a><br><strong><a href="deliveries/modules/watch/07-motion/README.md">07 越野运动</a></strong><br>换轮、跃上路沿与复位</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/08-assembly/README.md"><img src="sources/frames/08-assembly.jpg" alt="08 整机装配" width="100%"></a><br><strong><a href="deliveries/modules/watch/08-assembly/README.md">08 整机装配</a></strong><br>爆炸图、剖视与复装</td>
</tr>
</table>

## 产品规格

[完整规格书与图解](docs/SPEC-002-产品规格书.html) · [妙动科技《Beni 用户手册》V1.1 附录 E](sources/README.md#manual) · [芯片辨识依据](sources/README.md#chips)

标称参数取自《Beni 用户手册》V1.1。固件分析和重建选型单独标出，原机料号以实物丝印为准。

| 模块 | 参数 |
| --- | --- |
| 整机 | 妙动科技 Beni · LZA5211 · 1.8 kg |
| 标准轮尺寸 | 长 × 宽 × 高，站立 166 × 215 × 218 mm，收纳 166 × 215 × 165 mm |
| 外挂负载 | 最大 300 g |
| 轮腿 | 水泥路最高 8 m/s、跟随最高 6 m/s · 3 cm 平整草地配越野轮两项最高 5 m/s |
| 跳跃 | 最大高度 25 cm · 自主跳上台阶 10–20 cm |
| 水平云台 | 偏航 ±270° · 最大转速 5 rad/s |
| 主控 SoC | 地平线 / 地瓜机器人 旭日 X5 · 8 核 Arm Cortex-A55 · BPU 最高 10 TOPS · [固件分析](sources/README.md#chips) |
| 影像 SoC | 影微创新 A350 · 图像信号处理、电子防抖与 4K 录像 · [厂商报道](sources/README.md#chips) |
| 主摄 | 1/1.3 英寸 CMOS · 155° · f/2.8 · 1–2 倍变焦 |
| 主摄传感器 | 豪威 OV50H · 5,000 万像素 · [固件分析](sources/README.md#chips) |
| 前下双目 | 思特威 SC035HGS × 2 · 单颗 640 × 480 · 全局快门 · [固件分析](sources/README.md#chips) |
| 感知 | 0.2–6.5 m · 对角视角 149° · 开启自动避障时限速须低于 5 m/s |
| 录像 | 横屏 4K 60 fps、1080p 120 fps · 竖屏 3K 60 fps · 10 bit HEVC |
| 麦克风 | 三麦空间阵列 · 48 kHz、16 bit、AAC · 原机麦克风料号待核 |
| 麦克风选型 | TDK InvenSense T5838 × 3 · PDM 数字输出 · [重建选型](sources/README.md#components) |
| 扬声器 | 输出功率 1 W · 语音对讲、提示音与拟声 |
| 扬声器单元 | MD20N · 8 Ω · 供应商待核 · [固件分析](sources/README.md#chips) |
| 音频功放 | 艾为电子 AW88166 · 驱动扬声器 · [固件分析](sources/README.md#chips) |
| 存储 | 内置 32 GB · microSD 最大 1 TB · exFAT |
| 无线连接 | Wi-Fi 6 · BLE 5.4 · UWB IEEE 802.15.4z |
| 动力电池 | 妙动科技 I0982A · 4S 锂离子 · 14.4 V · 2,210 mAh · 31.83 Wh |
| 续航与快充 | 25 °C、3 m/s 录像约 90 分钟 · USB-C PD 3.0，45 W 充电约 60 分钟 |

<details>
<summary>录像、图传与控制</summary>

| 模块 | 参数 |
| --- | --- |
| 横屏 16∶9 | 3840 × 2160、3072 × 1728 均支持 30 / 60 fps |
| 慢动作 | 1920 × 1080 · 30 / 60 / 120 fps |
| 竖屏 9∶16 | 1728 × 3072 · 30 / 60 fps |
| 曝光 | ISO 100–25600 · 快门 1/8000 秒至一帧时长 |
| 预录制 | 5 / 10 / 15 / 30 秒或 1 / 2 / 5 分钟 · MP4 |
| 机身姿态 | 俯仰 ±20° · 横滚 ±17° · 转向最高 5 rad/s |
| 翻转与复位 | 前、后、左、右空翻 · 支持倒地复位 |
| 视觉避障 | 白天或室内照明、表面纹理丰富 · 有效避障速度 5 m/s |
| 图传 | 最高 1080p 60 fps · 最低延时 120 ms · 素材下载最高 20 MB/s |
| 图传距离 | 最远 200 m · FCC 条件、iPhone 17 Pro、无遮挡无干扰 |
| 通信与灯光 | 802.11 a/b/g/n/ac/ax · RGBW LED 阵列 |
| 兼容手柄 | Xbox Wireless Controller · Sony DualSense |
| 蓝牙麦克风 | DJI Mic 3、Mic Mini 2、Mic Mini · Insta360 Mic Pro |

</details>

<details>
<summary>电池、充电仓与体感追踪器</summary>

| 模块 | 参数 |
| --- | --- |
| 电池包 | 63 × 51 × 75 mm · 约 267 g · 充电限制电压 16.8 V |
| 工作与存放 | 机身与电池工作、储存 0–40 °C · 充电 5–35 °C |
| 充电仓 | 200 × 70 × 50 mm · 274 g · USB-C PD 3.0 最大输入 65 W |
| 追踪器 | 妙动科技 MTA9100 · 47 × 36 × 22 mm · 含腕带 43 g |
| 腕带 | 硅胶 · 20 mm 接口 · 腕围 150–200 mm |
| 追踪器供电 | 3.6 V · 110 mAh · 396 mWh · 双触点充电线或充电仓 |
| 追踪器续航 | 约 10 小时 · 25 °C、相距 1 m、静置连接 |
| UWB 定位 | 无遮挡无干扰最远 30 m · 7,737.6–8,236.8 MHz · 频段因地区而异 |

</details>

<details>
<summary>板卡、传动与器件选型</summary>

| 模块 | 参数 |
| --- | --- |
| 主控板 | 美光 LPDDR4 · 三星 KLMBG2JETD-B041，32 GB eMMC 5.1 · [重建选型](sources/README.md#components) |
| 影像板 | 美光 LPDDR5 · 华邦 W25N02KVZE，2 Gbit SPI NAND · [重建选型](sources/README.md#components) |
| 主摄排线 | 拆机图 28 可见双排、每排 20 个接触位 · 针序待测 · [实拍](sources/README.md#chips) |
| 无线芯片 | 爱科微 AIC8800D40X2 · 双发双收 · [重建选型](sources/README.md#components) |
| 超宽带定位 | MKSemi · 机身与追踪器测距、测向 · [固件分析](sources/README.md#chips) |
| 姿态传感器 | 头部 TDK ICM-42670-P · 机身 Bosch BMI270 · [重建选型](sources/README.md#components) |
| 轮腿驱动 | 双髋、双膝、双轮 · 每侧三路电调 · ST STM32G431KBU · [重建选型](sources/README.md#components) |
| 云台驱动 | TI MSP430G2353 与 DRV8313 · 空心轴走线 · [重建选型](sources/README.md#components) |
| 电池管理 | NB401 · 4 串电池管理模块 · [固件分析](sources/README.md#chips) |
| 充电控制 | 英集芯 IP2369 · 4S 电池 USB-C PD 充电 · [固件分析](sources/README.md#chips) |

</details>

## 机械结构与源文件

在仓库根目录执行 `git lfs pull`，再打开 FCStd、Blender 工程和原片。

### FreeCAD

<a href="https://www.freecad.org/"><img src="sources/frames/FreeCAD-symbol.svg" width="40" height="48" alt="FreeCAD"></a>

[FreeCAD 官网](https://www.freecad.org/)

[整机源文件](cad/beni_assembly.FCStd) · [完整特征树与零件索引](sources/freecad-tree.csv) · [材料、工艺与装配清单](web/assets/models/parts_manifest.json)

点击特征树中的 **8 个模块名** 可单独打开 FCStd。各模块保留整机坐标，树中选列部分零件。配色与轮组切换见整机。

<pre>
<a href="cad/beni_assembly.FCStd">beni_assembly.FCStd</a>
└─ Beni_Root
   ├─ <a href="cad/modules/Mod_01_Main_Housing_Shells.FCStd" title="6 个对象">Mod_01_Main_Housing_Shells</a>
   │  ├─ Front_Torso_Shell
   │  └─ Rear_Service_Cover
   ├─ <a href="cad/modules/Mod_02_Battery_Pack.FCStd" title="205 个对象">Mod_02_Battery_Pack</a>
   │  └─ Battery_Pack_Housing
   ├─ <a href="cad/modules/Mod_03_Chassis_Frame_And_Bay.FCStd" title="74 个对象">Mod_03_Chassis_Frame_And_Bay</a>
   │  └─ Battery_Bay_Housing
   ├─ <a href="cad/modules/Mod_04_Torso_Power_Electronics.FCStd" title="340 个对象">Mod_04_Torso_Power_Electronics</a>
   │  └─ Mod_05_Front_Perception
   │     └─ Stereo_Window_Left
   ├─ <a href="cad/modules/Mod_05_Head_Gimbal_Module.FCStd" title="818 个对象">Mod_05_Head_Gimbal_Module</a>
   │  ├─ Head_Imager
   │  │  └─ Head_Prime_Carrier
   │  └─ Head_Electronics_Mic1
   │     └─ PCB_Mic1_U1_Carrier
   ├─ <a href="cad/modules/Mod_06_Central_Hip_Motor_Module.FCStd" title="185 个对象">Mod_06_Central_Hip_Motor_Module</a>
   │  ├─ Mechanism_driver
   │  │  └─ Hip_Drive_Shaft_Left
   │  └─ Hip_Belt_Tensioner_Left
   ├─ <a href="cad/modules/Mod_07_Left_Leg_Assembly.FCStd" title="335 个对象">Mod_07_Left_Leg_Assembly</a>
   │  └─ Left_Thigh_L1
   │     └─ Left_Shin_L2
   │        └─ Left_Wheel_LW
   │           └─ Wheel_Standard_Tire_Left
   └─ <a href="cad/modules/Mod_08_Right_Leg_Assembly.FCStd" title="335 个对象">Mod_08_Right_Leg_Assembly</a>
      └─ Right_Thigh_R1
         └─ Right_Shin_R2
            └─ Right_Wheel_RW
               └─ Wheel_OffRoad_Tire_Right
</pre>

![FreeCAD 整机与内部结构](sources/frames/fc-native.png)

*左侧为标准轮装配，右侧隐藏部分外壳和紧固件，露出相机板、传动与双目模组。*

| 统计方式 | 分组 | 对象数 |
| --- | --- | ---: |
| 类型 | Part::Feature | 1,991 |
| 类型 | Mesh::Feature | 307 |
| 轮组 | 共用 | 2,264 |
| 轮组 | 标准轮专用 | 16 |
| 轮组 | 越野轮专用 | 18 |

全树 **2,298 个对象**，标准轮装配使用 **2,280 个**。另有 [试装总成](deliveries/prototype/mechanics/BeniStudy.FCStd) 和 [早期 STEP](cad/mfg_parts/)，版本分开。

| 独立工程 | 文件 |
| --- | --- |
| 机构 | [Camera](deliveries/prototype/mechanics/Camera/Camera.FCStd) · [HipLimit](deliveries/prototype/mechanics/HipLimit/HipLimit.FCStd) · [Reducer](deliveries/prototype/mechanics/Reducer/Reducer.FCStd) · [Service](deliveries/prototype/mechanics/Service/Service.FCStd) |
| 装配 | [Insertion](deliveries/prototype/mechanics/assembly/Insertion.FCStd) · [RoofFit](deliveries/prototype/mechanics/assembly/RoofFit.FCStd) · [ServiceBezel](deliveries/prototype/mechanics/assembly/ServiceBezel.FCStd) · [TapBlank](deliveries/prototype/mechanics/assembly/TapBlank.FCStd) |
| 板卡 | [HeadFit](deliveries/prototype/compute/head-fit/HeadFit.FCStd) · [X5](deliveries/prototype/compute/platform/) · [KiCad](deliveries/prototype/interfaces/) |
| 场景 | [街景](cad/street_scene.FCStd) · [运动环境与角色](cad/scenes/) |

### Blender

主场景保留 **58 mm** 相机、四盏柔光灯和 **96 张内嵌贴图**。成片还使用各模块的镜头与[合成时间轴](cad/film_edition.py)。

![Blender 整机爆炸图](sources/frames/blender-exploded.png)

*整机拆装场景 · 第 175 帧 · 头部、机身、电池和轮腿*

| 工程与脚本 | 帧数 / fps | Demo |
| --- | ---: | --- |
| [整机拆装](blender/beni_video1_teardown.blend)<br>[Python](blender/assembly_studio.py) | 341 / 24 | <img src="sources/demos/assembly.gif" alt="整机复装" width="384"> |
| [带传动](blender/modules/transmission.blend)<br>[Python](blender/drive_motion.py) | 600 / 30 | <img src="sources/demos/transmission.gif" alt="髋关节带传动" width="384"> |
| [膝部剖视](blender/modules/knee_section.blend)<br>[Python](blender/knee_section.py) | 192 / 24 | <img src="sources/demos/flex.gif" alt="屈膝时柔板收放" width="384"> |
| [电池装配](blender/modules/pack_assembly.blend)<br>[Python](blender/pack_sequence.py) | 348 / 24 | <img src="sources/demos/battery.gif" alt="电池壳体与保护板" width="384"> |
| [场景演示](blender/modules/capabilities.blend)<br>[Python](blender/build_video2_capabilities.py) | 912 / 24 | <img src="sources/demos/obstacle.gif" alt="越障与复位" width="384"> |

<details>
<summary>材质和子文件</summary>

| 场景 | 文件与材质示例 |
| --- | --- |
| 08 | [beni_video1_&#8203;teardown.blend](blender/beni_video1_teardown.blend)<br><code>PC_ABS_WHITE_&#8203;e8e8e7_339_1560</code> |
| 01 | [transmission.blend](blender/modules/transmission.blend)<br>`COPPER_COIL_dd8241` |
| 02 | [knee_section.blend](blender/modules/knee_section.blend)<br>`FPC_POLYIMIDE_693410` |
| 03 | [pack_assembly.blend](blender/modules/pack_assembly.blend)<br>`4S / blue PET sleeve` |
| V2 | [capabilities.blend](blender/modules/capabilities.blend)<br>`Mat_OpenBeni_Official` |

[全部材质](sources/blender-materials.csv) · [贴图](cad/mfg_parts/) · [原始分镜](cad/feature_timeline.py) · [头部特写](blender/head_studio.py) · [模块脚本](blender/)

</details>

## 物料清单 · BOM

[早期重建估算表](sources/beni-bom.csv) 共 54 行，含选配越野轮一对。下表按标准轮统计，供结构对照。

| 模块 | 料号前缀 | 件数 |
| --- | --- | ---: |
| 外壳与承力框架 | BN-SH · BN-FR | 10 |
| 轮腿与传动 | BN-DR | 24 |
| 云台、主摄与双目 | BN-OP | 8 |
| 计算与供电 | BN-EL · BN-PW | 18 |
| 无线与交互 | BN-RF · BN-IN | 11 |
| 紧固件 | BN-HW | 130 |
| **标准轮整机** | | **201** |

[物料原表](reference/beni_bom_ssot.json) · [用料与紧固方式](docs/SPEC-001-beni-4k-product-spec-and-bom.md) · 材料和器件选型仍需实物确认。

## 参考来源

### kpopRC 真机拆解

<table>
<tr>
<td width="50%" valign="top"><a href="https://www.youtube.com/watch?v=Ds3sKpndzTA"><img src="https://i.ytimg.com/vi/Ds3sKpndzTA/maxresdefault.jpg" alt="kpopRC · 拆开机身与传动" width="100%"><br>▶ 拆开机身与传动</a></td>
<td width="50%" valign="top"><a href="https://www.youtube.com/watch?v=p3SAWH4o9yc"><img src="https://i.ytimg.com/vi/p3SAWH4o9yc/maxresdefault.jpg" alt="kpopRC · 样机路测与拆解" width="100%"><br>▶ 样机路测与拆解</a></td>
</tr>
</table>

### 项目实拍

<table>
<tr>
<td width="50%" valign="top"><a href="sources/photos/mount-contacts.jpg"><img src="sources/photos/mount-contacts.jpg" alt="顶部安装孔与金属触点" width="100%"></a><br>顶部安装孔与金属触点</td>
<td width="50%" valign="top"><a href="sources/photos/optical-windows.jpg"><img src="sources/photos/optical-windows.jpg" alt="主摄与前下部光学窗口" width="100%"></a><br>主摄与前下部光学窗口</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="sources/photos/side.jpg"><img src="sources/photos/side.jpg" alt="收腿姿态与轮组" width="100%"></a><br>收腿姿态与轮组</td>
<td width="50%" valign="top"><a href="sources/photos/shield-wiring.jpg"><img src="sources/photos/shield-wiring.jpg" alt="机内屏蔽层与走线" width="56%"></a><br>机内屏蔽层与走线</td>
</tr>
</table>

**[按模块查来源](sources/README.md)** · 官方手册、拆解图文、Open-Beni、芯片资料与 FCC 记录

## 工程复现

[能力地图](docs/ARCH-010-beni-engineering-map.html) · [搭建规程](docs/SOP-010-beni-engineering-replay.html) · [造型与运镜](docs/TASTE-010-beni-design-and-film.html) · [项目技能](.agents/skills/beni-engineering/SKILL.md) · [运行脚本](scripts/engineering_loop.py)

<details>
<summary>安装、检查与复跑</summary>

从 [Windows x64 初装](docs/SOP-010-beni-engineering-replay.html#start) 开始。以下命令在仓库根目录执行。

```powershell
git lfs pull
powershell.exe -NoProfile -NonInteractive -File .\scripts\engineering_setup.ps1 -Suite bench
```

| 任务 | 参数 |
| --- | --- |
| 轮廓、力学与供电 | `-Suite core` |
| 原片与规格书 | `-Suite full` |
| [重建头部三板](docs/SOP-010-beni-engineering-replay.html#buildHead) | `-Mode Build -Suite head` |
| [核对工程系列](docs/SOP-010-beni-engineering-replay.html#series) | `-Mode Film -Suite full` |

已有 Python 3.12 环境时，可以单独检查交付文件。

```powershell
python -m pip install numpy beautifulsoup4 pillow
python scripts/check_beni_release.py --selftest
python scripts/check_beni_spec.py --selftest
```

把 `FREECAD_BIN` 指向 FreeCAD 的 `bin` 目录。[导出工具](scripts/export_beni_part.py) 可提取一个零件或全部八个模块，保留整机坐标，遇到重名文件会停止。

```powershell
& "$env:FREECAD_BIN\python.exe" scripts/export_beni_part.py --name Wheel_Standard_Tire_Left --out "$env:TEMP\Beni-parts"
& "$env:FREECAD_BIN\python.exe" scripts/export_beni_part.py --modules --out "$env:TEMP\Beni-modules"
```

[整机验证](web/assets/models/checks/installed_fv.json) · [供电计算](web/assets/models/jump_power.json) · [影片记录](web/assets/models/checks/film_program.json) · [恢复与复测](docs/SOP-010-beni-engineering-replay.html#resume) · [版本记录](CHANGELOG.md)

</details>

## 工程影片与设计复盘

| 影片 | 工程记录 | Demo |
| --- | --- | --- |
| [A00 逆向工程全记录](deliveries/modules/A00-engineering-reconstruction.mp4) | [12 章目录](docs/ARCH-010-beni-engineering-map.html#film)<br>[复盘](docs/RESEARCH-010-beni-engineering-loops.md) | <img src="sources/demos/reconstruction.gif" alt="从整机到带轮" width="384"> |
| [A12 电池仓与主摄](deliveries/modules/A12-inside-the-bay.mp4) | [实机对照](docs/RESEARCH-030-beni-evidence.html#reel12)<br>[图纸](docs/RESEARCH-030-beni-evidence.html#handoff) | <img src="sources/demos/bay.gif" alt="电池解锁与抽出" width="384"> |
| [A13 从模型到电路](deliveries/modules/A13-from-model-to-circuit.mp4) | [板卡](docs/RESEARCH-020-beni-eda.html#head-boards)<br>[布线](docs/RESEARCH-020-beni-eda.html#head-signal)<br>[装配](docs/RESEARCH-020-beni-eda.html#head-fit) | <img src="sources/demos/circuit.gif" alt="排线座布线与修正" width="384"> |
| [场景展示](deliveries/beni_video2_capabilities.mp4) | [Blender 源文件](blender/modules/capabilities.blend) | <img src="sources/demos/coast.gif" alt="多地形行驶" width="384"> |

<details>
<summary>播放 A00 · 逆向工程全记录 · 46:36.5</summary>

<details>
<summary>00:00 · 开场与八个模组</summary>

https://github.com/user-attachments/assets/b5c8b310-9df8-43f1-a955-2c005c9bc535

</details>

<details>
<summary>03:48.5 · 轮腿外形</summary>

https://github.com/user-attachments/assets/6f37d234-c4d5-439b-acec-cb85e5985ad7

</details>

<details>
<summary>06:41.5 · 传动、弹簧与支承</summary>

https://github.com/user-attachments/assets/26065ed4-8074-45e9-8f40-75da67e84738

</details>

<details>
<summary>10:25.5 · 快拆轮与柔性排线</summary>

https://github.com/user-attachments/assets/705bf36f-4af6-4a1d-93db-c8eb45ad0f89

</details>

<details>
<summary>13:51.5 · 电池与配电</summary>

https://github.com/user-attachments/assets/665e0499-eb18-4d99-a177-01cd5ad06afb

</details>

<details>
<summary>17:55.5 · 机身与装配</summary>

https://github.com/user-attachments/assets/18faa4c9-ecd9-447f-9c36-47f65a13c47c

</details>

<details>
<summary>21:36.5 · 双板堆叠与时序</summary>

https://github.com/user-attachments/assets/b367fdef-443a-4f89-ba71-551cae1367fc

https://github.com/user-attachments/assets/b341fd04-8604-4c4d-8faa-3e78e3425c9a

</details>

<details>
<summary>26:16.5 · 云台、光路与声孔</summary>

https://github.com/user-attachments/assets/64f8cf4a-effd-4ec4-8fde-0551dc1a3226

https://github.com/user-attachments/assets/9654813f-e8f7-46d8-9d9a-f6f31cc6336d

</details>

<details>
<summary>32:37.5 · 起跳与供电边界</summary>

https://github.com/user-attachments/assets/5662e9de-f5e2-4e50-b781-b77c91037008

https://github.com/user-attachments/assets/caa8ae82-20f7-44f8-8c10-00c8e13ebb49

</details>

<details>
<summary>37:47.5 · 越野与整机复验</summary>

https://github.com/user-attachments/assets/d9455118-a496-494c-bc48-e79b15b03b4d

https://github.com/user-attachments/assets/29b054ed-2709-41d9-b652-f3edd78ed284

</details>

<details>
<summary>43:37.5 · 失败与改版时间轴</summary>

https://github.com/user-attachments/assets/8d502e84-a59b-4510-9929-ffe86fb66239

</details>

</details>

<details>
<summary>播放 A12 · 电池仓与主摄</summary>

https://github.com/user-attachments/assets/538678d8-cacc-443e-8ed3-30879580816f

</details>

<details>
<summary>播放 A13 · 从模型到电路</summary>

https://github.com/user-attachments/assets/8cf1d63b-1e40-4351-9bcc-dc8716965f30

</details>

<details>
<summary>播放场景展示</summary>

https://github.com/user-attachments/assets/fc082f17-5990-4767-a6ea-2b81c6f529cd

</details>

[试板与图纸](docs/RESEARCH-030-beni-evidence.html#boardTransfer)用于工程评审。原厂端点、实物配合及上电条件待核，不能直接投产。

## 许可

| 范围 | 许可 |
| --- | --- |
| 本仓原创程序和脚本 | [MIT](LICENSE) |
| 本仓原创机械和电路设计 | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| Open-Beni、字体和第三方组件 | [各自许可](sources/README.md#licenses) |
| 影片、照片、商标及引用资料 | 权利归各自权利人 |

© 2026 zhenzoo。硬件许可适用于 `cad/` 与 `deliveries/prototype/` 中的原创设计，包括保留 FreeCAD 默认版权字段的两份总成。第三方权利不变。
