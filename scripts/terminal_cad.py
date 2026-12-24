from pose_members import *
from shop import cylinder
def terminals(job):
    t0=time.monotonic()
    prior=catalog()[0]
    doc,root,reg=newdoc()
    groups={}
    bank=get(AS_BUILT/"leads_neutral.json")
    if bank["angle"]!=STAND_HIP:raise ValueError("neutral")
    def emit(k,shape,fields,links=None):
        r=prior[k][1]
        p=r["parent_group"]
        if links:r=dict(r,mating_targets=links,motion="knee_feed",mount="四路剥线端垂直入板，锡柱连接背面铜盘")
        if p not in groups:groups[p]=group(doc,p,root)
        remake(reg,groups[p],r,shape,dict(r["detail"],**fields))
        print(k,round(shape.Volume,6),round(time.monotonic()-t0,2),flush=True)
    test={}
    for side in MIRROR:
        joints=[]
        links=["Knee_ESC_Interfaces_"+side]
        for net,ctrl in bank["curves"][side].items():
            base="Knee_Drop_"+net+"_"
            k=base+side
            core,jacket,q=lead(prior[k][1],ctrl)
            q["form"]=bank["versions"][side]
            q["design_length_mm"]=prior[k][1]["detail"]["length_mm"]
            x,y,z=ctrl[-1]
            solder=cylinder(x,z,CORE[net]*.954,7.35,7.906)
            if side=="Right":solder=solder.mirror(O,Y)
            if abs(abs(y)-7.35)>.000001:raise ValueError("terminal height")
            distance=core.distToShape(solder)[0]
            collision=abs(core.common(solder).Volume)+abs(jacket.common(solder).Volume)
            if distance>1.e-6 or collision>1.e-6:raise ValueError((k,distance,collision))
            joints.append(solder)
            links.append(k)
            test[k]=dict(common_mm3=collision,contact_gap_mm=distance)
            emit(k,core,q)
            emit(base+"Cover_"+side,jacket,q)
        emit("Knee_Drop_Solder_"+side,compound(joints),dict(net_to_solid=list(bank["curves"][side]),column_mm=.556),links)
    finish(doc,reg.items,dict(boards={},board_count=0),job,{},set(),t0)
    dump(WORK/job/"replacement.json",[r["id"] for r in reg.items])
    dump(WORK/job/"electrical.json",dict(evidence=bank["versions"],splices=test))
if __name__=="__main__":terminals(sys.argv[1])
