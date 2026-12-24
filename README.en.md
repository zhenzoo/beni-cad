<a id="films"></a>

# Beni · 4K Camera Robot

[MONDO Robotics · 妙动科技](https://www.mondorobotics.com/) · Independent engineering reconstruction

[![FreeCAD](https://img.shields.io/badge/FreeCAD-FCStd-195baa)](cad/beni_assembly.FCStd) [![Blender](https://img.shields.io/badge/Blender-blend-d86625)](blender/beni_video1_teardown.blend) [![MIT](https://img.shields.io/badge/Code-MIT-24804d)](LICENSE) [![CERN-OHL-P-2.0](https://img.shields.io/badge/Hardware-CERN--OHL--P--2.0-426688)](LICENSES/CERN-OHL-P-2.0.txt)

[简体中文](README.md#films) · **English**

[![Beni teardown](sources/frames/beni_video1_teardown.jpg)](deliveries/modules/watch/teardown/README.md)

**[▶ Full teardown](deliveries/modules/watch/teardown/README.md)** · 02:09.5 · [Offline 3D assembly and 12 chapters](web/index.html)

Open `web/index.html` locally to explore the assembly and step through the film.

## Module films

<table>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/01-transmission/README.md"><img src="sources/frames/01-transmission.jpg" alt="01 Drivetrain" width="100%"></a><br><strong><a href="deliveries/modules/watch/01-transmission/README.md">01 Drivetrain</a></strong><br>Belt, reducer and spring</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/02-leg/README.md"><img src="sources/frames/02-leg.jpg" alt="02 Legs" width="100%"></a><br><strong><a href="deliveries/modules/watch/02-leg/README.md">02 Legs</a> · <a href="deliveries/modules/watch/02-flex/README.md">Flex</a></strong><br>Hub motor and knee wiring</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/03-battery/README.md"><img src="sources/frames/03-battery.jpg" alt="03 Battery pack" width="100%"></a><br><strong><a href="deliveries/modules/watch/03-battery/README.md">03 Battery pack</a></strong><br>Four cells and a protection board</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/04-body/README.md"><img src="sources/frames/04-body.jpg" alt="04 Chassis" width="100%"></a><br><strong><a href="deliveries/modules/watch/04-body/README.md">04 Chassis</a></strong><br>Stereo pair, power board and latches</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/05-boards/README.md"><img src="sources/frames/05-boards.jpg" alt="05 Board stack" width="100%"></a><br><strong><a href="deliveries/modules/watch/05-boards/README.md">05 Board stack</a></strong><br>Sensor, imaging and vision boards</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/06-head/README.md"><img src="sources/frames/06-head.jpg" alt="06 Camera head" width="100%"></a><br><strong><a href="deliveries/modules/watch/06-head/README.md">06 Camera head</a></strong><br>Lens stack, mics and yaw motor</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="deliveries/modules/watch/07-motion/README.md"><img src="sources/frames/07-motion.jpg" alt="07 Off-road motion" width="100%"></a><br><strong><a href="deliveries/modules/watch/07-motion/README.md">07 Off-road motion</a></strong><br>Wheel swap, curb jump and recovery</td>
<td width="50%" valign="top"><a href="deliveries/modules/watch/08-assembly/README.md"><img src="sources/frames/08-assembly.jpg" alt="08 Assembly" width="100%"></a><br><strong><a href="deliveries/modules/watch/08-assembly/README.md">08 Assembly</a></strong><br>Exploded view, section and refit</td>
</tr>
</table>

## Product specifications

[Illustrated specifications](docs/SPEC-002-产品规格书.html) · [Mondo Robotics Beni manual v1.1, Appendix E](sources/README.en.md#manual) · [Chip identification](sources/README.en.md#chips)

Ratings follow the Beni v1.1 manual. Links identify parts reported in firmware or selected for the reconstruction.

| Module | Parameters |
| --- | --- |
| Robot | Mondo Robotics Beni · LZA5211 · 1.8 kg |
| Dimensions | Standard wheels, L × W × H. Standing 166 × 215 × 218 mm, folded 166 × 215 × 165 mm |
| Payload | 300 g maximum |
| Wheel legs | Max speed on concrete 8 m/s, following 6 m/s. Both reach 5 m/s on level 3 cm grass with off-road wheels |
| Jump | Up to 25 cm · autonomous step jumps 10–20 cm |
| Gimbal | Pan ±270° · up to 5 rad/s |
| Main SoC | Horizon / D-Robotics Sunrise X5 · 8 Arm Cortex-A55 cores · BPU up to 10 TOPS · [Firmware analysis](sources/README.en.md#chips) |
| Camera SoC | IMVISION A350 · image signal processing, electronic stabilization and 4K video · [Chip report](sources/README.en.md#chips) |
| Main camera | 1/1.3″ CMOS · 155° · f/2.8 · 1–2× zoom |
| Image sensor | OmniVision OV50H · 50 MP · [Firmware analysis](sources/README.en.md#chips) |
| Front stereo | 2 SmartSens SC035HGS sensors · 640 × 480 each · global shutter · [Firmware analysis](sources/README.en.md#chips) |
| Depth sensing | 0.2–6.5 m · 149° diagonal field of view · set speed below 5 m/s with automatic avoidance |
| Video | Landscape up to 4K 60 fps or 1080p 120 fps · portrait up to 3K 60 fps · 10-bit HEVC |
| Microphones | Three-mic array · 48 kHz, 16-bit AAC · factory mic part number unconfirmed |
| Mic reference | 3 TDK InvenSense T5838 MEMS microphones · PDM output · [Reconstruction](sources/README.en.md#components) |
| Speaker | 1 W · two-way talk, alerts and character sounds |
| Speaker driver | MD20N · 8 Ω · supplier unconfirmed · [Firmware analysis](sources/README.en.md#chips) |
| Audio amp | Awinic AW88166 · drives the speaker · [Firmware analysis](sources/README.en.md#chips) |
| Storage | 32 GB built in · microSD up to 1 TB · exFAT |
| Wireless | Wi-Fi 6 · BLE 5.4 · UWB IEEE 802.15.4z |
| Battery | Mondo Robotics I0982A · 4S Li-ion · 14.4 V · 2,210 mAh · 31.83 Wh |
| Runtime and charging | About 90 min recording at 3 m/s and 25 °C · USB-C PD 3.0, 45 W · about 60 min to charge at 25 °C |

<details>
<summary>Recording, video link and control</summary>

| Module | Parameters |
| --- | --- |
| Landscape 16∶9 | 3840 × 2160 and 3072 × 1728 at 30 / 60 fps |
| High frame rate | 1920 × 1080 · 30 / 60 / 120 fps |
| Portrait 9∶16 | 1728 × 3072 · 30 / 60 fps |
| Exposure | ISO 100–25600 · shutter from 1/8000 s to one frame interval |
| Pre-recording | 5 / 10 / 15 / 30 s or 1 / 2 / 5 min · MP4 |
| Body angles | Pitch ±20° · roll ±17° · turn rate up to 5 rad/s |
| Flips and recovery | Front, back and side flips · self-righting |
| Obstacle sensing | Daylight or indoor lighting with textured surfaces · effective avoidance speed 5 m/s |
| Live view | Up to 1080p 60 fps · minimum latency 120 ms · file transfer up to 20 MB/s |
| Video range | Up to 200 m under FCC conditions with iPhone 17 Pro in an open, interference-free area |
| Radios and lights | 802.11 a/b/g/n/ac/ax · RGBW LED array |
| Controllers | Xbox Wireless Controller · Sony DualSense |
| Bluetooth mics | DJI Mic 3, Mic Mini 2, Mic Mini · Insta360 Mic Pro |

</details>

<details>
<summary>Battery, charging hub and Motion Tracker</summary>

| Module | Parameters |
| --- | --- |
| Battery pack | 63 × 51 × 75 mm · approx. 267 g · charge voltage limit 16.8 V |
| Environment | Robot and battery operation and storage 0–40 °C · charging 5–35 °C |
| Charging hub | 200 × 70 × 50 mm · 274 g · USB-C PD 3.0 input up to 65 W |
| Motion Tracker | Mondo Robotics MTA9100 · 47 × 36 × 22 mm · 43 g including band |
| Band | Silicone · 20 mm connector · 150–200 mm wrist circumference |
| Tracker power | 3.6 V · 110 mAh · 396 mWh · two-contact charging cable or hub |
| Tracker runtime | Approx. 10 h at 25 °C, connected and stationary 1 m from Beni |
| UWB tracking | Up to 30 m in clear, interference-free conditions · 7,737.6–8,236.8 MHz depending on region |

</details>

<details>
<summary>Board stack, drivetrain and reference components</summary>

| Module | Parameters |
| --- | --- |
| Main board | Micron LPDDR4 · Samsung KLMBG2JETD-B041, 32 GB eMMC 5.1 · [Reconstruction](sources/README.en.md#components) |
| Imaging board | Micron LPDDR5 · Winbond W25N02KVZE, 2 Gbit SPI NAND · [Reconstruction](sources/README.en.md#components) |
| Camera flex | Teardown photo 28 shows two rows of 20 contact positions · pinout unverified · [Photo](sources/README.en.md#chips) |
| Wi-Fi chip | AIC Semiconductor AIC8800D40X2 · 2×2 radio · [Reconstruction](sources/README.en.md#components) |
| UWB chipset | MKSemi · ranging and direction finding between robot and tracker · [Firmware analysis](sources/README.en.md#chips) |
| Inertial sensors | TDK ICM-42670-P in the head · Bosch BMI270 in the body · [Reconstruction](sources/README.en.md#components) |
| Wheel-leg drive | Two hips, two knees and two wheels · three drives per side · ST STM32G431KBU · [Reconstruction](sources/README.en.md#components) |
| Gimbal drive | TI MSP430G2353 and DRV8313 · cable through hollow shaft · [Reconstruction](sources/README.en.md#components) |
| Battery control | NB401 · 4S battery management module · [Firmware analysis](sources/README.en.md#chips) |
| Charge controller | Injoinic IP2369 · USB-C PD charging for a 4S pack · [Firmware analysis](sources/README.en.md#chips) |

</details>

## Mechanical design and source files

Run `git lfs pull` at the repository root before opening the FCStd files, Blender projects and films.

### FreeCAD

<a href="https://www.freecad.org/"><img src="sources/frames/FreeCAD-symbol.svg" width="40" height="48" alt="FreeCAD"></a>

[FreeCAD website](https://www.freecad.org/)

[Main assembly](cad/beni_assembly.FCStd) · [Full object tree](sources/freecad-tree.csv) · [Materials, processes and assembly data](web/assets/models/parts_manifest.json)

Select a module name to open its **FCStd** in assembly coordinates. The tree shows selected parts. Use the main assembly for colors and wheel options.

<pre>
<a href="cad/beni_assembly.FCStd">beni_assembly.FCStd</a>
└─ Beni_Root
   ├─ <a href="cad/modules/Mod_01_Main_Housing_Shells.FCStd" title="6 objects">Mod_01_Main_Housing_Shells</a>
   │  ├─ Front_Torso_Shell
   │  └─ Rear_Service_Cover
   ├─ <a href="cad/modules/Mod_02_Battery_Pack.FCStd" title="205 objects">Mod_02_Battery_Pack</a>
   │  └─ Battery_Pack_Housing
   ├─ <a href="cad/modules/Mod_03_Chassis_Frame_And_Bay.FCStd" title="74 objects">Mod_03_Chassis_Frame_And_Bay</a>
   │  └─ Battery_Bay_Housing
   ├─ <a href="cad/modules/Mod_04_Torso_Power_Electronics.FCStd" title="340 objects">Mod_04_Torso_Power_Electronics</a>
   │  └─ Mod_05_Front_Perception
   │     └─ Stereo_Window_Left
   ├─ <a href="cad/modules/Mod_05_Head_Gimbal_Module.FCStd" title="818 objects">Mod_05_Head_Gimbal_Module</a>
   │  ├─ Head_Imager
   │  │  └─ Head_Prime_Carrier
   │  └─ Head_Electronics_Mic1
   │     └─ PCB_Mic1_U1_Carrier
   ├─ <a href="cad/modules/Mod_06_Central_Hip_Motor_Module.FCStd" title="185 objects">Mod_06_Central_Hip_Motor_Module</a>
   │  ├─ Mechanism_driver
   │  │  └─ Hip_Drive_Shaft_Left
   │  └─ Hip_Belt_Tensioner_Left
   ├─ <a href="cad/modules/Mod_07_Left_Leg_Assembly.FCStd" title="335 objects">Mod_07_Left_Leg_Assembly</a>
   │  └─ Left_Thigh_L1
   │     └─ Left_Shin_L2
   │        └─ Left_Wheel_LW
   │           └─ Wheel_Standard_Tire_Left
   └─ <a href="cad/modules/Mod_08_Right_Leg_Assembly.FCStd" title="335 objects">Mod_08_Right_Leg_Assembly</a>
      └─ Right_Thigh_R1
         └─ Right_Shin_R2
            └─ Right_Wheel_RW
               └─ Wheel_OffRoad_Tire_Right
</pre>

![FreeCAD assembly and internals](sources/frames/fc-native.png)

*Standard wheels at left. Hiding selected covers and fasteners reveals the camera boards, drive and stereo pair at right.*

| Group by | Set | Objects |
| --- | --- | ---: |
| Type | Part::Feature | 1,991 |
| Type | Mesh::Feature | 307 |
| Wheels | Shared | 2,264 |
| Wheels | Standard only | 16 |
| Wheels | Off-road only | 18 |

The full tree contains **2,298 objects**, with **2,280** in the standard build. The [fit study](deliveries/prototype/mechanics/BeniStudy.FCStd) and [early STEP files](cad/mfg_parts/) are separate revisions.

| Separate studies | Files |
| --- | --- |
| Mechanisms | [Camera](deliveries/prototype/mechanics/Camera/Camera.FCStd) · [HipLimit](deliveries/prototype/mechanics/HipLimit/HipLimit.FCStd) · [Reducer](deliveries/prototype/mechanics/Reducer/Reducer.FCStd) · [Service](deliveries/prototype/mechanics/Service/Service.FCStd) |
| Assembly | [Insertion](deliveries/prototype/mechanics/assembly/Insertion.FCStd) · [RoofFit](deliveries/prototype/mechanics/assembly/RoofFit.FCStd) · [ServiceBezel](deliveries/prototype/mechanics/assembly/ServiceBezel.FCStd) · [TapBlank](deliveries/prototype/mechanics/assembly/TapBlank.FCStd) |
| Electronics | [HeadFit](deliveries/prototype/compute/head-fit/HeadFit.FCStd) · [X5](deliveries/prototype/compute/platform/) · [KiCad](deliveries/prototype/interfaces/) |
| Scenes | [Street](cad/street_scene.FCStd) · [Locations and actors](cad/scenes/) |

### Blender

The main scene includes a **58 mm** camera, four softboxes and **96 packed textures**. The [edit timeline](cad/film_edition.py) combines shots from multiple scenes.

![Exploded view from Blender](sources/frames/blender-exploded.png)

*Assembly scene · Frame 175 · Head, chassis, battery and legs*

| Scene / script | Frames / fps | Demo |
| --- | ---: | --- |
| [Assembly](blender/beni_video1_teardown.blend)<br>[Python](blender/assembly_studio.py) | 341 / 24 | <img src="sources/demos/assembly.gif" alt="Assembly" width="384"> |
| [Belt drive](blender/modules/transmission.blend)<br>[Python](blender/drive_motion.py) | 600 / 30 | <img src="sources/demos/transmission.gif" alt="Hip drive" width="384"> |
| [Knee section](blender/modules/knee_section.blend)<br>[Python](blender/knee_section.py) | 192 / 24 | <img src="sources/demos/flex.gif" alt="Knee flex" width="384"> |
| [Battery](blender/modules/pack_assembly.blend)<br>[Python](blender/pack_sequence.py) | 348 / 24 | <img src="sources/demos/battery.gif" alt="Battery pack and PCB" width="384"> |
| [Field scenes](blender/modules/capabilities.blend)<br>[Python](blender/build_video2_capabilities.py) | 912 / 24 | <img src="sources/demos/obstacle.gif" alt="Obstacle recovery" width="384"> |

<details>
<summary>Materials and scene files</summary>

| Scene | File and sample material |
| --- | --- |
| 08 | [beni_video1_&#8203;teardown.blend](blender/beni_video1_teardown.blend)<br><code>PC_ABS_WHITE_&#8203;e8e8e7_339_1560</code> |
| 01 | [transmission.blend](blender/modules/transmission.blend)<br>`COPPER_COIL_dd8241` |
| 02 | [knee_section.blend](blender/modules/knee_section.blend)<br>`FPC_POLYIMIDE_693410` |
| 03 | [pack_assembly.blend](blender/modules/pack_assembly.blend)<br>`4S / blue PET sleeve` |
| V2 | [capabilities.blend](blender/modules/capabilities.blend)<br>`Mat_OpenBeni_Official` |

[Full material list](sources/blender-materials.csv) · [Textures](cad/mfg_parts/) · [Shot list](cad/feature_timeline.py) · [Head close-ups](blender/head_studio.py) · [Scene scripts](blender/)

</details>

## Bill of materials

The [preliminary BOM](sources/beni-bom.csv) has 54 lines, including an optional pair of off-road wheels. Counts below cover the standard configuration.

| Group | Part prefix | Qty |
| --- | --- | ---: |
| Shell and frame | BN-SH · BN-FR | 10 |
| Legs and drive | BN-DR | 24 |
| Gimbal, camera and stereo | BN-OP | 8 |
| Compute and power | BN-EL · BN-PW | 18 |
| Radio and controls | BN-RF · BN-IN | 11 |
| Fasteners | BN-HW | 130 |
| **Standard build** | | **201** |

[Source data](reference/beni_bom_ssot.json) · [Materials and fasteners](docs/SPEC-001-beni-4k-product-spec-and-bom.md) · Verify parts and materials against a physical unit before procurement.

## Sources

### Physical teardowns by kpopRC

<table>
<tr>
<td width="50%" valign="top"><a href="https://www.youtube.com/watch?v=Ds3sKpndzTA"><img src="https://i.ytimg.com/vi/Ds3sKpndzTA/maxresdefault.jpg" alt="kpopRC · Inside Beni" width="100%"><br>▶ Inside Beni</a></td>
<td width="50%" valign="top"><a href="https://www.youtube.com/watch?v=p3SAWH4o9yc"><img src="https://i.ytimg.com/vi/p3SAWH4o9yc/maxresdefault.jpg" alt="kpopRC · We Cracked Beni Open!" width="100%"><br>▶ We Cracked Beni Open!</a></td>
</tr>
</table>

### From the workbench

<table>
<tr>
<td width="50%" valign="top"><a href="sources/photos/mount-contacts.jpg"><img src="sources/photos/mount-contacts.jpg" alt="Mounting point and contacts" width="100%"></a><br>Mounting point and contacts</td>
<td width="50%" valign="top"><a href="sources/photos/optical-windows.jpg"><img src="sources/photos/optical-windows.jpg" alt="Main lens and lower optical window" width="100%"></a><br>Main lens and lower optical window</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="sources/photos/side.jpg"><img src="sources/photos/side.jpg" alt="Folded legs and wheels" width="100%"></a><br>Folded legs and wheels</td>
<td width="50%" valign="top"><a href="sources/photos/shield-wiring.jpg"><img src="sources/photos/shield-wiring.jpg" alt="Shielding and cable routing" width="56%"></a><br>Shielding and cable routing</td>
</tr>
</table>

**[Sources by module](sources/README.en.md)** · Manuals, teardown photos, Open-Beni, chip references and FCC records

## Reproducing the work

[Architecture](docs/ARCH-010-beni-engineering-map.html) · [Setup](docs/SOP-010-beni-engineering-replay.html) · [Design and camera work](docs/TASTE-010-beni-design-and-film.html) · [Agent skill](.agents/skills/beni-engineering/SKILL.md) · [Runner](scripts/engineering_loop.py)

<details>
<summary>Setup, verification and replay</summary>

Start with [Windows x64 setup](docs/SOP-010-beni-engineering-replay.html#start). Run these commands from the repository root.

```powershell
git lfs pull
powershell.exe -NoProfile -NonInteractive -File .\scripts\engineering_setup.ps1 -Suite bench
```

| Task | Options |
| --- | --- |
| Geometry, mechanics and power | `-Suite core` |
| Original films and specifications | `-Suite full` |
| [Rebuild the three head boards](docs/SOP-010-beni-engineering-replay.html#buildHead) | `-Mode Build -Suite head` |
| [Review the engineering series](docs/SOP-010-beni-engineering-replay.html#series) | `-Mode Film -Suite full` |

To check the release files separately with Python 3.12, run the following commands.

```powershell
python -m pip install numpy beautifulsoup4 pillow
python scripts/check_beni_release.py --selftest
python scripts/check_beni_spec.py --selftest
```

Set `FREECAD_BIN` to FreeCAD’s `bin` directory. The [exporter](scripts/export_beni_part.py) keeps assembly coordinates and refuses to overwrite files.

```powershell
& "$env:FREECAD_BIN\python.exe" scripts/export_beni_part.py --name Wheel_Standard_Tire_Left --out "$env:TEMP\Beni-parts"
& "$env:FREECAD_BIN\python.exe" scripts/export_beni_part.py --modules --out "$env:TEMP\Beni-modules"
```

[Assembly checks](web/assets/models/checks/installed_fv.json) · [Power](web/assets/models/jump_power.json) · [Film records](web/assets/models/checks/film_program.json) · [Resume](docs/SOP-010-beni-engineering-replay.html#resume) · [Changelog](CHANGELOG.md)

</details>

## Engineering films and design notes

| Film | Design notes | Demo |
| --- | --- | --- |
| [A00 Full film](deliveries/modules/A00-engineering-reconstruction.mp4) | [12 chapters](docs/ARCH-010-beni-engineering-map.html#film)<br>[Review](docs/RESEARCH-010-beni-engineering-loops.md) | <img src="sources/demos/reconstruction.gif" alt="From robot to pulleys" width="384"> |
| [A12 Battery bay and camera](deliveries/modules/A12-inside-the-bay.mp4) | [Photos](docs/RESEARCH-030-beni-evidence.html#reel12)<br>[Drawings](docs/RESEARCH-030-beni-evidence.html#handoff) | <img src="sources/demos/bay.gif" alt="Battery release" width="384"> |
| [A13 Models to circuits](deliveries/modules/A13-from-model-to-circuit.mp4) | [Boards](docs/RESEARCH-020-beni-eda.html#head-boards)<br>[Routing](docs/RESEARCH-020-beni-eda.html#head-signal)<br>[Fit](docs/RESEARCH-020-beni-eda.html#head-fit) | <img src="sources/demos/circuit.gif" alt="Routing and repair" width="384"> |
| [Field scenes](deliveries/beni_video2_capabilities.mp4) | [Blender source](blender/modules/capabilities.blend) | <img src="sources/demos/coast.gif" alt="Mixed terrain" width="384"> |

<details>
<summary>Play A00 · Full reconstruction · 46:36.5</summary>

<details>
<summary>00:00 · Overview and eight modules</summary>

https://github.com/user-attachments/assets/b5c8b310-9df8-43f1-a955-2c005c9bc535

</details>

<details>
<summary>03:48.5 · Leg profile</summary>

https://github.com/user-attachments/assets/6f37d234-c4d5-439b-acec-cb85e5985ad7

</details>

<details>
<summary>06:41.5 · Drive, springs and supports</summary>

https://github.com/user-attachments/assets/26065ed4-8074-45e9-8f40-75da67e84738

</details>

<details>
<summary>10:25.5 · Wheel release and knee flex</summary>

https://github.com/user-attachments/assets/705bf36f-4af6-4a1d-93db-c8eb45ad0f89

</details>

<details>
<summary>13:51.5 · Battery and power distribution</summary>

https://github.com/user-attachments/assets/665e0499-eb18-4d99-a177-01cd5ad06afb

</details>

<details>
<summary>17:55.5 · Chassis and assembly</summary>

https://github.com/user-attachments/assets/18faa4c9-ecd9-447f-9c36-47f65a13c47c

</details>

<details>
<summary>21:36.5 · Board stack and timing</summary>

https://github.com/user-attachments/assets/b367fdef-443a-4f89-ba71-551cae1367fc

https://github.com/user-attachments/assets/b341fd04-8604-4c4d-8faa-3e78e3425c9a

</details>

<details>
<summary>26:16.5 · Gimbal, optics and sound</summary>

https://github.com/user-attachments/assets/64f8cf4a-effd-4ec4-8fde-0551dc1a3226

https://github.com/user-attachments/assets/9654813f-e8f7-46d8-9d9a-f6f31cc6336d

</details>

<details>
<summary>32:37.5 · Jump and power limits</summary>

https://github.com/user-attachments/assets/5662e9de-f5e2-4e50-b781-b77c91037008

https://github.com/user-attachments/assets/caa8ae82-20f7-44f8-8c10-00c8e13ebb49

</details>

<details>
<summary>37:47.5 · Rough terrain and final checks</summary>

https://github.com/user-attachments/assets/d9455118-a496-494c-bc48-e79b15b03b4d

https://github.com/user-attachments/assets/29b054ed-2709-41d9-b652-f3edd78ed284

</details>

<details>
<summary>43:37.5 · Design revisions</summary>

https://github.com/user-attachments/assets/8d502e84-a59b-4510-9929-ffe86fb66239

</details>

</details>

<details>
<summary>Play A12 · Battery bay and camera</summary>

https://github.com/user-attachments/assets/538678d8-cacc-443e-8ed3-30879580816f

</details>

<details>
<summary>Play A13 · Models to circuits</summary>

https://github.com/user-attachments/assets/8cf1d63b-1e40-4351-9bcc-dc8716965f30

</details>

<details>
<summary>Play field scenes</summary>

https://github.com/user-attachments/assets/fc082f17-5990-4767-a6ea-2b81c6f529cd

</details>

[Boards and drawings](docs/RESEARCH-030-beni-evidence.html#boardTransfer) are for design review. Pin assignments, physical fit and power-up conditions still require verification before production.

## Licensing

| Scope | Terms |
| --- | --- |
| Original code and scripts | [MIT](LICENSE) |
| Original mechanical and circuit designs | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| Open-Beni, fonts and third-party components | [Respective licenses](sources/README.en.md#licenses) |
| Films, photos, trademarks and references | Rights remain with their respective owners |

© 2026 zhenzoo. The hardware license covers original contributions in `cad/` and `deliveries/prototype/`, including the two assemblies with FreeCAD’s default “All rights reserved” field. Third-party rights remain unchanged.
