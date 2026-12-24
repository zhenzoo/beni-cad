<a id="references"></a>

[← Beni](../README.en.md#films) · [简体中文](README.md#references) · **English**

# Beni · Sources and engineering files

Use the manual for ratings and the teardown for visible construction. A reference part can establish a package size or interface without establishing the factory part number.

<a id="manual"></a>

## Product and regulatory records

| Source | Record | What it shows |
| --- | --- | --- |
| Product | [Mondo Robotics](https://www.mondorobotics.com/) · [Beni](https://www.mondorobotics.com/pages/beni-camera-robot) | Product name, shooting modes and use cases |
| Mondo Robotics | [V1.1 中文](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=91) · [English v1.0](https://www.mondorobotics.com/cdn/shop/files/Beni_User_Manual_EN_V1.0.pdf) | Ratings in the Chinese v1.1 manual, Appendix E |
| Motion | [E.1](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=91) | Wheel and surface conditions, size, speed and pan range |
| Camera and storage | [E.2 – E.3](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=92) | Field of view, video formats, bit depth and storage |
| Sensing and radio | [E.4](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=93) | Range, microphones, video link and UWB |
| Battery | [E.5](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=94) | I0982A rating and runtime conditions |
| Hub and tracker | [E.6](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=95) · [E.7](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=96) · [E.8](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=97) | Charging, UWB, controllers and Bluetooth mics |
| Support | [Mondo Robotics](https://www.mondorobotics.com/pages/support/product-tutorials) | Setup and care videos |
| FCC | [2BXIE-&#8203;LZA5211](https://fccid.io/2BXIE-LZA5211) · [2BXIE-&#8203;MTA9100](https://fccid.io/2BXIE-MTA9100) | Robot and tracker filings indexed by FCC ID |
| Design | [Design record](https://patents.google.com/patent/EM151393420003S/en) | Published exterior views |

## Teardown footage and photographs

| Author | Source | Where to look |
| --- | --- | --- |
| kpopRC | [Inside Beni](https://www.youtube.com/watch?v=Ds3sKpndzTA) | [Shell 05:55](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=355s) · [Drive 08:31](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=511s) · [Camera 09:10](https://www.youtube.com/watch?v=Ds3sKpndzTA&t=550s) |
| kpopRC | [We Cracked Beni Open!](https://www.youtube.com/watch?v=p3SAWH4o9yc) | Prototype field test and teardown |
| Project | Beni Product Research | [Contacts](photos/mount-contacts.jpg) · [Windows](photos/optical-windows.jpg) · [Folded legs](photos/side.jpg) · [Wiring](photos/shield-wiring.jpg) |
| Luoboyi | “I took Beni apart” | Xiaohongshu photo notes on the chassis |
| Qunqing | Beni board notes | Xiaohongshu notes on board functions |

The films share an author. Search the image notes by their [original Chinese titles](README.md).

<a id="chips"></a>

## Chip identification

| Part | Evidence | Finding |
| --- | --- | --- |
| Main SoC | [Firmware analysis](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [X5 manual](https://developer.d-robotics.cc/sdk_doc/versions/2.0.0/en/preface/overview.html) | Horizon / D-Robotics Sunrise X5, eight Cortex-A55 cores, up to 10 TOPS |
| Image SoC | [Beni chip report](https://www.21ic.com/a/1018387.html) · [IMVISION](https://www.ai-imvision.cn/cpzxA.html) | A350 video and image processing |
| Camera sensors | [Firmware profiles](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [OV50H](https://www.ovt.com/products/ov50h/) | OV50H and two SC035HGS sensors. Package markings remain unverified |
| Audio | [Manual E.4](https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260#page=93) · [Audio profiles](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) | Three mics and a 1 W speaker. Channel count alone cannot identify the mic model |
| Speaker | [Firmware analysis](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [Awinic](https://www.awinic.com/cn/productDetail/AW88166FCR) | MD20N, 8 Ω, supplier unknown. Awinic makes the AW88166 amplifier |
| Power and tracking | [Firmware analysis](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) | NB401, Injoinic IP2369 and MKSemi UWB |
| Camera FPC | [Photo 28](../docs/RESEARCH-030-beni-evidence.html) | Two rows of 20 contact positions. Pin assignments remain open |

<a id="components"></a>

## Modules and components

| Module | Reference and scope |
| --- | --- |
| Legs, chassis and gimbal | [URDF](https://github.com/Mondo-Robotics/Open-Beni/tree/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base/urdf) · [MJCF](https://raw.githubusercontent.com/Mondo-Robotics/Open-Beni/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base/mjcf/beni.xml)<br>Open-Beni axes, frames and link positions |
| Drive and flex | [Drive scene](../blender/modules/transmission.blend) · [Flex still](frames/02-flex.jpg) · [Flex film](../deliveries/modules/02-flex.mp4)<br>Pulley, linkage and flex models |
| Battery | [BQ40Z50-R2](https://www.ti.com/lit/ds/symlink/bq40z50-r2.pdf) · [BQ2961](https://www.ti.com/lit/ds/symlink/bq2961.pdf)<br>Gauge and cell protection ICs |
| Body power | [TPSM53604](https://www.ti.com/lit/ds/symlink/tpsm53604.pdf) · [TPSM63603](https://www.ti.com/lit/ds/symlink/tpsm63603.pdf) · [TLV755P](https://www.ti.com/lit/ds/symlink/tlv755p.pdf)<br>Reference regulator packages |
| Vision compute | [RDK X5](https://developer.d-robotics.cc/en/rdkx5) · [X5 Module](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/drobotics_rdk_x5_module_zh_v1_2.pdf#page=5)<br>D-Robotics board data |
| Carrier | [Circuit](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/RDK%20X5%20Module%20Carrier%20Board%20V1P1.pdf) · [Design guide](https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/RDK%20X5%20Module%20Hardware%20Design%20Guide%20V1P1.pdf#page=10)<br>X5 carrier interfaces, power and routing |
| Imaging and storage | [open_ineb](https://raw.githubusercontent.com/k5njm/open_ineb/559ea622a175b2d6a20affa394963ef4ff81fa81/docs/hardware.md) · [KLMAG1JETD](https://www.uugear.com/doc/datasheet/KLMAG1JETD-B041.pdf#page=4)<br>Community evidence on A350 and X5, plus a reference eMMC |
| Image sensor | [OV50H](https://www.ovt.com/wp-content/uploads/2023/09/OV50H-PB-v1.1-WEB.pdf#page=2)<br>Sensor comparison only |
| Audio and lighting | [T5838](https://d17t6iyxenbwp1.cloudfront.net/s3fs-public/2026-01/DS-000383-T5838-Datasheet-v1.2.pdf#page=5) · [LP5009](https://www.ti.com/lit/ds/symlink/lp5009.pdf)<br>Microphone and LED driver references |
| Motion sensing | [ICM-42670-P](https://cdn-shop.adafruit.com/product-files/5787/DS-000451-ICM-42670-P-v1.0.pdf#page=12) · [BMI270](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf#page=11)<br>IMU packages and ranges |
| Wireless | [AIC8800D40X2](https://www.skmatesynx.com/upload/pdf/AIC8800D40X2_Datasheet_v1.0.1.pdf#page=4)<br>Wi-Fi chip reference |

## Editable files

| Look up | Index | Source |
| --- | --- | --- |
| FreeCAD | [Tree CSV](freecad-tree.csv) | [FCStd](../cad/beni_assembly.FCStd) · [JSON](../web/assets/models/parts_manifest.json) |
| Blender | [Materials CSV](blender-materials.csv) | [Main scene](../blender/beni_video1_teardown.blend) · [Scenes](../blender/modules/) |
| BOM | [beni-bom.csv](beni-bom.csv) | [Preliminary estimates](../reference/beni_bom_ssot.json) |
| KiCad | [Design review](../docs/RESEARCH-020-beni-eda.html) | [Interfaces](../deliveries/prototype/interfaces/) · [Compute](../deliveries/prototype/compute/) |

Combine `common` with either `standard` or `offroad`. The preliminary BOM groups parts differently from the current CAD tree.

<a id="licenses"></a>

## Third-party notices

| Material | Source and terms |
| --- | --- |
| Open-Beni | [Mondo Robotics](https://github.com/Mondo-Robotics/Open-Beni/tree/4545b86a131d05519050df11a424368ef9f06b4f/assets/beni_base) · [MIT](../LICENSES/Open-Beni-MIT.txt) |
| FreeCAD | [FreeCAD Project Association](https://fpa.freecad.org/handbook/process/logo.html) · [Logo kit](https://fpa.freecad.org/images/logos/logo_kit.zip) |
| Geist Mono · Instrument Serif | [Geist Mono OFL](../blender/fonts/geistmono/OFL.txt) · [Instrument Serif OFL](../blender/fonts/instrumentserif/OFL.txt) |
| meshoptimizer | [MIT](../web/assets/vendor/meshopt_LICENSE.txt) |
| KiCad | [Package library license](../deliveries/prototype/interfaces/packages/KiCad-LICENSE.txt) |

The field scene packs the white, emissive, normal and ORM maps from Open-Beni. Beni and Mondo Robotics identify the original product and brand.
