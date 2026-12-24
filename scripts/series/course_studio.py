from __future__ import annotations
import numpy as np
from studio_gl import MODEL_FRAG
from stage_mesh import ensure
from trail_contact import lawn
from exhibits import Inserts


SURFACE="""
float sqr(float v){return v*v;}
float sand(vec2 q){
    vec2 i=floor(q);
    vec2 f=fract(q);
    f=f*f*(3.-2.*f);
    return mix(mix(hash31(vec3(i,4.)),hash31(vec3(i+vec2(1.,0.),4.)),f.x),
        mix(hash31(vec3(i+vec2(0.,1.),4.)),hash31(vec3(i+vec2(1.,1.),4.)),f.x),f.y);
}
float edge(float x,float w){return 1.-smoothstep(w*.81,w,abs(x));}
float repeatLine(float p,float period,float w){return edge(mod(p+period*.5,period)-period*.5,w);}
vec4 groundShade(){
    vec2 q=obj.xy;
    float d=length(pos.xy*vec2(.86,1.));
    vec3 K=normalize(lamp);
    vec3 n=normalize(nrm);
    float light=max(.01,dot(n,K));
    float spot=exp(-sqr(d/365.));
    float e=abs(q.y);
    float h=max(flags.x-obj.z,0.);
    float wheel=exp(-sqr((e-96.6)/(12.+h*.5))-sqr(pos.x/(16.+h*.54)))*exp(-h*.037);
    float body=exp(-sqr((pos.x-flags.y+9.)/98.)-sqr(q.y/118.))*exp(-h*.009);
    float shade=max(.17,1.-.31*body-.83*wheel);
    float micro=hash31(floor(obj*1.9));
    float fine=sand(q*.31);
    float pool=sand(q*.033);
    float tuft=sand(q*.11);
    float a=base.a;
    vec3 c=base.rgb;
    float trace=exp(-sqr((e-96.6)/13.));
    float printx=mod(q.x+abs(e-96.6)*.54,9.);
    float tread=.43+.57*smoothstep(.4,1.9,printx)*(1.-smoothstep(5.4,7.,printx));
    float imprint=trace*tread*(1.-smoothstep(-2.,14.,pos.x));
    if(flags.z<3.5){
        float strip=smoothstep(425.,620.,q.x+55.*(pool-.5))*(1.-smoothstep(5980.,6230.,q.x));
        float dirt=smoothstep(1580.,1840.,q.x+140.*(pool-.5))*(1.-smoothstep(2680.,2940.,q.x+140.*(pool-.5)));
        vec3 moss=mix(vec3(.135,.234,.134),vec3(.355,.44,.198),.68*pool+.32*tuft);
        vec3 soil=mix(vec3(.215,.147,.093),vec3(.58,.435,.26),.54*pool+.46*tuft);
        vec3 slate=mix(vec3(.156,.18,.20),vec3(.27,.302,.31),.6*pool+.4*tuft);
        c=mix(slate,mix(moss,soil,dirt),strip);
        c*=1.+(.42*strip+.11)*(fine-.5)+(.21+.18*strip)*(micro-.5);
        c*=1.-imprint*(.18+.25*strip);
        c*=.91+.17*light;
        float stripe=edge(e-165.,1.9)*edge(mod(q.x+36.,92.)-38.,31.);
        c=mix(c,vec3(.61,.66,.62),.62*(1.-strip)*stripe);
        c=mix(c,vec3(.83,.6,.27),edge(q.x-flags.w-4.,3.));
    }else if(flags.z<4.5){
        c*=.72+.36*abs(dot(K,n))+.22*tuft;
        c*=1.-imprint*.65;
    }else if(flags.z<5.5){
        vec2 v=obj.yz;
        float seam=max(repeatLine(v.y-80.,75.,.88),repeatLine(v.x+floor((v.y-80.)/75.)*77.,154.,.9));
        float warn=clamp(edge(v.y-237.,5.)+edge(v.y-91.,2.),0.,1.);
        c=vec3(.24,.31,.325)*(.86+.25*sand(v*.089)+.19*micro);
        c=mix(c,vec3(.07,.107,.115),.86*seam);
        c=mix(c,mix(vec3(.73,.44,.2),vec3(.17,.20,.19),step(.51,fract(.028*(v.x-v.y)))),warn);
        c*=.66+.43*abs(dot(n,K));
        c*=.89+.11*spot;
        c*=1.-.31*exp(-sqr(pos.x/143.)-sqr(q.y/99.)-sqr((obj.z-167.)/88.));
        c*=1.-.61*exp(-sqr((obj.z-80.)/15.));
        return vec4(c,a*(1.-smoothstep(315.,820.,d)));
    }else{
        c=mix(vec3(.194,.235,.25),vec3(.376,.365,.326),.32*micro+.68*sand(obj.yz*.094));
        c=mix(c,vec3(.88,.53,.16),edge(obj.z-76.,4.2)*(.7+.3*edge(mod(q.y-obj.z*.56,28.)-15.,7.)));
        c*=.78+.29*light;
    }
    c*=shade*(.58+.58*spot);
    c*=1.-.33*smoothstep(198.,385.,e);
    a*=1.-smoothstep(265.,427.,e);
    a*=1.-smoothstep(444.,910.,d);
    return vec4(c,a);
}
"""


def shader():
    marker="void main(){"
    assert MODEL_FRAG.count(marker)==1
    return MODEL_FRAG.replace(marker,SURFACE+marker+"""
    if(flags.z>2.5){
        radiance=groundShade();
        vec3 normal=normalize(nrm);
        detail=vec4(dot(normal,L),dot(normal,U),dot(normal,F),dot(eye-pos,F));
        return;
    }
""")


def quad(xyz):
    a,b,c,d=np.asarray(xyz,float)
    return np.array([a,b,c,d]),np.array([[0,1,2],[0,2,3]])


def strip(x0,x1,z=0.):
    x=np.linspace(x0,x1,int(np.ceil((x1-x0)/3.))+1)
    h=lawn(x)+z
    v=np.c_[np.repeat(x,2),np.tile([-442.,442.],len(x)),np.repeat(h,2)]
    start=np.arange(0,len(v)-2,2)
    f=np.vstack([start[:,None]+[0,2,1],start[:,None]+[1,2,3]])
    return v,f


def grass(rng,density):
    x=rng.uniform(520.,6120.,density)
    y=rng.uniform(-354.,354.,density)
    cut=np.abs(np.abs(y)-96.6)
    keep=((x<rng.uniform(1600.,1780.,density))|(x>rng.uniform(2670.,2870.,density)))&(cut>8.2)
    x=x[keep]
    y=y[keep]
    m=len(x)
    h=lawn(x)
    a=np.column_stack((x,y,h-.32))
    angle=rng.uniform(-np.pi,np.pi,m)
    w=rng.uniform(.22,1.23,(m,1))
    edge=w*np.column_stack((np.sin(angle),np.cos(angle),np.zeros(m)))
    length=rng.uniform(1.4,7.8,m)*np.clip((cut[keep]-5.)/14.,.18,1.)
    length*=np.clip(np.minimum(x-520.,6120.-x)/165.,.14,1.)
    top=a+np.c_[length*.24+np.sin(x*.07)*.61,rng.normal(0.,.89,m),length]
    v=np.stack((a-edge,a+edge,top),axis=1).reshape(-1,3)
    return v,np.arange(len(v)).reshape(-1,3)


def gravel(rng,count):
    center=rng.uniform([1630.,-305.],[2810.,305.],(count,2))
    x,y=center.T
    k=(abs(abs(y)-96.6)>14.)&(x>rng.uniform(1630.,1820.,count))&(x<rng.uniform(2640.,2810.,count))
    x,y=x[k],y[k]
    pts=np.c_[x,y,lawn(x)-.35]
    b=np.array([[-1.,-.7,0.],[.91,-.74,0.],[.65,.86,0.],[-.72,.76,0.],[-.17,.08,1.]])
    radii=rng.uniform([.6,.8,.65],[2.86,2.7,2.29],(len(x),1,3))
    v=pts[:,None,:]+b*radii
    tri=np.array([[0,1,4],[1,2,4],[2,3,4],[3,0,4]])
    f=tri+np.arange(len(x))[:,None,None]*5
    return v.reshape(-1,3),f.reshape(-1,3)


def scenery(g,lip,wall):
    g.surface_shader=shader()
    g.terrain={}
    objects=Inserts(g)
    def add(label,kind,geom,color=(.2,.3,.25)):
        name="Course_"+label
        v,f=geom
        objects.add(name,"Head_Prime_Window",v,f,np.eye(4),color=color)
        g.terrain[name]=kind
    add("field",3,strip(-1200.,lip))
    add("sidewalk",3,strip(lip,10340.,80.))
    add("edge",6,quad([[lip,-440.,0.],[lip,-440.,80.],[lip,440.,80.],[lip,440.,0.]]))
    add("wall",5,quad([[wall,-304.,80.],[wall,-304.,355.],[wall,304.,355.],[wall,304.,80.]]))
    add("cap",5,quad([[wall,-304.,355.],[wall+33.,-304.,355.],[wall+33.,304.,355.],[wall,304.,355.]]))
    add("butt",5,quad([[wall,-304.,80.],[wall+33.,-304.,80.],[wall+33.,-304.,355.],[wall,-304.,355.]]))
    rng=np.random.default_rng(140205)
    for i,col in enumerate(((.22,.35,.15),(.32,.44,.185),(.253,.396,.192),(.42,.47,.18),(.19,.28,.108))):
        add("leaf"+str(i),4,grass(rng,41000),col)
    for i,col in enumerate(((.59,.465,.31),(.35,.23,.123),(.495,.39,.284))):
        add("grit"+str(i),4,gravel(rng,1985),col)
    objects.apply()
    g.fields=np.array([g.lookup[name] for name in g.terrain])
    g.kinds=np.array(list(g.terrain.values()))
    ensure(len(g.fields)==len(g.kinds),"ground shapes")


def stage(s,pos,hub,lip,k):
    if k<.0001:
        return
    g=s.g
    sel=g.fields
    s.show(sel,k,0)
    s.transform[sel]=np.eye(4)
    s.transform[sel,0,3]=-pos
    s.props[sel,0]=hub[2]-50.
    s.props[sel,1]=hub[0]
    s.props[sel,2]=g.kinds
    s.props[sel,3]=lip
    s.ground=1.-.94*k
