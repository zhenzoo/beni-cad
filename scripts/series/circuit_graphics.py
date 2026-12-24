from __future__ import annotations
from functools import lru_cache
import pymupdf as pdf
import skia as sk

from chapters import *
import circuit_geometry as cg

@lru_cache(None)
def diagram(name):
    is_map=name=="Map18"
    file=cg.IFACE/"Map18/Map18.pdf" if is_map else cg.JF/"kicad.pdf"
    tag="M" if is_map else "T"
    traces=[]
    with pdf.open(file) as doc:
        page=doc[0]
        words=page.get_text("words")
        for item in page.get_drawings():
            for cmd in item["items"]:
                if cmd[0]!="l":
                    continue
                x,y=cmd[1]
                u,v=cmd[2]
                if min(y,v)>412 or abs(v-y)>.002 or u-x<100:
                    continue
                net=[r[4] for r in words if abs(r[0]-x)<.3 and
                     0<y-r[1]<6 and r[4].startswith(tag) and r[4][1:].isdigit()]
                if not net:
                    continue
                pins=[int(r[4]) for r in sorted(words) if str(r[4]).isdecimal() and
                      0<y-r[1]<6 and (0<x-r[0]<12 or 0<r[0]-u<5)]
                ensure(len(pins)==2 and int(net[0][1:])==pins[0] and
                       pins[1]==(pins[0] if is_map else 28-pins[0]),"PDF pin assignment")
                traces.append((round(y,4),*pins,net[0]))
    ensure(len(traces)==(18 if is_map else 27),"schematic coverage "+name)
    return [q[1:] for q in sorted(traces) if 12<=q[1]<=16]


def enlarged(p,name,y,k,emphasis):
    view=diagram(name)
    ensure(len(view)==5,name)
    p.save(label="schematic")
    end="TP1" if name=="Map18" else "J2"
    for xx,txt,u in [(115,"J1",ramp(k,0.,.33)),(622,end,ramp(k,.64,.97))]:
        p.text(txt,xx,y,25,PAPER,"mono",a=u,align=.5)
        p.rect(xx-33,y+39,66,208,CYAN,u*.08,5.)
        p.rect(xx-33,y+39,66,208,CYAN,u*.53,5.,1.5)
    for j,(left,right,net) in enumerate(view):
        h=y+61+41*j
        progress=ramp(k,j*.094,.59+j*.094)
        f=emphasis if left==14 else 0.
        c=tint(SOFT,GOLD,f)
        p.text(left,114,h-10,25,c,"mono",a=ramp(k,0.,.28),align=.5)
        p.text(right,622,h-10,25,c,"mono",a=ramp(k,.62,1.),align=.5)
        p.text(net,194,h-11,26,c,"mono",a=progress)
        p.line(149,h,180,h,c,progress,2.)
        if progress>.001:
            p.line(264,h,264+324*progress,h,tint(STROKE,GOLD,f),.93,2.7)
            p.dot(264+324*progress,h,4.5,c)
        if f>.001:
            u=ramp(f,0.,1.)
            p.line(264,h,264+324*u,h,GOLD,.95,4.9)
            p.dot(264+324*u,h,7.,GOLD)
    p.restore()


@lru_cache(None)
def sense_values():
    file=cg.IFACE/"SenseC/SenseC.pdf"
    with pdf.open(file) as doc:
        words=[v[4] for v in doc[0].get_text("words") if 340<v[1]<400 and v[0]>458]
    ensure({"C1","R3","2u2","1k"}<=set(words),"SenseC output network")
    return True


def load_circuit(p,draw):
    sense_values()
    for j,(x,ref,val) in enumerate([(302,"R3","1 kΩ"),(510,"C1","2.2 µF")]):
        k=ramp(draw,.18*j,.68+.19*j)
        for y,z in [(548,612),(713,820)]:
            p.line(x,y,x,z,SOFT,k,2.6)
            p.dot(x,548 if y==548 else 820,5.,CYAN,k)
        if j==0:
            p.rect(x-17,612,34,101,GOLD,k,0.,3.2)
        else:
            p.line(x,612,x,650,SOFT,k,2.55)
            p.line(x,675,x,713,SOFT,k,2.55)
            for y in (650,675):
                p.line(x-32,y,x+32,y,GOLD,k,3.8)
        p.text(ref,x+51,625,26,SOFT,"mono",a=k)
        p.text(val,x+51,677,28,GOLD,"cb",a=k)
    for y,cap in [(548,"VBUS"),(820,"GND")]:
        p.text(cap,80,y-15,26,SOFT,"mono")
        p.line(161,y,161+453*draw,y,CYAN,1.,3.)
        p.dot(161+453*draw,y,6.,CYAN)


def numeral(p,y,label,value,c=GOLD,k=1.,size=51):
    caption(p,y,label,SOFT,k,27)
    caption(p,y+51,value,c,k,size)


def key(p,x,y,u,label,c,align=.5):
    if u<.005:
        return
    p.text(label,x+1,y+2,31,INK,"cb",a=u,align=align,record=False)
    p.text(label,x,y,31,c,"cb",a=u,align=align)


def point(p,cam,xyz,a,color=GOLD,r=13):
    if a>.001:
        x,y=cam.project(xyz)
        if 690<x<1896 and 28<y<1052:
            p.rings(x,y,a,color,r)


def lead(p,cam,xyz,a,y,c=GOLD):
    if a>.001:
        x,h=cam.project(xyz)
        if 730<x<1870 and 40<h<1040:
            p.leader((x,h),x=653,y=y,c=c,a=a,elbow=51)


def route(p,cam,xyz,k,a,c=GOLD,w=4.):
    if a<.001 or k<=0.:
        return
    pt=cam.project(np.asarray(xyz))
    p.save()
    p.canvas.clipRect(sk.Rect.MakeXYWH(699,0,1221,1080))
    traced(p,pt,k,c,a,w)
    p.rings(*pt[0],a,c,9.)
    p.rings(*pt[-1],a*ramp(k,.86,1.),c,12.)
    p.restore()


def photo(p,pic,scans,t):
    caption(p,386,"拆机图 28   /   排线端实拍",SOFT,sz=27)
    scale,base=crop(p,pic,(335,1032,390,174),(80,449,570,256))
    for i,r in enumerate(scans[1:]):
        for j,x in enumerate(r["x"]):
            q=base+scale*([x-335,(r["lo"]+r["hi"])/2-1032])
            a=ramp(t,8.91+.085*j+.68*i,9.24+.085*j+.68*i)
            p.dot(*q,6.4,INK,.78*a)
            p.dot(*q,4.4,(GOLD,CYAN)[i],a)


def numbering(p,cam,coords,a,swap,mode):
    if a<.001:
        return
    labels=(("J2 · 15","J2 · 14"),("J2 · 14","J2 · 15"))
    for j,(first,last) in enumerate(coords):
        x,y=cam.project(first)
        u,v=cam.project(last)
        c=(CYAN,GOLD)[j]
        sign=1. if j else -1.
        for z,b,k in [(u,v,-1.),(x,y,1.)]:
            offset=z+sign*94
            p.path([(z,b),(z,b+44*k),(offset,b+66*k)],c,a,1.8)
            p.rings(z,b,a,c,8.)
            if k==1.:
                key(p,offset,b+84,a,"T"+str(13+j),c)
            else:
                key(p,offset,b-104,a*(1.-ramp(swap,0.,.5)),labels[0][j],c)
                key(p,offset,b-104,a*ramp(swap,.5,1.),labels[1][j],RED if mode else c)


def legend(p,y,left,right,c1=GOLD,c2=CYAN):
    for x,s,c in ((84,left,c1),(372,right,c2)):
        p.line(x,y+12,x+31,y+12,c,1.,4.2)
        p.text(s,x+47,y,26,c,"cb",width=245)


def rise_chart(p,series,x0,x1,show=True):
    legend(p,400,"4.7 kΩ","1.6 kΩ")
    g=Chart(p,137,484,475,210,(0,1400),(0,1.8))
    g.axes(ticks([0,350,700,1050,1400]),[(0,"0"),(.54,"0.54"),(1.26,"1.26"),(1.8,"1.8")])
    for i,(data,a,c) in enumerate(zip(series,(x0,x1),(GOLD,CYAN),strict=True)):
        g.trace(data["time_ns"],data["voltage_V"],c,a,1.,4.,True,True)
        xx=[np.interp(level,data["voltage_V"],data["time_ns"]) for level in [.54,1.26]]
        for when,v in zip(xx,[.54,1.26]):
            p.dot(g.x(when),g.y(v),6.8,INK,ramp(a,when/1400-.01,when/1400+.04))
            p.dot(g.x(when),g.y(v),4.9,c,ramp(a,when/1400-.01,when/1400+.04))
    if show:
        p.text("电压  /  V",82,448,21,SOFT)
        p.text("时间  /  ns",653,753,21,SOFT,align=1.)


def current_chart(p,series,a,b):
    legend(p,401,"100 µs 上升","1 ms 上升")
    p.text("输入电流  /  mA",80,462,23,SOFT)
    g=Chart(p,138,520,487,195,(0,1050),(0,120))
    g.axes(ticks([0,250,500,750,1000]),ticks([0,30,60,90,120]))
    for q,k,c in zip(series,[a,b],[GOLD,CYAN]):
        arr=np.asarray(q["trace"])
        g.trace(arr[:,0],arr[:,2],c,k,1.,4.4,True,True)
        if k>.9:
            idx=arr[:,2].argmax()
            p.dot(g.x(arr[idx,0]),g.y(arr[idx,2]),6.,c,ramp(k,.9,1.))
    p.text("时间  /  µs",653,768,21,SOFT,align=1.)


def feeders(p,samples,md,m):
    caption(p,386,"各供电脚峰值  /  mA",SOFT,sz=28)
    g=Chart(p,148,482,465,188,(-.5,10.5),(291,303))
    g.axes([],ticks([291,294,297,300,303]))
    g.limit(300)
    for j,pin in enumerate(md):
        y0,y1=[d["max_each_A"][j]*1000 for d in samples]
        u=g.x(j)
        p.line(u,g.y(y0),u,g.y(mix(y0,y1,m)),SOFT,m*.67,2.3)
        p.dot(u,g.y(y0),6.8,RED if y0>300 else GOLD,1.-m*.32)
        p.dot(u,g.y(mix(y0,y1,m)),7.,CYAN,m)
        if j in (0,3,6,8,10):
            p.text(str(pin),u,694,21,SOFT,"mono",align=.5)
    p.text("核心板针号",648,739,22,SOFT,align=1.)
