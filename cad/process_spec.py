from pathlib import Path
from dataclasses import asdict
import re,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"blender"))
from surface_finishes import Finish,finish_for,CMF

PROCESS_REFERENCES={
    "texture":"https://www.protolabs.com/resources/design-tips/mold-texture-standards-and-finishes/",
    "draft":"https://www.protolabs.com/resources/design-tips/improving-part-moldability-with-draft/",
    "bearing":"https://www.ntnglobal.com/en/products/catalog/pdf/2203E_a13.pdf",
    "flex":"https://www.dupont.com/content/dam/dupont/amer/us/en/ei-transformation/public/documents/en/EI-10117-Pyralux-LF-CCL-Data-Sheet.pdf",
    "wafer":"https://www.analog.com/en/resources/analog-dialogue/articles/mems-microphones-future-for-hearing-aids.html",
    "protection":"https://www.littelfuse.com/assetdocs/littelfuse_itv4030_12a_15a_datasheet.pdf?assetguid=395a7ef1-7753-4b9f-ab36-cd3d0ea00512",
    "contact":"https://connectorsupplier.com/100212-cs-dr-bob-nickel-underplates-part-2/",
    "mems":"https://community.infineon.com/t5/Knowledge-Base-Articles/XENSIV-MEMS-microphones-package-FAQs/ta-p/852515"
}

PROCESSES="""SAFETY_FUSE|ITV4030L1415|三端电池保护器|表面贴装、回流焊|低光泽封装|按型号核焊盘与安装方向，脉冲寿命待测
ACOUSTIC_MESH|Acoustex 260|阻尼织网|精密编织、定形、模切|炭黑疏织面|声孔周缘复合，自由面积不涂胶
VENT_MESH|PET mesh|防尘网|聚酯编织、热定形、模切|黑色网面|透气区与胶框分离
SHIELD_CAN|Sn plated steel|屏蔽罩|冲切折弯、电镀|细哑银色|接地周边连续
RF_ANTENNA|PI · Cu|柔性天线|铜图蚀刻、绝缘覆膜|黑色覆盖膜|天线净空与馈点分离
COAX|Micro-coax|射频微同轴线|同轴成缆、外被挤出、压接|黑色缎面|接头减载，转角保留弯曲余量
INSULATION_CLOTH|Insulating cloth|绝缘布|交斜编织、模切|深灰纤维|避开电源座与焊脚
LCP_BLACK|LCP|消光隔环与衬套|薄壁精密注塑|黑色消光细纹|孔轴面免纹，保留净口径
PA6_GF30|PA6-GF30|增强尼龙骨架|干燥注塑、修浇口、孔系复检|细纹本色|嵌件周边留实壁，受压面免纹
PC_ABS_WHITE|PC+ABS|珍珠白外壳|模内着色、注塑、脱模|粗蚀纹模面，缎光珠白|压合口与导轨免纹，外表拔模及缩痕待试模
PC_ABS_ORANGE|PC+ABS|橙色饰件|注塑、模内着色|暖橙细砂面|外缘圆角，安装根部免纹
PC_ABS_CHARCOAL|PC+ABS|炭黑内饰|注塑、修边|黑色消光纹|接口面不得积漆
PA6_NATURAL|PA6-GF30|本色尼龙|注塑、定型、修毛刺|本色细纹|配合面免纹，装配前检查翘曲
ALU_6061|6061-T6|本色铝合金|数控铣削、倒锐边、清洗|微喷砂，本色阳极氧化封孔|精配孔、螺纹与接地位按需遮蔽
BLACK_ALU|6061-T6|黑色铝合金|数控加工、倒棱、清洗|喷砂，黑色阳极氧化封孔|精配孔与贴合面隔离喷砂
AL_DOME|Al|扬声器球顶|薄箔模压成形|黑色消光表面|保留音圈运动间隙
STEEL_BEARING|GCr15|轴承钢|热处理、研磨、分选|亮面精磨滚道|防尘、润滑，压装时力不经钢球传递
BALL_STEEL|GCr15|滚珠|成球、淬回火、精研|镜面|分组选配，保持润滑
STAMP_CAGE|SPCC|保持架与防尘盖|冷冲压、整形去毛刺|压延钢原色|兜孔边缘不得刮球
GEAR_STEEL|20CrMnTi|齿轮钢|制齿、表面硬化、齿面精整|深银磨齿面|齿侧隙、润滑与热变形待样件验证
GROUND_SHAFT|40Cr|轴与销|车削、调质、精磨|轴颈细磨|装配肩、挡圈槽与滑动带去锐边
STEEL_SPACER|SUS304|钢垫圈与隔环|切断、双面研磨|银灰钝化表面|研合面检查平行度
STAINLESS|SUS304|不锈钢紧固件|冷成形、制螺纹、钝化|不锈钢缎面|螺纹防咬合，锁固扭矩待实测
STEEL_PRESS|SUS304|连接器屏蔽件|冲压、折弯|冷轧银灰面|接地弹片与屏蔽壳连续
POLISHED_RING|SUS304|主摄亮边|车削、抛光、钝化|窄边镜面|内缘消光
BLACK_OXIDE|Steel · Fe₃O₄|黑化紧固件|冷镦、滚丝、发黑|发黑后防锈封闭|光学、胶接及电触点区域禁油
OPTIC_STOP|Steel · matte|光阑与遮光环|薄片蚀刻、去毛刺|黑色低反射|通光口避开溢胶与反光切边
SPRING_WIRE|SWP|弹簧钢丝|绕簧、去应力、端面修整|深灰弹簧丝|预压与压并余量分开核查
SPRING_CLIP|Spring steel|弹性挡圈|冲压、热处理、去毛刺|深色防锈膜|装入沟槽后复核贴合
SILICON_STEEL|Fe-Si|电工钢叠片|冲片、绝缘叠压|暗银叠片断面|槽口去锐边，层间绝缘
FLUX_RETURN|Low carbon steel|导磁轭|冲压、整形|深灰防护层|贴磁面清洁，隔离金属屑
WINDING|Cu · enamel|定子绕组|成形绕制、浸漆、端部去漆焊接|红铜绝缘漆|槽口隔离，出线端固定
COPPER_COIL|Cu · enamel|细漆包线|绕制、点胶、引线焊接|琥珀漆膜|运动段预留自由长度
MAGNET_N52|NdFeB · N52SH|永磁体|烧结、磨弧、镀层、充磁|镍铜镍防护层|极性分选，粘接面除油
TIMING_BELT|CR · glass cord|同步带|玻纤绳芯铺设、齿形模压硫化|石墨黑齿面|对中与预张紧，隔离油污
GROMMET|VMQ|橡胶护圈|模压、硫化、修边|炭黑哑光|孔口防磨，唇边避免翻卷
SILICONE_SEAL|VMQ|硅橡胶密封件|成形、硫化、修边|柔黑消光|检查压缩量与连续接触
BEARING_LIP|NBR|轴承密封唇|骨架包胶、硫化|半哑黑|唇边避让保持架
INNER_TUBE|IIR|内胎|模压硫化|暗黑弹性体|与胎腔贴合
RUBBER_TIRE|NR/SBR · carbon black|硫化橡胶轮胎|胎体、胎面与侧壁合模硫化|深炭黑硫化面|胎圈落槽，花纹排气与飞边检查
INDEX_INK|Pad ink|换轮对位标|表面处理、移印固化|橘红移印|与机械对位面同向
BRASS|H59|黄铜螺套|切削、滚花、攻丝|本色防变色|隔离异种金属，检查抗拔
BUSH_BRONZE|Cu-Sn|滑动轴套|粉末成形、烧结、整径|暖灰铜面|滑动面润滑，止推面去毛刺
RF_BRASS|Cu-Zn|射频柱|车削、清洗、选择电镀|黄铜本色与镀层|接地与馈电端分离
CONTACT_AU|Cu alloy · Ni/Au|弹性接触件|精密冲压、折弯、局部电镀|镍底金面|接触区禁胶，擦拭行程待实测
BOND_FILM|Epoxy|结构胶层|定量点胶、定位、固化|琥珀半光|避开配合面与通孔
PSA|Acrylic PSA|压敏背胶|模切、去离型层、定位压合|半透胶膜|压实边缘，开孔区无胶
ACF|ACF|各向异性导电膜|对位、热压、固化|淡琥珀色|端子对位，绝缘间距待实测
POTTING_GEL|Silicone gel|局部硅胶包封|点胶、排气、固化|灰黑半光|护套根部减载，避开活动段与通气孔
TIM_PAD|Filled silicone|绝缘导热垫|定厚成形、模切|灰蓝哑面|双面贴紧，绝缘与压缩率待核
MICRO_PU|PU foam|闭孔缓冲垫|模切、定位贴合|深灰微孔|吸收冲击，避开光路及声孔
MICA_PAPER|Mica laminate|云母隔热屏|冲裁、边缘检查|灰白片层|隔热绝缘，阻燃等级待测
EPTFE|ePTFE|微孔透气膜|开孔冲切、环胶贴合|微孔白膜|周缘压实，中心留空
CELL_PP|Polyolefin|电芯绝缘隔离件|成形与裁切|米白绝缘层|与壳底、封口、极耳隔离
NICKEL_STRIP|Ni 200|镍连接片|冲裁成形|冷轧镍面|焊接区域绝缘遮蔽
LIION_CELL|18650|卷芯与吸附电解液|成品电芯整体装配|卷芯等效材质|密封电芯内部等效体，未建自由液面
PET_SKIN|PET|电芯热缩套|套覆热缩|蓝色半光膜|边缘覆盖壳肩，破损检查
INSULATOR_GREEN|Vulcanized fibre|青稞纸绝缘垫|模切贴合|绿色纤维|隔离正极与卷边
NI_STEEL|Nickel plated steel|镀镍钢壳|冲压成形、镀镍|镍面细拉丝|镀层连续，封口防腐
NI_HARDWARE|Nickel plated steel|镀镍连接件|切削成形、镀镍|细亮镍面|安装面去毛刺
NI_SCREW|Nickel plated steel|镀镍螺钉|冷镦、滚丝、镀镍|亮镍面|按螺纹深度控制旋入
AL_CURRENT|Al|正极引出片|冲切成形|轧制亮面|接触区与外壳绝缘
AL_CAN|Al|电容铝壳|深拉成形|银色拉伸面|底座绝缘，顶面留空
CAP_FILM|Polymer sleeve|电容绝缘套|热缩套覆|半光黑膜|套管覆盖金属侧壁
LABEL|Printed polyester|电池铭牌|印刷、模切贴合|浅灰耐磨字面|防擦，原厂认证标识不补造
CU_ED|Cu · ED|电解铜箔|覆铜、图形转移、蚀刻|红铜蚀刻面|间距及回流按板图复核
CU_RA|Cu · RA|压延退火铜|压延铜贴合、显影蚀刻|压延铜亮面|长向排铜，动态弯曲段无孔无焊点
CU_VIA|Cu · plating|孔壁铜|钻孔、沉铜、孔铜电镀|孔壁红铜面|孔环连续，按钻孔图复核
CU_WIRE|Cu · conductor|线束导体|绞合、裁线、剥端|裸铜端头|跨活动段留弯曲余量，根部减载
CU_THERMAL|Cu|均热铜片|压延、冲切、整平|拉丝铜面|贴合导热垫，避开邻侧焊点
CU_TAB|Cu|铜带与引脚|裁切折弯、去毛刺|轧制铜面|边缘留绝缘间距
PCB_GLASS|FR-4 · Tg170|环氧玻纤层压板|叠层压合、钻铣|玻纤断面|孔边与裸铜保持绝缘
PREPREG|Epoxy|声孔填充树脂|压合填充、固化钻孔|固化树脂|孔壁连续，膜口无树脂残留
CHIP_CARRIER|Laminate|芯片封装基板|布线层压、成形|半哑封装基板|与焊球层对位
SOLDER_GREEN|LPI green|绿色阻焊|涂覆、曝光、显影、固化|深绿半光|焊盘开窗，铜线区覆盖
SOLDER_BLACK|LPI black|黑色阻焊|涂覆、曝光、显影、固化|炭黑半光|焊盘开窗，铜线区覆盖
SAC305|Sn96.5Ag3Cu0.5|无铅焊料|锡膏印刷与回流焊|银灰凝固面|润湿边界按焊盘，桥连与空洞待检
ENIG|Cu · Ni/Au|沉金焊盘|化学镀镍、浸金|薄层金面|开窗与焊盘对准
TIN_PLATE|Cu · Ni/Sn|镀锡端头|端头成形、阻挡层镀锡|哑银锡面|金属化层连续
IC_PACKAGE|Epoxy molding compound|芯片塑封体|模塑封装、表面标识|黑色细粒环氧|核对一脚与安装方向
MIC_CAN|Plated metal|麦克风罩壳|冲压屏蔽盖、封合|金属缎面|基板周围密封，声孔畅通
MEMS_FRAME|Si · MEMS|微机电振膜座|晶圆微加工、芯片贴装|硅片冷灰面|与声孔对位，避免胶液入腔
MEMS_FILM|MEMS film|麦克风薄膜|微加工成膜、释放|极薄膜层|背腔与自由行程保留
SILICON_DIE|Si|裸晶粒|晶圆切割、固晶|深灰镜面|隔离污染与静电
CFA|CFA · microlenses|像元有效区|微透镜阵列与滤色层|紫绿色干涉光|保留通光区
FLASH_CARD|microSD|可换存储卡|树脂封装、端子露金|深色防滑面|防呆缺口，金指朝下
FERRITE_MN|Ferrite|铁氧体与电感|压制烧结、绕制或叠层|深灰烧结面|端头防碰，避开磁敏件
THERMISTOR|Oxide ceramic|热敏元件|陶瓷烧结、端头金属化|暗色陶瓷|测温面贴合
SMD_MLCC|MLCC|多层陶瓷电容|印刷、叠层共烧、端头处理|浅褐瓷面|避开板弯应变集中区
METAL_FILM|Thick film · Al₂O₃|厚膜电阻|印刷烧结、激光调阻、覆膜|黑色保护膜|焊端对称
JACKET_GRAY|ETFE|灰色线被|挤塑包覆、定长剥端|石墨灰缎面|拐弯处防夹伤
JACKET_INK|ETFE|黑色线被|挤塑包覆、定长剥端|墨黑缎面|核对端点，护套不入焊区
JACKET_PEARL|ETFE|白色线被|挤塑包覆、定长剥端|米白缎面|避开旋转件
JACKET_TEAL|ETFE|青色线被|挤塑包覆、定长剥端|青色缎面|数据对随束弯曲
JACKET_RED|ETFE|红色线被|挤塑包覆、定长剥端|朱红缎面|电源线与壳孔隔离
FPC_POLYIMIDE|PI|柔板基膜|裁切、层压、开孔|琥珀膜|折弯区与焊盘错开
PI_ROLL_FILM|PI film|聚酰亚胺覆盖膜|冲切开窗、压合|茶色薄膜|外缘覆盖铜边
BOARD_INK|Epoxy ink|白色丝印|印刷与固化|象牙白字面|避开焊盘与接点
FRIT|Black matrix|遮光黑边|边缘印刷、固化|低反射黑|遮光边与有效口径错开
LCP_SOCKET|LCP|耐热绝缘座|精密注塑|黑色细纹|触片槽与锁扣净空
ZIF_CAM|LCP|翻盖压片|精密注塑|黑色缎面|开合避开排线补强端
CONN_IVORY|PA9T|本色连接器|精密注塑、嵌装端子|象牙白|插拔通道与端子腔保持清洁
LED_CUP|Reflective resin|发光器件反射杯|嵌件成形|白色反射面|保留发光窗口
LED_EYE_EMISSIVE|Optical PC|眼灯扩散罩|扩散料注塑、内侧微纹|柔白渐变|唇边压合，隔开主摄
SOC_LIGHT|Optical PC|四格电量导光|注塑、局部微纹|半透绿光|四路遮光槽对位
SMD_EMITTER|LED|电量光源|固晶、连接与封胶|黄绿发光面|按极性回流焊
EYE_CHIP|LED · phosphor|眼灯发光面|固晶与封胶|冷白柔光面|与混光腔对位
LED_CAP|Optical encapsulant|灯珠光学窗|点胶与固化|透明封胶|封口无气泡
OPTICAL_GLASS|Optical glass · AR|镀膜镜片|成形、抛光、减反射镀膜|蓝紫色多层膜|检查光轴、边缘与净口径
IR_CUT|IR-cut glass|红外截止滤片|切片、介质镀膜|青红干涉膜|感光区无污染，边缘封胶
COVER_GLASS|Glass · AR|光学保护窗|切割、抛光、镀膜|冷蓝减反射面|外围密封，露窗面免胶
PPA_FRAME|PPA-GF30|扬声器骨架|精密注塑|深灰细纹|磁路与悬边同心
PEEK_CONE|PEEK film|扬声器振膜|薄膜热压|灰黑半光|避开盆架及前腔""".splitlines()
CATALOG={}
for line in PROCESSES:
    key,stock,label,method,finish,care=line.split("|")
    if key in CATALOG:raise ValueError(key)
    CATALOG[key]=dict(standard=stock,label=label,method=method,finish=finish,care=care)

EXACT={
 "Head_Speaker_Dome":"AL_DOME","Head_Prime_Bright":"POLISHED_RING","Head_Prime_IR":"IR_CUT",
 "Battery_Data_Plate":"LABEL","Battery_SOC_LED_Bars":"SOC_LIGHT","USB_Plane":"STEEL_PRESS",
 "Conn_Main_USBC_16P":"STEEL_PRESS","Head_MicroSD_Card":"FLASH_CARD",
 "Head_X5Plate":"CU_THERMAL","Head_ISPplate":"CU_THERMAL","PCB_Sensor_U1_Case":"SILICON_DIE",
 "PCB_Sensor_U1_Pixel":"CFA","Head_Prime_Ferrule":"OPTIC_STOP","Head_Prime_Iris":"OPTIC_STOP",
 "Head_Speaker_Pole":"FLUX_RETURN","Head_Speaker_Rim":"FLUX_RETURN","Head_Speaker_Yoke":"FLUX_RETURN",
 "Head_Yaw_Cup":"FLUX_RETURN","Head_FanYoke":"FLUX_RETURN","Head_FanSleeve":"BUSH_BRONZE",
 "Head_Speaker_Mount":"PSA","Head_Speaker_PSA":"PSA","Pack_Vent_Tape":"PSA","PDB_Blade_Tabs":"CONTACT_AU",
 "PDB_C7":"AL_CAN","PDB_C8":"AL_CAN","PDB_C7_Film":"CAP_FILM","PDB_C8_Film":"CAP_FILM",
 "BMS_S1_Leaf":"STAMP_CAGE","Battery_9Pin_Blade_Contacts":"CONTACT_AU","Battery_9Pin_Female_Contacts":"CONTACT_AU"
}

def classify(k,a):
    m=a["material_key"]
    name=a["zh_name"]
    if k in EXACT:return EXACT[k]
    if k=="BMS_F1":return "SAFETY_FUSE"
    if k=="Head_Yaw_Retainer":return "SPRING_CLIP"
    if k=="Head_WifiCap":return "SHIELD_CAN"
    if k.startswith("Head_RF") and k.endswith("_Film"):return "RF_ANTENNA"
    if k.startswith("Head_RF") and k.endswith("_Cable"):return "COAX"
    if k.startswith(("Head_FinR_Spindle","Head_FinL_Spindle","Head_FanScrews")):return "NI_SCREW"
    if k.endswith("_Web") and k.startswith("Head_Mic"):return "ACOUSTIC_MESH"
    if k.startswith(("Head_Inlet","Head_Exhaust")) and k.endswith("_Mesh") or k=="Head_Speaker_Grille":return "VENT_MESH"
    if k in ("PDB_ZIF_Tape","Head_Yaw_Band") or k.startswith("Knee_Terminal") and "_Bond_" in k:return "PSA"
    if k=="PDB_Fabric":return "INSULATION_CLOTH"
    if k in ("Head_Yaw_Root_Adhesive","Head_Yaw_MagnetFilm","Head_Yaw_Sensing","PDB_Epoxy"):return "BOND_FILM"
    if m=="LCP_SOCKET" and k.startswith(("Head_Prime","Head_Mic")):return "LCP_BLACK"
    if m=="ENIG" and (k.endswith(("_Shield","_Leaves","_Tongue")) or "弹片" in name):return "CONTACT_AU"
    if m=="CU_ED" and k.startswith("Head_Power_"):return "CU_WIRE"
    if k.startswith("Knee_Phase_Posts_") or k=="USB_RigidFlex_Join":return "CU_TAB"
    if k in ("Vision_Lines","Inertial_Lines") or k.startswith("Stereo_Flex_") and k.endswith("_Track"):return "CU_RA"
    if k.startswith("Hip_Belt_Tensioner_"):return "STAINLESS"
    if k.startswith("Knee_Follower_Plate_"):return "STEEL_SPACER"
    if m=="STEEL_BEARING":
        if "Balls" in k:return "BALL_STEEL"
        if "Cage" in k or "Shield" in k or "Retainer" in k:return "STAMP_CAGE"
        if k.startswith(("Knee_Annulus_","Knee_Planet","Knee_Sun_","Hip_Pinion_")) and "Shaft" not in k and "Tip" not in k:return "GEAR_STEEL"
        if k.startswith(("Head_Yaw_Spring","Hip_Race_Shim")) or any(t in k for t in ("Spacer","Collar","Shim")):return "STEEL_SPACER"
        if "Race" in k or "Bearing" in k:return "STEEL_BEARING"
        if k.startswith("Fastener") or any(t in k for t in ("Screw","_Nut","_Fastener")):return "STAINLESS"
        return "GROUND_SHAFT"
    if k.startswith("Thigh_Service_Screw"):return "BLACK_OXIDE"
    if m=="NI_STEEL" and k.startswith("Head_"):
        return "NI_SCREW" if ("螺钉" in name or "_M2" in k) else "NI_HARDWARE"
    if m=="SPRING_WIRE" and ("挡圈" in name or "卡簧" in name):return "SPRING_CLIP"
    if k.startswith(("Hip_Bearing_Seals","Wheel_Hub_Rear_Shields","Wheel_Hub_Front_Shields","Wheel_Hub_OilSeal")):return "BEARING_LIP"
    if k.startswith(("Wheel_Standard_Tube","Wheel_OffRoad_Tube")):return "INNER_TUBE"
    if k.startswith("Wheel_Hub_Rotor_Return"):return "FLUX_RETURN"
    if k.startswith("PCB_UWB_AN"):return "RF_BRASS"
    if k.startswith("Stereo_Face_"):return "PSA"
    if m=="BRASS" and k.startswith("Knee_"):return "BUSH_BRONZE"
    if m=="BRASS" and "CoaxJack" in k:return "CONTACT_AU"
    if k.startswith(("Stereo_Stop","Stereo_Backstop")):return "OPTIC_STOP"
    if m=="ENIG" and any(t in k for t in ("_Pin","_Plunger","_Contact","_Crimp","_Finger","_Tip","_Tail","Spring")):return "CONTACT_AU"
    if m=="CU_ED":
        if any(t in k for t in ("_Via","_Posts","_Barrel","_Hole")):return "CU_VIA"
        if k.startswith(("Head_Flex","Knee_Spool","USB_Flex","Flex_","Knee_Transfer_Copper")) or "压延" in name:return "CU_RA"
        if "Tab" in k or "_Terminal_" in k or "Finger" in k:return "CU_TAB"
        if k.startswith(("Battery_Link","Pack_Tap","Gimbal_In","Head_Speaker","Head_Yaw_Wire","Head_Accessory_Lead","Hip_Phase","Knee_Phase","Wheel_Power","Hip_Drop","Knee_Drop","Shin_Tail","Shin_Harness","Knee_Pass")) or k.endswith("_Strand"):return "CU_WIRE"
    if k.startswith("PCB_Mic"):
        for tail,stock in [("_U1_Case","MIC_CAN"),("_U1_ASIC","SILICON_DIE"),("_U1_Diaphragm","MEMS_FILM"),("_U1_Sensor","MEMS_FRAME"),("_U1_Carrier","CHIP_CARRIER")]:
            if k.endswith(tail):return stock
    if k.startswith("Head_Mic") and k.endswith("_Prepreg"):return "PREPREG"
    if k.startswith("Stereo_Sensor_") and not k.startswith("Stereo_Sensor_PCB"):return "SILICON_DIE"
    if k.startswith("Stereo_Die_"):return "CFA"
    if k.startswith("Stereo_Frit_"):return "FRIT"
    if k.startswith(("Stereo_Window","Stereo_Cover_Glass")):return "COVER_GLASS"
    if k.startswith("Stereo_Filter"):return "IR_CUT"
    if k.startswith(("PDB_JF","PDB_JC","PDB_JX","Vision_Clamp","Inertial_Clamp")) and k.endswith("_Clamp"):return "ZIF_CAM"
    if m in ("SOLDER_BLACK","SOLDER_GREEN"):
        if k.endswith("_Latch"):return "ZIF_CAM"
        if k.endswith(("_Substrate","_Contact")):return "CHIP_CARRIER"
    if k.startswith("PCB_Eye"):
        if k.endswith("_D_Lid"):return "LED_CAP"
        if k.endswith("_D_Phosphor"):return "EYE_CHIP"
    if k.startswith(("BMS_T",)) and m=="FERRITE_MN":return "THERMISTOR"
    if k.startswith("BMS_L") and m=="CONN_IVORY":return "LED_CUP"
    if m=="BOND_FILM":
        if "_acf_" in k:return "ACF"
        if any(t in k for t in ("PSA","Tape","VentPad","ScreenPad")) or "背胶" in name or "双面胶" in a["mount"]:return "PSA"
    return m

LOOKS="""SAFETY_FUSE bbb7a6 .52 .018
ACOUSTIC_MESH 22232a .768 .014
VENT_MESH 24262a .666 .036
SHIELD_CAN bbc0c5 .326 .874
RF_ANTENNA 27272a .426 .07
COAX 19191b .459 .007
INSULATION_CLOTH 36373b .62 .01
LCP_BLACK 14151a .584 .019
FPC_POLYIMIDE b56a23 .341 .08
LIION_CELL 6b6e6c .49 .24
INSULATOR_GREEN 31795d .593 .01
AL_DOME 3e4046 .31 .76
BALL_STEEL c3c8ce .137 .972
STAMP_CAGE 95989a .32 .855
GEAR_STEEL 979a9f .298 .908
GROUND_SHAFT 979b9e .25 .93
STEEL_SPACER a0a5ab .274 .84
STAINLESS c4c8cb .239 .902
STEEL_PRESS c0c3c8 .244 .902
POLISHED_RING bbbfc3 .111 .965
OPTIC_STOP 131416 .576 .19
SPRING_CLIP 393b40 .397 .746
FLUX_RETURN 585c61 .29 .85
BEARING_LIP 202224 .453 .01
INNER_TUBE 333437 .666 .002
BUSH_BRONZE b08b58 .284 .83
RF_BRASS c59a5d .26 .913
CONTACT_AU ebc062 .196 .95
PSA 82776a .43 .01
ACF b78448 .345 .047
NI_HARDWARE a2a6ab .289 .914
NI_SCREW b6b9bf .226 .886
AL_CAN b5b8bb .25 .918
CAP_FILM 28292c .359 .011
LABEL e3e1dc .517 .005
CU_RA c27947 .271 .87
CU_VIA b36539 .31 .887
CU_WIRE c97c47 .22 .895
CU_THERMAL d88959 .284 .908
CU_TAB c17b50 .237 .879
PREPREG 99835c .475 .01
CHIP_CARRIER 233a32 .424 .045
MIC_CAN b5b5b3 .297 .84
MEMS_FRAME 5d6277 .218 .35
MEMS_FILM 707579 .18 .34
SILICON_DIE 352f49 .127 .385
CFA 163239 .135 .26
FLASH_CARD 232429 .43 .018
THERMISTOR 433638 .431 .025
FRIT 111216 .561 .013
ZIF_CAM 27272a .32 .013
LED_CUP eeece0 .35 .001
SOC_LIGHT a4f788 .29 .0
LED_EYE_EMISSIVE d6e1e3 .28 .0
EYE_CHIP e2eee8 .255 .015
LED_CAP c5cac5 .145 .028
IR_CUT 264047 .104 .314
COVER_GLASS 121923 .059 .316
SOLDER_BLACK 202524 .32 .025
PC_ABS_WHITE e8e8e7 .343 .004
PC_ABS_ORANGE ff591e .303 .002
RUBBER_TIRE 26262a .543 .003
ALU_6061 b8bec3 .313 .815
OPTICAL_GLASS 101824 .06 .32""".splitlines()
COLORS={key:(hexcode,float(rough),float(metal)) for key,hexcode,rough,metal in map(str.split,LOOKS)}

def surface(k,r,mat):
    if mat in CMF:base=finish_for(dict(r,material_key=mat))
    elif mat in COLORS:
        color,rho,metal=COLORS[mat]
        base=Finish(color,rho,metal,.044,.002,.107,.094,.18 if metal>.6 else 0.)
    else:raise KeyError((k,mat))
    detail=asdict(base)
    if mat in COLORS:detail.update(zip(("color","rough","metal"),COLORS[mat]))
    if mat=="PC_ABS_WHITE":
        detail.update(size=.227,depth=.028,bump=.411,coat=.136)
        if k.startswith(("Wheel_","Head_Fin")):detail.update(rough=.339,size=.156,depth=.014,bump=.315,coat=.178)
        if k.startswith(("Battery_Grip","Battery_Power")):detail.update(size=.181,depth=.018,bump=.4,rough=.406)
    if mat=="PC_ABS_ORANGE":detail.update(size=.128,bump=.3,depth=.011,coat=.245)
    if mat=="RUBBER_TIRE":
        if "_Tread_" in k:detail.update(color="232428",size=.216,bump=.408,depth=.029,rough=.602)
        elif "_Sidewall_" in k:detail.update(color="2b2c30",rough=.467)
    if "Rotor_Cup" in k and mat=="ALU_6061":detail.update(color="a4a8ad",metal=.853)
    if k=="Head_Prime_Window":detail.update(color="1b1c20",rough=.297)
    if mat in ("OPTICAL_GLASS","IR_CUT","COVER_GLASS","CFA","LED_CAP"):
        detail.update(size=0.,depth=0.,bump=0.,coat=.69,brush=0.)
    if mat=="LED_EYE_EMISSIVE":detail.update(coat=.19,size=.041,depth=.001,bump=.083)
    item=dict(hex="#"+detail["color"],roughness=detail["rough"],metalness=detail["metal"],label=CATALOG[mat]["label"],
        texture_mm=detail["size"],height_mm=detail["depth"],strength=detail["bump"],coat=detail["coat"],brushed=detail["brush"])
    if mat in ("LED_EYE_EMISSIVE","SOC_LIGHT","SMD_EMITTER","EYE_CHIP"):
        item["emissive"]="#a0fa68" if mat in ("SOC_LIGHT","SMD_EMITTER") else "#e3eff6"
    return item

FIX={
    "MEMS_FRAME":("die_attach","感应芯片与底孔同轴，边缘固晶"),
    "MEMS_FILM":("wafer_level","与振膜座晶圆级集成"),
    "MIC_CAN":("seam_sealed","屏蔽盖周边封合，底部声道开放"),
    "SILICON_DIE":("die_attach","晶粒置于封装基板，边缘固晶"),
    "CHIP_CARRIER":("package_lamination","封装层压并对准底部焊区"),
    "CFA":("wafer_level","感光面与晶粒共基准"),
    "LED_CAP":("encapsulated","贴合光源与反射杯，透明封胶"),
    "ACF":("thermocompression","压接膜与端子对位热压"),
    "ZIF_CAM":("hinge","两侧转轴卡入排线座，翻合压紧排线"),
    "PREPREG":("laminated","声孔周边铺胶固化后钻通"),
    "CU_VIA":("plated","孔壁沉铜、电镀并连接各层焊环"),
    "CU_ED":("laminated","铜面与层间介质压合并按网表布线"),
    "SOLDER_BLACK":("coated","曝光显影，焊盘及触点开窗"),
    "SOLDER_GREEN":("coated","曝光显影，焊盘及触点开窗")
}

def mounting(k,r,m,d):
    joint,note=r["joint_type"],r["mount"]
    if k in ("PDB_Epoxy","PDB_Restraints"):return "adhesive_bonded","焊接后侧边点胶固定，避开触片和翻盖"
    if k=="PDB_ZIF_Tape":return "pressure_sensitive","排线插入并闭锁后贴合"
    if k=="PDB_Fabric":return "laminated","器件贴装检查后贴绝缘布"
    if k=="Head_WifiCap":return "shield_can","屏蔽罩折边与接地框配合"
    if k.endswith("_Leaf") and k=="BMS_S1_Leaf":return "clamped","轻触开关弹片定位"
    if m=="SAC305" and k.startswith(("Head_Speaker","Head_Accessory","Head_RF","PDB_HV_","Knee_Drop_Solder")):return "wire_soldered",note
    if m=="CU_WIRE" and k.startswith("Head_Power_"):return "wire_harness","绝缘护套随束固定，旋转处留弯"
    if m=="CU_ED" and "CapLand" in k:return "package_lamination","器件基板金属化，电容端头对准焊盘"
    if m in FIX and (joint.startswith("solder") or joint=="laminated" or m in ("ACF","ZIF_CAM")):
        return FIX[m]
    if joint.startswith("solder"):
        if m=="ENIG":return "plated","阻焊开窗后，在焊盘露铜处镀镍浸金"
        if m=="TIN_PLATE":return "terminal","端头随本体装配，经锡膏与板面连接"
        if m=="RF_BRASS":return ("hand_solder","馈针定位，法兰与接地面按天线版图连接")
        if m=="PCB_GLASS" and ("Substrate" not in k and "Base" not in k):return ("laminated","层间压合后钻孔")
        if m in ("FPC_POLYIMIDE","PI_ROLL_FILM"):return "laminated","柔性基膜与导体层定位压合"
        if d.get("install")=="hand solder":return "hand_solder","座体定位、端脚手焊"
    if k.startswith("Knee_Drop_Solder_") or k=="PDB_HV_Joints":return ("wire_soldered",note)
    if k.startswith("Head_Yaw_Winding") or m in ("WINDING","COPPER_COIL"):return "winding",note
    return joint,note

def order(k,r,m,joint):
    if k in ("PDB_Restraints","PDB_Epoxy","PDB_HV_Bond","PDB_ZIF_Tape","PDB_Fabric"):return 42,"板端保护与固定"
    if k.startswith("Cell_"):return 10,"成品电芯与包覆"
    if joint in ("wafer_level","die_attach","seam_sealed","package_lamination","encapsulated","terminal"):return 10,"器件内部封装"
    if k.startswith(("PCB_","PDB_","BMS_","Stereo_","Hip_ESC_","Knee_ESC_","Wheel_ESC_","Wheel_Star_","Head_Mic")) or r.get("card"):
        if joint in ("plated","laminated","coated") or m=="PCB_GLASS" and not k.endswith("_Base"):return 15,"基板、镀层与阻焊"
        if joint in ("soldered","soldered_smd","hand_solder","hinge","thermocompression"):return 20,"板上装联"
        if joint=="wire_soldered":return 35,"板端接线"
        if m=="POTTING_GEL":return 42,"接线后局部封胶"
    if k.startswith(("Pack_Bridge","Pack_Tap","Battery_Link")):return 24,"电池组连接"
    if k.startswith(("Pack_","BMS_")):return 28,"电池组隔离与拘束"
    if k.startswith(("Head_Prime_","Head_Eye","Head_Mic","Head_Speaker")):return 32,"成像、灯眼与声学分装"
    if k.startswith(("Wheel_Standard_","Wheel_OffRoad_")):return 80,"整轮快拆与定位检查"
    if k=="Head_MicroSD_Card":return 85,"卡槽装入"
    if k=="Battery_Pack_Housing":return 46,"电池盒合盖"
    if k.startswith("Battery_"):return 33,"电池分装"
    if k.startswith(("Rear_Service_Cover","Head_Cowl_","Front_Torso_Shell","Fastener_Front","Fastener_Rear","Thigh_Service_","Shin_Wire_Lid")):return 69,"收线后合壳"
    if m in ("WINDING","COPPER_COIL","MAGNET_N52","SILICON_STEEL","FLUX_RETURN"):return 18,"电机与磁路预装"
    if m in ("STEEL_BEARING","STAMP_CAGE","BALL_STEEL","BUSH_BRONZE","BEARING_LIP","GEAR_STEEL"):return 23,"传动与支承分装"
    if m in ("CU_WIRE","CU_RA","CU_TAB","PI_ROLL_FILM","FPC_POLYIMIDE") or m.startswith("JACKET_"):return 36,"线束弯曲与固定"
    if k.startswith(("Head_Fin","Head_Diffuser","Mondo_","Battery_Data")):return 67,"外露饰件与导光"
    if joint in ("molded","integral_moulded","heat_stake","insert_mould","heat_set_insert"):return 12,"成形与嵌件"
    if joint in ("adhesive_bonded","elastomer_seal","potted","overmould"):return 41,"密封、点胶与缓冲"
    if k.startswith("Head_"):return 44,"头部组装"
    if k.startswith(("Knee_","Wheel_","Hip_","Thigh_","Shin_")):return 39,"轮腿组装"
    return 50,"机身装配与接口复核"

def identity(k,r,d,m):
    ref=d.get("ref",r.get("device")) or d.get("parent")
    model=d.get("label") or d.get("model")
    silk=d.get("diemark") or d.get("mark")
    if not isinstance(model,(str,int)):model=None
    if m in ("BOARD_INK","INDEX_INK","LABEL","FRIT"):kind="印刷图形"
    elif m in ("IC_PACKAGE","FLASH_CARD"):kind="激光标识"
    elif ref and model:kind="装配位号"
    else:kind=None
    return {a:b for a,b in dict(designator=ref,part=model,package=d.get("pkg"),identification=kind,mark=silk).items() if b}

def specification(k,a):
    mat=classify(k,a)
    line=CATALOG[mat]
    d=a.get("detail") or {}
    if not isinstance(d,dict):raise TypeError(k)
    joint,note=mounting(k,a,mat,d)
    sequence,station=order(k,a,mat,joint)
    method=line["method"]
    care=line["care"]
    face=line["finish"]
    if k.startswith("Knee_Follower_Plate_"):method="车铣、端面研磨"
    if k.startswith("Knee_Annulus_"):method="内齿插齿、齿面硬化、精整"
    if k.startswith("Hip_Pinion_"):method="轴孔车削、滚齿、齿面精整"
    if k.startswith("Stereo_Face_"):face="黑色遮光胶环"
    if k=="Mondo_White_Ink":method="移印、固化"
    if k.startswith("Head_Prime_Barrel") or k.startswith("Stereo_Barrel"):face="内壁消光黑，外壁喷砂阳极氧化"
    if k in ("Head_X5Fins","Head_ISPfins"):method="铲齿成形、底面精加工"
    if k.startswith("Hip_Belt_Tensioner"):method="冷镦、滚丝、钝化"
    if k.startswith(("Knee_Drop_Solder_","PDB_HV_Joints","Head_Speaker_Terminal")):method=a["mfg_process"] if mat!="SAC305" else "在线端与铜焊盘间形成焊角"
    if k.startswith("Head_Prime_Glass_"):method="非球面成形、减反射镀膜"
    if k.startswith("Head_Mic") and mat=="EPTFE":care="周边密封，拾音有效区保持通气"
    if k.startswith("Thigh_Hip_Cup_"):care="圆壳内缘避让转动法兰，配合唇免纹"
    if "Grip_" in k and k.startswith("Wheel_"):care="捏合后两侧背钩退让，拔出前复核间隙"
    if k=="Battery_Pack_Housing":care="搭接面留胶道，卡扣滑面免纹，防护等级未测"
    if k=="Battery_QuickRelease_Latch":care="双侧滑道防刮，装配后核回弹和退钩"
    if k=="Head_Cowl_Dorsal":care="主摄锥口与左右混光杯留壁，轴向位置待管控"
    ref=[]
    if mat.startswith(("PC_ABS","PA6_")):ref.extend(["texture","draft"])
    if mat in ("BALL_STEEL","STAMP_CAGE","STEEL_BEARING"):ref.append("bearing")
    if mat in ("PI_ROLL_FILM","FPC_POLYIMIDE","CU_RA","CU_ED"):ref.append("flex")
    if mat in ("MEMS_FRAME","MIC_CAN","MEMS_FILM"):ref.extend(["mems","wafer"])
    if mat=="CONTACT_AU":ref.append("contact")
    if mat=="SAFETY_FUSE":ref.append("protection")
    if k=="BMS_S1_Leaf":care="保留按键回弹空间"
    if mat=="NI_SCREW" and "Spindle" in k:method="钢杆滚丝、镀镍、头部包覆注塑"
    if mat=="SAC305" and joint=="wire_soldered":method="剥端浸锡与局部焊接"
    if not note or not a["mating_targets"] or not a.get("evidence"):raise ValueError(k)
    return dict(a,material_key=mat,analysis_material_key=a["material_key"],material_std=line["standard"],mfg_process=method,cmf=surface(k,a,mat),
        mount=note,joint_type=joint,surface_finish=face,protection=care,assembly_phase=station,assembly_order=sequence,
        identification=identity(k,a,d,mat),process_refs=ref,process_basis="工程拟定",material_basis="零件选材估计，计算沿用原等效密度")

def specs(entries):
    complete={k:(j,specification(k,a)) for k,(j,a) in entries.items()}
    used={r["material_key"] for j,r in complete.values()}
    if used!=CATALOG.keys():raise ValueError(("unused",used^CATALOG.keys()))
    return complete
