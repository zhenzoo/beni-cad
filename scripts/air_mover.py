from secondary_cad import *
from blower_path import POLES,RADIUS,TURNS,BEND,X0,Y0,path,local
from head_card import rim,offset,turned
from head_fixture import wire,chain_length

def finish_tag(deck,motion,card,source):
    r=deck.reg.items[-1]
    o=deck.doc.getObject(r["id"])
    r.update(motion=motion,card=card,evidence=source,top_module="Mod_05_Head_And_Gimbal")
    o.KinematicGroup=motion
    o.Board=card
    o.EvidenceSource=source

def aerial(deck):
    rails=[]
    bond=[]
    feet=[]
    top=96.25
    outside=82.92
    reach=top-outside-.18
    for x in (25.719,34.681):
        for y in (-15.42,15.42):
            h=outside+.18
            r=1.437
            draft=math.radians(.77)
            body=Part.makeCone(r,r+reach*math.tan(draft),reach,V(x,y,h),Z)
            bore=Part.makeCone(.798,.604,reach-.722,V(x,y,h-.001),Z)
            base=body.cut(bore)
            rails.append(base)
            bond.append(rim(x,y,1.408,.873,outside,h))
            feet.append(dict(post=[x,y,h],angle_deg=.77,wall_mm=.639))
    source="Support between the dorsal shell underside and the ranging card mask. Four moulded risers, bond choice, strength and RF margin inferred."
    deck.feature("Head_Ranging_Posts","测向板四点薄壁柱","PC_ABS_WHITE",rails,targets=["Head_Cowl_Dorsal","Head_Ranging_Adhesive"],local=False,
       process="上壳一体拔模，内孔减胶",joint_type="fixed",detail=dict(supports=feet,crown_z=top))
    finish_tag(deck,"cowl_upper","UWB",source)
    deck.feature("Head_Ranging_Adhesive","测向板四处环胶","BOND_FILM",bond,targets=["Head_Ranging_Posts","PCB_UWB_Mask_F"],local=False,
       process="局部压敏胶环贴合",joint_type="adhesive_bonded",detail=dict(area_mm2=sum(q.Volume for q in bond)/.18,thickness=.18))
    finish_tag(deck,"card_UWB","UWB",source)

def stator(deck):
    z0,z1=76.946,79.388
    x,y=X0,Y0
    stock=rim(x,y,1.445,1.171,z0,z1)
    tooth=box(1.396,-.192,z0,2.703,.192,z1)
    shoe=rim(0.,0.,2.798,2.593,z0,z1)
    ix=math.tan(math.radians(24.))
    clip=profile([(0.,0.),(3.5,-ix*3.5),(3.5,ix*3.5)],z0-.19,z1-z0+.38)
    shoe=shoe.common(clip)
    tooth=tooth.fuse(shoe).removeSplitter()
    core=stock.multiFuse([offset(turned(tooth,a),x,y) for a in POLES]).removeSplitter()
    fins=[]
    for a in POLES:
        base=box(1.491,-.253,z0-.064,2.529,.253,z1+.064)
        bore=box(1.412,-.192,z0,2.63,.192,z1)
        fins.append(offset(turned(base.cut(bore),a),x,y))
    source="Proposed single-phase four-pole radial stator, series winding and outer magnetic ring. No manufacturer winding data, current or temperature rating."
    deck.feature("Head_FanYoke","风机四极硅钢叠片","SILICON_STEEL",core,targets=["Head_FanSleeve"],local=False,process="叠铆及压装",joint_type="press_fit",detail=dict(poles=4,yoke_radius=2.798,magnet_inner_radius=2.972))
    finish_tag(deck,"head_blower","Fan",source)
    deck.feature("Head_FanBobbins","绕线齿绝缘套","LCP_SOCKET",fins,targets=["Head_FanYoke"],local=False,process="嵌件注塑",joint_type="fixed")
    finish_tag(deck,"head_blower","Fan",source)
    trail=path()
    turn=wire(trail,RADIUS,BEND)
    length=float(chain_length(trail,BEND))
    target=math.pi*RADIUS**2*length
    print("coil",turn.Volume,target,turn.isValid(),flush=True)
    if abs(turn.Volume-target)>.0005 or len(turn.Solids)!=1 or not turn.isValid():raise ValueError("winding")
    deck.feature("Head_FanWinding","四极反向串绕线圈","COPPER_COIL",turn,targets=["Head_FanBobbins","Head_FanWeld"],local=False,process="漆包铜线绕制浸渍，线尾焊接",joint_type="fixed",
       detail=dict(turns_per_pole=TURNS,number_of_poles=4,copper_diameter=RADIUS*2,path_mm=trail,bend_mm=BEND,wire_mm=length,ohms_at_20=1.724e-5*length/(math.pi*RADIUS**2)))
    finish_tag(deck,"head_blower","Fan",source)
    deck.doc.getObject("Head_FanWinding").MountingTargets=["Head_FanBobbins","Head_FanWeld"]
    deck.reg.items[-1]["mating_targets"]=["Head_FanBobbins","Head_FanWeld"]
def generate(run):
    start=time.monotonic()
    doc,root,reg=newdoc()
    c=get(DRAW/"Fan.json")
    tower=Plate(doc,reg,group(doc,"Head_Housing",root),c)
    aerial(tower)
    deck=Plate(doc,reg,group(doc,"Head_Interconnects",root),c)
    stator(deck)
    finish(doc,reg.items,dict(boards={},board_count=0),run,{},set(),start)
    dump(WORK/run/"replacement.json",[q["id"] for q in reg.items if q["id"] in PRIOR])
if __name__=="__main__":generate(sys.argv[1])
