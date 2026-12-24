from candidate_mesh import WORK,polygons
from shop import Part,App
import numpy as np
import sys
folder=WORK/sys.argv[1]
bank={}
for f in sorted(folder.glob("*.brep")):
 if f.stem in ("bay","upper","skin") or f.stem.endswith("_raw"):continue
 p=Part.read(str(f))
 vertices,index,_=polygons(p,f.stem,True)
 print(f.name,len(vertices),len(index),p.isValid(),flush=True)
 bank[f.stem+"_v"]=vertices
 bank[f.stem+"_f"]=index
np.savez(folder/"diagnosis.npz",**bank)
