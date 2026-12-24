import head_route as route
from head_route import *
from shapely import STRtree
from shapely.validation import make_valid
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
from collections import deque

def antenna(b):
    part=next(p for p in b["parts"] if p["ref"]=="ANTB")
    px,py=part["u"],part["v"]
    def run(x,w):return LineString([(px+u,py+v) for u,v in x]).buffer(w*.5,cap_style="flat",join_style="mitre")
    strip=run([(-7.2,2.249),(6.83,2.249),(6.83,-.268),(-2.51,-.268),(-2.51,-1.964)],.702)
    neck=run([(-.768,-2.26),(-.768,-.269)],.681)
    ret=run([(-5.16,-2.26),(-5.16,-1.88),(-2.51,-1.88),(-2.51,-.27)],.76)
    return unary_union((strip,neck,ret))

def group(c):
    groups=defaultdict(list)
    for p in c["pads"]:
        groups[p["layer"],p["net"]].append(land_shape(p))
        if p["ref"]=="ANTB" and p["net"]==GND:groups[0,GND].append(box(p["x"]-.199,20.905,p["x"]+.199,21.997))
    for q in c["routes"]:groups[q["layer"],q["net"]].append(LineString(q["pts"]).buffer(q["w"]*.5,quad_segs=4))
    for v in c["vias"]:
        poly=Point(v["x"],v["y"]).buffer(v["d"]*.5,quad_segs=6)
        for i in range(v['lo'],v['hi']+1):groups[i,v["net"]].append(poly)
    g={k:sh.union_all(v) for k,v in groups.items()}
    return g

def layer_edge(c,loss=.212,pours=False):
    edge=border(c,loss)
    if pours:
        for x,y,r in c.get("acoustic",[])+c.get("radio_holes",[]):edge=edge.difference(Point(x,y).buffer(r+loss,quad_segs=16))
        for item in c.get("keepout",[]):
            u,v,r,t=item["bounds"]
            edge=edge.difference(box(u-.2,v+.014,r+.2,t+.31))
    return edge

def dc_net(c):
    if c["id"]!="CPU":return c
    d=dict(c)
    for k in ("pads","vias","routes"):d[k]=[dict(q,net=GND) if q["net"]=="BT_FEED" else q for q in c[k]]
    return d

def install_ifa(c,g):
    if c["id"]!="CPU":return
    metal=antenna(c)
    land={p["net"]:land_shape(p) for p in c["pads"] if p["ref"]=="ANTB"}
    if set(land)!={GND,"BT_FEED"}:raise ValueError("IFA terminals")
    for n in land:
        if metal.intersection(land[n]).area<.05:raise ValueError("open antenna terminal")
        if not g[0,n].intersection(metal).difference(land[n].buffer(.364)).is_empty:raise ValueError("unexpected antenna tap "+n)
    for (l,n),shape in g.items():
        if l==0 and n not in land and shape.distance(metal)<.065:raise ValueError(("RF keepout",n))
    for i in range(len(c["layers"])):
        if (i,"BT_FEED") in g:g[i,GND]=unary_union([g[i,GND],g.pop((i,"BT_FEED"))])
    g[0,GND]=unary_union([g[0,GND],metal])
    c["tie"]=dict(physical="shorting arm of inverted F",net="BT_FEED",dc=GND,reference="fcc/ant_gain_1.pdf page 2",scope="continuity only, no impedance result",xy=list(metal.exterior.coords))

def planes(c,g):
    edge=layer_edge(c,.246,True)
    for i in c["planes"]:
        p=[v for (l,n),v in g.items() if l==i and n!=GND]
        gap=sh.union_all([v.buffer(.107,quad_segs=3) for v in p])
        plane=edge.difference(gap)
        main=g[i,GND]
        full=[main]+[q for q in shapes(plane) if q.intersects(main)]
        g[i,GND]=sh.union_all(full)

def widen(c,g):
    edge=layer_edge(c,.257,True)
    track=defaultdict(list)
    for tr in c["routes"]:
        n=tr["net"]
        w=CAP.get(n)
        if not w:
            if n.startswith(("BT_","WF0","WF1","ANT","RF_P")):w=.132
            elif n.startswith("LED_"):w=.16
            else:continue
        track[tr["layer"],n].append(LineString(tr["pts"]).buffer(w*.5,quad_segs=3))
    face={}
    for (i,n),p in g.items():face.setdefault(i,[]).extend((n,q) for q in shapes(p))
    for i,a in face.items():
        if i not in c['channels']:continue
        keys=sorted((n for j,n in track.keys() if i==j),key=lambda t:-CAP.get(t,0))
        tree=STRtree([q for n,q in a])
        for n in keys:
            clip=sh.union_all(track[i,n]).intersection(edge)
            others=set()
            for v in shapes(clip):
                others.update(int(x) for x in tree.query(v,predicate="dwithin",distance=.139))
            avoid=[a[j][1] for j in others if a[j][0]!=n]
            barriers=sh.union_all([s.buffer(.091,quad_segs=3) for s in avoid])
            shapeset=clip.difference(barriers)
            m=g[i,n]
            sh.prepare(m)
            add=[p for p in shapes(shapeset) if m.intersects(p) and p.area>.005]
            if not add:continue
            q=sh.union_all(add+[m])
            g[i,n]=q
            a.extend((n,s) for s in shapes(q))
            tree=STRtree([r for _,r in a])

def contour(g):
    for poly in shapes(g):
        for p in shapes(sh.set_precision(poly,.0005).simplify(.0016)):
            if p.is_valid and p.area>.0001:yield p

def pack(g):
    path=[]
    for (i,n),shape in sorted(g.items()):
        for p in contour(shape):
            def coords(r):return [[round(x,5),round(y,5)] for x,y in list(r.coords)[:-1]]
            path.append(dict(layer=i,net=n,boundary=coords(p.exterior),cutouts=[coords(r) for r in p.interiors if Polygon(r).area>.00017]))
    return path

def recover(path):
    data=defaultdict(list)
    for q in path:
        g=Polygon(q["boundary"],q["cutouts"])
        if not g.is_valid:raise ValueError(("invalid contour",q['layer'],q["net"]))
        data[q["layer"],q["net"]].append(g)
    return {k:sh.union_all(v) for k,v in data.items()}

def drill_shapes(c):
    on=defaultdict(list)
    for i,v in enumerate(c["vias"]):
        for l in range(v["lo"],v["hi"]+1):on[l].append(i)
    err=[]
    closest=2.
    for l,indices in on.items():
        polys=[Point(c["vias"][i]["x"],c["vias"][i]["y"]) for i in indices]
        tree=STRtree(polys)
        for j,k in np.array(tree.query(polys,predicate="dwithin",distance=.405)).T:
            if j>=k:continue
            v,w=(c["vias"][indices[t]] for t in (j,k))
            gap=polys[j].distance(polys[k])-.5*(v["drill"]+w["drill"])
            if gap<.058:err.append(("drill",l,indices[j],indices[k],round(gap,4),v["net"],w["net"]))
            closest=min(closest,gap)
    return err,round(closest,5)

def topology(c,g,verify_rules=True):
    index=defaultdict(list)
    refs=defaultdict(list)
    bylayer=defaultdict(list)
    netname={}
    vertices={}
    errors=[]
    edge=layer_edge(c,.182)
    for key,poly in g.items():
        l,n=key
        for q in shapes(poly):
            i=len(vertices)
            vertices[i]=q
            netname[i]=n
            index[key].append(i)
            bylayer[l].append(i)
    graph=[set() for _ in vertices]
    def link(ids):
        for i in ids:graph[i].update(ids)
    lookup={}
    for key,v in index.items():
        lookup[key]=(v,STRtree([vertices[j] for j in v]))
    def hit(key,pt):
        if key not in lookup:return []
        ids,tree=lookup[key]
        return [ids[r] for r in tree.query(pt,predicate="intersects")]
    min_gap=99
    if verify_rules:
        sh.prepare(edge)
        for l,keys in bylayer.items():
            a=[vertices[j] for j in keys]
            distances=STRtree(a)
            for i,poly in zip(keys,a):
                if not edge.covers(poly):errors.append(("edge",l,netname[i],list(map(lambda t:round(t,3),poly.bounds))))
            for x,y in distances.query(a,predicate="dwithin",distance=.15).T:
                if x>=y:continue
                s,t=netname[keys[x]],netname[keys[y]]
                if s==t:continue
                dist=a[x].distance(a[y])
                if dist<.063:errors.append(("gap",l,s,t,round(dist,5)))
                min_gap=min(min_gap,dist)
    for p in c["pads"]:
        xy=anchor(p)
        pt=Point(mm(xy[0]),mm(xy[1]))
        touched=hit((p["layer"],p["net"]),pt)
        if len(touched)!=1:errors.append(("land",nt(p),p["net"],touched))
        else:refs[p["net"]].append((nt(p),touched[0]))
    for v in c["vias"]:
        pt=Point(v["x"],v["y"])
        a=[]
        for l in range(v['lo'],v['hi']+1):
            keys=hit((l,v["net"]),pt)
            if len(keys)!=1:errors.append(("via",l,v["net"],v['x'],v['y'],keys))
            else:a+=keys
        link(a)
    seen=set()
    for n,term in refs.items():
        pending=[term[0][1]]
        while pending:
            seed=pending.pop()
            if seed in seen:continue
            seen.add(seed)
            pending.extend(graph[seed]-seen)
        absent=[k for k,i in term if i not in seen]
        if absent:errors.append(("open",n,len(absent),absent[:8]))
    loose=[(k,[i for i in v if i not in seen]) for k,v in index.items() if set(v)-seen]
    if loose:errors.append(("island",len(loose),loose[:4]))
    return errors,dict(minimum_copper_mm=round(min_gap,6),islands=len(vertices),reachable=len(seen),groups=len(refs),contacts=sum(map(len,refs.values())))

def enforce(b,g,title):
    err,info=topology(b,g)
    print(b['id'],title,info,len(err),err[:5],flush=True)
    return info,err

def length(c,n):
    return sum(LineString(q["pts"]).length for q in c["routes"] if q["net"]==n)+sum(c["foil_z"][v["lo"]]-c["foil_z"][v["hi"]] for v in c["vias"] if v["net"]==n)

def tuning(c):
    pairs=["CLK","D0","D1","D2","D3","LC","RC","LD","RD","XUSB"]
    for prefix in ("D4_","D5_"):
        for edge in ["CK","DQS0","DQS1","WCK0","WCK1","RDQS0","RDQS1"]:
            for sub in ("A","B"):pairs.append((prefix+edge+"_t_"+sub,prefix+edge+"_c_"+sub))
    out={}
    edge=layer_edge(c,.33,True)
    signatures=group(c)
    for pref in pairs:
        v,w=[pref+"+",pref+"-"] if type(pref) is str else pref
        val={n:length(c,n) for n in [v,w]}
        if min(val.values())==0:continue
        n=min(val,key=val.get)
        goal=max(val.values())-val[n]
        remain=goal
        corr=[]
        cache={}
        for rep in range(8):
            if remain<.04:break
            choices=[]
            for i,q in enumerate(c["routes"]):
                if q["net"]!=n:continue
                l=q['layer']
                for j,(a,b) in enumerate(zip(q["pts"],q["pts"][1:])):
                    size=math.dist(a,b)
                    if size>1.09:choices.append((-size,i,j,l,a,b))
            gain=0.
            take=None
            for dist,i,j,l,a,b in sorted(choices):
                if l not in cache:
                    g=[q for (z,u),p in signatures.items() if l==z and u!=n for q in shapes(p)]
                    cache[l]=STRtree(g)
                tree=cache[l]
                dist*=-1
                d=(np.array(b)-a)/dist
                normal=np.array([-d[1],d[0]])
                for step in [1.,.77,.55,.361,.248,.171,.115,.08]:
                    extra=remain*step
                    a0=min(.238,(dist-.684)/4.)
                    if a0<.101:continue
                    if extra<4*(math.sqrt(2.)-1.)*a0+.124:
                        r0=min((dist-.715)*.5,extra/(2*(math.sqrt(2.)-1)))
                        if r0<.049:continue
                        span=r0*2+.337
                        path=[(0.,0.),(r0,r0),(r0+.337,r0),(span,0.)]
                        extra=2*r0*(math.sqrt(2.)-1.)
                    else:
                        if extra>3.05:continue
                        straight=(extra-4*a0*(math.sqrt(2.)-1))*.5
                        span=a0*4+.289
                        path=[(0.,0.),(a0,a0),(a0,a0+straight),(2*a0,2*a0+straight),(span-2*a0,2*a0+straight),
                              (span-a0,a0+straight),(span-a0,a0),(span,0.)]
                    if extra<=gain:continue
                    for frac in [.5,.22,.78,.02,.98]:
                        x=.189+(dist-span-.378)*frac
                        for r in [-1,1]:
                            replace=[list(np.round(np.array(a)+d*(x+dx)+normal*(r*dy),5)) for dx,dy in path]
                            shape=LineString(replace)
                            if len(tree.query(shape,predicate="dwithin",distance=.118)) or not edge.covers(shape):continue
                            row=c["routes"][i]["pts"]
                            newrow=row[:j+1]+replace+row[j+1:]
                            seg=LineString(newrow)
                            if not seg.is_simple:continue
                            small=LineString(replace)
                            if len(row)>2:
                                if j>0 and small.distance(LineString(row[:j+1]))<.164:continue
                                if j<len(row)-2 and small.distance(LineString(row[j+1:]))<.164:continue
                            if any(math.dist(mid,point)<.168 for point in row for mid in replace):continue
                            gain=extra
                            take=(i,j,newrow)
                            break
                        if take and gain==extra:break
                    if gain>=remain-.01:break
                if gain>=remain-.01:break
            if take is None:break
            i,j,newrow=take
            c["routes"][i]["pts"]=newrow
            corr.append(round(gain,4))
            remain-=gain
        if corr:
            for z in set(q["layer"] for q in c["routes"] if q["net"]==n):
                signatures[z,n]=sh.union_all([signatures[z,n]]+[LineString(q["pts"]).buffer(q["w"]/2,quad_segs=4) for q in c["routes"] if n==q["net"] and q["layer"]==z])
        out[v]=dict(with_net=w,before=round(goal,5),after=round(abs(length(c,v)-length(c,w)),5),compensated=corr,mm=[round(length(c,t),5) for t in (v,w)])
    c['matched']=out
    return out

def review(b):
    error,gap=drill_shapes(b)
    if error:print("drill errors",len(error),error[:5],flush=True)
    begin=time.time()
    tuning(b)
    g=group(b)
    planes(b,g)
    info,issues=enforce(b,g,"nominal")
    if issues or error:
        (OUT/(b['id']+".violations.json")).write_text(json.dumps(error+issues,indent=1),encoding="utf8")
        return None
    widen(b,g)
    install_ifa(b,g)
    data=pack(g)
    a=recover(data)
    info,issues=enforce(dc_net(b),a,"poured")
    if issues:
        (OUT/(b['id']+".violations.json")).write_text(json.dumps(issues,indent=1),encoding="utf8")
        return None
    b["copper"]=data
    info["min_drill_gap_mm"]=gap
    b["copper_report"]=info
    out=OUT/(b["id"]+".json")
    out.write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print(b['id'],"saved",round(time.time()-begin,2),out.stat().st_size,flush=True)
    return b

def batch():
    arg=argparse.ArgumentParser()
    arg.add_argument("cards",nargs="*")
    arg.add_argument("--jobs",default=3,type=int)
    a=arg.parse_args()
    todo=a.cards or list(json.loads(RAW.read_text("utf8")))
    def job(s):
        b=json.loads(target(s).read_text('utf8'))
        return review(b) is not None
    with ThreadPoolExecutor(a.jobs) as pool:
        status=list(pool.map(job,todo))
    if not all(status):raise ValueError([n for n,ok in zip(todo,status) if not ok])

if __name__=="__main__":batch()
