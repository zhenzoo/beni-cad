from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad'))
from axis_ratio import *
import numpy as np,json
from shapely import Polygon
from shapely.affinity import rotate,translate
def check():
    if (ZS+ZR)%N or ZS+2*ZP!=ZR:raise ValueError(gear_data())
    sun=Polygon(outline(ZS))
    tooth=Polygon(outline(ZP))
    cut=Polygon(outline(ZR,True,math.pi/ZR))
    if not all(q.is_valid for q in [sun,tooth,cut]):raise ValueError("open involute")
    def roll(o,a):return rotate(o,a,origin=(0,0),use_radians=True)
    def pair(t,idx,phase=0.):
        a,theta=planet_angles(idx)
        reg=register(t)
        x,y=xy(a+t,CENTER)
        s=roll(sun,reg['knee_motor'])
        planet=translate(roll(tooth,theta+phase+reg['planet_own']),x,y)
        return s,planet
    rows=[]
    for i in range(N):
        for t in np.linspace(-.5,.5,97)*math.tau/ZR:
            a,b=pair(float(t),i)
            c,d=a.intersection(b).area,b.difference(cut).area
            if max(c,d)>1.e-8:raise ValueError((i,t,c,d))
            rows.append((i,math.degrees(t),a.distance(b),cut.boundary.distance(b)))
    a,b=pair(0.,0,math.pi/ZP)
    defect=[float(a.intersection(b).area),float(b.difference(cut).area)]
    if min(defect)<.2:raise ValueError(defect)
    flank=2*CENTER*math.sin(math.pi/N)-(ZP+2)*M
    p=math.pi*M*math.cos(ALPHA)
    def contact(n,inner=False):
        r,b,lo,hi,_=parameters(n,inner)
        s=math.sqrt((lo if inner else hi)**2-b**2)-r*math.sin(ALPHA)
        return -s if inner else s
    ratios=[(contact(ZP)+contact(n,k))/p for n,k in [(ZS,False),(ZR,True)]]
    if min(ratios)<1 or flank<.1:raise ValueError((ratios,flank))
    return dict(design=gear_data(),min_transverse_gap_mm=np.array(rows).min(axis=0)[2:].tolist(),planet_tip_gap_mm=flank,ratio=ratios,
         half_tooth_error_area_mm2=defect,samples=rows,rationale="One repeat interval of the carrier relative to the 80-tooth annulus. Rotation of the sun relative to the carrier traverses one sun pitch simultaneously. Rigid nominal teeth in the transverse plane only.")
if __name__=="__main__":
    out=check()
    parent=Path(__file__).resolve().parents[1]/"deliveries/video1_frames/engineering"/sys.argv[1]
    parent.mkdir(exist_ok=True)
    (parent/"mesh_fit.json").write_text(json.dumps(out,indent=1),"utf8")
    print({k:m for k,m in out.items() if k not in ("samples","rationale")})
