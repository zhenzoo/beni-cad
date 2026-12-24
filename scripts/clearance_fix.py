from secondary_cad import *
from torso_port_flex import braid,OUTSIDE,CORE,ORDER

def remake(reg,g,old,shape,spec):
    k=old["id"]
    o=reg.add_part(g,k,shape,old["zh_name"],old["subsystem"],old["material_key"],old["mount"],old["spec_anchor"],explode=tuple(old["explode"]),mating_targets=old["mating_targets"],joint_type=old["joint_type"],ref_ids=old["ref_ids"])
    q=reg.items[-1]
    if o.Name!=k or not q["valid"]:raise ValueError(k)
    q.update(motion=old["motion"],confidence=old["confidence"],evidence=old["evidence"],detail=spec,top_module=old["top_module"])
    for name,value,type_ in [("KinematicGroup",q["motion"],"String"),("MountingTargets",old["mating_targets"],"StringList"),("EvidenceSource",old["evidence"],"String")]:
        if name not in o.PropertiesList:o.addProperty("App::Property"+type_,name,"Engineering")
        setattr(o,name,value)
    return o

def cables(doc,root,reg):
    g=group(doc,"Mod_04_Torso_Power_Electronics",root)
    for j,role in enumerate(ORDER):
        a="Gimbal_In_"+role
        b="Gimbal_In_Sheath_"+role
        path=PRIOR[a]["detail"]["guide"]
        x,y,z=path[-1]
        h=path[4][2]
        offset=-6.872
        pts=path[:5]+[[-30.104,offset,h],[-23.476-j*1.529,offset,h+.312],
             [x,offset,h+5.214],[x,offset,20.38],[x,y+(path[-2][1]-y)*3.5/(z-path[-2][2]),z-3.5],path[-1]]
        core,cover,l=braid(pts,OUTSIDE[role],CORE[role])
        for k,p in [(a,core),(b,cover)]:
            remake(reg,g,PRIOR[k],p,dict(net=role,guide=pts,length_mm=l,core_diameter=2*CORE[role],outside_diameter=2*OUTSIDE[role]))
def generate(run):
    start=time.monotonic()
    doc,root,reg=newdoc()
    cables(doc,root,reg)
    finish(doc,reg.items,dict(boards={},board_count=0),run,{},set(),start)
    dump(WORK/run/"replacement.json",[q["id"] for q in reg.items])
if __name__=="__main__":generate(sys.argv[1])
