import json,math,itertools,sys
import shapely as sh
from yaw_layout import Card,rt,cu,proc,art,fit,singles,V,G,publish

RAW=rt.SOURCE/"encoder_floorplan.json"
Z0=48.91
T=.541
ID=10.934
OD=17.094
PHASE="AacCBbaACcbB"
ORDER="ABC"
HALLS=[75./7+i*120. for i in range(3)]
CONTACT=[(-72.,13.99),(-65.,13.99),(-58.,13.99),(-24.,13.24),(-18.4,13.24),(-12.8,13.24),(-7.2,13.24),(-1.6,13.24)]
ART={"H"+str(j+1):["13AD"] for j in range(3)}
SIG=["PH_"+s for s in "ABC"]+["HALL_"+s for s in "ABC"]+[V,G]

def uv(angle,r=12.318,tan=0.):
    a=math.radians(angle)
    return r*math.sin(a)+tan*math.cos(a),-r*math.cos(a)+tan*math.sin(a)
def tip(i,j):
    return uv(i*30.,tan=(j*2-1)*(-.336 if PHASE[i].islower() else .336))
def route_order(s,entry):
    def cost(order):
        return math.dist(entry,tip(order[0],0))+sum(math.dist(tip(a,1),tip(b,0)) for a,b in zip(order,order[1:]))+.52*math.dist(uv(135.),tip(order[-1],1))
    return min(itertools.permutations(i for i,q in enumerate(PHASE) if q.upper()==s),key=cost)

def ring():
    c=Card("Encoder",(0.,0.,Z0+T*.5),(2*OD,2*OD),T,1.5,[(0.,0.,ID)])
    c.b.update(outline=list(sh.Point(0.,0.).buffer(OD,quad_segs=64).exterior.coords)[:-1],
        rationale="Hall sensing and 12 wound coils, Y connection. Hidden circuitry, commutation alignment and laminated core are inferred.",
        evidence="TI DRV5013ADQDBZR SLIS150N DBZ0003A. 12N14P design at 6704ZZ fixed shaft, not OEM.",
        winding_order=PHASE,winds={},phase_sequence=SIG,sensor_angles_deg=HALLS)
    for i,(name,(a,r)) in enumerate(zip(SIG,CONTACT)):
        u,v=uv(a,r)
        d=1.026 if i<3 else .731
        p=c.add("J"+str(i+1),"WIRE",u,v,(d,d,.15),0,5,name)
        c.pad(p,1,name,0,0,d,d,"land","loom")
    for j,s in enumerate(ORDER):
        path=route_order(s,uv(*CONTACT[j]))
        node="PH_"+s
        for k,i in enumerate(path):
            n="W"+s+str(k+1) if k<3 else "STAR"
            c.b["winds"][i+1]=dict(start=node,end=n,entry=tip(i,0),exit=tip(i,1),turns=26,sign=PHASE[i])
            for h in [0,1]:
                u,v=tip(i,h)
                ref="L%02d%s"%(i+1,"pn"[h])
                q=c.add(ref,"WIRE",u,v,(.379,.379,.059),0,0,PHASE[i])
                c.pad(q,1,[node,n][h],0.,0.,.402,.402,"land","coil")
            node=n
    for i,a in enumerate(HALLS):
        u,v=uv(a,14.59)
        fn="HALL_"+ORDER[i]
        p=c.add("H"+str(i+1),"DBZ3",u,v,(1.30,2.92,1.12),0,0,"13AD",source="DRV5013ADQDBZR")
        for k,(x,y,t,net) in enumerate([(-1.05,.95,"VCC",V),(-1.05,-.95,"OUT",fn),(1.05,0,"GND",G)]):
            c.pad(p,k+1,net,x,y,1.30,.60,"land",t)
        for k,(dev,val,u1,u2) in enumerate([("C","100n",V,G),("R","1k",V,fn),("C","1n5",fn,G)]):
            x,y=uv(15.+120.*i+[-1.,8.8,18.6][k],14.45)
            rot=90 if abs(x)>abs(y) else 0
            c.pair(dev,val,x,y,u1,u2,"0402",rot,5)
    return c.b

def main():
    b=ring()
    err=fit(b)+singles(b)
    if err:raise ValueError(err)
    proc.RECORDS["DBZ3"]="TI DRV5013AD DBZ, SOT-23 three pin, top sensitive face"
    rt.RAW=proc.RAW=RAW
    rt.CAP.update({net:.82 for net in [p["net"] for p in b["pads"]] if net.startswith(("PH_","W","STAR"))})
    rt.CAP[V]=.299
    RAW.write_text(json.dumps({"Encoder":b},ensure_ascii=False,indent=1),"utf8")
    b=rt.run("Encoder","--refresh" in sys.argv)
    if cu.review(b) is None:raise ValueError("copper")
    publish(b,ART)

if __name__=="__main__":main()
