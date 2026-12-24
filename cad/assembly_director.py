from shot_design import View,ease,ramp,camera_path
from dataclasses import dataclass
from math import sin,cos,pi

FPS=24
SETS=(
    ("body",0,50,"release"),
    ("pack",50,115,"release"),
    ("dock",115,145,"release"),
    ("loom",145,190,"release"),
    ("drive",190,245,"release"),
    ("eyes",245,295,"release"),
    ("spread",295,365,"release"),
    ("surface",365,376,"solid"),
    ("section",376,417,"mid"),
    ("head",417,450,"mid"),
    ("torso",450,495,"mid"),
    ("tooth",495,531,"stereo"),
    ("gears",531,567,"solar"),
    ("motor",567,606,"hub"),
    ("refit",606,669,"release"),
    ("home",669,708,"release")
)
START={k:a for k,a,b,t in SETS}
DURATION=SETS[-1][2]

def V(a,e,p,h,l=88.,u=960.,v=540.):return View(a,e,p,h,u,v,l)
@dataclass
class Frame:
    index:int
    name:str
    plane:str
    duration:int
    local:int
    t:float
    progress:float
    floor:bool
    view:View

def view(i):
    name,a,b,slicer=next(w for w in SETS if w[1]<=i<w[2])
    p=i-a
    n=b-a
    t=p/(n-1)
    r=ramp(t,0.,1.)
    u=.38*t+.62*r
    q=0.
    floor=False
    if name=="body":
        v=V(-17.-20.*u,8.3+4.3*u,(0.,0.,113.),302.-22.*u,59.,1276.,522.)
        floor=True
    elif name=="pack":
        floor=True
        q=.217*t
        v=V(-150.,9.8,(0.,0.,108.),265.,79.,1181.,531.).blend(
            V(-127.,13.5,(-62.,0.,110.),297.,79.,1195.,516.),.23*t+.77*ease(t,.12,.96))
    elif name=="dock":
        q=.217+.095*t
        v=V(-128.,15.,(-36.,0.,111.),159.,104.,1255.,510.).blend(V(-138.,10.8,(-38.,0.,107.),125.,111.,1191.,498.),u)
    elif name=="loom":
        q=.312+.096*t
        v=V(-152.+11.*u,7.-4.*u,(-23.-1.95*u,26.1,109.5),39.-5.*u,95.,1187.,537.)
    elif name=="drive":
        q=.408+.228*t
        v=V(-135.,11.,(-82.,0.,108.),298.,86.,1088.,539.).blend(
            V(-146.,14.,(-41.,0.,119.),423.,89.,981.,551.),u)
    elif name=="eyes":
        q=.636+.247*t
        v=V(-37.,9.,(11.,0.,258.),178.,87.,1264.,544.).blend(
            V(-24.,13.,(40.,0.,302.),192.,91.,1226.,541.),u)
    elif name=="spread":
        q=.883+.117*(1.-(1.-min(1.,p/40.))**2)
        v=V(-44.,17.,(-44.,-9.,118.),625.,101.,962.,550.).blend(
            V(-37.4,14.4,(-49.,-21.,137.),609.,89.,957.,543.),u)
    elif name in {"surface","section"}:
        v=V(-92.8,5.,(0.,0.,111.),276.,121.,1229.,532.)
        if name=="section":v=v.blend(V(-87.6,4.,(0.,0.,110.),261.,127.,1226.,529.),ramp(t,.15,1.05))
    elif name=="head":
        v=V(-95.+6.*u,4.,(5.,0.,176.),112.-9.*u,126.,1190.,543.)
    elif name=="torso":
        v=V(-92.+3.*u,5.,(-8.+13.*u,0.,109.),155.-16.*u,107.,1166.,540.)
    elif name in {"tooth","gears"}:
        f=(i-495)/71.
        v=V(-90.9+3.*f,5.,(15.-9.*f,-35.,107.),110.-24.*f,124.,1186.,533.)
    elif name=="motor":
        v=V(-94.+5.*u,3.6,(0.,-76.,48.-6.*u),94.-9.*u,98.,1210.,536.)
    elif name=="refit":
        q=1.-(.32*t+.68*r)
        v=camera_path(t,[
            (0.,V(-42.,18.,(-46.,-10.,122.),639.,102.)),
            (.34,V(-40.,17.,(-56.,0.,105.),548.,93.)),
            (.59,V(-38.,14.,(-66.,0.,111.),354.,79.)),
            (1.,V(-34.,10.,(1.,0.,109.),291.,65.))])
    elif name=="home":
        floor=True
        v=V(-34.+10.*u,10.-3.6*u,(1.,0.,109.),291.+13.*u,65.,960.+85.*u,540.)
    else:raise ValueError(name)
    return Frame(i,name,slicer,n,p,t,q,floor,v)
