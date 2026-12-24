from circuit_synth import circuit, Component, Net
from circuit_synth.kicad.sch_gen import schematic_writer
from pathlib import Path
import sys

mode = sys.argv[1]

def local_log(name,*args,**kwargs):
    return open(Path.cwd()/"circuit_synth_debug.log" if name=="/tmp/circuit_synth_debug.log" else name,*args,**kwargs)


schematic_writer.open=local_log


@circuit(name="SensePilot")
def sense():
    gnd,cc1,cc2,bus=(Net(i) for i in ("GND","CC1","CC2","VBUS"))
    for index,net in enumerate((cc1,cc2,bus,gnd),1):
        point=Component(symbol="BeniPrototype:TP",ref=f"TP{index}",value=f"TP{index}",footprint="BeniPrototype:TP_100")
        point[1]+=net
    for index,net in enumerate((cc1,None if mode=="open" else cc2,bus,bus),1):
        name,value,pkg=(("R1","5k1","R_0805_R"),("R2","5k1","R_0805"),("R3","2000" if mode=="value" else "1000","R_1206"),("C1","2u2","C_0805"))[index-1]
        kind="capacitor" if name=="C1" else "resistor"
        item=Component(symbol=f"BeniPrototype:{kind}_{pkg}",ref=name,value=value,footprint=f"BeniPrototype:{pkg}")
        if net is not None:
            item[1]+=net
        item[2]+=gnd

if __name__=="__main__":
    circuit=sense()
    circuit.generate_kicad_netlist("input.net")
    result=circuit.generate_kicad_project("SensePilot",generate_pcb=False,update_source_refs=False)
    if not result.get("success"):
        raise RuntimeError(result.get("error"))
