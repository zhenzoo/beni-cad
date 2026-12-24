from head_skin import *
from head_fixture import wire,chain_length

SOURCE="Beni ZH 1.1 11.5 E.2 E.4. InvenSense T5838 DS-000383 v1.2 figs 30-38. GORE Designing an acoustic system with acoustic vents pp 7-14."
SPEC="https://www.sameskydevices.com/product/resource/cms-151125-18sp-x8.pdf"
FACES=[("Mic1","左前"),("Mic2","右前"),("Mic3","后方")]
LAND=92.68
LIMIT=93.68
TOPRAD=.363

def absorb(b):
    b.trace=SOURCE
    b.assumption="Three bottom-port digital MEMS packages inferred. Hole positions, transfer impedance and seals are reconstruction choices, not OEM dimensions or ingress ratings."
    b.scope="Head_Microphone_Interface"
    b.checks["inlets"]=[]
    inner=housing(1.42)
    for j,((x,y),(mid,where)) in enumerate(zip(MIC,FACES)):
        name="Head_"+mid+"_"
        face="PCB_"+mid+"_Mask_F"
        def put(tag,g,title,mat,operation,targets,method,**kw):
            return b.put(name+tag,g,where+title,mat,operation,targets,"mic_stack",method,False,False,(0.,0.,12.),**kw)
        def ring(z0,z1,outer,clear):
            return rim(x,y,outer,clear,z0,z1)
        def shell(z0,z1,r0,r1):
            return Part.makeCone(r0,r1,z1-z0,V(x,y,z0),Z)
        top=98.992 if j<2 else 96.749
        z=96.949 if j<2 else 95.222
        screen=.366
        boss=shell(z+.16,top,1.707,1.848).common(inner)
        boss=boss.cut(shell(z+.149,top+.06,.396,.366))
        put("Inlet",boss,"导声柱",WHITE,"上盖内侧一体注塑，声道向电路板放宽",[TOP,name+"VentPad"],"molded",
            dimension=dict(InsideExit=.792,Mouth=.726))
        sleeve=shell(LIMIT,z-.174,2.196,1.747).cut(shell(LIMIT-.015,z-.146,.409,.387))
        put("Sleeve",sleeve,"导声衬管","LCP_SOCKET","板端锥孔衬管与声窗同轴热压",[name+"ScreenPad",name+"Rim",name+"TubeBond"],"adhesive_bonded")
        put("VentPad",ring(z+.024,z+.16,1.694,screen),"声道背胶","BOND_FILM","环状背胶固定在导声柱端面",[name+"Screen",name+"Inlet"],"adhesive_bonded")
        put("Screen",disk(x,y,1.69,z,z+.024),"透声膜","EPTFE","透声膜周圈复合，微孔等效成面",[name+"VentPad",name+"Web"],"laminated",
             dimension=dict(Film=.024,FreeDiameter=screen*2))
        put("Web",disk(x,y,1.69,z-.06,z),"阻尼织网","JACKET_INK","Acoustex 260 织网，按包络表示，周边复合",[name+"Screen",name+"ScreenPad"],"laminated",
            flow_R=260,area_mass_g_m2=48,source="https://www.saati.com/sites/default/files/documento/SAATIFIL%20ACOUSTEX%20RANGE.pdf")
        put("ScreenPad",ring(z-.174,z-.06,1.691,screen),"膜片承胶","BOND_FILM","背胶环压合，中心留声窗",[name+"Web",name+"Sleeve"],"adhesive_bonded")
        foot=ring(92.825,LIMIT,2.198,1.484)
        put("Rim",foot,"定位环","LCP_SOCKET","内外分圈控制泡棉压缩量",[name+"Sleeve",name+"Bond"],"ultrasonic")
        put("Bond",ring(LAND,92.825,2.177,1.558),"板端背胶","BOND_FILM","环形模切，背压贴合阻焊面",[name+"Rim",face],"adhesive_bonded")
        put("Seat",ring(LAND,92.787,1.385,.43),"密封圈底胶","BOND_FILM","双面胶模切，下粘阻焊层",[face,name+"Seal"],"adhesive_bonded")
        put("Seal",ring(92.787,93.558,1.385,.43),"隔振圈","MICRO_PU","微孔聚氨酯泡棉预压，避开拾音口",[name+"Seat",name+"TubeBond"],"clamped",
            dimension=dict(FreeHeight=.96,InstalledHeight=.771))
        put("TubeBond",ring(93.558,LIMIT,1.385,.43),"衬管环胶","BOND_FILM","端面压接",[name+"Seal",name+"Sleeve"],"adhesive_bonded")
        b.checks["inlets"].append(dict(board=mid,center=[x,y],mount=face,seat_z=LAND,film=name+"Screen",taper_r_mm=[.409,.387],seal_nominal=.96,window_r=screen,mesh=name+"Web"))

S="Head_Speaker_"
CX=30.704
FL=58.25
UP=FL+2.50
WIDTH=14.886
THICK=.642
HT=25.29
SIDE=(6.142,12.001)
LUG=6.973
SHIFT=[-4.602,4.602]

def slab(w,h,z,t,r=.642,x=CX,y=0.):
    return plate(x,y,w,h,z,t,r)

def edge(w,h,z,t,w2,h2,r=.642,s=.535):
    return slab(w,h,z,t,r).cut(slab(w2,h2,z-.1,t+.1,s))

def duct(w,h,a,b,delta=.0):
    r0=slab(w,h,a,b,1.03-delta)
    for j in [1.,-1.]:
        h0=SIDE[0]+delta
        h1=h*.5
        mon=slab(w,h1-h0,b-.24,66.76-delta,.653-delta*.62,CX,j*(h0+h1)*.5)
        r0=r0.fuse(mon)
    return r0.removeSplitter()

def speaker(b):
    b.trace="Beni E.4 1 W, "+SPEC+" pp1-2. Head floor, sensor clearance and drive contacts from assembly."
    b.assumption="Selected 8 ohm micro speaker and inferred frame interior, back volume, wires, seals and chip routing. Not evidence of OEM model, water resistance or response."
    b.scope="Head_Monitor"
    def part(key,solid,title,mat,op,mount,method="adhesive_bonded",**kw):
        return b.put(S+key,solid,title,mat,op,[S+n if not n.startswith(("Head_","PCB_")) else n for n in mount],
             "speaker",method,False,False,(0.,0.,-24.),**kw)
    def flange(a,c):
        return edge(WIDTH,16.90,a,c,12.817,13.524,1.42,1.73)
    part("Mount",flange(57.11,57.232),"出音口背胶","BOND_FILM","冲孔背胶沿底壳压合",[FLOOR,"Grille"])
    part("Grille",slab(WIDTH,16.90,57.232,57.305,1.42),"扬声器防尘织网","JACKET_INK","聚酯疏织物热定形，按包络表示",["Mount","Foam"])
    part("Foam",flange(57.305,57.816),"前腔阻尼圈","MICRO_PU","聚氨酯冲切，环状粘接",["Grille","Tray"])
    tray=slab(WIDTH,HT,57.816,UP,1.04)
    tray=tray.cut(slab(9.974,12.94,57.4,58.54,1.577))
    tray=tray.cut(slab(11.45,15.45,58.118,UP+.35,.414))
    for side in (-1.,1.):
        tray=tray.cut(slab(11.76,3.624,58.333,UP+.35,.916,CX,side*9.992))
    part("Tray",tray,"前腔导声架","PC_ABS_CHARCOAL","双侧后腔让位，扬声器嵌于内肩",["Foam","PSA","Seal","Rear"])
    part("PSA",edge(10.96,14.69,58.118,FL,10.027,13.054,.443,1.206),"振盆避让环","BOND_FILM","圆角双面背胶定位",["Tray","Frame"])
    part("Seal",edge(11.45,15.45,FL+.42,UP,11.,15.,.414,.339),"声腔填缝胶","POTTING_GEL","四侧窄缝点胶封边，后盖局部封胶",["Tray","Frame"])
    frame=edge(11.,15.,FL,UP-.077,8.6,12.6,.339,1.467)
    frame=frame.cut(slab(9.511,13.511,FL+.288,UP+.01,1.12))
    frame=frame.fuse(edge(11.,15.,UP-.077,UP,9.511,13.511,.339,1.12))
    pads=[]
    braids=[]
    for i,dx in enumerate(SHIFT):
        tag="AB"[i]
        hand=1 if i else -1
        a=CX+1.918*hand
        c=CX+dx
        coords=[(a,5.04,FL+.813),(a,5.04,FL+.48),(a+hand*.387,5.791,FL+.427),(CX+3.766*hand,6.218,FL+.547),(c,LUG,FL+.833),(c,LUG,UP-.099)]
        braid=wire(coords,.022,.23)
        frame=frame.cut(braid)
        braids.append((tag,braid,coords))
        pad=slab(1.296,.795,UP-.099,UP,.069,CX+dx,LUG)
        frame=frame.cut(pad)
        pads.append(pad)
    for tag,w,pts in braids:
        part("Braid_"+tag,w,"音圈引出 "+tag,"CU_ED","漆包铜线，留弯后封进盆架",["Coil","Terminal_"+tag],"overmould",path_mm=pts)
    part("Frame",frame.removeSplitter(),"扬声器盆架","PPA_FRAME","按 PPA 盆架轮廓建模，包边固定振盆",["PSA","Seal","Cone"],"clamped",
        model="CMS-151125-18SP-X8",material_nominal="PPA",dimension=dict(Length=15.,Width=11.,Depth=UP-FL))
    cone=slab(9.50,13.50,FL+.288,FL+.324,1.14)
    part("Cone",cone,"扬声器振膜","PEEK_CONE","PEEK 复合振膜，周圈热压粘接",["Frame","Dome"],material_nominal="PEEK")
    dome=slab(7.334,10.96,FL+.11,FL+.288,1.408)
    dome=round_edges(dome,.13,lambda e:e.BoundBox.ZMax<FL+.135)
    part("Dome",dome,"振膜球顶","BLACK_ALU","轻质夹层热粘",["Cone"])
    part("Suspension",edge(8.485,12.484,FL+.125,FL+.288,7.482,11.189,1.51,1.321),"弹性悬边","GROMMET","热成形支撑振膜",["Cone"])
    part("Former",edge(6.42,9.84,FL+.324,FL+1.621,6.31,9.73,1.125,1.07),"音圈骨架","FPC_POLYIMIDE","薄膜卷制，端部粘合",["Cone","Coil"])
    part("Coil",edge(6.926,10.346,FL+.813,FL+1.613,6.42,9.84,1.378,1.125),"扁形音圈","COPPER_COIL","漆包线绕制，双端引至焊片",["Former","Terminal_A","Terminal_B"],"wound")
    part("Magnet",slab(5.842,9.26,FL+1.203,UP-.323,.863),"扬声器永磁体","MAGNET_N52","钕铁硼磁钢，背胶固定",["Yoke","Pole"])
    part("Pole",slab(5.875,9.295,FL+.761,FL+1.203,.888),"内导磁片","SILICON_STEEL","模冲，端面研磨",["Magnet"])
    part("Yoke",slab(9.261,12.21,UP-.323,UP,.84),"后导磁片","SILICON_STEEL","磁路闭合，外缘铆合",["Rim","Magnet"],"press_fit")
    rim0=edge(9.511,12.785,FL+.781,UP-.323,7.416,10.84,1.132,1.506)
    part("Rim",rim0,"外磁轭","SILICON_STEEL","下压定位，侧面卡入盆架",["Yoke","Frame"],"press_fit")
    for code,pad in zip("AB",pads):
        part("Terminal_"+code,pad,"扬声器焊片 "+code,"ENIG","正负镀金端子，上锡",["Frame","Coil"],"overmould",net="SP_"+code)
    back=duct(WIDTH,HT,UP,62.999)
    well=duct(WIDTH-2*THICK,HT-2*THICK,UP-.021,62.999-THICK,THICK)
    hollow=back.common(well)
    back=back.cut(well)
    cable(b,back,part)
    b.checks["speaker"]=dict(model="CMS-151125-18SP-X8",drawing=SPEC,impedance=8.,power_W=1.,front=FL,rear=UP,
        box_above_driver_mm3=hollow.Volume,side_openings_mm3=2*slab(11.76,3.624,58.333,UP,.916).Volume,
        note="Geometric back volume before adhesive, wires and port displacement. No measurement to IEC-268-5.")

def cable(b,back,part):
    b.checks["voice_lines"]=[]
    for i,dx in enumerate(SHIFT):
        lab="AB"[i]
        x=CX+dx
        px=-24.92-i*1.56
        y=23.22
        x1=-21.45-1.245*i
        z1=89.261+.674*i
        z2=72.861+i*.64
        y2=34.267+i*.805
        x2=22.381+i*1.173
        z3=62.22+.64*i
        y3=14.776+2.413*i
        z4=61.835
        trail=[(px,y,86.739),(px,y,z1),(x1,25.4,z1),(x1,y2,z1),(x1,y2,z2),(x2,y2,z2),
           (x2,24.01,z3),(x2,y3,z3),(x,y3,z4),(x,LUG,z4),(x,LUG,UP)]
        f=wire(trail,.102,1.487)
        g=wire(trail,.218,1.487)
        plug=slab(.657,.965,86.739,86.947,.111,px,y).cut(f)
        tip=slab(.983,.662,UP,UP+.222,.116,x,LUG).cut(f)
        slot=Part.makeCylinder(.376,2.304,V(x,HT*.5-1.309,z4),Y)
        seal=back.common(slot).cut(g)
        back=back.cut(slot)
        part("Plug_"+lab,plug,"主板扬声器焊点 "+lab,"SAC305","JSP 端剥皮浸锡",["PCB_CPU_Set_F_joint_Wet_Pattern","Line_"+lab],"soldered")
        part("Solder_"+lab,tip,"扬声器焊锡 "+lab,"SAC305","焊片局部焊接",["Terminal_"+lab,"Line_"+lab],"soldered")
        part("Pot_"+lab,seal,"出线灌封胶 "+lab,"POTTING_GEL","后腔出线口局部封胶",["Rear","Tube_"+lab],"potted")
        part("Line_"+lab,f,"扬声器引线 "+lab,"CU_ED","细绞铜线，双端镀锡，窄边排布",["Solder_"+lab,"Plug_"+lab],"soldered",
            path_mm=trail,length_mm=chain_length(trail,1.487),endpoints=["CPU.JSP."+str(i+1),S+"Terminal_"+lab],net="SP_"+lab)
        cover=g.cut(f).cut(plug).cut(tip)
        part("Tube_"+lab,cover,"引线绝缘套 "+lab,"JACKET_RED" if i==0 else "JACKET_INK","挤出护套，焊接处剥离",["Line_"+lab],"overmould")
        b.checks["voice_lines"].append(dict(index=i,start=trail[0],end=trail[-1],length_mm=chain_length(trail,1.487),d=.204))
    part("Rear",back,"扬声器后腔","PC_ABS_CHARCOAL","避开影像排线，两翼扩容，封边熔接",["Tray","Pot_A","Pot_B"],"ultrasonic")

def build(b):
    absorb(b)
    speaker(b)
