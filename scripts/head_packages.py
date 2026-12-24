from pathlib import Path
import json
import hashlib
import re
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
p=ROOT/"reference/official"
DEST=ROOT/"cad/mfg_parts/head_packages.json"
SOURCE=ROOT/"deliveries/video1_frames/engineering/head01"
def read(n):
    import pymupdf
    return pymupdf.open(p/(n+".pdf"))
def spans(pg):
    for b in pg.get_text("dict")["blocks"]:
        for l in b.get("lines",()):
            for s in l["spans"]:
                x0,y0,x1,y1=s["bbox"]
                yield (round((x0+x1)*.5,2),round((y0+y1)*.5,2),s["text"].strip().replace("\u00a0"," "))


def grid_raw(gen):
 if gen==4:
  n,pg,origin,step,rows,nx="LPDDR4a",21,(123.58,147.21),(33.92,20.007),"A B C D E F G H J K L M N P R T U V W Y AA AB",12
 else:
  n,pg,origin,step,rows,nx="LPDDR5",9,(170.41,126.18),(31.20,18.3525),"A B C D E F G H J K L M N P R T U V W Y AA",15
 rows=rows.split()
 page=read(n)[pg-1]
 piles={}
 for x,y,s in spans(page):
  col,row=(x-origin[0])/step[0],(y-origin[1])/step[1]
  j,i=round(col),round(row)
  if i not in range(len(rows)) or j not in range(nx):continue
  if abs(row-i)>.37 or abs(col-j)>.439 or not s:continue
  piles.setdefault((i,j),[]).append((x,s))
 return {rows[i]+str(j+1):"".join(u for x,u in sorted(z)).replace(" ","") for (i,j),z in sorted(piles.items())}


def lpddr(n):
    p=grid_raw(n)
    if n==5:
        for k,old,correct in (("A13","VVDDQSS","VDDQ"),("A14","NCVSS","NC"),("A15","NCVSS","NC"),("G12","VCA6_ASS","CA6_A"),("L13","VSSV","VSS"),("V1","VDQ8_BSS","DQ8_B"),("V14","VVVSSSSSS","VSS")):
            if p[k] not in (old,correct):raise ValueError(("overprinted label",k,p[k]))
            p[k]=correct
    if len(p)!=(200 if n==4 else 315):raise ValueError(("count",len(p)))
    for channel in "AB":
        for i in range(16):
            if list(p.values()).count(f"DQ{i}_{channel}")!=1:raise ValueError((n,channel,i))
    if re.search("SSV|SSSS|NCS|DDQSS|_ASS|VCA|VDQ"," ".join(p.values())):raise ValueError("parse")
    return p


def storage_name(capacity_gb):
    with read("Samsung32") as document:
        rows=" ".join(document[3].get_text().split())
    entries=re.findall(r"(\d+) GB (KLM[A-Z0-9]+-B041) (\d+)Gb x (\d+)",rows)
    selected=[(model,int(bits)*int(dies)) for size,model,bits,dies in entries if int(size)==capacity_gb]
    if len(selected)!=1 or selected[0][1]!=capacity_gb*8:
        raise ValueError(("eMMC capacity",capacity_gb,selected))
    return "Samsung "+selected[0][0]


def storage():
    ring="ABCDEFGHJKLMNP"
    occupied={c+str(i):"NC" for c in ring for i in range(1,15) if c in "ABCMNP" or i<=3 or i>=12 or (c=="D" and i==4) or (c in "EFGHJK" and (i in (5,10) or (c in "EK" and 5<i<10)))}
    for i,k in enumerate("A3 A4 A5 B2 B3 B4 B5 B6".split()):occupied[k]="DAT"+str(i)
    for fun,pos in {"RSTN":"K5","VCCQ":"C6 M4 N4 P3 P5","VCC":"E6 F5 J10 K9","VDDI":"C2","CMD":"M5","DS":"H5","CLK":"M6","VSS":"J5 A6 C4 E7 G5 H10 K8 N2 N5 P4 P6","RFU":"A7 E5 E8 E9 E10 F10 G3 G10 K6 K7 K10 P7 P10"}.items():
        for k in pos.split():
            if occupied[k]!="NC":raise ValueError(k)
            occupied[k]=fun
    if len(occupied)!=153:raise ValueError(len(occupied))
    return occupied


def indexed(rows):
    return {str(i+1):q for i,q in enumerate(rows.split())}


def act88():
    lines=[
      "LDO6 VINL6 LDO4 VINL4 AGND VINL3 LDO3 VINL5 LDO5",
      "PGND1 PGND1 PGND1 FB_B1 GPIO3 AVIN GPIO4 PGND3 PGND3",
      "SW_B1 SW_B1 SW_B1 GPIO7 REFBYP GPIO1 FB_B3 SW_B3 SW_B3",
      "VIN_B1 VIN_B1 VIN_B1 GPIO8 VIO SCL GPIO5 VIN_B3 VIN_B3",
      "VIN_B2 VIN_B2 VIN_B2 GPIO9 GPIO2 SDA GPIO6 VIN_B4 VIN_B4",
      "SW_B2 SW_B2 SW_B2 GPIO10 FB_B7 GPIO11 FB_B4 SW_B4 SW_B4",
      "PGND2 PGND2 PGND2 FB_B2 VIN_B7 SW_B7 PGND7 PGND4 PGND4",
      "PGND5 FB_B5 VINL2 LDO2 VIN_B7 SW_B7 PGND7 FB_B6 PGND6",
      "SW_B5 VIN_B5 VINL1 LDO1 VIN_B7 SW_B7 PGND7 VIN_B6 SW_B6"]
    return {r+str(i+1):n for r,line in zip("ABCDEFGHI",lines) for i,n in enumerate(line.split())}


def aic():
    a=read("AIC8800D40X2")[6].get_text().split("Figure 2")[0]
    seq=re.findall(r"^(\d+)\s+([A-Z][A-Z_0-9]+)$",a,re.M)
    d={k:v.replace("UDB_","USB_") for k,v in seq}
    if sorted(map(int,d))!=list(range(1,61)):raise ValueError(d)
    d["61"]="EPAD"
    return {str(i):d[str(i)] for i in range(1,62)}


def uwb():
    return indexed("XTAL32K_IN XTAL32K_OUT VDD_RF RSTn GPIO_00 GPIO_01 VDD_CORE_DEC GND GPIO_02 GPIO_03 GPIO_04 GPIO_05 GPIO_06 GPIO_07 GPIO_08 BVDD VX PVSS GPIO_09 GPIO_10 GPIO_11 GPIO_12 GPIO_13 GPIO_14 GPIO_15 GPIO_16 GPIO_17 VDD_AN XTAL38M4_IN XTAL38M4_OUT VDD_RX_DEC VCC RF_P0 GND RF_P1 GND RF_P2 GND RF_P3 VDD_TX_DEC")


def horizon_power():
    return indexed("VOUT5 SW5_1 SW5_2 NC_1 PVIN5 VOUT1 SW1_1 SW1_2 NC_2 PVIN1 PVIN2 NC_3 SW2_1 SW2_2 VOUT2 VOUT3 SW3_1 SW3_2 NC_4 PVIN3 PVIN4 NC_5 SW4_1 SW4_2 VOUT4 AGND_1 VLDO3 VLDO2 VL23 VLDO1 VL1 CLKO X2 X1 VRTC OTPSEL VSEL RSTN_N SCL SDA ALARM_N VDDIO POR 32KHz EN PWRKEY AGND_2 AVIN PGND")


def x5_reference():
    data={}
    for n,xyz in (("RDK X5 Module V1P2 3D.stp",[16.,16.,1.]),("RDK_X5_LPDDR4_4266MHz_V1P0_pcb.stp",[16.,16.,1.21])):
        r=(p/n).read_bytes()
        if b"BGA565-16X16_THERMAL2" not in r:raise ValueError(n)
        data[n]=dict(sha256=hashlib.sha256(r).hexdigest(),bbox=xyz)
    return data


def cmpl():
    return {
        "X5":dict(name="D-Robotics X5",type="SoC",board="CPU",role="Perception, motor commands, storage and radio",package="BGA565",xyz=[16,16,1.21],view="envelope",source=x5_reference(),assumption="X5 grade and ball assignments unknown. Use taller mechanical envelope, no land pattern."),
        "A350":dict(name="ImVision A350",type="ISP SoC",board="ISP",role="Main imaging engine",xyz=[9,10,1.14],view="envelope",source=["https://www.ai-imvision.cn/cpzxA.html","https://www.21ic.com/a/1018387.html"],assumption="Height, perimeter finish, thermal cap. Ball map unknown."),
        "OV50H":dict(name="OmniVision OV50H",type="CMOS",board="Sensor",xyz=[10.94,8.48,.15],view="bare_die",area=[9.844128,7.430976],active_px=[8192,6144],pixel_um=1.197,source="OV50H.pdf p2",rails=[1.2,2.8,1.8],role="RAW10 image acquisition",assumption="Wafer-thinned option. Scribe streets, passivation, PCB placement and interconnect envelope estimated. Actual die pads not public."),
        "HPU3501":dict(name="HPU3501A",type="PMIC",board="CPU",xyz=[6,6,.85],view="QFN",pitch=.4,lead=[.2,.4],ep=[4.35,4.35],pins=horizon_power(),source="hpu_1.png U15 and RDK_X5_LPDDR4_4266MHz_V1P0_pcb.stp QFN48_600X600X85_P40",assumption="X5 EVB circuit, candidate body and exposed pad. U15 reference only."),
        "ACT88760":dict(name="Qorvo ACT88760",type="PMIC",board="ISP",xyz=[3.85,3.85,.62],view="CSP",pitch=[.4,.4],ball=[.25,.163],grid=["ABCDEFGHI",9],pins=act88(),source="https://www.mouser.com/datasheet/2/412/ACT88760_Data_Sheet-2581251.pdf#page=4",assumption="Height and solder standoff provisional. OTP variant and A350 rail voltages unavailable."),
        "LP4":dict(name="Micron LPDDR4 x32",type="RAM",board="CPU",xyz=[10,14.5,.927],view="FBGA",pitch=[.8,.65],ball=[.363,.227],grid=[list("ABCDEFGHJKLMNPRTUVWY")+["AA","AB"],12],pins=lpddr(4),source="LPDDR4a.pdf pp21,24",assumption="Two channels, one rank DDP DS. Supplier and density open."),
        "LP5":dict(name="Micron LPDDR5 x32",type="RAM",board="ISP",xyz=[12.4,15.,1.29],view="FBGA",pitch=[.8,.7],ball=[.475,.29],grid=[list("ABCDEFGHJKLMNPRTUVWY")+["AA"],15],pins=lpddr(5),source="LPDDR5.pdf pp9,11",assumption="315 ball, two channels DS. Supplier and density open."),
        "EMMC":dict(name=storage_name(32),type="eMMC 5.1",board="CPU",xyz=[11.5,13.,.93],view="FBGA",pitch=[.5,.5],ball=[.3,.21],grid=["ABCDEFGHJKLMNP",14],pins=storage(),source="Samsung32.pdf pp4–6",assumption="32 GB internal storage is published. Supplier and die stack not confirmed."),
        "AIC":dict(name="AIC8800D40X2",type="Wi-Fi 6 and BLE",board="CPU",xyz=[6,6,.75],view="QFN",pitch=.35,lead=[.15,.4],end_lead=.307,ep=[4.6,4.6],pins=aic(),source="AIC8800D40X2.pdf pp7–9,24,25,28",assumption="FCC 2Tx2Rx for both bands. Not replacing the model with a confirmed marking. SDIO uses Figure 10. Table 12 P17 to P22 conflicts with the QFN pinout."),
        "MK8000":dict(name="MKSemi MK8000",type="UWB",board="UWB",xyz=[5,5,.53],view="LGA",pitch=.4,lead=[.2,.33],ep=[2.1,1.3],pins=uwb(),source="MK8000.pdf pp9–11,22,45",assumption="Package candidate LGA40. Center land not assigned to a supply without supporting drawing."),
    }


def footprint():
    aw={j+str(i+1):t for j,s in zip("ABCDEF",("SCL SDA BCK WCK DATAO","DVLDO . . . DATAI","DVDD . . . RSTN","AD . GND . VBAT","INTN BGND BGND PGND PGND","SW VBST VOP PVDD VON")) for i,t in enumerate(s.split()) if t!="."}
    return {
        "W25N":dict(name="Winbond W25N02KVZE",type="SPI NAND",board="ISP",xyz=[8.,6.,.75],view="WSON",pitch=1.27,lead=[.4,.5],ep=[3.4,4.3],pins=indexed("CS_N IO1 IO2 GND IO0 CLK IO3 VCC"),source="W25N02.pdf pp8,69",assumption="2 Gbit 3.3 V option. Pinout of the ZE package. Capacity and manufacturer uncertain."),
        "ICM42670":dict(name="TDK ICM-42670-P",type="IMU",board="ISP",xyz=[3.,2.5,.76],view="IMU",lead=[.25,.475],pitch=.5,pins=indexed("SDO RESV RESV INT1 VDDIO GND FSYNC VDD INT2 RESV RESV CS SCL SDA"),source="https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000451-icm-42670-p.pdf#page=18",assumption="Candidate with FSYNC. No physical chip ID. Mount in 14-pad design, not interchangeable on pins 6 and 7 with BMI270 without net checks."),
        "BMI270":dict(name="Bosch BMI270",type="IMU",board="CPU",xyz=[3.,2.5,.83],view="IMU",lead=[.25,.475],pitch=.5,pins=indexed("SDO ASDx ASCx INT1 VDDIO GNDIO GND VDD INT2 OCSB OSDO CSB SCx SDx"),source="BMI270.pdf pp134–136,143",assumption="Alternative for head inertial sensor. No verified count of head IMUs."),
        "AW88166":dict(name="Awinic AW88166FCR",type="Smart PA",board="CPU",xyz=[2.,2.5,.55],view="FCQFN",pitch=[.4,.4],ball=[.26,.064],grid=["ABCDEF",5],pins=aw,marking="DYNW",source="AW88166.pdf pp2,3,5,45–46",assumption="I2C 0x35 from open_ineb. Production tracing code, pixel position and supplier revision unknown. Candidate pad finish."),
        "T5838":dict(name="TDK T5838",type="PDM MEMS",board="Mic",xyz=[3.5,2.65,.98],view="MIC",pins=indexed("DATA SELECT GND WAKE THSEL CLK VDD"),lands=[[1.364,.8375,.522,.725],[.542,.8375,.522,.725],[-.71,0.,1.625,1.625],[-1.475,1.05,.30,.30],[-1.475,-1.05,.30,.30],[.542,-.8375,.522,.725],[1.364,-.8375,.522,.725]],inner=1.025,port=.375,drill=.70,source="T5838.pdf pp11,39,41",assumption="Engineering candidate. 3 microphones, two PDM data lines. WAKE and THSEL open with activity detection off."),
        "LP5009":dict(name="TI LP5009",type="9-channel LED sink",board="Eye",xyz=[3.,3.,.8],view="QFN",pitch=.4,lead=[.2,.4],ep=[1.7,1.7],pins=indexed("VCAP OUT0 OUT1 OUT2 OUT3 OUT4 OUT5 OUT6 OUT7 OUT8 NC_1 NC_2 NC_3 ADDR0 ADDR1 VCC SDA SCL EN IREF GND"),source="https://www.ti.com/lit/ds/symlink/lp5009.pdf pp4,6,8,36,47",assumption="Candidate for seven emitters and independent I2C addressing. Actual eye PCB unknown."),
        "TPSM":dict(name="TI TPSM53604",type="Switching regulator",board="CPU",xyz=[5.,5.5,4.1],view="B3QFN",pins=indexed("VIN EN NC DNC DNC PGOOD VOUT VOUT FB NC NC AGND V5V VIN PGND"),source="TPSM53604.pdf pp3,32–34",assumption="4 A head-local converter. Worst case body height, separate 3.3 V supply. Thermal pad and signal pad mapping for RDA."),
        "WA":dict(name="INPAQ WA-F-LB-02-403",type="Wi-Fi FPC",board="WiFi",xyz=[30.10,10.10,.13],view="FPC",coax=[65.,1.13],mount="3M 467, IPEX",material="black FPC",source="fcc/ant_gain_bt_wifi.pdf pp1–2",assumption="FCC 2Tx2Rx. Wall position and coax routing inferred."),
        "BT":dict(name="On-board Bluetooth",type="BLE",board="CPU",xyz=[14.4,5.21,None],view="IFA",source="fcc/ant_gain_1.pdf pp1–2",assumption="Copper path digitized from FCC diagram. Matching values and feed to be tested."),
        "UWB":dict(name="INPAQ WAG-M-UWB-00-001",type="UWB radiator",board="UWB",xyz=[2.50,2.50,7.],view="Post",stem=1.0,stem_h=1.5,flange=.5,body=2.,material="black brass",source="fcc/ant_gain_wbt.pdf pp1–2",assumption="Location and count unknown. Separate installed antenna from candidate radio.")
    }


def provenance(c):
    group={
        "X5":("firmware + teardown discussion","upper","X5","copper slug + 0.6 mm pad to heat spreader"),
        "A350":("press + lz110_a350","upper","A350","0.5 mm pad to bonded spreader"),
        "OV50H":("firmware profile","front",None,"active alignment and sealed filter carrier"),
        "HPU3501":("X5 EVB + independent block diagram","upper","HPU3501A","exposed ground pad + thermal vias"),
        "ACT88760":("independent block diagram","upper","ACT88760","solder array, ground copper"),
        "LP4":("RDK X5 memory interface","upper","LPDDR4","reflow and optional corner bond"),
        "LP5":("A3 boot image contains lpddr5_fw.bin","upper","LPDDR5","reflow and optional corner bond"),
        "EMMC":("Mondo 32 GB and firmware eMMC","upper","32 GB","reflow"),
        "AIC":("FCC 2Tx2Rx + AIC family hypothesis","upper","8800D40X2","ground paddle, dual diplexers"),
        "MK8000":("MKSemi firmware + independent block diagram","upper","MK8000","ground copper"),
        "W25N":("SPI-NAND firmware partition size","upper","25N02","bonded ground area"),
        "ICM42670":("independent block diagram","upper","42670","flat low strain near sensor"),
        "BMI270":("alternative only","unassigned",None,"no production choice inferred"),
        "AW88166":("firmware I2C speaker profile","upper","DYNW","ground return to bulk capacitor"),
        "T5838":("PDM input hypothesis","outer",None,"annular solder and gasket"),
        "LP5009":("illumination design","lower","5009","exposed ground pad and local bypass"),
        "TPSM":("local conversion design","upper and lower","53604","ground paddle, via field"),
        "WA":("FCC antenna exhibit","side wall","LZ100 WiFi","3M467"),
        "BT":("FCC antenna exhibit","edge",None,"plated copper on FR4"),
        "UWB":("FCC antenna exhibit","upper",None,"through stem + solder collar")}
    if set(c)!=set(group):raise ValueError("package role")
    for k,(kind,side,mark,sink) in group.items():
        t=c[k]
        t.update(evidence=kind,design_face=side,render_mark=mark,thermal_fixation=sink,position_confirmed=False,marking_confirmed=False)
        if "pins" in t:
            t["mount"]="reflow"
            t["pin_view"]="component top, local +Y up, +X right"
    return c


def battery_comparison():
    file=ROOT/"cad/mfg_parts/gauge_4s.json"
    pins=json.loads(file.read_text("utf8"))["pads"]
    m={v["ref"]+"."+str(v["pin"]):v["net"] for v in pins}
    want={"U1."+str(i):v for i,v in {6:"SRN",8:"SRP",9:"B0",17:"DISP",18:"MD",19:"MC",20:"LA",21:"LB",22:"LC",23:"PTC",24:"BAT",25:"FUSE",27:"PACK",28:"DSG",31:"CHG",32:"BAT"}.items()}
    for i,s in enumerate(("AB","BA","BC","CB"),1):
        want.update({f"L{i}.1":"L"+s[0],f"L{i}.2":"L"+s[1]})
    want.update({"Q1.4":"CG","Q2.4":"DG","Q3.1":"FET","R8.1":"FUSE","R9.1":"OVP","F1.3":"HEATER"})
    def issues(state):return [k for k,v in want.items() if state.get(k)!=v]
    if issues(m):raise ValueError(issues(m))
    swapped=m|{"U1.18":m["U1.19"],"U1.19":m["U1.18"]}
    if issues(swapped)!=["U1.18","U1.19"]:raise ValueError("SMBus swap")
    return dict(actual_pack="unknown",source="open_ineb docs/x5_os_and_services.md, pack module 0x0A00",
        NB401=dict(source="https://www.nsingtech.com/product/powerbms/NB401/",package="QFN32 4x4",cells=[2,3,4],led_max=6,
          bus="SMBus",protection="high side N FET, hardware overcurrent, PTC and precharge",pinout=None),
        BQ40Z50_R2=dict(source="SLUSCS4C pp3–5",candidate_net_map=want,bus_swap_detected=issues(swapped),board_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),led_paths=["AB","BA","BC","CB"]),
        conclusion="Only the TI candidate pin map is implemented. Equal package size does not establish compatibility. External monitor and fuse topology not verified in the product.")


def dossier():
    return dict(physical_scope="No head PCB exposed in kpopRC Ds3sKpndzTA 534.90–577.0 s or 06_luoboyi_real_teardown 01–08. FCC 2BXIE-LZA5211 lists internal photos for 2027-03-20. All inner positions are engineered.",
        excluded=["Unopened head in 01_beni_teardown_claude","02_fable_3d_modeling estimates hip transmission","05_embedded_arch 01 says 32GB and 02 says 64GB. Use Mondo 32 GB."],
        references=["reference/repos/open_ineb/docs/hardware.md","reference/repos/open_ineb/docs/x5_os_and_services.md","reference/repos/Open-Beni/assets/beni_base/urdf/beni.urdf","https://www.youtube.com/watch?v=Ds3sKpndzTA&t=535s","https://www.mondorobotics.com/products/beni-camera-robot","https://fccid.io/2BXIE-LZA5211","https://d-robotics.github.io/rdk_x_doc/Quick_start/download/","https://developer.d-robotics.cc/x5_sdk_doc_v2.0.0/en/linux_development/driver_develop_guide/32-PMIC_Driver_Debug_Guide.html"],
        alternatives=dict(control="LKS32MC07x is a family claimed by a secondary diagram. No die marking for an ESC identified. Keep STM32G4 motor drive example pending electrical check.",
         wifi="D40 has one 2.4 GHz Wi-Fi output and one 5 GHz output. QFN60 D40X2 offers independent dual chains for both bands. Product silicon marking unknown.",
         memory="LPDDR4 on X5 is a development board reference. LPDDR5 relates to the camera processor.",motion="UART firmware rates describe serial links. RS485 transceiver type and bus timing require separate evidence."),
        battery=battery_comparison())


def build():
    c=provenance({**cmpl(),**footprint()})
    for k,n in {"LP4":200,"LP5":315,"EMMC":153,"AIC":61,"HPU3501":49,"ACT88760":81,"MK8000":40,"BMI270":14,"W25N":8,"ICM42670":14,"AW88166":22,"LP5009":21,"T5838":7,"TPSM":15}.items():
        r=c[k]
        if len(r["pins"])!=n:raise ValueError(k)
        if "grid" in r:
            a,b=r["grid"]
            for name in r["pins"]:
                m=re.fullmatch("([A-Z]+)([0-9]+)",name)
                if not m or m.group(1) not in list(a) or int(m.group(2))>b:raise ValueError((k,name))
        elif sorted(map(int,r["pins"]))!=list(range(1,n+1)):raise ValueError(k)
    if c["ACT88760"]["pins"]["D6"]!="SCL" or c["LP5"]["pins"]["G12"]!="CA6_A":raise ValueError("orientation")
    SOURCE.mkdir(exist_ok=True)
    reports=dossier()
    out=SOURCE/DEST.name
    (SOURCE/"reference_review.json").write_text(json.dumps(reports,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
    out.write_text(json.dumps(c,ensure_ascii=False,indent=1)+"\n",encoding="utf8",newline="\n")
    print({k:len(t.get("pins",{})) for k,t in c.items()})
    print(Counter(c["EMMC"]["pins"].values()))
    if DEST.is_file():
        if json.loads(DEST.read_text("utf8"))!=json.loads(out.read_text("utf8")):raise ValueError("package snapshot is stale")
        print("matching",hashlib.sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    build()
