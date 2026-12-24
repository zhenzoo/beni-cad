from head_skin import *
from head_fixture import wire,chain_length

def bridge(b):
    b.scope="Head_Crown_Contacts"
    p=b.put
    block="Head_Accessory_Block"
    body=plate(PINX,0.,4.163,21.03,95.481,96.25,.854)
    code="PCB_CPU_Set_B_TAIL_Film"
    for j,n in enumerate(["GND","ACC_RX","ACC_TX","HEAD_5V","GND"]):
        y=(2-j)*2.68
        num=str(j+1)
        key="Head_Accessory_Pin"+num
        plug="Head_Accessory_Lead"+num
        body=body.cut(disk(PINX,y,.665,94.,97.))
        shoe=axis_round(disk(PINX,y,.641,95.324,97.796),"Z",97.796,.088)
        p(key,shoe,"顶面镀金触点 "+num,"ENIG","黄铜柱模内嵌装，焊端与排线端面齐平",[block,plug],"roof_contact","overmould",True,
          dimension=dict(Spacing=2.68,PostDiameter=1.282),net=n,terminal=num)
        y0=23.14+.84*(2-j)
        x=-36.692
        escape=[25.531,24.301,23.071,21.83,20.75][j]
        z=94.97-j*.414
        t=-26.373-j*.436
        pts=[(-32.984,y0,85.273),(-34.735,y0,85.273),(x,escape,85.273),(x,escape,z),(t,y0,z),(t,y,z),(PINX,y,z),(PINX,y,95.324)]
        r=.157
        cable=wire(pts,r,.863)
        lead=wire(pts,.097,.863)
        bottom=box(-33.154,y0-.156,85.43,-32.703,y0+.156,85.46)
        wrap=box(-33.154,y0-.156,85.434,-33.12,y0+.156,85.521)
        bridge=box(-33.154,y0-.156,85.517,-32.018,y0+.156,85.521)
        trace=plug+"_Finger"
        p(trace,fused([bottom,wrap,bridge]),"端面包铜 "+n,"CU_ED","铜箔绕尾带断面接至热压指",["PCB_CPU_Set_B_TAIL_Tip",plug+"_Fillet"],"roof_lead","laminated",net=n)
        p(plug+"_Fillet",plate(-32.866,y0,.236,.312,85.17,85.43,.052,True),"焊端包脚","SAC305","尾带引出焊接",[trace,plug],"roof_lead","soldered",net=n)
        p(plug,lead,"附件接线 "+n,"CU_ED","细绞铜软线，板端热压，触针端锡焊",[plug+"_Fillet",key],"roof_lead","soldered",
          endpoints=["CPU.JA."+num,key],net=n,path_mm=pts,length_mm=chain_length(pts,.863))
        p(plug+"_Skin",cable.cut(lead),"附件接线绝缘膜","JACKET_INK","绝缘层热缩，焊端局部剥线",[plug],"roof_lead","overmould")
    for y in [-8.58,8.58]:
        block_id="Head_Accessory_Seat"+("L" if y>0 else "R")
        body=body.cut(disk(PINX,y,1.262,94.89,96.88))
        anchor=disk(PINX,y,1.229,95.481,97.54).cut(disk(PINX,y,.671,95.99,97.79))
        anchor=axis_round(anchor,"Z",97.54,.073)
        p(block_id,anchor,"顶面附件定位孔套","NI_STEEL","衬套压入支撑梁，抛光口沿",[block],"roof_contact","press_fit",True)
    p(block,body,"顶部连接器内梁",WHITE,"内侧超声焊接，双孔套定位，不含外接转接件",[TOP],"roof_contact","ultrasonic")
    b.checks["accessory"]=dict(origin="CPU.JA",pins=5,body=block,seats=2,extent="metal contacts and terminal-harness geometry, OEM pinout unknown")

def lap(b):
    b.scope="Head_Housing_Joints"
    p=b.put
    a=box(-43.98,-28.655,66.74,-43.272,28.655,68.529)
    p("Head_RearLap",a,"卡盖下方挡边","PA6_NATURAL","沿后壁焊接，插卡面留空",[FLOOR,TOP],"cowl_lower","ultrasonic")
    for i in (-1,1):
        s="L" if i>0 else "R"
        q=box(-31.49,40.255,65.98,4.83,40.98,79.3)
        q=q.common(seam(1.423)).cut(seam(-1.53))
        q=q.cut(cylinder(EARX,EARZ,4.643,39.,42.))
        p("Head_SideLap"+s,mirror(i,q),"侧壁止口衬边","PA6_NATURAL","贴合分模线，耳座开缺口",[FLOOR,TOP],"cowl_lower","ultrasonic")
        m=xring(21.15,45.72,i*Y0,Z0,EYES-1.42,EYES-2.006)
        a1=i*(Y0+EYES-4.28)
        a2=i*(Y0+EYES-.24)
        t=box(20.,min(a1,a2),76.617,46.,max(a1,a2),78.933)
        p("Head_CupLap"+s,m.common(t),"灯杯接缝遮光肋",WHITE,"夹在上下壳内缘，固定在下壳",[FLOOR,TOP],"cowl_lower","molded")
        bar=box(-28.61,36.626,80.58,.471,37.472,90.068)
        for x in [-27.74,-3.22]:
            bar=bar.fuse(plate(x,38.958,1.744,4.044,81.42,89.94,.41))
        bar=bar.removeSplitter()
        p("Head_RF_Bracket"+s,mirror(i,bar),"侧壁天线承板",WHITE,"两肋热铆，下沿让开转接螺钉",[TOP,"Head_RF"+str(1 if i>0 else 0)+"_Bond"],"cowl_upper","heat_stake")

def build(b):
    bridge(b)
    lap(b)
