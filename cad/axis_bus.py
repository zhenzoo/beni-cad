from clock_roll import unit,circle,ease,np,math
import json
import numpy as np
import math

R0=.633
Z0=49.805
Z1=66.048
R=.377
RC=.213
ZV=68.426
def relief(j,a,A,q):
    r=R0+A*np.sin(np.pi*q)**2
    return circle(r,np.pi*j+a*ease(q),Z0+(Z1-Z0)*q)
def running(p):
    return float(np.linalg.norm(np.diff(p,axis=0),axis=1).sum())
L0=running(relief(0,np.radians(270.),.036,np.linspace(0.,1.,721)))
def slack(a):
    q=np.linspace(0.,1.,193)
    lo=0.
    hi=1.97
    for _ in range(28):
        mid=(lo+hi)*.5
        if running(relief(0,a,mid,q))<L0:lo=mid
        else:hi=mid
    return (lo+hi)*.5

def curve(corners,limits,n=11):
    pts=np.array(corners,float)
    result=[pts[0]]
    for i,(a,b,c) in enumerate(zip(pts,pts[1:],pts[2:])):
        u=unit(b-a)
        v=unit(c-b)
        angle=math.acos(float(np.clip(np.dot(u,v),-1.,1.)))
        if angle<1.e-6:continue
        r=limits[i]
        l=r*math.tan(angle*.5)
        p=b-u*l
        if (p-result[-1]).dot(u)<.001 or np.linalg.norm(c-b)<l+.001:raise ValueError((a,b,c,l))
        k=unit(v-u*np.cos(angle))
        q=np.linspace(0.,angle,n+1)
        result.extend(p+r*(np.sin(q)[:,None]*u[None,:]+(1.-np.cos(q))[:,None]*k[None,:]))
    result.append(pts[-1])
    return np.stack(result)
def guides(j,section,a=0.):
    x=(-1)**j*R0
    if section=="Root":
        y=2.61+1.72*j
        return curve([(4.64,y,31.909),(4.64,y,46.973),(x,0.,48.26),(x,0.,Z0)],[1.277,1.219])
    if section=="Swing":
        return relief(j,a,slack(a),np.linspace(0.,1.,193))
    if section=="Link":
        y=20.645+2.47*j
        out=curve([(x,0.,Z1),(x,0.,ZV),(x,y,ZV),(19.72,y,ZV),(19.72,y,83.57),(16.45,y,83.57),(16.45,y,85.521)],
            [1.92,2.51,1.09,1.06,1.088])
        return out@np.array([[np.cos(a),np.sin(a),0.],[-np.sin(a),np.cos(a),0.],[0.,0.,1.]])
    raise KeyError(section)

def tube(centers,inside,outside,twist=0.,sides=20,zaxis=False):
    delta=unit(np.diff(centers,axis=0))
    direction=unit(np.vstack([delta[:1],delta[:-1]+delta[1:],delta[-1:]]))
    direction[[0,-1]]=[0.,0.,1.]
    e=np.zeros_like(direction)
    e[0]=(math.cos(twist),math.sin(twist),0.)
    for j in range(1,len(direction)):
        a,b=direction[j-1],direction[j]
        v=np.cross(a,b)
        w=np.cross(v,e[j-1])
        e[j]=e[j-1]+w+np.cross(v,w)/(1+a@b)
    ang=np.arctan2(e[-1,1],e[-1,0])-twist
    a=np.pi*2./sides*np.arange(sides)[None,:]-np.linspace(0.,ang,len(e))[:,None]
    normal=e[:,None,:]*np.cos(a)[:,:,None]+np.cross(direction,e)[:,None,:]*np.sin(a)[:,:,None]
    p=centers[:,None,:]
    rings=[p+outside*normal]
    if inside:rings.append(p+inside*normal)
    v=np.concatenate([r.reshape(-1,3) for r in rings])
    top=len(v)
    grid=np.arange(top).reshape(len(rings),len(p),sides)
    f=[]
    def surface(q,r,reverse):
        a,b=q.ravel(),r.ravel()
        c,t=np.roll(r,-1,axis=-1).ravel(),np.roll(q,-1,axis=-1).ravel()
        if reverse:b,t=t,b
        f.extend([np.stack([a,b,c],1),np.stack([a,c,t],1)])
    for n in range(len(rings)):surface(grid[n,:-1],grid[n,1:],n==0)
    if inside:
        surface(grid[0,0],grid[1,0],False)
        surface(grid[0,-1],grid[1,-1],True)
    else:
        v=np.vstack([v,p[0],p[-1]])
        for n in [0,1]:
            q=grid[0,-n]
            f.append(np.stack([q,np.roll(q,-1 if n else 1),np.full(len(q),top+n)],1))
    return v.astype("float32"),np.vstack(f).astype("int32"),1

def build(b):
    from head_fixture import Fixture
    from build_module import group
    g=group(b.d,"Head_Power_Pair",b.root)
    obj=Fixture(b.d,b.r,g)
    for j,role in enumerate(["Bus","Return"]):
        for sec,title,motion in [("Root","接入","yaw_stator"),("Swing","余量","yaw_pigtail"),("Link","上引","yaw_rotor")]:
            obj.motion=motion
            pts=guides(j,sec)
            name="Power_"+sec+"_"+role
            net=["PACK","GND"][j]
            wire=["正极","回流"][j]
            data=dict(order=[net],endpoints=["Yaw.JV."+str(j+1),"CPU.JHV."+str(j+1)],thickness_mm=RC*2,developed_length_mm=running(pts),span=sec)
            obj.web(name,"云台电源"+wire+" · "+title,"CU_ED",tube(pts,0.,RC),"软绞线等效连续截面",["PCB_Yaw_Core","PCB_CPU_Core"],**data)
            coat=pts.copy()
            if sec=="Root":coat[0,2]+=.32
            if sec=="Link":coat[-1,2]-=.32
            obj.web(name+"_Skin","绝缘层"+wire+" · "+title,["JACKET_RED","JACKET_INK"][j],tube(coat,RC,R),"柔性护套",["Head_"+name],thickness_mm=R-RC,span=sec)
            b.checks[name]=dict(data,neutral_mm=pts.tolist())
            for row in b.r.items[-2:]:
                row.update(evidence="Yaw.JV to CPU.JHV branch. Beni V1.1 E.1 excursion.",confidence="Reconstruction. Strands, wear and thermal life not measured.")
                b.d.getObject(row["id"]).EvidenceScope=row["confidence"]
