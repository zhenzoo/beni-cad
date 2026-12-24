from __future__ import annotations
import skia as sk
from chapters import *
from trail_contact import lawn


def clip_view(p):
    p.save()
    p.canvas.clipRect(sk.Rect.MakeXYWH(725.,46.,1170.,971.))


def ball(p,x,y,c,a,size=9.):
    p.dot(x,y,size+1.,INK,.54*a)
    p.dot(x,y,size,c,a,2.5)
    p.dot(x,y,.4*size,c,a)


def line(p,u,v,c,a,pen=2.7):
    p.line(*u,*v,INK,.46*a,pen+2.)
    p.line(*u,*v,c,a,pen)


def ruler(p,cam,x,y,lo,hi,c,a):
    if a<.001:
        return
    u,v=cam.project([[x,y,lo],[x,y,hi]])
    line(p,u,v,c,a,3.)
    for q in (u,v):
        line(p,q-[14.,0.],q+[14.,0.],c,a,2.4)
        ball(p,*q,c,a,6.7)


def chart_mark(q,x,y,c,a=1.):
    ball(q.p,q.x(x),q.y(y),c,a,8.)


def rolling(p,cam,q,amount):
    clip_view(p)
    step=100.
    i=q[0]*1.e3
    ticks=np.arange(math.floor(i/step)-8,math.floor(i/step)+9)
    xyz=np.c_[ticks*step-i,np.full(len(ticks),-121.),np.zeros(len(ticks))]
    a=cam.project(xyz)
    b=cam.project(xyz+[0.,-19.,0.])
    for j,x in enumerate(a):
        m=amount*clip(1.-abs(xyz[j,0])/530.)
        k=GOLD if ticks[j]%5==0 else SOFT
        line(p,x,b[j],k,m*.78,2.4)
    line(p,a[0],a[-1],SOFT,.42*amount,1.5)
    p.restore()


def ring_guide(p,cam,t,q,k):
    clip_view(p)
    phase=q[5]
    center=np.array([0.,-111.,q[1]*1000.])
    axis=np.linspace(0.,math.tau,99)
    xyz=center+40.*np.c_[np.cos(axis),np.zeros(len(axis)),np.sin(axis)]
    u,v=cam.project([center,center+40.*np.array([np.cos(phase),0.,np.sin(phase)])])
    p.path(cam.project(xyz),CYAN,k*.69,2.25)
    line(p,u,v,GOLD,k,3.)
    ball(p,*u,CYAN,k,11.5)
    ball(p,*v,GOLD,k,7.)
    p.restore()


def mass_trace(p,cam,d,j,dx,k,v):
    if k+v<.001:
        return
    clip_view(p)
    x=np.arange(max(0.,j-26.),j+.01,.1)
    for c,z,alpha,r in ((GOLD,d.fixed(np.minimum(x,240.)),v,11.),(CYAN,d.cf(x),k,13.)):
        xyz=np.c_[z[:,0]+d.qfn(x)[:,0]*1.e3-dx,np.full(len(z),-119.),z[:,2]]
        xy=cam.project(xyz)
        for start in range(0,len(xy)-1,8):
            a=alpha*(start/len(xy))**.52
            p.path(xy[start:start+9],INK,.69*a,5.99)
            p.path(xy[start:start+9],c,a,3.3)
        ball(p,*xy[-1],c,alpha,r)
    p.restore()


def road_marks(p,cam,d,j,q,root,k,s,h,a,nose):
    clip_view(p)
    offset=q[0]*1.e3
    x=np.linspace(-444.,444.,296)
    profile=np.c_[x,np.full(len(x),-117.),lawn(x+offset)]
    if k>.001:
        xy=cam.project(profile)
        p.path(xy,INK,k*.75,5.2)
        p.path(xy,CYAN,k*.8,2.9)
        trace=d.a["right"]
        c0,z0=np.cos(q[5]),np.sin(q[5])
        track=trace@np.array([[c0,z0],[-z0,c0]])+[0.,q[1]*1.e3]
        u=track[np.argmin(track[:,1]-lawn(track[:,0]+offset))]
        start,end=cam.project([[u[0],-117.,u[1]],[0.,-117.,q[1]*1.e3]])
        line(p,start,end,GOLD,k,3.)
        ball(p,*start,GOLD,k,14.)
        ball(p,*end,CYAN,k,11.)
    if s>.001:
        theta=q[2]+q[3]
        fk=root+[-70.*np.cos(theta),0.,-70.*np.sin(theta)]
        foot=[0.,-96.6,q[1]*1.e3]
        hip,knee,foot=cam.project([root+[0.,-61.,0.],fk+[0.,-72.,0.],foot])
        line(p,hip,knee,CYAN,s)
        line(p,knee,foot,CYAN,s)
        for pos,c in ((hip,GOLD),(knee,CYAN),(foot,WHITE)):
            ball(p,*pos,c,s,14.)
    if h>.001:
        edge=d.lip-offset
        ruler(p,cam,edge,-137.,0.,80.,GOLD,h)
        ruler(p,cam,0.,-106.,0.,1000.*q[1]-50.,CYAN,h*gate(j,260.,291.,7.))
    if a>.001:
        spot=np.array([d.wall-offset,nose[1],nose[2]])
        u,v=cam.project([spot+[0.,0.,-49.],spot+[0.,0.,70.]])
        line(p,u,v,GOLD,a*.62)
        line(p,cam.project(spot),cam.project(nose),GOLD,a)
        ball(p,*cam.project(nose),GOLD,a,14.)
    p.restore()


def peg(p,cam,pt,c,a,ref=False):
    clip_view(p)
    v=cam.project(pt)
    if ref:
        line(p,v-[54.,0.],v+[54.,0.],c,.6*a,2.3)
        line(p,v-[0.,54.],v+[0.,54.],c,.6*a,2.3)
    ball(p,*v,c,a,20.)
    p.restore()


def overlay(f,s,t,pose,base):
    q,angle,floor,field,basis,shift,v,pinch,away,rise,r=pose
    d=f.d
    if t<54.:
        s.overlay(rolling,s.cam,q,gate(t,3.,53.46,2.5))
    if 11.<t<24.9:
        s.overlay(ring_guide,s.cam,t,q,gate(t,11.57,24.4,2.36))
    if field is not None:
        j=field[1]
        p=gate(t,78.,109.,4.3)
        leg=gate(t,105.25,120.,3.1)+gate(t,154.,171.,3.2)+gate(t,185.,195.9,2.2)
        curb=gate(t,197.3,204.3,1.78)
        wall=gate(t,215.4,222.7,2.28)
        if p+leg+curb+wall>.001:
            s.overlay(road_marks,s.cam,d,j,q,basis[:3,3],p,leg,curb,wall,getattr(s,"nose",None))
        if 100.<t<155.:
            s.overlay(mass_trace,s.cam,d,j,q[0]*1.e3,gate(t,101.,154.,3.7),gate(t,130.2,152.,3.))
        if 224.<t<238.7:
            from course_data import ring
            cloud=ring(q[2],d.outlines[0])
            foot=cloud[np.argmin(cloud[:,1])]
            pos=basis[:3,3]+[foot[0],0.,foot[1]]
            k=1.-ramp(pos[2]-80.,.1,5.)
            s.overlay(peg,s.cam,pos,GOLD,k*gate(t,224.,238.7,2.6))
    if 254.<t<279.:
        for i in range(3):
            s.pin(s.fix("Fastener_Yaw_"+str(i+1)),c=GOLD if i==0 else CYAN,r=14.,a=gate(t,256.8+i*1.73,277.,1.53))
    if 279.<t<304.:
        pos=base[:3,3]+base[:3,:3]@d.fold["joint_mm"]
        s.overlay(peg,s.cam,pos,GOLD,gate(t,287.75,291.98,.68))
    if 317.<t<335.:
        s.overlay(peg,s.cam,[0.,-96.6,50.],CYAN,gate(t,318.5,334.7,2.85),True)


def terrain(p,d,j):
    cap=min(5160.,max(2780.,d.sky[round(j),0]*1.e3))
    x=np.linspace(cap-479.,cap+479.,315)
    q=unit_chart(p,497,192,(-479.,479.),(-16.,16.),[-400.,-200.,0.,200.,400.],[-12.,0.,12.])
    q.trace(x-cap,lawn(x),GOLD,weight=3.25,mark=False)
    chart_mark(q,0.,float(lawn(cap)),CYAN)


def stability(p,d,k,y=392.,full=False):
    caption(p,y,"重心高度  /  mm       原片连续 87 帧",SOFT,1.,28)
    a=d.curve
    graph=unit_chart(p,y+105,196,(120,206),(94.,124.),[120,140,160,180,206],[96,102,108,114,120])
    graph.trace(a[:,0],a[:,4],GOLD,k,.91,2.92)
    graph.trace(a[:,0],a[:,3],CYAN,k,1.,3.9)
    row(p,y+389,"锁定髋膝",f"{d.spans[3]:.2f} mm",GOLD)
    row(p,y+449,"随路面补偿",f"{d.spans[2]:.2f} mm",CYAN)
    if full:
        caption(p,y+522,f"同一套越野轮，重心起伏减少 {d.gain:.1%}。",MINT,1.,29)


def sweep(p,d,k,rate=False):
    x=d.stats[:,0]
    y=d.stats[:,2 if rate else 1]
    q=unit_chart(p,484.,190.,(0.,3.2),(0.,8. if rate else 32.),[0.,.8,1.6,2.4,3.2],
                 [0.,2.,4.,6.,8.] if rate else [0.,8.,16.,24.,32.])
    q.trace(x,y,CYAN,k,weight=3.3)
    for i,c in ((4,GOLD),(9,MINT)):
        if k*14>i-.01:
            chart_mark(q,x[i],y[i],c)
    return q


def shock_plot(p,d,u,visible):
    s=d.impact["current"]
    cap=s[0]["limit_N"]
    v=s[0]["critical_mm"]
    curve=np.linspace(2.81,7.3,130)
    force=np.interp(1./curve,1./np.array([s[-1]["stop_mm"],s[0]["stop_mm"]]),[s[-1]["max_N"],s[0]["max_N"]])
    ensure(abs(float(np.interp(v,curve,force))-cap)<.18,"shock boundary")
    q=unit_chart(p,488.,181.,(2.8,7.3),(150.,595.),[3.,4.,5.,6.,7.],[200.,300.,400.,500.])
    q.trace(curve,force,CYAN,visible,1.,3.,False)
    q.limit(cap,RED,visible)
    for i,c in enumerate((RED,MINT)):
        if i==0 or u>.52:
            chart_mark(q,s[i]["stop_mm"],s[i]["max_N"],c,visible)


def intersect(p,d,angle):
    q=unit_chart(p,480.,195.,(0.,14.),(0.,112.),[0.,3.,6.,9.,12.,14.],[0.,25.,50.,75.,100.])
    v=d.angles[:,1:].sum(1)
    q.trace(d.angles[:,0],v,RED,1.,.69,3.17,False)
    z=float(np.interp(angle,d.angles[:,0],v))
    chart_mark(q,angle,z,RED if z>.001 else CYAN)
    return z
