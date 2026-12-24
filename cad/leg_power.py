import math
import json
from pathlib import Path
from functools import lru_cache
from shop import Part,V,X,Y,Z,O,Assembly,cylinder,ring,section,box,span,compound,round_edges,smooth_sides
from kinematics import L2,DRIVE
from params import HIP_Y

FILE=Path(__file__).resolve().parent/"mfg_parts"/"foc_8316.json"
SOURCE="kpopRC 478, 504–512 s; Open-INEB device addresses; TI SLVSF16B and SLLSEY3E; ST DS12589"
LIMIT="Distributed drive concept. Circuit, component selection and PCB locations not claimed as factory layout."
WHEEL_BACK=-8.02
STATIONS={"Hip":(19.6,3.56,-8.68),"Knee":(0.,8.65-HIP_Y,0.),"Wheel":(0.,WHEEL_BACK,-L2)}


def circle(x,z,r,y):
    return Part.Wire(Part.makeCircle(r,V(x,y,z),Y))


def perimeter(points,y):
    pts=[V(x,y,z) for x,z in points]
    return Part.makePolygon(pts+[pts[0]])


def panel(outline,holes,t):
    if not holes:return Part.Face(outline).extrude(Y*t)
    return Part.makeFace([outline]+holes,"Part::FaceMakerBullseye").extrude(Y*t)


def block(x,z,w,h,y0,y1):
    return box(x-w/2,y0,z-h/2,x+w/2,y1,z+h/2)


def land(p,delta=0.):
    x,z,a,b=p["x"],p["y"],p["w"]/2+delta,p["h"]/2+delta
    return [(x-a,z-b),(x+a,z-b),(x+a,z+b),(x-a,z+b)]


@lru_cache(4)
def board(side=""):
    path=FILE if not side else FILE.with_name("foc_8323_"+side.lower()+".json")
    return json.loads(path.read_text(encoding="utf8"))


def via_glass(b,depth,t,knee=False):
    holes=[circle(p["x"],p["y"],p["drill"]*.5,depth) for p in b["vias"]]
    if knee:holes.extend(circle(x,11.84,.327,depth) for x in (1.98,.20,-1.94))
    return panel(circle(0,0,b["radius"],depth),holes,t)


@lru_cache(4)
def artwork(side=""):
    b=board(side)
    result={}
    def record(k,label,mat,shape,process,detail):
        if k in result:raise ValueError(("Duplicate reference",k))
        if not shape.isValid():raise ValueError(("Esc invalid",k))
        result[k]=(label,mat,shape,process,detail)
    y=-b["thickness"]+.024
    glass=[]
    pillars=[]
    for l,t in enumerate(b["layers"]):
        pieces=[]
        nets=[]
        for p in b["copper"]:
            if p['layer']!=l:continue
            s=panel(perimeter(p["boundary"],y),[perimeter(q,y) for q in p["cutouts"]],t)
            if not s.isValid():raise ValueError(("Bad copper",l,p["net"],p["boundary"][:2]))
            pieces.append(s)
            nets.append(p["net"])
        record("L"+str(l+1),"第"+str(l+1)+"层铜路","CU_ED",compound(pieces),"铜箔蚀刻",dict(layer=l+1,thickness_mm=t,net_to_solid=nets))
        y+=t
        if l+1==len(b["layers"]):break
        sep=b["stack_daylight"][l]
        glass.append(via_glass(b,y,sep))
        pillars.extend(cylinder(p["x"],p["y"],p["drill"]/2,y,y+sep) for p in b["vias"])
        y+=sep
    if abs(y+.024)>1e-6:raise ValueError(y)
    record("Substrate","六层电调板芯与半固化片","PCB_GLASS",compound(glass),"Tg170 FR-4 同轴压合，导热胶固定",
           dict(outer_r=b["radius"],finished_thickness=b["thickness"],dielectric=b["stack_daylight"]))
    record("Posts","铜填孔","CU_ED",compound(pillars),"填孔电镀并磨平",dict(count=len(b["vias"]),hole_mm=b["vias"][0]["drill"]))
    mask=[perimeter(land(q,.034),-.76) for q in b["pads"]]
    mask_part=panel(circle(0,0,b["radius"],-.76),mask,.024)
    record("Mask","双面感光阻焊","SOLDER_GREEN",compound([mask_part,cylinder(0,0,b["radius"],-.024,0)]),
           "焊盘开窗，曝光显影固化",dict(expansion=.034,base=.024))
    fins=[];tips=[];fillets=[]
    for p in b["pads"]:
        if p["kind"] in ("power","phase","test","data","sensor"):
            fins.append(section(land(p),-.744,-.736))
            continue
        fillets.append(section(land(p,-.009),-.83,-.736))
        if p['ref'].startswith(("U","Q")):
            tips.append(section(land(p,-.026),-.896,-.83))
    record("Joints","回流锡层","SAC305",compound(fillets),"分区印锡，氮气回流",dict(nominal_height_mm=.094,sites=len(fillets)))
    record("Interfaces","相线、电源、通讯与测试焊盘","ENIG",compound(fins),"焊盘镍金表面处理",dict(thickness_mm=.008))
    record("IC_Pins","芯片端子与散热焊盘","TIN_PLATE",compound(tips),"QFN 底部焊端",dict(count=len(tips)))
    term=[]
    for p in b["parts"]:
        x,z,a,h,t=[p[k] for k in ("u","v","du","dv","height")]
        k=p["ref"][0]
        mat={"C":"SMD_MLCC","L":"FERRITE_MN","R":"METAL_FILM","U":"IC_PACKAGE","Q":"IC_PACKAGE","D":"IC_PACKAGE"}[k]
        if k in ("U","Q"):
            model=block(x,z,a,h,-.83-t,-.896)
            model=round_edges(model,.086,lambda e:e.BoundBox.YLength>.2)
            sign=1 if p["angle"]==0 else -1
            dir_x=sign*(-1 if side=="Right" else 1)
            ref_z=-sign if k=="Q" else sign
            model=model.cut(cylinder(x-dir_x*(a/2-.45),z+ref_z*(h/2-.45),.155,-.89-t,-.769-t))
        else:
            d=.218 if k=="L" else min(a,h)*.26
            dy=.048
            vertical=p["angle"]==90
            da,db=(0.,d) if vertical else (d,0.)
            model=block(x,z,a-2*da,h-2*db,-.83-t+dy,-.83-dy)
            if k=="L":model=round_edges(model,.19,lambda e:e.BoundBox.YLength>.5)
            for sign in (-1,1):
                px=x+sign*(a-d)/2 if not vertical else x
                pz=z+sign*(h-d)/2 if vertical else z
                term.append(block(px,pz,a if vertical else d,d if vertical else h,-.83-t,-.83))
        record("Coil_L1" if k=="L" else p['ref'],p["label"]+" "+p['pkg'],mat,model,"SMT 回流焊",p)
    record("End_Caps","贴片元件镀锡端帽","TIN_PLATE",compound(term),"镍底镀锡",dict(ends=len(term)))
    return result


def place(a,role,cn,motion,mate,catalog,alternate=False):
    side=a.label if alternate else ""
    b=board(side)
    x,y,z=STATIONS[role]
    origin=V(x,y,z)
    key=role+"_ESC_"
    main=key+"Substrate"
    def add(k,obj,title,mat,method,mates,info,fix="soldered"):
        a.add(key+k,obj,cn+title,mat,motion,method,mates,load=False,spec="compute_elec",kind="electronics",
              joint=fix,source=SOURCE+" / "+", ".join(b["sources"]) if alternate else SOURCE,confidence=LIMIT,detail=info,out=(0,-20,0))
    key_id=a.full(main)
    catalog.boards[key_id]=dict(board_id=key_id,plane="XZ",origin_local_mm=[x,a.sign*y,z],
          y_sign=-a.sign,motion=motion,radius_mm=b["radius"],thickness_mm=b["thickness"],
          registers=role,pads=b["pads"],vias=b["vias"],routes=b["routes"],copper=b["copper"],
          components=b["parts"],theme="satin_green",stack_copper=b["layers"],dielectric=b["stack_daylight"],
          sources=b["sources"],mount=mate,controller_address={"Wheel":"0x0202","Knee":"0x0201","Hip":"0x0200"}[role],status=LIMIT)
    for k,(title,mat,shape,method,info) in artwork(side).items():
        if role!="Wheel" and k=="R7":continue
        m=shape.copy()
        if role=="Knee" and alternate and k in ("Substrate","Mask"):
            if k=="Substrate":
                zeta=-b["thickness"]+.024
                sheets=[]
                for t,sep in zip(b["layers"],b["stack_daylight"]):
                    zeta+=t
                    sheets.append(via_glass(b,zeta,sep,True))
                    zeta+=sep
                m=compound(sheets)
            else:
                top=panel(circle(0,0,b["radius"],-.024),[circle(x,11.84,.327,-.024) for x in (1.98,.20,-1.94)],.024)
                m=compound([min(m.Solids,key=lambda x:x.BoundBox.YMin),top])
        m.translate(origin)
        mates=[key+"Bond"] if k=="Substrate" else [main]
        add(k,m,title,mat,method,mates,info,"adhesive_bonded" if k=="Substrate" else "soldered")
    if role=="Wheel":
        pad=ring(0.,z,13.3,5.42,y,-7.75)
    elif role=="Knee":
        pad=compound(cylinder(8.45*math.cos(q),8.45*math.sin(q),1.14,y,10.-HIP_Y) for q in [0.,math.pi,math.pi*1.5])
    else:
        pad=block(x+3.,z-3.,12.,12.,y,y+.36)
    add("Bond",pad,"绝缘导热胶垫","TIM_PAD","背胶定位，铜面朝热沉",[main,mate],{"adhesive":True},"adhesive_bonded")


def populate(a,s,catalog):
    g=a.reg.doc.getObject("Mod_06_Central_Hip_Motor_Module")
    inner=Assembly(a.reg,g,a.label,a.sign)
    place(s,"Wheel","轮端","shin","Shin_Metal_Link",catalog)
    place(a,"Knee","膝关节","thigh","Hip_Crown",catalog)
    place(inner,"Hip","髋关节","base","/Central_Hip_Motor_Bracket",catalog)
