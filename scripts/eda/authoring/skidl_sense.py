import os
from pathlib import Path
import sys

from skidl import ERC, KICAD10, Net, Part, generate_netlist, generate_pcb, generate_xml, lib_search_paths


def build(mode):
    source = Path(os.environ["KICAD10_SYMBOL_DIR"])
    lib_search_paths[KICAD10] = [str(source)]
    nets = {key:Net(key) for key in ("GND","CC1","CC2","VBUS")}
    for i, net in enumerate(("CC1","CC2","VBUS","GND"),1):
        ref = f"TP{i}"
        point = Part("BeniPrototype","TP",ref=ref,value=ref,footprint="BeniPrototype:TP_100",tag=ref,tool=KICAD10)
        point[1] += nets[net]
    parts = [("R1","5k1","R_0805_R","CC1"),("R2","5k1","R_0805","CC2"),
             ("R3","2000" if mode=="value" else "1000","R_1206","VBUS"),("C1","2u2","C_0805","VBUS")]
    for ref, value, package, net in parts:
        symbol = ("resistor_" if ref[0]=="R" else "capacitor_")+package
        part = Part("BeniPrototype",symbol,ref=ref,value=value,footprint="BeniPrototype:"+package,tag=ref,tool=KICAD10)
        if mode!="open" or ref!="R2":
            part[1] += nets[net]
        part[2] += nets["GND"]
    ERC()
    generate_xml(file_="pilot.xml",tool=KICAD10)
    generate_netlist(file_="pilot.net",tool=KICAD10,do_backup=False)
    if mode=="pcb":
        generate_pcb(file_="pilot.kicad_pcb",fp_libs=[str(source)],tool=KICAD10,do_backup=False)


if __name__=="__main__":
    build(sys.argv[1])
