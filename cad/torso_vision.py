from body_feed import *
from torso_reference import FRONT_LENS,TIP
from torso_stage import Torso,PDB_GROUP
from dataclasses import dataclass

SIGHT="XHS luoboyi images 04 and 08, KpopRC 410–422 s. open_ineb hardware tx -0.06007 m. SC035HGS v0.8 §1.2 and Design Guide v1.0 Table 2-2."
INFER="Optomechanical reconstruction. Chip package and MIPI ball assignment from guide. Unmeasured barrel geometry, element prescription and mounts."
PINS=[
    "OTPPGM AVDD SID1 AGND",
    "LEDSTROBE TRIG AGND XSHUTDN",
    "SDA DVDD SID0 RSTM",
    "EXTCLK SCL DOGND VREFGS",
    "DOGND DVDD AVDD VREF1",
    "DVDD MD0P MD1N VREFN1",
    "MD0N MCP AGND VREFH",
    "DOVDD MCN MD1P VREFN"]
WIDTH=3.7038
HEIGHT=3.0720
DECENTRE=(.03898,-.172655)
CSP_X=58.098
ACTIVE_X=CSP_X+.315
B0=57.28
B1=CSP_X-.038
GROUP="Mod_05_Front_Perception"
GLASS=[
    (61.24,62.01,1.96,-.218,.164),(62.71,63.32,2.16,.263,.195),
    (63.67,64.23,2.20,.112,.536),(65.46,66.33,2.57,-.27,-.32),
    (67.63,68.46,3.24,.62,1.48)]


def balls():
    for row,group in enumerate(PINS):
        for n,pin in enumerate(group.split()):
            j=n*2+(1-row%2)
            name="ABCDEFGH"[row]+str(j+1)
            yield dict(pin=name,net=pin,x=(j-3.5)*.4-DECENTRE[0],y=(3.5-row)*.3-DECENTRE[1],ref="S1",w=.237,h=.237)


def optical_element(a,b,r,sag0,sag1):
    edges=[]
    for left,sag,rev in [(a,sag0,False),(b,sag1,True)]:
        radius=.5*(r*r+sag*sag)/sag
        mid=left+sag-radius+math.copysign(math.sqrt(radius**2-(r*.5)**2),radius)
        pts=[V(left+sag,0.,0.),V(mid,0.,r*.5),V(left,0.,r)]
        if rev:pts.reverse()
        if rev:edges.append(Part.makeLine(V(a,0.,r),V(b,0.,r)))
        edges.append(Part.Arc(*pts).toShape())
    edges.append(Part.makeLine(V(b+sag1,0.,0.),V(a+sag0,0.,0.)))
    return valid(Part.Face(Part.Wire(edges)).revolve(O,X,360.),"asphere")


def glass_module(b,hand):
    name="Left" if hand>0 else "Right"
    cn="左" if hand>0 else "右"
    v=V(0.,hand*FRONT_LENS[1],FRONT_LENS[2])
    def tag(k):return "Stereo_"+k+"_"+name
    def add(key,obj,title,mat,method,mates,link="adhesive_bonded",**data):
        obj.translate(v)
        glob={"Shell":FRONT_SHELL,"Seal":tag("Seal"),"Link":"Stereo_Bridge"}
        b.put(tag(key),obj,cn+"目"+title,mat,method,[glob.get(k,tag(k)) for k in mates],
            motion="eye_"+name,kind="perception",group=GROUP,travel=(24.,0.,0.),joint=link,scope=INFER,
            evidence=SIGHT,detail=data)
    def hoop(ro,ri,xa,xb):return axial(ro,O,X,xa,xb).cut(axial(ri,O,X,xa-.1,xb+.1))
    def flat(w,h,base,end):return box(base,-w*.5-DECENTRE[0],-h*.5-DECENTRE[1],end,w*.5-DECENTRE[0],h*.5-DECENTRE[1])
    add("Window",round_edges(axial(6.561,O,X,TIP-1.074,TIP-.26),.081),"镀膜保护窗","OPTICAL_GLASS","边缘熏黑，周圈密封",["Seal"])
    add("Frit",hoop(5.887,4.96,71.557,71.576),"镜窗黑边","BOARD_INK","玻璃内缘丝印",["Window"])
    collar=hoop(6.02,4.21,59.78,69.68)
    for i in range(9):collar=collar.cut(hoop(6.42,5.81,60.806+i*.491,60.998+i*.491))
    front=hoop(6.123,3.91,69.68,70.634)
    lip=hoop(5.567,3.96,70.634,70.949)
    brim=hoop(5.872,4.62,70.949,71.189)
    top=collar.multiFuse([front,lip,brim]).removeSplitter()
    add("Barrel",round_edges(top,.028,lambda e:e.BoundBox.XMin>70.8),"消光镜筒","BLACK_ALU","精车内挡光槽，消光处理",["Gland","Cell"],"fastener_bolted")
    add("Gland",compound(hoop(6.18,6.02,a,a+.769) for a in [65.552,68.379]),"止动套","SILICONE_SEAL","预压密封",["Shell","Barrel"],"snap_on")
    add("Face",hoop(5.871,4.62,71.189,71.556),"环形前挡片","BOND_FILM","压合黑胶环",["Barrel","Frit"])
    cell=cuboid(CSP_X+.851,-4.61,-4.61,59.78,4.61,4.61,1.21,X)
    cell=cell.cut(axial(2.697,O,X,58.28,60.21))
    legs=[cuboid(CSP_X-.001,y-.504,z-.561,CSP_X+.851,y+.504,z+.561,.169,X) for y in (-3.32,3.32) for z in (-3.29,3.29)]
    add("Cell",cell.multiFuse(legs).removeSplitter(),"光轴基座","LCP_SOCKET","四脚胶合，光轴定位",["Barrel","Sensor_PCB"])
    add("Filter",axial(2.696,O,X,59.1,59.4),"滤光片","OPTICAL_GLASS","周缘低挥发胶固化",["Cell"])
    for i,recipe in enumerate(GLASS):
        a,c,r,s,v1=recipe
        add(f"L{i+1}",optical_element(*recipe),f"透镜 {i+1}","OPTICAL_GLASS","定心点胶",["Seats"],profile=recipe)
    add("Seats",compound(hoop(4.21,r,a,c) for a,c,r,*_ in GLASS),"镜片隔圈","PA6_GF30","各级定心止口",["Barrel"],"snap_on")
    add("Stop",hoop(4.21,.343,64.894,65.016),"光阑","BLACK_OXIDE","冲压消光，限束孔",["Barrel"],"snap_on")
    add("Backstop",hoop(4.21,1.845,60.311,60.497),"后挡光圈","BLACK_OXIDE","压装挡杂散光",["Barrel"],"snap_on")
    mount=cuboid(B0,-4.875,-4.875,B1,4.875,4.875,1.08,X)
    add("Sensor_PCB",mount,"感知板基材","PCB_GLASS","微盲孔工艺候选",["Cell","Flex"],"laminated")
    add("Mask",flat(9.05,8.921,B1,B1+.037),"阻焊层","SOLDER_BLACK","黑色感光阻焊",["Sensor_PCB"],"laminated")
    joints=[];lands=[]
    for pin in balls():
        u,w=pin["x"],pin["y"]
        q=V(0.,u,w)
        sphere=Part.makeSphere(.125,q+X*(CSP_X+.065))
        joints.append(sphere.common(box(CSP_X,u-.15,w-.15,CSP_X+.13,u+.15,w+.15)))
        lands.append(axial(.1185,q,X,CSP_X-.001,CSP_X))
    add("BGA",compound(joints),"错列焊球","SAC305","晶圆级封装回流",["Sensor","Pads"],"soldered",ball_map=list(balls()))
    add("Pads",compound(lands),"阵列焊盘","ENIG","化镍浸金",["Sensor_PCB","BGA"],"laminated")
    add("Sensor",flat(WIDTH,HEIGHT,CSP_X+.13,ACTIVE_X),"全局快门晶圆","IC_PACKAGE","晶圆级封装",["BGA"],"soldered",model="SC035HGS",optical_center=tuple(v+ACTIVE_X*X),decenter=DECENTRE)
    add("Die",box(ACTIVE_X,-1.19808,-.89856,ACTIVE_X+.006,1.19808,.89856),"有效像区","IC_PACKAGE","有效像素区光学表示",["Sensor"],"laminated",pitch_um=3.744,pixels=[640,480])
    add("Bond",flat(WIDTH,HEIGHT,ACTIVE_X,ACTIVE_X+.045).cut(axial(1.526,O,X,ACTIVE_X-.02,ACTIVE_X+.079)),"封窗胶","POTTING_GEL","留出像区",["Sensor","Cover_Glass"])
    add("Cover_Glass",flat(WIDTH,HEIGHT,ACTIVE_X+.045,CSP_X+.76),"晶圆封窗","OPTICAL_GLASS","透明盖板",["Sensor","Bond"])
    b.catalog.boards[tag("Sensor_PCB")]=dict(board_id=tag("Sensor_PCB"),plane="YZ",origin_local_mm=[B1,v.y,v.z],
        axes=[[0,1,0],[0,0,1],[1,0,0]],motion="eye_"+name,pads=list(balls()),theme="dark",status=INFER,sources=SIGHT)
