import json,sys,hashlib
from pathlib import Path
import FreeCAD as App
import Part
root=Path(__file__).resolve().parents[1]
source=root/'cad/beni_assembly.FCStd'
doc=App.openDocument(str(source))
parts=json.loads((root/'web/assets/models/parts_manifest.json').read_text(encoding='utf8'))['parts']
def shape(k):
    return doc.getObject(k).Shape
tests={}
def pair(a,b):
    A,B=shape(a),shape(b)
    tests[a+'/'+b]=round(A.common(B).Volume,6)
for a,b in [('Head_microSD_Card','Head_microSD_Socket'),('Head_microSD_Card','Head_Lower_Shell'),('Head_PDM_Packages','Head_Upper_Shell'),('Head_PDM_Mic_Array_PCB','Head_Upper_Shell'),('Head_microSD_Socket','Head_Lower_Shell'),('Conn_X5_B2B_USB3','Conn_A350_B2B_USB3')]:
    pair(a,b)
for tag in ('_Left','_Right'):
    for a,b in [('Thigh_Fairing','Thigh_Outer_Shell'),('Thigh_Fairing','Thigh_Service_Cover'),('Leg_ESC_SMD_Packages','Thigh_Service_Cover'),('Wheel_StarSpline_Clutch','Wheel_Hub_Bearing_Races'),('Wheel_StarSpline_Clutch','Wheel_Hub_Rotor_Magnets'),('Wheel_StarSpline_Clutch','Wheel_Hub_Shaft'),('Wheel_Hub_Stator_Core','Wheel_Hub_Bearing_Races')]:
        pair(a+tag,b+tag)
def bore(p,r,h,v):
    test=Part.makeCylinder(r,h,App.Vector(*p),App.Vector(*v))
    return round(sum(test.common(shape(n)).Volume for n in ['Head_Upper_Shell','Head_Lower_Shell']),6)
acoustic=[bore((4,y,52.5),.43,9,(0,0,1)) for y in (-9,0,9)]
optical=bore((43.9,0,32),3,18,(1,0,0))
bad=[p['id'] for p in parts if not shape(p['id']).isValid() or abs(shape(p['id']).Volume-p['volume_mm3'])>.11]
wrong=shape('Head_microSD_Card').copy()
wrong.translate(App.Vector(1.5,0,0))
fault=wrong.common(shape('Head_microSD_Socket')).Volume
report=dict(source=hashlib.sha256(source.read_bytes()).hexdigest(),checked=len(parts),invalid=bad,penetration_mm3=tests,blocked_acoustic_mm3=acoustic,blocked_optical_axis_mm3=optical,blocked_negative_mm3=bore((6,0,52.5),.43,9,(0,0,1)),card_overtravel_negative_mm3=round(fault,5))
report['clear']=not bad and max(list(tests.values())+acoustic+[optical])<.001 and report['blocked_negative_mm3']>.1 and fault>1
(root/'docs/beni_fit.json').write_text(json.dumps(report,indent=2))
print({k:v for k,v in tests.items() if v>.001},acoustic,optical,bad,fault,report['clear'])
sys.exit(0 if report['clear'] else 1)
