from head_skin import *
from head_card import rim,plate,disk

def medium(b):
    b.scope="Head_Access"
    p=b.put
    shoulder=sd_hatch(-45.31,-44.532,.134)
    shoulder=axis_round(shoulder,"X",-45.31,.179)
    nail=aperture(-45.66,-44.949,0.,SLOT-2.77,12.7,1.211,.57)
    shoulder=shoulder.cut(nail)
    step=sd_hatch(-44.578,-44.338,.473)
    legs=[aperture(-44.59,-43.514,i*9.26,SLOT,2.86,2.781,.801) for i in [-1,1]]
    moulded=fused([shoulder,step]+legs)
    seal=sd_hatch(-44.53,-43.595,.057).cut(sd_hatch(-44.7,-43.29,.469))
    p(LID,moulded,"存储卡防尘盖",WHITE,"背面双柱定位，下缘开指槽，白色缎面注塑",[TOP,"Head_MicroSD_Liner"],"sd_cap","snap_on",True,False,(-20.,0.,0.))
    p("Head_MicroSD_Seal",seal,"卡盖密封边","SILICONE_SEAL","边缘双色包胶，唇口留压缩余量",[TOP,LID],"sd_cap","overmould",True,False,(-20.,0.,0.))
    ridge=sd_hatch(-43.98,-42.27,-.595).cut(sd_hatch(-44.1,-43.381,.052))
    ridge=ridge.cut(aperture(-44.6,-41.74,0.,SLOT+.049,15.16,3.109,.734))
    for i in (-1,1):ridge=ridge.cut(aperture(-44.78,-42.087,i*9.26,SLOT,2.89,2.87,.816))
    p("Head_MicroSD_Liner",ridge,"卡口导入唇","GROMMET","后壳卡口内侧压合，避让插入方向",[TOP],"cowl_upper","adhesive_bonded")
    tail,tip=-44.196,-29.196
    h=71.836735
    pts=[(tip,4.437),(tip-1.024,5.5),(tip-6.017,5.5),(tip-6.93,4.603),(tip-8.32,4.603),
         (tip-8.32,5.5),(tail,5.5),(tail,-5.5),(tail+6.097,-5.5),(tail+6.097,-5.01),(tip-1.502,-5.01),(tip,-4.412)]
    blank=profile(pts,h+.028,.911)
    blank=round_edges(blank,.113,lambda e:e.BoundBox.ZLength>.82)
    raised=plate(tail+.444,0.,.822,9.7,h+.899,h+1.117,.227,True)
    p(CARD,blank.fuse(raised).removeSplitter(),"microSD 存储卡","IC_PACKAGE","树脂塑封与尾端防滑凸台，金手指朝下",
      ["PCB_ISP_JS_Cover","PCB_ISP_JS_Contacts"],"sd_card","socket",True,False,(-32.,0.,0.),
      dimension=dict(BodyLength=tip-tail,BodyWidth=11.,TerminalPitch=1.1),nominal="microSD, eight contacts")
    contacts=[plate(-31.642+(j in (3,5))*.059,(3.5-j)*1.1,4.376+(j in (3,5))*.115,.796,h,h+.028,.157) for j in range(8)]
    p("Head_MicroSD_Fingers",contacts,"存储卡八位镀金触片","ENIG","化镍金，避开侧壁防呆边",[CARD,"PCB_ISP_JS_Contacts"],
      "sd_card","laminated",True,False,(-32.,0.,0.),pin_order=["D2","D3","CMD","VDD","CLK","VSS","D0","D1"])
    b.checks["media"]=dict(plane=h,cover=LID,card=CARD,travel=16.2,contacts=8)

def eyes(b):
    b.scope="Head_Eye_Mounts"
    for j in (1,-1):
        y=j*(Y0+.03)
        s="L" if j>0 else "R"
        eye="Head_Eye"+s
        led="PCB_Eye"+s+"_Core"
        mount=eye+"_Mount"
        bodyc=xring(47.57,49.885,y,Z0,17.822,12.164)
        bodyc=bodyc.cut(box(47.,y-1.822,64.652,50.,y+1.822,69.9))
        land=box(48.196,min(y+j*16.,y+j*20.62),Z0-6.7,49.544,max(y+j*16.,y+j*20.62),Z0+6.7)
        land=land.common(sweep(47.,j*Y0,Z0,EYES-1.42,4.))
        bodyc=bodyc.fuse(land)
        for n in [-1,1]:
            z=Z0+n*13.96
            bodyc=bodyc.cut(sweep(47.,y,z,.803,4.))
            bolt=cam_bolt(50.715,y,z,1.6,3.,X,1.32,.929,1.16)
            b.put(eye+("_Lower" if n<0 else "_Upper")+"_M16",bolt,"灯板 M1.6 螺钉","NI_STEEL","自前向后锁入灯板架",
              [mount,led],"eye_bolt"+s,"fastener_bolted",False,False,(19.,0.,0.))
        b.put(mount,bodyc.removeSplitter(),"灯板后座",WHITE,"外壁贴合，走线避让槽朝下",[TOP,led],"eye_carrier"+s,"ultrasonic",False,False,(10.,0.,0.))
        wall=xring(49.885,54.109,j*Y0,Z0,19.312,16.532)
        wall=wall.cut(box(49.72,y-1.646,58.,50.07,y+1.646,62.14))
        b.put(eye+"_Well",wall,"灯眼混光杯","PA6_NATURAL","高反射白色树脂，卡入固定圈",[mount,TOP],"eye_cup"+s,"clamped")
        gasket=xring(54.109,54.574,j*Y0,Z0,19.007,17.935)
        b.put(eye+"_Foam",gasket,"灯杯背面缓冲圈","MICRO_PU","背胶冲型，内圈避开扩散面",[eye+"_Well","Head_Diffuser"+s],"eye_lid"+s,"adhesive_bonded")
        shape=radial_ends(sweep(54.574,j*Y0,Z0,18.573,1.136),54.574,55.71,.093,.443)
        lens=xring(54.574,55.336,j*Y0,Z0,19.841,18.444)
        b.put("Head_Diffuser"+s,lens.fuse(shape).removeSplitter(),"柔光扩散罩","LED_EYE_EMISSIVE",
            "乳白扩散料，内缘微结构，外围止口限位",[eye+"_Foam",TOP],"eye_lid"+s,"clamped",True,False,(27.,0.,0.))
        b.put(eye+"_Rim",xring(55.336,56.043,j*Y0,Z0,19.744,18.887),"前缘压圈","GROMMET",
            "压圈藏在前壳边缘，环向遮光",[TOP,"Head_Diffuser"+s],"eye_seal"+s,"clamped")
        tape=xring(55.001,55.683,j*Y0,Z0,18.68,18.59).cut(lens)
        b.put(eye+"_Lip",tape,"遮光唇","PC_ABS_CHARCOAL","压接防漏光",["Head_Diffuser"+s],"eye_lid"+s,"snap_on")
    b.checks["pupils"]=dict(centres=[-Y0,Y0],z=Z0,ring_clear_d=PUPIL*2)

def build(b):
    medium(b)
    eyes(b)
