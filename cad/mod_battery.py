from pack_shell import *
from pcba import FOLDER,assemble
import json


PLANE=3.75
BACK=4.75
KEY="BMS_Substrate"
BMS="TI SLUSCS4C, SLUUAV7C, SLPS489A, SLUSBU5V / Littelfuse ITV4030 / Open-INEB hardware 0x0A00"


def gauge(b,catalog):
    source=json.loads((FOLDER/"gauge_4s.json").read_text("utf8"))
    def place(key,label,mat,shape,process,detail):
        mm=shape.copy()
        mm.rotate(O,Z,-90)
        mm.translate(V(BACK,0,0))
        main=key=="Substrate"
        target=["Pack_Clamp_A","Pack_Clamp_B"] if main else [KEY]
        if key in ("S1_Key","S1_Leaf"):target=["BMS_S1"]
        if key.startswith("L") and key.endswith("Chip"):target=["BMS_"+key.split("_")[0]]
        b.put("BMS_"+key,mm,label,mat,process,target,"clamped" if main else "soldered",evidence=BMS,
                 scope=source["status"],detail=detail)
    assemble(source,place)
    catalog.boards[KEY]=dict(board_id=KEY,plane="YZ",origin_mm=list(ORIGIN+V(BACK,0,0)),
             axes=[(0,-1,0),(0,0,1),(-1,0,0)],motion="pack",thickness_mm=BACK-PLANE,theme="satin_green",
             pads=source["pads"],vias=source["vias"],routes=source["routes"],copper=source["copper"],
             components=source["parts"],stack_copper=source["layers"],dielectric=source["stack_daylight"],
             sources=source["sources"],status=source["status"],pin_order=source["pin_order"])


def interior(b,catalog):
    from pack_bus import bus
    gauge(b,catalog)
    bus(b)
    install_cells(b)


def install_cells(b):
    from pack_support import cells,protection
    cells(b)
    protection(b)


def build_battery_pack(reg,battery_group,pcb_catalog):
    b=Pack(reg,battery_group)
    external(b)
    interior(b,pcb_catalog)
