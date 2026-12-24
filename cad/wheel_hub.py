import math
from shop import V,X,Y,Z,O,Part,box,cylinder,ring,span,sector,compound,round_edges,smooth_sides,orient_xz,circlip,fastener,polar,fused
from industrial import arc,line,bezier,axis_round
from rotary import repeat,radial_bearing,add_bearing,d_shaft
from kinematics import L2
from shin import DATUM

CENTER=3.12
STATOR_R=19.06
SHOE=17.72
ROOT=12.04
STACK=8.73
TOOTH=3.22
WIRE=.378
PITCH=.479
TURNS=10
LAYERS=3
SLOTS=12
POLES=14
GAP=.4
MAGNET=1.35
JOURNAL=4.
BEARINGS=(-1.18,7.86)
WINDING_A=ROOT+.429
WINDING_B=WINDING_A+PITCH*TURNS
TERMINAL_Y=-3.52
BACK_IRON=STATOR_R+GAP+MAGNET
CUP_R=23.16
SOURCE="Open-Beni LW/RW. Mondo EP10 73, 88 s. kpopRC 512.72 and 521.1 s."
SCOPE="Axial location and visible envelope constrained by images. Slot/pole count, winding, seats, materials, fits and tolerances are a design hypothesis."


def round_wire(radius=WIRE/2,layers=LAYERS,step=.415,bend=.357,base=WINDING_A,turns=TURNS,pitch=PITCH,stack=STACK,tooth=TOOTH,offset=CENTER,stop_y=TERMINAL_Y,gap0=.303,tail=.73):
    if layers not in (1,2,3):raise ValueError(layers)
    t=bend/math.sqrt(2)
    stop=stop_y-offset
    x=base
    def section(n):
        gap=gap0+n*step
        return -stack/2-gap,stack/2+gap,tooth/2+gap
    y0,y1,b=section(0)
    path=[line((x,stop,-tail),(x,y0-bend,-tail)),
          arc((x,y0-bend,-tail),(x,y0-bend+t,-tail-bend+t),(x,y0,-tail-bend))]
    for j in range(layers):
        for i in range(turns):
            r=x+(-1 if j%2 else 1)*pitch
            start=-tail-bend if i==j==0 else 0.
            final=i==turns-1 and j==layers-1
            end=tail+bend if final else 0.
            path.extend([
                line((x,y0,start),(x,y0,-b+bend)),
                arc((x,y0,-b+bend),(x,y0+bend-t,-b+bend-t),(x,y0+bend,-b)),
                line((x,y0+bend,-b),(x,y1-bend,-b)),
                arc((x,y1-bend,-b),(x,y1-bend+t,-b+bend-t),(x,y1,-b+bend)),
                bezier((x,y1,-b+bend),(x,y1,-.58),(r,y1,.58),(r,y1,b-bend)),
                arc((r,y1,b-bend),(r,y1-bend+t,b-bend+t),(r,y1-bend,b))])
            if i==turns-1 and not final:
                y0,q,bt=section(j+1)
                path.append(bezier((r,y1-bend,b),(r,2.42,b),(r,-2.42,bt),(r,y0+bend,bt)))
                y1,b=q,bt
            else:path.append(line((r,y1-bend,b),(r,y0+bend,b)))
            path.extend([arc((r,y0+bend,b),(r,y0+bend-t,b-bend+t),(r,y0,b-bend)),line((r,y0,b-bend),(r,y0,end))])
            x=r
    path.extend([
         arc((x,y0,bend+tail),(x,y0-bend+t,bend+tail-t),(x,y0-bend,tail)),
         line((x,y0-bend,tail),(x,stop,tail))])
    spine=Part.Wire(path)
    prof=Part.Wire(Part.makeCircle(radius,V(base,stop,-tail),Y))
    body=spine.makePipeShell([prof],True,False)
    if not body.isValid() or len(body.Solids)!=1:raise ValueError("Open copper path")
    body.translate(Y*offset)
    return body,spine.Length


def yoke():
    a=math.pi/SLOTS
    root=ring(0,0,ROOT,10.13,-STACK/2,STACK/2)
    shoe=sector(0,0,SHOE,STATOR_R,-a*.877,a*.877,-STACK/2,STACK/2)
    stem=box(ROOT-.21,-STACK/2,-TOOTH/2,SHOE+.112,STACK/2,TOOTH/2)
    part=root.fuse(repeat(shoe.fuse(stem).removeSplitter(),SLOTS)).removeSplitter()
    part.translate(Y*CENTER)
    if len(part.Solids)!=1:
        raise RuntimeError("Disconnected stator")
    return part


def magnets():
    a=math.pi/POLES*.89
    tile=sector(0,0,STATOR_R+GAP,BACK_IRON,-a,a,CENTER-STACK*.5-.20,CENTER+STACK*.5+.20)
    p=round_edges(tile,.132,lambda e:e.BoundBox.YLength>4.)
    tile=p.makeChamfer(.066,[e for e in p.Edges if e.BoundBox.YLength<1e-5])
    return repeat(tile,POLES,start=math.pi/(POLES*2))

def shaft():
    base=d_shaft(4.999,4.39,-7.68,-3.99)
    shoulder=cylinder(0,0,4.94,-4.01,-3.68)
    seat=cylinder(0,0,JOURNAL,-3.76,11.925)
    seat=seat.cut(ring(0,0,4.25,3.74,10.375,11.095))
    seat=axis_round(seat,"Y",11.925,.18)
    shaft=fused([base,shoulder,seat])
    bore=cylinder(0,0,1.91,-8.,12.18)
    return shaft.cut(bore)


def bearing_clips():
    spacer=ring(0,0,4.816,4.01,1.32,5.36)
    bush=ring(0,0,7.985,7.08,1.32,5.36)
    clip=circlip(0,0,10.402,11.06,3.754,4.96,math.pi*.8)
    snap=circlip(0,0,-4.33,-3.71,7.06,8.21,-math.pi*.62)
    return spacer,bush,clip,snap


def rotor():
    bush=ring(0,0,8.872,8.006,-4.57,10.775)
    bush=bush.cut(ring(0,0,8.239,7.87,-4.36,-3.69))
    inner=ring(0,0,8.89,7.054,10.36,11.056)
    face=smooth_sides(ring(0,0,24.253,8.418,8.925,11.1),.115)
    step=smooth_sides(ring(0,0,24.73,23.32,8.013,11.1),.259)
    body=fused([bush,inner,face,step])
    bolts=[]
    for a in [90,210,330]:
        x,z=polar(10.31,math.radians(a))
        bolts.append(cylinder(x,z,1.107,8.77,11.42))
        x,z=polar(21.96,math.radians(a+48.))
        bolts.append(cylinder(x,z,.86,8.77,11.42))
    body=body.cut(compound(bolts))
    recess=sector(0,0,12.32,19.85,-.349,.349,8.8,9.83)
    relief=round_edges(recess,.87,lambda e:e.BoundBox.YLength>.67)
    body=body.cut(repeat(relief,6,start=math.pi/6))
    strap=smooth_sides(ring(0,0,CUP_R,BACK_IRON+.047,-2.08,8.925),.081)
    tie=fastener(21.96,0,9.56,1,1.6,2.65,1.24,.78,1.1)
    pts=repeat(tie,3,start=math.radians(138.))
    sink=repeat(cylinder(21.96,0,1.32,9.56,11.37),3,start=math.radians(138.))
    body=body.cut(sink)
    holes=repeat(cylinder(21.96,0,.808,6.75,9.27),3,start=math.radians(138.))
    strap=strap.cut(holes)
    glue=ring(0,0,BACK_IRON+.047,BACK_IRON,CENTER-STACK*.5-.2,CENTER+STACK*.5+.2)
    return body,strap,pts,glue


def support():
    root=ring(0,0,13.84,9.138,-4.77,-2.86)
    wall=ring(0,0,10.12,9.138,-3.22,7.39)
    stop=ring(0,0,10.78,9.265,-2.87,CENTER-STACK/2)
    housing=fused([root,wall,stop])
    holes=support_bores()
    sink=repeat(cylinder(11.405,0,1.571,-3.92,-2.31),3,start=math.pi/12.)
    wire_relief=span((WINDING_A-.22,-.73),(14.05,-.73),.57,.67,-4.82,-2.54)
    housing=housing.cut(holes).cut(sink).cut(repeat(wire_relief,SLOTS))
    screw=fastener(11.405,0,-3.92,1,1.6,2.50,1.385,.936,1.15)
    return housing,repeat(screw,3,start=math.pi/12.)


def support_bores():
    return repeat(cylinder(11.405,0,.834,-6.59,-2.61),3,start=math.pi/12.)


def rear():
    from industrial import meridian
    envelope=meridian([
        ((0.,-7.75),(23.50,-7.75)),
        ((23.50,-7.75),(22.60,-9.06),(19.76,-11.83),(18.19,-11.83)),
        ((18.19,-11.83),(0.,-11.83)),
        ((0.,-11.83),(0.,-7.75))])
    def split(delta):
        return cylinder(0,0,15.84+delta,-12.24,-7.48).fuse(
            span((0,12.37),(0,18.775),6.325+delta,3.754+delta,-12.24,-7.48)).removeSplitter()
    ringed=envelope.cut(split(.164))
    raw=envelope.common(split(0.))
    pocket=cylinder(0,0,15.1,-10.88,-7.53)
    interior=span((-.30,12.25),(-.09,16.50),5.56,3.42,-10.853,-7.49)
    cover=raw.cut(pocket).cut(interior)
    if not cover.isValid() or len(cover.Solids)!=1 or not ringed.isValid() or len(ringed.Solids)!=1:
        raise ValueError("Cover opening")
    return ringed,cover


def add_covers(a):
    shell,cap=rear()
    for short,model,zh,fix,mate in [
        ("Cowl",shell,"轮端内侧斜肩","定子杯背部周向粘接","Shin_Metal_Link"),
        ("Back_Cap",cap,"轮端内侧圆盖","圆盖与线槽共面收口，周边密封胶压合","Wheel_Hub_Cowl")]:
        m=model.copy()
        m.translate(Z*DATUM)
        a.add("Wheel_Hub_"+short,m,zh,"PA6_NATURAL","shin",fix,[mate],
           joint="adhesive_bonded",source=SOURCE,confidence=SCOPE,case=True)


def add_hub(a):
    def mount(key,solid,title,material,tag,how,mates,joint,detail=None,case=False):
        p=solid.copy()
        p.translate(Z*DATUM)
        a.add("Wheel_Hub_"+key,p,title,material,tag,how,
             [name[1:] if name.startswith("*") else "Wheel_Hub_"+name for name in mates],
             joint=joint,source=SOURCE,confidence=SCOPE,case=case,detail=detail or {})
    mount("Shaft",shaft(),"中空轮轴","STEEL_BEARING","shin","D 面止转，轴肩与卡簧限制轴向窜动",
          ["*Shin_Metal_Link","Front_Inner_Race","Rear_Inner_Race","Shaft_Clip"],"shaft_keyed_circlip",
          {"journal_mm":8.,"bore_mm":3.82,"flat_offset_mm":4.39,"process":"turn, grind bearing seats, machine D flat, retaining compound"})
    collar,shield,inner,outer=bearing_clips()
    mount("Journal_Spacer",collar,"内圈隔垫","STEEL_BEARING","shin","双轴承内圈间隔片",["Front_Inner_Race","Rear_Inner_Race"],"press_fit_bearing")
    mount("Cup_Spacer",shield,"外圈隔垫","STEEL_BEARING","hub","双轴承外圈间隔片",["Front_Outer_Race","Rear_Outer_Race"],"press_fit_bearing")
    mount("Shaft_Clip",inner,"轴用卡簧","SPRING_WIRE","shin","压入轴环槽，限位外端内圈",["Shaft","Front_Inner_Race"],"shaft_keyed_circlip",
          {"groove_y":[10.375,11.095],"root_radius_mm":3.74})
    mount("Cup_Clip",outer,"孔用弹性挡圈","SPRING_WIRE","hub","转杯内孔槽防脱",["Rotor_Cup","Rear_Outer_Race"],"shaft_keyed_circlip",
          {"groove_y":[-4.36,-3.69],"root_radius_mm":8.239})
    for prefix,y in zip(("Rear","Front"),BEARINGS):
        add_bearing(a,"Wheel_Hub_"+prefix,"688AVV",(0,y,DATUM),("hub","shin","hub_balls"),("Wheel_Hub_Rotor_Cup","Wheel_Hub_Shaft"))
    cup,strap,studs,glue=rotor()
    mount("Rotor_Cup",cup,"轮毂转杯与轴承座","ALU_6061","hub","三点沉头锁紧导磁环，前端与快拆盘同转",
          ["*Wheel_Quick_Plate","*Wheel_Drive_Screws","Rotor_Return","Rear_Outer_Race","Front_Outer_Race"],
          "fastener_bolted",{"bolt_circle_mm":20.62,"outer_seat_r_mm":8.006,"process":"machined and anodised, preloaded thread lock"},True)
    mount("Rotor_Return",strap,"转子导磁环","SILICON_STEEL","hub","端面三孔锁入转杯",["Rotor_Cup","Return_Screws","Adhesive"],"fastener_bolted",
          {"inner_r_mm":BACK_IRON+.047,"outer_r_mm":CUP_R})
    mount("Return_Screws",studs,"导磁环锁紧螺钉","STEEL_BEARING","hub","三颗内六角螺钉加螺纹胶",["Rotor_Cup","Rotor_Return"],"fastener_bolted",{"diameter_mm":1.6,"count":3})
    mount("Rotor_Magnets",magnets(),"弧形磁钢","MAGNET_N52","hub","沿转子内壁交替排布，工装定位固化",["Rotor_Return","Adhesive"],
          "adhesive_bonded",{"count":POLES,"inner_radius_mm":STATOR_R+GAP,"thickness_mm":MAGNET,"polarisation":"alternating radial N/S"})
    mount("Adhesive",glue,"磁钢胶层","BOND_FILM","hub","导磁环内表面定厚涂胶",["Rotor_Return","Rotor_Magnets"],"adhesive_bonded",{"radial_mm":.047})
    support_ring,screws=support()
    mount("Stator_Seat",support_ring,"定子支架","ALU_6061","shin","止口定位，底部三颗螺钉紧固，绕组末端独立让位",["*Shin_Metal_Link","Seat_Screws","Stator_Core"],
          "fastener_bolted",{"relief_count":SLOTS,"bolt_circle_mm":22.81})
    mount("Seat_Screws",screws,"定子座内六角螺钉","STEEL_BEARING","shin","沉孔紧固于小腿定子杯",["*Shin_Metal_Link","Stator_Seat"],"fastener_bolted",{"dia_mm":1.6,"length_mm":2.5,"count":3})
    mount("Stator_Core",yoke(),"轮毂定子叠片","SILICON_STEEL","shin","铁芯轴向靠肩，内径胶固在定子支架上",["Stator_Seat","Motor_Core"],"adhesive_bonded",
          {"slots":SLOTS,"stack_mm":STACK,"outer_r_mm":STATOR_R,"air_gap_mm":GAP,"process":"lamination, insulated stack"})
    winding,length=round_wire()
    mount("Motor_Core",repeat(winding,SLOTS),"轮毂连续漆包线绕组","WINDING","shin","线圈两端从背面落到相线转接板",
          ["Stator_Core","Stator_Seat"],"wound_insert",{"coils":SLOTS,"turns":TURNS*LAYERS,"layers":LAYERS,"turns_per_layer":TURNS,"conductor_d_mm":.34,"wire_d_mm":WIRE,"single_length_mm":length,"axial_end":TERMINAL_Y,
          "terminals_local":[[WINDING_A,TERMINAL_Y,-.73],[WINDING_B,TERMINAL_Y,.73]],"pitch_mm":PITCH})
    lip=ring(0,0,23.706,23.324,6.21,7.29)
    lip=lip.fuse(ring(0,0,23.41,23.282,6.33,6.65)).removeSplitter()
    mount("OilSeal",lip,"非接触防尘唇","GROMMET","shin","压装在小腿内壁，轮端留排砂间隙",["*Shin_Metal_Link","Rotor_Return"],"elastomer_seal",{"running_gap_mm":.122,"ingress_test":None})
    add_covers(a)
