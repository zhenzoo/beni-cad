from rig_pair import *
from build_module import group
from shop import Assembly
from leg_power import place,artwork,board

def run(job,s):
    t=time.monotonic()
    d=App.newDocument("Beni_Discrete_Inverter")
    base=group(d,"Beni_Assembly")
    reg=PartRegistry(d)
    pcb=PcbLayerCatalog()
    sign=1 if s=="Left" else -1
    alt=board(s)
    print(alt["layout"],s,len(alt["vias"]),flush=True)
    print("template",len(artwork(s)),time.monotonic()-t,flush=True)
    hip=group(d,"Mod_06_Central_Hip_Motor_Module",base)
    thigh=group(d,s+"_Thigh_"+s[0]+"1",base)
    shin=group(d,s+"_Shin_"+s[0]+"2",base)
    for tag,label,grp,motion,mate in [
         ("Hip","髋关节",hip,"base","/Central_Hip_Motor_Bracket"),
         ("Knee","膝关节",thigh,"thigh","Hip_Crown"),
         ("Wheel","轮端",shin,"shin","Shin_Metal_Link")]:
        a=Assembly(reg,grp,s,sign)
        place(a,tag,label,motion,mate,pcb,True)
        print(tag,len(reg.items),time.monotonic()-t,flush=True)
    finish(d,reg.items,dict(boards=pcb.boards,board_count=len(pcb.boards)),job,{},set(),t)

if __name__=="__main__":run(sys.argv[1],sys.argv[2])
