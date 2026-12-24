from pack_shell import *
import json
from pcba import FOLDER

XA=15.62
XB=34.49
YT=9.65
ZA=32.6
CELL_R=9.3
CELLS=[(XA,YT,1),(XB,YT,-1),(XB,-YT,1),(XA,-YT,-1)]


def turn(x,z,inner,outer,width,y):
    foot=V(x,y-width*.5,z)
    def at(r,a):return foot+V(r*math.cos(a),0,r*math.sin(a))
    def edge(r):return Part.Arc(at(r,0.),at(r,pi*.25),at(r,pi*.5)).toShape()
    e=edge(inner)
    e.reverse()
    loop=Part.Wire([edge(outer),Part.makeLine(at(outer,pi*.5),at(inner,pi*.5)),e,Part.makeLine(at(inner,0.),at(outer,0.))])
    return Part.Face(loop).extrude(Y*width)


def fold(x0,x1,z0,z1,top,width,thick,y,r,side=1):
    lo,hi=y-width/2,y+width/2
    a=x0+r
    b=x1-r if z1 is not None else x1
    c=top-r
    d=thick*.5
    m=turn(0,c,r-d,r+d,width,y).mirror(O,X)
    m.translate(V(a,0,0))
    pieces=[m,box(x0-d,lo,z0,x0+d,hi,c),box(a,lo,top-d,b,hi,top+d)]
    if z1 is not None:
        pieces.extend([turn(b,c,r-d,r+d,width,y),box(x1-d,lo,z1,x1+d,hi,c)])
    shape=fused(pieces)
    return shape if side>0 else shape.mirror(O,Z)


def bus(b):
    board=json.loads((FOLDER/"gauge_4s.json").read_text("utf8"))
    pads={(p["ref"],p["pin"]):p for p in board["pads"]}
    for i,y in enumerate(CONTACT_Y):
        q=pads["J1",i+1]
        assert abs(q["x"]+y)<.00001
        heavy=q["net"] in ("PLUS","MINUS")
        h=.24 if heavy else .079
        w=1.02 if heavy else .54
        start=3.655-h*.5
        end=44.3-h*.5
        level=34.64
        rad=1.13
        shape=fold(start,end,26.2,30.45,level,w,h,y,rad)
        b.put(f"Battery_Link_{i+1:02d}",shape,f"九位引出带 {i+1} · "+q["net"],"CU_ED",
              "冲压弯折，插座端电阻焊，板端热压焊",["Battery_9Pin_Female_Contacts","BMS_Tails"],"welded",
              detail=dict(net=q["net"],pin=i+1,csa=w*h,thickness_mm=h,length_mm=shape.Volume/(w*h)))
    back=cuboid(49.42,-13.84,CONTACT-4.53,50.66,13.84,CONTACT+4.53,.395,X)
    void=cuboid(49.35,-13.72,CONTACT-4.42,50.78,13.72,CONTACT+4.42,.29,X)
    seal=back.cut(void)
    b.put("Battery_Port_Bond",seal,"端子槽周边密封","POTTING_GEL","插座贴合处四周点胶，排除导电区",
           ["Battery_Pack_Nose","Conn_Battery_9Pin_Receptacle"],"bonded_lap")
    film=compound([cuboid(5.1,-9.3,l,42.7,9.3,l+.085,.66,Z) for l in (34.435,34.76)])
    b.put("Battery_Port_Shield",film,"端子带上下绝缘面","PI_ROLL_FILM","热压绝缘，两端留折弯段",
          ["Battery_Link_01","Battery_Link_09"],"laminated")
    edges=[box(5.1,y-.26,34.52,42.7,y+.26,34.76) for y in [i*2.05+1.025 for i in range(-4,4)]]
    edges+=[box(5.1,y-.27,z0,42.7,y+.27,z1) for y in CONTACT_Y[2:7] for z0,z1 in [(34.52,34.6005),(34.6795,34.76)]]
    b.put("Battery_Port_Ribs",compound(edges),"分道绝缘支撑","CELL_PP","嵌条分隔信号与功率带",
          ["Battery_Port_Shield"],"laminated")
    for i,(x,y) in enumerate([(XA,YT),(XA,-YT)]):
        p=box(x-3.04,y-2.33,32.6,XB+3.04,y+2.33,32.75)
        p=round_edges(p,.82,lambda e:e.BoundBox.ZLength>.145)
        pick=16.12 if y>0 else -16.12
        wing=box(x-1.46,min(y,pick)-.74,32.6,x+1.46,max(y,pick)+.74,32.75)
        p=p.fuse(wing).removeSplitter()
        key="B"+str(2*i+1)
        k=2*i+1
        weld=[Part.makeSphere(.19,V(cx+ox,y+oy,32.87)) for cx in [x,XB] for ox in (-1.05,1.05) for oy in (-.96,.96)]
        p=p.cut(compound(weld))
        b.put("Pack_Bridge_"+key,p,"串联汇流片 "+key,"NICKEL_STRIP","两组四点电阻焊",
              [f"Cell_{k}_Cap",f"Cell_{k+1}_Can"],"spot_welded",detail=dict(net=key,thickness_mm=.15,width_mm=4.66))
    low=cuboid(XB-2.35,-12.43,-32.75,XB+2.35,12.43,-32.6,.96,Z)
    low=low.cut(compound([Part.makeSphere(.19,V(XB+ox,y+oy,-32.87)) for y in [-YT,YT] for ox in (-1.05,1.05) for oy in (-.96,.96)]))
    b.put("Pack_Bridge_B2",low,"串联汇流片 B2","NICKEL_STRIP","两组四点电阻焊",["Cell_2_Cap","Cell_3_Can"],"spot_welded",detail=dict(net="B2",thickness_mm=.15))
    for i,y in enumerate([YT,-YT]):
        k="B"+str(i*4)
        p=cuboid(XA-3.53,y-2.26,-32.75,XA+2.73,y+2.26,-32.6,.54,Z)
        if i:p=p.fuse(box(XA-1.46,-16.86,-32.75,XA+1.46,y,-32.6)).removeSplitter()
        weld=compound([Part.makeSphere(.2,V(XA+1.21,y+oy,-32.87)) for oy in (-1.18,1.18)])
        b.put("Pack_Bridge_"+k,p.cut(weld),"总端镍片 "+k,"NICKEL_STRIP","正负出线端点焊",
              ["Cell_4_Cap" if i else "Cell_1_Can"],"spot_welded",detail=dict(net=k,thickness_mm=.15))
    for i in range(1,7):
        q=pads["W",i]
        y=-q["x"]
        heavy=i in (1,5)
        sign=1 if q["y"]>0 else -1
        h=.23 if heavy else .087
        x=XA-.1 if i!=3 else XB+.8
        jog=i in (2,4,6)
        p=fold(3.655-h/2,5.77 if jog else x,26.36,None,32.75+h*.5,3.44 if heavy else 1.28,h,y,1.34,sign)
        if jog:
            bend=math.copysign(16.12,y)
            q=extrude_xy([(5.77,y-.64),(6.22,y-.64),(9.43,bend-.64),(x,bend-.64),(x,bend+.64),
                          (9.43,bend+.64),(6.22,y+.64),(5.77,y+.64)],32.75,32.75+h)
            q=round_edges(q,.354,lambda e:e.BoundBox.ZLength>.083 and 6.<e.CenterOfMass.x<10.)
            p=p.fuse(q if sign==1 else q.mirror(O,Z)).removeSplitter()
        key=pads["W",i]["net"]
        dst=key if key!="KT" else "B4"
        b.put("Pack_Tap_"+key,p,"电芯引出 "+key,"CU_ED","镍片端超声焊，回折到板端热压焊",
               ["Pack_Bridge_"+dst,"BMS_Tails"],"welded",detail=dict(net=key,pin=i,csa=h*(3.44 if heavy else 1.28)))
