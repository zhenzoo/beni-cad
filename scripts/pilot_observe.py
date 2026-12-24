import argparse
import csv
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import io
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WHERE = ROOT / "deliveries/prototype"
SHEET = WHERE / "first-article.csv"
FIELD = ROOT / "docs/assets/beni-evidence"
DATA = FIELD / "first-article.js"
CASES = (
    ("network", "接入", "无线接入", "附录 C", "使用已授权客户端，记设备和网络连接状态变化", "连接时间和本机网络就绪时间。此处不判断业务是否可用", 0),
    ("session", "接入", "设备会话", "附录 C", "同一设备在官方客户端进入连接状态，观察状态刷新", "设备在线、持续刷新和断开时刻。仅 Wi-Fi 就绪不能确认", 0),
    ("bound", "接入", "绑定与业务", "附录 C", "使用已完成绑定的自有设备，进入实况并核对本机状态", "绑定状态与一次可见业务结果。只记脱敏结果，不记录账号凭据", 14),
    ("record", "接入", "录制与标记", "§5.4", "同一轮录像依次记录开录、Mark、停录与相册条目", "本机文件时间、时长与标记相对位置。屏幕按钮只证明输入", 14),
    ("replay", "接入", "回放与导出", "§5.4、§7", "从相册打开本次原片，核开头、标记附近、末尾和导出文件", "解码时长、画幅、声轨、读回错误和导出实测字节数。另拍一张照片核快门", 0),
    ("response", "运动", "驾驶与制动", "§3.2、§5.1", "同一轮胎和可控低速下比较柔和、标准、灵敏，分别记录正反向的指令和实测速度", "四方向加减速的大小、停车距离、输入至响应时延，标明地面与载荷", 0),
    ("inputs", "运动", "输入与控制权", "§5.1、§5.2、§5.6", "分别核横竖屏、手柄与手持遥控器，记录方向、回中、停止和恢复反馈", "输入源、控制权与实际动作顺序。核对手持换挡与屏幕显示，分开动作准备及冷却", 14),
    ("landing", "运动", "起跳与落地", "§3.3、§3.4", "先复核受控试验记录。同步采集标尺平面、机身姿态和电流，分开标准轮与越野轮", "离地和落地帧、同平面轮底高度、接地峰值、地面、侧倾和外力扶正。禁用慢放倍数估算冲击", 4),
    ("protection", "运动", "外部保持", "§1.1、§3.4", "在定位架里分别核侧护件和顶置物的锁定、位移和取下状态", "位置、质量、紧固方式及松动前后照片。未固持不得开始动态试验", 9),
    ("avoid", "运动", "避障与状态提示", "§3.1、§3.4、§7", "复核受控平地软障碍的已有记录，核对避障开关、光照、速度设置与图像", "首次识别时刻、偏移量、提示、双目观测、制动和控制记录。手册条件低于 5.0 m/s", 8),
    ("tail", "跟拍", "后跟 Tail", "§5.3、§7", "空旷平地直行与转向。记录选中对象、确认状态和进入跟随的时刻", "前后距离、全身入画比例、目标中心偏差及出画时长。手持遥控辅助单列", 13),
    ("side", "跟拍", "侧跟 Side", "§5.3", "同一路段换侧方机位，平行移动后停下", "侧向间距、前后往复偏差、腿部单独入画帧、停稳时间", 15),
    ("spot", "跟拍", "焦点 Spotlight", "§5.3", "换目标方位，独立记录机身朝向与镜头方向", "画面中心误差与云台角度。分清机身移动和镜头跟随", 16),
    ("circle", "跟拍", "环绕 Circle", "§5.3", "固定目标，通过外部参照还原机位轨迹", "半径变化、机位角度、目标出画时间与边缘拉伸", 17),
    ("lost", "跟拍", "失去目标与重捕获", "§5.3、§8", "只在受控平地比较遮挡与取消，楼梯口仅复看资料", "目标状态、最后有效帧、轨迹、停止与重捕获时刻。18 和 19 属于同一事件", 19),
    ("stabilize", "影像", "三档防抖", "§4.2", "固定 204 cm 宽标线，逐档量齐边距离并在同机位复拍", "基础、标准、超级的覆盖宽度与有效水平角。原稿距离依次 90、103、131 cm。基础档仍有防抖", 0),
    ("slow", "影像", "游动与构图", "§4.1、§4.2、§8", "同机位静止、低速直线、转弯，分别拍竖线与全身标靶", "整体漂移、边缘形变、竖线倾角、地面与头顶裁切，分开上身姿态和独立俯仰", 12),
    ("profile", "影像", "录像档与原片", "§4.1、§7", "登记能选的分辨率、帧率与横竖屏，核对原片解码信息和时间戳", "区分 4K30 显示与实际可用、4K60 码率和帧间隔。按版本记录竖屏 3K60 与高帧率", 0),
    ("exposure", "影像", "曝光和白平衡", "§4.3、§4.4", "同位置拍亮暗转场，逐项记录 Pro 面板 EV、快门、ISO、白平衡的实际档位", "对齐时间与相同取景范围，比较中位亮度、过曝比例和回稳时间。静态选项不计可调", 0),
    ("listen", "声音", "声源与转头", "§2.2、§5.5、§8", "按左右已知方位轮流播放相同声源，区分待机和跟拍", "麦克风输入、背景声级、头部转角、误向和响应时延，区分互动状态", 0),
    ("talk", "声音", "通话与录像音轨", "§2.2、§5.5", "分别回放角色音、提示音、对讲和录像音轨，核对静音及输入开关", "收发端是否实际出声、录音位置与声画偏移，蓝牙麦克风型号和版本另列", 0),
    ("interact", "玩法", "互动与互斥", "§5.5、§8", "记录待机和跟拍时相同挥手、触摸、V 手势的界面反馈", "眼睛、头部、声音与短视频逐项分开。跟拍状态下记录互动入口能否使用", 0),
    ("coin", "玩法", "吃金币", "§6.1", "同场地比对方向和距离变化时的提示音与拾取", "响度、节奏、5 枚计数和结算时刻", 0),
    ("tug", "玩法", "双人拔河", "§6.2", "核两位玩家加入、就位、计时、结算和重开", "实际局长、约 15 秒规则、提前结束条件、胜方和最终位置", 0),
    ("sense", "玩法", "体感操控", "§6.3、§6.4", "记录校准、倾斜、回中、退出后的控制状态", "映射方向、停止时延、动作触发反馈及退出后控制权。动作演示不能代替游戏状态", 0)
)
DEPENDENCY = {"session": "network", "bound": "session", "record": "bound", "replay": "record"}
COLUMNS = ["编号", "项目", "出处", "操作", "观察量", "样件编号", "固件版", "客户端版", "批次", "输入和条件",
           "实际现象与单位", "原始记录相对路径", "结论", "差异或中止原因"]


ASSEMBLY = (
    ("isolate", "准备", "隔离与支承", "装配基准", "用未装电芯的等重件和断电板，支住机身，移除顶载，确认工具和防坠托盘", "样件质量 g 和支承照片。接有电源或无托盘就停止", 0),
    ("datum", "准备", "孔槽与立式座", "Service", "核对圆孔、槽向、支撑高度与竖直小板，立式座朝向电池仓", "孔心和偏移 mm。方向相反或干涉就停止", 0),
    ("lead", "机身", "穿排线再落板", "Service", "夹绝缘区送线，靠近配电板前观察弯曲和焊点。确认避让后再落板", "最小净空和弯曲半径 mm。夹线、折白或低于线厂半径就停止", 0),
    ("press", "主摄", "下层排线压接", "Camera", "支撑下层板，对准座子垂直压合再撤压头，确认两端等高后叠上板", "两端高度和板间距 mm。偏斜、翘起或背面无支承就停止", 0),
    ("coupon", "紧固", "同材试片", "TapBlank", "量四处底孔与孔深。在独立同材试片按已核工艺验牙与候选 M2 × 5 mm 沉头，不在整机试扭", "孔径与有效牙深 mm、实测扭矩 mN·m、残余夹力 N。未定工艺、压痕或滑牙就停止", 0),
    ("clamp", "紧固", "复核四处支承", "Service", "比对壳柱、板厚和头下余量，按试片获准范围交叉就位，标记头部和邻面", "逐孔扭矩 mN·m 和间隙 mm。无扭矩依据、触底或板弯就停止", 0),
    ("latch", "拆装", "双侧解锁", "Insertion", "托住等重无电芯件，两侧同时捏合，沿轴退出。模型行程各 1.72 mm，退出 12 mm 后松键", "左右行程和脱钩距离 mm、力 N。单边仍锁住、卡滞或无法回弹就停止", 0),
    ("bezel", "拆装", "更换挡片", "ServiceBezel", "保留下方两颗，退上方两颗。用吸头取出挡片，装开窗压板，恢复四处支承", "杆身、吸头和壳口净空 mm。碰壁、松脱或支承不足就停止", 0),
    ("access", "拆装", "无电插拔", "Insertion", "用匹配座子的绝缘量规。拇指和食指夹窄颈，按轴向进退。核对线径和最小弯曲半径", "最小净空、插入行程和半径 mm。碰壳或挤压舌片就停止，不接线", 0),
    ("reseat", "拆装", "恢复封闭挡片", "Service", "抽出量规，复装封闭挡片，核对四处紧固标记、线束、九位接触区和两侧卡扣", "复装间隙 mm 和双锁回弹照片。少紧固件、夹线或单侧失效就停止", 0),
    ("roof", "顶载", "双侧定位", "RoofFit", "卸下两侧耳件，自上落座。核两侧孔、顶部触点、三处声孔和六处出风口，卸件时先退两侧紧固", "左右间隙 mm、支架与假件各自质量 g。偏心、遮挡或紧固依据不明就停止", 0),
    ("guard", "外壳", "护件保持", "视频 08、09", "对照安装前后两侧护件接缝与紧固标记，给各外件编号和近照", "接缝变化 mm 和标记转角 °。松动即停止，不预设飞离物所属零件", 0),
    ("invert", "保持", "空载缓慢倒置", "保持筛查", "限位托架内用无电芯件，先确认防坠保护和双锁，缓慢翻面再复位", "角度 °、位移 mm 与标记照片。松动、脱钩或防坠件受力就停止", 0),
    ("motion", "保持", "空载受控往复", "保持筛查", "在有防护的夹具上按已批准试验谱低速起步，核紧固和双锁，不照搬模拟冲击值", "峰值加速度 g、频率 Hz、循环次数和位移 mm。无试验谱或有异常即停止", 0),
    ("mass", "保持", "假载复核", "RoofFit", "装回可追溯支架和等效假载，复核双侧和防坠保护。按空载同条件复核保持", "总附加质量 g、力臂 mm、位移 mm 和转角 °。达到 200 g 或发生滑移即停止", 0),
)
BOARD = (
    ("map-stock", "Map18", "排线和锁扣", "Map18 · J1", "单独核对样线的首尾、露铜面与锁扣方向。原机隐蔽排线保持拆离", "记录样线芯数、跨距、厚度、座子料号与同面标尺照片。不能由芯数推断间距", 0),
    ("map-path", "Map18", "断电通断", "Map18 · M01 至 M18", "只用已知样线，按同一面逐路对照插座和测试孔，标出首尾翻转", "保留完整 18 × 18 通断矩阵和表笔底阻。缺路、并路、反序或方向不明即停", 0),
    ("map-frame", "Map18", "夹具和插拔", "Map18 · 板框与安装孔", "对照板形及安装孔，断电试合夹具，观察锁扣开启和出线", "拍下插接方向、孔距和线缆避让位置。不得施力强插。该板没有通电步骤", 0),
    ("sense-seat", "SenseC", "金属脚与长槽", "SenseC · J1", "核对插座版本、四个固定脚的圆角、孔槽位置及露铜边界", "记录同面坐标、实际槽宽、孔边留铜与插合阻力。任何一脚顶住即停", 0),
    ("sense-cc", "SenseC", "两路方向识别", "SenseC · CC1 与 CC2", "保持断电，核对两方向识别电阻、保护器件极性和地线，确认无误接", "分别记录 CC1 和 CC2 对地读数与仪表量程。两路不可短接，值与器件规格不符即停", 0),
    ("sense-input", "SenseC", "独立负载与限值", "SenseC · 电路仿真", "核对负载、电容型号和接线图。另行审查隔离电源、保护与测量条件", "记录限值依据、探头和隔离边界。未核准前保持断电，不接原机或电池", 0),
    ("cpu-fit", "X5Bench", "核心板配座", "X5Bench · 连接器", "按核心板版本核定位缺口、第一脚、扣件、净高和配对件。核对存储配置和启动介质", "记录料号、硬件版、关键器件高度、定位及针位实拍。未确认兼容性即停", 0),
    ("cpu-gnd", "X5Bench", "电源与回流", "X5Bench · 电流分配", "保持断电，先审查接触电阻的逐脚测量条件，分开连接器与铜面回流。无法分辨单脚时保留未测", "记录各供电与地脚电阻、仪表分辨率、温度及夹具补偿。任一脚模型超限必须重评", 0),
    ("cpu-start", "X5Bench", "复位与调试", "X5Bench · 启动与串口", "核对串口电平、收发方向、启动脚、复位时序和 USB 对线。单独审查电源方案", "记录原理图版次、信号方向、上拉、串口参考地及限值依据。未核准前不得接主机或供电", 0),
)
BOARD_COLUMNS = [*COLUMNS[:6], "电路版", "加工版", *COLUMNS[8:]]
BOARD_SHEET = WHERE / "board-record.csv"
MAP_SHEET = WHERE / "map18-record.csv"
MAP_HEADER = ["样件编号", "电路版", "加工版", "批次", "仪表及判据来源", "首脚核对", "表笔底阻 Ω",
              "扣底阻后通路上限 Ω", "扣底阻后隔离下限 Ω", "量程上限 Ω"]
MAP_FACE = "J1 同面首脚对 M01"
MAP_LANES = [f"M{n:02d}" for n in range(1, 19)]


HEAD_SHEET = WHERE / "compute/head-fit/fixture-record.csv"
FLEX_SHEET = WHERE / "compute/head-fit/bridge28-record.csv"
HEAD_COLUMNS = [*COLUMNS[:6], "板图版", "装配版", *COLUMNS[8:]]
FLEX_HEADER = [*HEAD_COLUMNS[5:9], *MAP_HEADER[4:]]
FLEX_FACE = "离板 JI.1 对 JX.28"
FLEX_LANES = [f"JX.{n}" for n in range(1, 29)]
HEAD = (
    ("head-parts", "头部", "连接器与排线", "CPU.JI / ISP.JX", "拍下两端首脚、触面、锁扣开向、标尺和料号，单独核对主摄原件", "两端针数、间距、插入深度、补强长度和厚度 mm，标明依据。针数或触面冲突时记偏差", 0),
    ("head-map", "头部", "离板线序", "bridge28-record.csv", "全断电。排线两端取下后按首脚填满矩阵，把记录文件相对路径填入证据列", "同一片 28 芯排线的 784 个读数，仪表、量程、判据来源和底阻。单独测排线，避免板内共地", 0),
    ("head-seat", "头部", "固定与定位", "H1 至 H4", "核主控和影像板孔径孔距、板厚、隔套、铜柱及实际螺纹，用同一基准记录定位", "孔径和中心距 mm、最小侧隙 mm、有效啮合、材料与紧固件规格。主摄座与四孔旧板分开", 0),
    ("head-feed", "头部", "插入与解锁", "JI / JX 与卡槽", "按连接器图纸记录防呆方向、先装哪块板、如何捏持和解锁。遇硬阻即停", "补强和导向工具包络、最小内半径与卡槽净空 mm，插拔力 N，手指或治具接触点", 0),
    ("head-grip", "头部", "保持与复测", "锁扣与固定柱", "基于已核实的供应商紧固和保持要求记录工装固定、位移及复测。无试验依据时中止", "规格和扭矩依据、保持力 N、位移 mm、插前插后通断和接触电阻变化。异常退回结构与接线", 0),
)


def map_blank(head=False):
    header, lanes = (FLEX_HEADER, FLEX_LANES) if head else (MAP_HEADER, MAP_LANES)
    stream = io.StringIO(newline="")
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(header)
    w.writerow([""] * len(header))
    w.writerow(["JI 引脚 / JX 引脚 Ω" if head else "J1 引脚 / 测试孔 Ω", *lanes])
    contact = "JI" if head else "J1"
    w.writerows([[f"{contact}.{j}", *([""] * len(lanes))] for j in range(1, len(lanes)+1)])
    return stream.getvalue().encode("utf-8-sig")


def read_map(data, identity, head=False):
    with localcontext() as ctx:
        ctx.prec = 96
        return measure_map(data, identity, head)


def measure_map(data, identity, head=False):
    header, lanes, face = (FLEX_HEADER, FLEX_LANES, FLEX_FACE) if head else (MAP_HEADER, MAP_LANES, MAP_FACE)

    def number(x, code):
        try:
            value = Decimal(x)
        except InvalidOperation as exc:
            raise ValueError(code) from exc
        if not value.is_finite() or value < 0 or abs(value.adjusted()) > 30 or len(value.as_tuple().digits) > 24:
            raise ValueError(code)
        return value

    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    layout = list(csv.reader(io.StringIO(map_blank(head).decode("utf-8-sig"), newline="")))
    if len(rows) != len(layout) or rows[0] != header or rows[2] != layout[2] or len(rows[1]) != len(header):
        raise ValueError("map layout")
    meta = [k.strip() for k in rows[1]]
    if tuple(meta[:4]) != identity or meta[4] in ("", "未知", "待测", "-") or meta[5] != face:
        raise ValueError("map sample or direction")
    lead, maximum, minimum, full = [number(k, "map limits") for k in meta[6:]]
    if not 0 < maximum < minimum <= full - lead:
        raise ValueError("map thresholds or range")
    faults = []
    diagonal, isolation = [], []
    for i, row in enumerate(rows[3:]):
        target = len(lanes) - i - 1 if head else i
        if len(row) != len(lanes) + 1 or row[0] != layout[i + 3][0]:
            raise ValueError("map row order")
        for j, cell in enumerate(row[1:]):
            where = f"{row[0]}/{lanes[j]}"
            if cell.strip() == "OL":
                if target == j:
                    faults.append(where + " open")
                continue
            raw = number(cell.strip(), "map reading " + where)
            if raw < lead or raw > full:
                raise ValueError("map reading outside range " + where)
            ohms = raw - lead
            if target == j:
                diagonal.append(ohms)
                if ohms > maximum:
                    faults.append(where + " high")
            else:
                isolation.append(ohms)
                if ohms < minimum:
                    faults.append(where + " isolation")
    if faults:
        raise ValueError("map continuity " + ", ".join(faults))
    return dict(pairs=len(lanes)**2, max_path_ohm=str(max(diagonal)),
                min_numeric_isolation_ohm=str(min(isolation)) if isolation else None,
                over_range=len(lanes)**2-len(diagonal)-len(isolation), over_range_above_ohm=str(full-lead),
                evidence_sha256=hashlib.sha256(data).hexdigest())


PRIOR = {
    "head-map": ("head-parts",), "head-seat": ("head-parts",),
    "head-feed": ("head-map", "head-seat"), "head-grip": ("head-feed",),
    "map-path": ("map-stock",), "map-frame": ("map-path",),
    "sense-cc": ("sense-seat",), "sense-input": ("sense-cc",),
    "cpu-gnd": ("cpu-fit",), "cpu-start": ("cpu-gnd",),
    "datum": ("isolate",), "lead": ("datum",), "press": ("isolate",), "clamp": ("lead", "coupon"),
    "latch": ("clamp",), "bezel": ("latch",), "access": ("bezel",), "reseat": ("access",),
    "roof": ("isolate",), "guard": ("reseat",), "invert": ("guard", "press"),
    "motion": ("invert",), "mass": ("motion", "roof"),
}
FIT_COLUMNS = [*COLUMNS[:6], "结构版", "图纸版", *COLUMNS[8:]]
FIT_SHEET = WHERE / "mechanics/assembly/fit-record.csv"


def template(cases=CASES):
    return [[key, title, source, action, units, *[""] * 7, "待测", ""] for key, _, title, source, action, units, _ in cases]


def encode(cases=CASES, columns=COLUMNS):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerows([columns, *template(cases)])
    return stream.getvalue().encode("utf-8-sig")


def review(table, directory, cases=CASES):
    expected = template(cases)
    if len(table) != len(expected):
        raise ValueError("missing checks")
    status = {}
    evidence = {}
    matrix = None
    distribution = None
    for row, source in zip(table, expected, strict=True):
        if len(row) != len(COLUMNS) or row[:5] != source[:5]:
            raise ValueError("sheet layout")
        key = row[0]
        identity = tuple(x.strip() for x in row[5:9])
        inputs, measured, record, result, why = [x.strip() for x in row[9:]]
        if result not in ("待测", "符合记录", "偏差", "中止"):
            raise ValueError("unrecognized result")
        if result == "待测":
            status[key] = "待测"
            continue
        if result in ("中止", "偏差") and not why:
            raise ValueError("failure without reason")
        if result == "中止":
            status[key] = result
            continue
        if any(x in ("", "-", "待测", "未知") for x in [*identity, inputs, measured, record]):
            raise ValueError("missing evidence")
        if Path(record).is_absolute():
            raise ValueError("relative records required")
        file = (directory / record).resolve()
        if not file.is_relative_to(directory.resolve()) or not file.is_file() or not file.stat().st_size:
            raise ValueError("record unavailable")
        with file.open("rb") as fh:
            digest = hashlib.file_digest(fh, "sha256").hexdigest()
        prior = [DEPENDENCY[key]] if key in DEPENDENCY else PRIOR.get(key, ())
        if result == "符合记录" and any(status[k] != "待复核" or evidence[k]["identity"] != identity for k in prior):
            raise ValueError("missing same-run prerequisite")
        if key in ("map-path", "head-map") and result == "符合记录":
            matrix = read_map(file.read_bytes(), identity, key == "head-map")
            if matrix["evidence_sha256"] != digest:
                raise ValueError("map evidence changed")
        if key == "cpu-gnd" and result == "符合记录":
            from pilot_current import contact_report
            distribution = contact_report(file.read_bytes(), identity)
            if distribution["evidence_sha256"] != digest:
                raise ValueError("X5 evidence changed")
            if distribution["blocked"]:
                raise ValueError("X5 current screen " + ", ".join(map(str, distribution["blocked"])))
        status[key] = "待复核" if result == "符合记录" else result
        evidence[key] = dict(identity=identity, evidence_sha256=digest)
    result = dict(states=status, pending_review=len(evidence), release=False)
    if matrix is not None:
        result["bridge28" if cases == HEAD else "map18"] = matrix
    if distribution is not None:
        result["x5_contacts"] = distribution
    return result


def audit():
    fields = json.loads((FIELD / "research.js").read_text("utf8").split("=", 1)[1])
    if fields["revision"] != 815 or any(fields["videos"][i - 1]["id"] != i for *_, i in CASES if i):
        raise ValueError("media identity")
    if len({row[0] for row in CASES + ASSEMBLY + BOARD + HEAD}) != len(CASES + ASSEMBLY + BOARD + HEAD):
        raise ValueError("duplicate item")
    with tempfile.TemporaryDirectory(prefix="beni-article-") as tmp:
        path = Path(tmp)
        t = template()
        if set(review(t, path)["states"].values()) != {"待测"}:
            raise ValueError("initial state")
        with (path / "record.csv").open("w", encoding="utf8") as sample:
            sample.write("synthetic,case\nnegative,test\n")
        def entry(k):
            return next(x for x in t if x[0] == k)

        def expect(key, cases=CASES):
            try:
                review(t, path, cases)
            except ValueError as exc:
                if str(exc) != key:
                    raise
            else:
                raise ValueError("unrejected " + key)

        def fill(k):
            entry(k)[5:13] = ["synthetic", "A", "B", "01", "input", "edge 1 s", "record.csv", "符合记录"]

        fill("network")
        if review(t, path)["states"]["bound"] != "待测":
            raise ValueError("implicit business")
        fill("bound")
        expect("missing same-run prerequisite")
        fill("session")
        entry("session")[6] = "old"
        expect("missing same-run prerequisite")
        fill("session")
        fill("record")
        fill("replay")
        status = review(t, path)
        if status["states"]["replay"] != "待复核" or status["release"]:
            raise ValueError("implied release")
        entry("replay")[11] = "missing.mp4"
        expect("record unavailable")
        entry("replay")[11] = ""
        expect("missing evidence")
        fill("replay")
        entry("record")[12:] = ["偏差", "lost segment"]
        expect("missing same-run prerequisite")
        entry("replay")[12] = "通过"
        expect("unrecognized result")
        t = template()
        entry("landing")[12] = "中止"
        expect("failure without reason")
        t.pop(2)
        expect("missing checks")
        t = template(ASSEMBLY)
        fill("mass")
        expect("missing same-run prerequisite", ASSEMBLY)
        for key, *_ in ASSEMBLY:
            fill(key)
        check = review(t, path, ASSEMBLY)
        if set(check["states"].values()) != {"待复核"} or check["release"]:
            raise ValueError("fit release")
        entry("roof")[7] = "new"
        expect("missing same-run prerequisite", ASSEMBLY)
        fill("roof")
        entry("press")[11] = "not-there.jpg"
        expect("record unavailable", ASSEMBLY)
        fill("press")
        entry("clamp")[12:] = ["偏差", "missing screw"]
        expect("missing same-run prerequisite", ASSEMBLY)
        fill("clamp")
        entry("access")[12:] = ["中止", "blocked"]
        expect("missing same-run prerequisite", ASSEMBLY)
        t = template(BOARD)
        for key in ("map-stock", "map-path", "map-frame"):
            fill(key)
        raw = list(csv.reader(io.StringIO(map_blank().decode("utf-8-sig"), newline="")))
        raw[1] = ["synthetic", "A", "B", "01", "synthetic limits", MAP_FACE, "0.1", "1", "10000", "100000"]
        for ix, row in enumerate(raw[3:]):
            row[1:] = ["1.1" if ix == j else "OL" for j in range(18)]
        raw[4][1] = "10000.1"

        def save():
            with (path / "matrix.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                csv.writer(stream).writerows(raw)

        def faulty(i, j, bad, reason):
            normal = raw[i][j]
            if bad == normal:
                raise ValueError("unchanged matrix")
            raw[i][j] = bad
            save()
            expect(reason, BOARD)
            raw[i][j] = normal

        expect("map layout", BOARD)
        entry("map-path")[11] = "matrix.csv"
        faulty(1, 2, "other", "map sample or direction")
        faulty(1, 5, "", "map sample or direction")
        faulty(1, 9, "10000", "map thresholds or range")
        faulty(1, 7, "NaN", "map limits")
        faulty(19, 17, "", "map reading J1.17/M17")
        faulty(20, 18, "OL", "map continuity J1.18/M18 open")
        faulty(10, 8, "1.101", "map continuity J1.8/M08 high")
        faulty(4, 1, "10000.099", "map continuity J1.2/M01 isolation")
        faulty(10, 11, "0.2", "map continuity J1.8/M11 isolation")
        faulty(6, 4, "0.09", "map reading outside range J1.4/M04")
        faulty(3, 0, "J1.18", "map row order")
        raw[3][1], raw[3][18] = raw[3][18], raw[3][1]
        save()
        expect("map continuity J1.1/M01 open, J1.1/M18 isolation", BOARD)
        raw[3][1], raw[3][18] = raw[3][18], raw[3][1]
        save()
        probe = review(t, path, BOARD)["map18"]
        if (probe["pairs"], probe["max_path_ohm"], probe["min_numeric_isolation_ohm"], probe["over_range"]) != (324, "1.0", "10000.0", 305):
            raise ValueError("matrix readback")
        status = review(t, path, BOARD)
        if status["states"]["map-frame"] != "待复核" or status["states"]["cpu-fit"] != "待测" or status["release"]:
            raise ValueError("board substitution")
        fill("cpu-start")
        expect("missing same-run prerequisite", BOARD)
        fill("cpu-fit")
        fill("cpu-gnd")
        entry("cpu-fit")[6] = "other"
        expect("missing same-run prerequisite", BOARD)
        fill("cpu-fit")
        from pilot_current import fixture, encode as write_contacts
        example = fixture()
        example[1] = [*entry("cpu-gnd")[5:9], "simulation", "synthetic", "20"]
        for row in example[3:]:
            row[3:] = ["45" if row[2] != "GND" else "89", "1"]
        example[-1][3:] = ["11", "1"]
        entry("cpu-gnd")[11] = "pins.csv"
        def save_contacts():
            (path / "pins.csv").write_bytes(write_contacts(example))
        save_contacts()
        expect("X5 current screen 260", BOARD)
        example[-1][4] = "0.1"
        example[1][3] = "archive"
        save_contacts()
        expect("X5 sample identity", BOARD)
        example[1][3] = "01"
        save_contacts()
        if review(t, path, BOARD)["x5_contacts"]["entries"] != 82:
            raise ValueError("X5 missing input")
        fill("sense-cc")
        expect("missing same-run prerequisite", BOARD)
        fill("sense-seat")
        fill("sense-input")
        status = review(t, path, BOARD)
        if set(status["states"].values()) != {"待复核"} or status["release"]:
            raise ValueError("unreviewed electrical evidence")
        entry("sense-cc")[12:] = ["偏差", "invalid orientation"]
        expect("missing same-run prerequisite", BOARD)
        t = template(HEAD)
        fill("head-map")
        expect("missing same-run prerequisite", HEAD)
        fill("head-parts")
        table = list(csv.reader(io.StringIO(map_blank(True).decode("utf-8-sig"), newline="")))
        table[1] = [*entry("head-parts")[5:9], "synthetic", FLEX_FACE, "0.1", "1", "1000", "2000"]
        for j, row in enumerate(table[3:]):
            row[1:] = ["OL"] * len(FLEX_LANES)
            row[-j-1] = "0.5"
        entry("head-map")[11] = "bridge.csv"
        def save_bridge():
            with (path / "bridge.csv").open("w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows(table)
        save_bridge()
        sample = review(t, path, HEAD)
        if sample["bridge28"]["pairs"] != 784 or sample["release"]:
            raise ValueError("invalid bridge record")
        table[3][-1] = "OL"
        save_bridge()
        expect("map continuity JI.1/JX.28 open", HEAD)
        table[3][-1] = "0.5"
        table[3][1] = "0.5"
        save_bridge()
        expect("map continuity JI.1/JX.1 isolation", HEAD)
        table[3][1] = ""
        save_bridge()
        expect("map reading JI.1/JX.1", HEAD)
        table[3][1] = "OL"
        table[1][3] = "other"
        save_bridge()
        expect("map sample or direction", HEAD)
    return "window.BeniObservation=" + json.dumps(CASES, ensure_ascii=False, separators=(",", ":")) + ";\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--review", type=Path)
    args = p.parse_args()
    content = audit()
    import pilot_current as current
    sheets = {SHEET: encode(), FIT_SHEET: encode(ASSEMBLY, FIT_COLUMNS), BOARD_SHEET: encode(BOARD, BOARD_COLUMNS),
              HEAD_SHEET: encode(HEAD, HEAD_COLUMNS), FLEX_SHEET: map_blank(True),
              MAP_SHEET: map_blank(), current.SHEET: current.encode(current.fixture())}
    if args.write:
        if any(path.exists() and path.read_bytes() != want for path, want in sheets.items()):
            raise ValueError("preserve existing sheet")
        for path, want in sheets.items():
            if not path.exists():
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(want)
        DATA.write_text(content, encoding="utf8", newline="\n")
    if any(path.read_bytes() != want for path, want in sheets.items()) or DATA.read_text("utf8") != content:
        raise ValueError("stale deliverable")
    source = args.review or SHEET
    with source.open("r", encoding="utf-8-sig", newline="") as f:
        header, *rows = list(csv.reader(f))
    choices = {tuple(COLUMNS): CASES, tuple(FIT_COLUMNS): ASSEMBLY, tuple(BOARD_COLUMNS): BOARD, tuple(HEAD_COLUMNS): HEAD}
    if tuple(header) not in choices:
        raise ValueError("column order")
    cases = choices[tuple(header)]
    print(json.dumps(review(rows, source.parent, cases), ensure_ascii=False))


if __name__ == "__main__":
    main()
