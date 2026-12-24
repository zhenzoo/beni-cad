from cranial_fit import *
import sys,math
from kinematics import DRIVE
from collections import Counter

BOX=(0.,0.,0.)

def plate(pos,dims):
    return mf.Manifold.cube(tuple(dims),True).translate(tuple(pos))

def phase(tags):
    groups=["trunk02","seat01"]+tags
    keep=lambda k:not (k.endswith("_Right") or k.endswith("_Left") or k=="Fastener_Yaw_4" or k.startswith(("PDB_R","PDB_C","PDB_L","PDB_U","PDB_V","PDB_S","PDB_D")))
    bank,points,owners,rows,sha=take(groups,keep)
    keys=[k for k,(m,l,h) in bank.items() if l[0]<23 and h[0]>-34.5 and l[1]<25 and h[1]>-25 and l[2]<47 and h[2]>21]
    issues=flood(bank,points,keys)
    print("targets",len(keys),issues,flush=True)
    for pos,dim in [((-6.5,0.,32.5),(38.8,32.,5.6)),((-6.5,0.,31.74),(38.8,32.,1.)),((-6.5,0.,30.2),(38.8,32.,2.)),((-6.5,0.,27.9),(38.8,32.,2.)),((0.,0.,38.),(14.,13.,13.))]:
        box=plate(pos,dim)
        hits=[]
        for k in keys:
            if bank[k][0] is None:continue
            common=bank[k][0]^box
            if common.status()!=mf.Error.NoError:raise KeyError(k)
            if common.volume()>1.e-5:hits.append([k,round(common.volume(),3),np.array(common.bounding_box()).round(2).tolist()])
        print(pos,len(hits),hits[:12],flush=True)
    for key in ["Gimbal_In_VM","Gimbal_In_A","Neck_Wire_Grommet"]:
        print(key,str(rows[key].get("detail"))[:341])
if __name__=="__main__":phase(sys.argv[1:])
