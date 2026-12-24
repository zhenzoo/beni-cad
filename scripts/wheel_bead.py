from pathlib import Path
import math,json,sys,hashlib,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad'))
import FreeCAD as App
from wheel_tire import TREAD_COUNTS
from wheel_motion import TIRES
from wheel_set import SWING
root=ROOT/"deliveries/video1_frames/engineering"
def verify(job):
 p=root/job
 source=p/'assembly.FCStd'
 digest=hashlib.sha256(source.read_bytes()).hexdigest()
 if digest!=json.loads((p/'assembly.json').read_text("utf8"))["sha256"]:raise ValueError(job)
 d=App.openDocument(str(source.resolve()))
 data={"sha256":digest}
 geo=lambda k:d.getObject(k).Shape.copy()
 for i,q in enumerate(TIRES):
  a=geo(q+"Tire_Left")
  b=geo(q+"Tread_Left")
  c=geo(q+"Hub_Left")
  e=geo(q+"Tube_Left")
  f=geo(q+"Grip_A_Left")
  g=geo(q+"Grip_B_Left")

  lug=0
  tread=[]
  for n in TREAD_COUNTS[i]:
   x=b.Solids[lug]
   tread.append(round(x.common(a).Volume,7))
   lug+=n
  bb=abs(a.common(c).Volume)
  shell=abs(a.common(e).Volume)
  df=f.distToShape(g)[0]
  print(q,"ID",bb,"Tube",shell,"Tread",tread,"Gap",df)
  data[q]={"tread_prototypes_intersection_mm3":tread,"tire_rim_intersection_mm3":bb,"tube_intersection_mm3":shell,
       "grip_gap_mm":df,"tread_instances":lug,"grasp_center_clear_at_20mm_mm":40*math.sin(math.radians(SWING))-2*1.734}
  if lug!=len(b.Solids) or max(tread+[bb,shell])>.0001:raise RuntimeError(data)
 (p/'bead_fit.json').write_text(json.dumps(data,indent=1))
 App.closeDocument(d.Name)
if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("job")
 verify(parser.parse_args().job)
