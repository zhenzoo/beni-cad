from pack_cells import *


def saddle(z):
    frame=cuboid(5.72,-19.91,z-1.24,44.14,19.91,z+1.24,3.1,Z)
    for x,y,_ in CELLS:
        frame=frame.cut(disk(CELL_R,z-2.,z+2.,x,y))
    for x,y,r in [(25.,0.,2.68),(25.,17.51,1.26),(25.,-17.51,1.26),(8.71,0.,1.52),(41.24,0.,1.52)]:
        frame=frame.cut(disk(r,z-2.,z+2.,x,y))
    return frame


def clamp():
    support=extrude_xy([(3.48,18.9),(3.48,19.41),(6.16,19.41),(6.16,21.2-.009*(19.67-6.16)),
             (8.6,21.2-.009*(19.67-8.6)),(8.6,18.9)],-13.8,13.8)
    tabs=[support]
    for z in (-11.51,11.51):
        tabs+=[box(3.48,17.0,z-1.46,3.75,19.23,z+1.46),box(4.75,16.54,z-1.46,5.43,19.23,z+1.46)]
    return fused(tabs)


def surround(z):
    a,c=22.84,39.03
    def edge(x):return 20.82-.0122*(x-15.42)
    return extrude_xy([(a,19.91),(a,edge(a)),(c,edge(c)),(c,19.91)],z-1.05,z+1.05)


def axial_stop(x,y,c,sign):
    r=.83
    rear=x==XA
    x=x-6.86 if rear else x+4.08
    a,b=x-r,x+r
    if x<17.2:
        roof=lambda u:35.8-.009*(19.67-u)
    else:
        roof=lambda u:35.71-.0122*(u-15.42)
    h=32.48 if c==sign else 32.6
    offset=12.74 if rear else 15.65
    foot=offset if y>0 else -offset-.61
    return section([(a,h*sign),(b,h*sign),(b,roof(b)*sign),(a,roof(a)*sign)],foot,foot+.61)


def thermal_strip(y,z,dz):
    y0=YT if y>0 else -YT
    return box(4.75,y-1.7,z-dz,8.48,y+1.7,z+dz).cut(disk(9.3,z-dz-.17,z+dz+.17,XA,y0))


def protection(b):
    for j,y in enumerate((1,-1)):
        key="Pack_Clamp_"+("A" if y==1 else "B")
        main=clamp()
        b.put(key,main if y==1 else main.mirror(O,Y),("左" if y==1 else "右")+"侧板夹",
               "LCP_SOCKET","贴合内壁热铆，卡齿夹住板边",["Battery_Pack_Housing","BMS_Substrate"],"snap")
    stops=[]
    tp=[]
    for i,z in enumerate((-19.,19.)):
        k="Pack_Cradle_"+str(i+1)
        q=saddle(z)
        b.put(k,q,("下" if i==0 else "上")+"排电芯支架","PA6_GF30","开模四孔夹持，周边柔性定位",
            ["Pack_Holder_Liner"]+[f"Cell_{n}_Wrap" for n in range(1,5)],"interlock")
        d=surround(z)
        stops+=[d,d.mirror(O,Y)]
    b.put("Pack_Holder_Liner",compound(stops),"支架减振条","MICRO_PU","泡棉预压贴合壳内壁",
          ["Pack_Cradle_1","Pack_Cradle_2","Battery_Pack_Nose"],"bonded")
    for sign in [1,-1]:
        tp+=[axial_stop(x,y,c,sign) for x,y,c in CELLS]
    b.put("Pack_End_Foam",compound(tp),"端面隔振限位垫","MICRO_PU","贴合端部边沿，避让正极泄压窗",
          ["Battery_Pack_Housing","Battery_Pack_Nose"]+[f"Cell_{j}_Collar" for j in range(1,5)],"compression")
    plate=box(XA+CELL_R,-18.42,-17.76,XB-CELL_R,18.42,17.76)
    b.put("Pack_Heat_Baffle",plate,"前后排云母隔热片","MICA_PAPER","竖向插入上下托架之间",
          ["Pack_Cradle_1","Pack_Cradle_2"],"captured")
    strips=[box(x-8.74,-.2,-17.76,x+8.74,.2,17.76) for x in (XA,XB)]
    b.put("Pack_Separator",compound(strips),"左右排云母隔片","MICA_PAPER","支架槽内贴合，侧留绝缘间隙",
          ["Pack_Cradle_1","Pack_Cradle_2"],"captured")
    pad=compound([thermal_strip(*t) for t in [(9.66,1.12,1.73),(-11.,4.1,1.72),(11.13,-22.36,1.17),(-10.28,9.76,1.6)]])
    b.put("Pack_Thermistor_Bond",pad,"温度检测导热垫","TIM_PAD","热敏电阻背面隔板贴合电芯套膜",
        ["Cell_1_Wrap","Cell_4_Wrap","BMS_Mask"],"adhesive_bonded")
    seal=drill(49.27,49.42,0,23.92,1.84).cut(drill(49.1,49.5,0,23.92,1.25))
    membrane=drill(49.14,49.27,0,23.92,1.84)
    b.put("Pack_Vent_Tape",seal,"均压孔背胶环","BOND_FILM","避开有效透气面积",
          ["Pack_Breather","Battery_Pack_Nose"],"adhesive_bonded")
    b.put("Pack_Breather",membrane,"电池盒均压膜","EPTFE","干侧环形贴附",
          ["Pack_Vent_Tape"],"adhesive_bonded",scope="Candidate pressure equalization only. No water resistance or thermal runaway flow rating.")
    bottom=box(5.77,-1.07,-33.115,XB+.74,1.07,-32.837)
    sides=[box(5.65,y-1.89,-33.115,13.11,y+1.89,-32.98) for y in [YT,-YT]]
    b.put("Pack_Base_Insulator",compound([bottom]+sides),"底部引片隔离带","PI_ROLL_FILM","覆盖取样带与主端铜片，绕开正极开窗",
          ["Pack_Tap_B0","Pack_Tap_B2","Pack_Tap_B4"],"laminated")
    for sign in [1,-1]:
        pad=cuboid(3.318 if sign>0 else 3.342,-15.6 if sign>0 else -14.82,29.89 if sign>0 else -30.91,3.415 if sign>0 else 3.425,15.6 if sign>0 else 13.3,30.88 if sign>0 else -30.08,.18,X)
        a="Upper" if sign>0 else "Lower"
        b.put("Pack_Flex_Cover_"+a,pad,("上" if sign>0 else "下")+"排引片固定带","PI_ROLL_FILM","端子折弯段应力释放",
              ["Battery_Link_01" if sign>0 else "Pack_Tap_B0"],"laminated")
