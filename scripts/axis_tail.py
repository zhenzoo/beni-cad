from rig_pair import *
from build_module import group
from leg_loom import rewrite,connect,knee_vias
from cable_routes import hip_power
from shop import Assembly,cylinder,compound,span,smooth_sides
from leg_power import STATIONS
from params import HIP_Y

def terminals(a,role,paths,motion,mates,title):
    p=[v[-1] for v in paths.values()]
    sg=-1 if role=="Hip" else 1
    d=role+"_Phase_"
    copper=[]
    for net,(x,y,z) in zip("UVW",p):
        e,f=sorted((y,y+.224*sg))
        copper.append(cylinder(x,z,.485,e,f))
    rewrite(a,d+"Tabs",compound(copper),title+"三相压接端子","CU_ED",motion,"漆包线去漆后焊接并压入绝缘托",[d+k for k in paths],{"circuits":list(paths),"wire_junction":p,"interface":"Termination plane only. Winding bridges not connected."})
    x,y,z=p[0]
    e,f=sorted((y+.224*sg,y+.372*sg))
    base=span((x,z),(p[-1][0],p[-1][2]),.735,.735,e,f)
    rewrite(a,d+"Insulator",base,title+"端子绝缘托","PCB_GLASS",motion,"F4 玻纤隔离片定位于定子端面",[d+"Tabs",mates[-1]],joint="adhesive_bonded")
    connect(a,d,paths,motion,mates[:-1]+[d+"Tabs"],title+"三相线",1.62)

def build(job):
    t=time.monotonic()
    d=App.newDocument("Beni_Winding_Contacts")
    base=group(d,"Beni_Assembly")
    hip=group(d,"Mod_06_Central_Hip_Motor_Module",base)
    reg=PartRegistry(d)
    for s,sign in (("Left",1),("Right",-1)):
        gr=group(d,s+"_Thigh_"+s[0]+"1",base)
        c=Assembly(reg,hip,s,sign)
        a=Assembly(reg,gr,s,sign)
        ph=hip_power()
        for net,pts in ph.items():
            x,_,z=pts[-2]
            pts[-1]=(x,18.190,z)
        terminals(c,"Hip",ph,"base",["Hip_ESC_Interfaces","Hip_Drive_Winding"],"髋关节")
        bits,_=knee_vias(a)
        k=STATIONS["Knee"][1]
        knee={n:[(x,k,z),(x,13.107-HIP_Y,z)] for n,(x,z) in zip("UVW",bits)}
        terminals(a,"Knee",knee,"thigh",["Knee_ESC_Interfaces","Hip_Crown_Gland","Knee_Motor_Copper_Stator"],"膝关节")
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),t)

if __name__=="__main__":build(sys.argv[1])
