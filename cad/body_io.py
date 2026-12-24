from datum_board import *
from torso_reference import CONTACT,BAT_Z
from pack_profile import CONTACT_Y
from pathlib import Path

BC_PATH=Path(__file__).resolve().parent/"mfg_parts"/"bc2.json"
BC_SOURCE="luoboyi 04,05,06; KpopRC Ds3sKpndzTA at 528.528, 531.31, 534.36; open_ineb 0503 and 0504; 05_embedded_arch"
BC_SCOPE="Measured 2D contour, headers and fasteners. Routing, footprints, internal face and circuit are hypotheses. No factory netlist."
BC_SILK="BC-2 E466435"
BC_RUN="94V-0 2620"
FACE=-1
SIDES=list(PORT_PIXELS)
PITCH=1.23
BCCONTACT=BAT_Z+CONTACT
BLADE_NAMES=("PACK","PACK","BAT_SCL","BAT_SDA","PRES","ALERT","ID","GND","GND")
BUS={"L-HIP":"L","L-KNEE":"L","R-HIP":"R","R-KNEE":"R","GIM":"H"}
ORDER=("A","B","GND","VM")
PORT_WIDTH=3.86
PORT_HEIGHT=6.12
FOILS={
    "VISION":(-10.8,-14.97,20,.5),
    "INERTIA":(11.11,-14.96,12,.5)}
SENSE01=("GND","LC+","LC-","LD+","LD-","GND","RC+","RC-","RD+","RD-","XCLK","VSYNC","I2C_D","I2C_C","RESET","3V3","3V3","GND","EN","GND")
SENSE02=("GND","IMU_MOSI","IMU_MISO","IMU_CLK","IMU_SS","IMU_IRQ","GND","3V3","3V3","GND","FSYNC","GND")
CHIPSET={
    "U1":dict(type="IP2369",source="Injoinic V1.10 pp.5–7/16/22/24",origin="open_ineb PMU 0x0504",package="QFNWB 7×7 · 60 leads and 5 EP",evidence="datasheet-derived pinout"),
    "U2":dict(type="CMS32C030",source="mcu.com.cn/Products/385; 05_embedded_arch 02",origin="third party report",
        package="CMS32C030DE32NB candidate QFN32 4×4",evidence="pin assignments unknown, no guessed MCU-to-pad routing"),
    "U3":dict(type="TPSM63603V5",source="TI SLVSFS5A, 5.1, 8.2.1.2, RDH0030A",origin="candidate 5 V supply",package="RDH"),
    "U4":dict(type="TLV75533P",source="TI TLV755P",origin="candidate 3.3 V housekeeping",package="DBV")}
PORTIONS={
    "orientation":"A is rear, B is motor side. 2D u points to the right on photo 05 and v points up. In assembled CAD, u=-Y and v=Z.",
    "source":BC_SOURCE,"scope":BC_SCOPE,
    "references":[{"file":REAR_REFERENCE,"holes":MOUNT_PIXELS,"ports":PORT_PIXELS,"blade":PIN_PIXELS,"silk":BC_SILK}],
    "known":["black mask","2+3 connector groups","lower flex pair","three retainers","power solder and cloth tape","9 contacts"],
    "uncertain":["PCB laminate schedule","MCU pin assignment","power switching and dock control","trace map","port conductors","mounted side of obscured ICs"]}


def side_name(n):
    return n.replace("-","_")


def mate(side):
    return ["RS_"+BUS[side]+"_A","RS_"+BUS[side]+"_B","GND","PACK"]


def motor_pad(side,i):
    y,z=PDB_PORTS[side]
    return -y,z+PITCH*(i-1.5)


def mount_joint(n):
    sign=1 if n.startswith("R") or n=="GIM" else -1
    y,z=PDB_PORTS[n]
    return -y-.04*sign,z,sign


def charge_tabs():
    return [(-y,BCCONTACT,q) for y,q in zip(CONTACT_Y,BLADE_NAMES)]
