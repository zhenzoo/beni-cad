<a id="references"></a>

[← 返回 Beni](../README.md#films) · **简体中文** · [English](README.en.md#references)

# Beni · 来源与工程索引

规格看手册，结构看拆解。相似器件的资料只说明重建时采用的尺寸和接口，不能据此确定原厂料号。

<a id="manual"></a>

## 产品与认证

| 来源 | 原件 | 可核对内容 |
| --- | --- | --- |
| 产品名称 | [妙动科技](https://www.mondorobotics.com/zh-cn) · [Beni 智能跟拍机器人](https://www.mondorobotics.com/zh-cn/pages/beni-camera-robot) | 中文名称、录像模式与使用场景 |
| Mondo Robotics | [V1.1 中文](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=91) · [English v1.0](https://www.mondorobotics.com/cdn/shop/files/Beni_User_Manual_EN_V1.0.pdf) | 规格表采用中文 V1.1 附录 E |
| 机身与运动 | [E.1](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=91) | 轮胎、路面、尺寸、速度与云台角度 |
| 主摄与存储 | [E.2 – E.3](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=92) | 视角、横竖画幅、位深和存储卡 |
| 感知与无线 | [E.4](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=93) | 双目测距、三麦、图传和 UWB |
| 电池 | [E.5](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=94) | I0982A、标称能量和续航工况 |
| 充电仓与追踪器 | [E.6](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=95) · [E.7](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=96) · [E.8](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=97) | 充电协议、UWB、手柄与蓝牙麦克风 |
| 原厂支持 | [Mondo Robotics](https://www.mondorobotics.com/pages/support/product-tutorials) | 操作视频与维护指导 |
| 美国无线认证 | [2BXIE-LZA5211](https://fccid.io/2BXIE-LZA5211) · [2BXIE-MTA9100](https://fccid.io/2BXIE-MTA9100) | FCC ID 镜像中的主机、追踪器与测试报告 |
| 外观 | [专利视图](https://patents.google.com/patent/EM151393420003S/en) | 公开外观视图与轮廓 |

## 真机拆解与实拍

| 作者 | 原片或图文 | 取证位置 |
| --- | --- | --- |
| kpopRC | [Inside Beni](https://www.youtube.com/watch?v=Ds3sKpndzTA) | [机壳 05:55](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s) · [传动 08:31](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=511s) · [主摄 09:10](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=550s) |
| kpopRC | [We Cracked Beni Open!](https://www.youtube.com/watch?v=p3SAWH4o9yc) | 样机路测与拆解 |
| 本项目 | Beni 实机研究 | [附件触点](photos/mount-contacts.jpg) · [光学窗口](photos/optical-windows.jpg) · [收腿](photos/side.jpg) · [走线](photos/shield-wiring.jpg) |
| 萝卜义 | 《认真的，我拆了妙动Beni》 | 小红书图文 · 机身体腔与拆装顺序 |
| 群青 | 《Beni嵌入式架构分析》 | 小红书图文 · 板卡功能线索 |

两条原片来自同一作者。小红书图文按作者和原题检索。

<a id="chips"></a>

## 芯片与器件辨识

| 模块 | 依据 | 可核对内容 |
| --- | --- | --- |
| 主控 | [固件分析](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [X5 芯片手册](https://developer.d-robotics.cc/sdk_doc/versions/2.0.0/preface/overview.html) | 地平线 / 地瓜机器人旭日 X5，8 核 Cortex-A55，最高 10 TOPS |
| 影像处理 | [Beni 应用报道](https://www.21ic.com/a/1018387.html) · [影微创新](https://www.ai-imvision.cn/cpzxA.html) | A350 处理影像、电子防抖与录像 |
| 图像传感器 | [固件配置](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [豪威 OV50H](https://www.ovt.com/products/ov50h/) | 主摄 OV50H、双目 SC035HGS，实物丝印待核 |
| 音频 | [手册 E.4](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=93) · [音频配置](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) | 三颗麦克风、1 W 扬声器，固件通道数不能用来推定麦克风数量 |
| 扬声器 | [固件分析](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [艾为电子](https://www.awinic.com/cn/productDetail/AW88166FCR) | MD20N，8 Ω，单元厂商待核。艾为 AW88166 为功放 |
| 电源与追踪 | [固件分析](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) | NB401、英集芯 IP2369 与 MKSemi UWB |
| 主摄连接 | [图 28 与复查](../docs/RESEARCH-030-beni-evidence.html) | 双排各 20 个接触位，针序待测 |

<a id="components"></a>

## 模块与器件

| 模块 | 资料 | 用途与边界 |
| --- | --- | --- |
| 轮腿、机身与云台 | [URDF](https://github.com/Mondo-Robotics/Open-Beni/tree/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base/urdf) · [MJCF](https://raw.githubusercontent.com/Mondo-Robotics/Open-Beni/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base/mjcf/beni.xml) | Open-Beni 关节轴、坐标系和连杆位置 |
| 传动与柔板 | [传动场景](../blender/modules/transmission.blend) · [柔板画面](frames/02-flex.jpg) · [柔板原片](../deliveries/modules/02-flex.mp4) | 对照重建带轮、推杆与跨膝排线 |
| 电池管理 | [BQ40Z50-R2](https://www.ti.com/lit/ds/symlink/bq40z50-r2.pdf) · [BQ2961](https://www.ti.com/lit/ds/symlink/bq2961.pdf) | 电量计与过压保护参考 |
| 机身供电 | [TPSM53604](https://www.ti.com/lit/ds/symlink/tpsm53604.pdf) · [TPSM63603](https://www.ti.com/lit/ds/symlink/tpsm63603.pdf) · [TLV755P](https://www.ti.com/lit/ds/symlink/tlv755p.pdf) | 电源模块与稳压器封装 |
| 视觉计算 | [RDK X5](https://developer.d-robotics.cc/en/rdkx5) · [X5 Module](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/drobotics_rdk_x5_module_zh_v1_2.pdf#page=5) | 地瓜机器人开发平台的算力与接口 |
| 载板设计 | [参考原理图](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/RDK%20X5%20Module%20Carrier%20Board%20V1P1.pdf) · [硬件设计指南](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/RDK%20X5%20Module%20Hardware%20Design%20Guide%20V1P1.pdf#page=10) | X5 参考载板的接口、供电和布线 |
| 影像与系统存储 | [open_ineb](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [KLMAG1JETD](https://www.uugear.com/doc/datasheet/KLMAG1JETD-B041.pdf#page=4) | A350 与 X5 的社区分析，eMMC 规格对照 |
| 主摄 | [OV50H](https://www.ovt.com/wp-content/uploads/2023/09/OV50H-PB-v1.1-WEB.pdf#page=2) | 同规格传感器对照，原机料号待核 |
| 麦克风与灯环 | [T5838](https://d17t6iyxenbwp1.cloudfront.net/s3fs-public/2026-01/DS-000383-T5838-Datasheet-v1.2.pdf#page=5) · [LP5009](https://www.ti.com/lit/ds/symlink/lp5009.pdf) | 麦克风、灯驱动器的规格对照 |
| 姿态测量 | [ICM-42670-P](https://cdn-shop.adafruit.com/product-files/5787/DS-000451-ICM-42670-P-v1.0.pdf#page=12) · [BMI270](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf#page=11) | 惯性器件的封装与量程 |
| 无线通信 | [AIC8800D40X2](https://www.skmatesynx.com/upload/pdf/AIC8800D40X2_Datasheet_v1.0.1.pdf#page=4) | 无线器件规格对照 |

## 可编辑原件

| 查找对象 | 索引 | 依据 |
| --- | --- | --- |
| FreeCAD | [特征树 CSV](freecad-tree.csv) | [FCStd](../cad/beni_assembly.FCStd) · [JSON](../web/assets/models/parts_manifest.json) |
| Blender | [材质表 CSV](blender-materials.csv) | [主场景](../blender/beni_video1_teardown.blend) · [子场景](../blender/modules/) |
| BOM | [beni-bom.csv](beni-bom.csv) | [早期估算原表](../reference/beni_bom_ssot.json) |
| KiCad | [电路评审](../docs/RESEARCH-020-beni-eda.html) | [接口试板](../deliveries/prototype/interfaces/) · [计算平台](../deliveries/prototype/compute/) |

清单里的 `common` 为共用件，`standard` 和 `offroad` 分属两套轮组。BOM 按早期估算分组，不能按行匹配新版 CAD。

<a id="licenses"></a>

## 第三方许可与署名

| 材料 | 来源与许可 |
| --- | --- |
| Open-Beni | [Mondo Robotics](https://github.com/Mondo-Robotics/Open-Beni/tree/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base) · [MIT](../LICENSES/Open-Beni-MIT.txt) |
| FreeCAD | [FreeCAD Project Association](https://fpa.freecad.org/handbook/process/logo.html) · [官方标志包](https://fpa.freecad.org/images/logos/logo_kit.zip) |
| Geist Mono · Instrument Serif | [Geist Mono OFL](../blender/fonts/geistmono/OFL.txt) · [Instrument Serif OFL](../blender/fonts/instrumentserif/OFL.txt) |
| meshoptimizer | [MIT](../web/assets/vendor/meshopt_LICENSE.txt) |
| KiCad | [封装库许可](../deliveries/prototype/interfaces/packages/KiCad-LICENSE.txt) |

展示场景内嵌 Open-Beni 的白色外观、自发光、法线与 ORM 贴图。Beni 和 Mondo Robotics 为原产品与品牌标识。
