from board_router import *
import shapely as sh
from itertools import product

TERMINALS={
    "MINUS":([(-10.3,-13.96),(-8.2,27.15),(-6.15,27.15)],[(-10.3,-13.96),(-10.3,21.7),(-7.25,27.15)],6.6),
    "PLUS":([(9.55,-5.77),(8.2,27.15),(6.15,27.15)],[(9.55,-5.77),(9.55,21.7),(7.25,27.15)],6.6),
    "B0":([(-9.65,-27.27),(-10.3,-19.64)],[(-9.65,-27.27),(-10.3,-19.64)],4.5),
    "B4":([(9.65,-27.27),(10.2,-22.15)],[(9.65,-27.27),(10.2,-22.15)],4.5),
    "FUSED":([(10.2,-18.85),(9.55,-13.94)],[(10.2,-18.85),(9.55,-13.94)],4.1),
    "DD":([(10.2,-12.22),(10.2,-7.477)],[(10.2,-12.22),(10.2,-7.477)],3.8)}


def plane(b,m):
    b["link_banks"]={}
    top=0
    bot=5
    for net,(terms,line,w) in TERMINALS.items():
        rail=LineString(line).buffer(.5*w,quad_segs=3)
        rail=rail.intersection(box(-17,-29.15,17,29.15))
        if net=="MINUS":rail=rail.union(box(-18.34,-16.,-10.,22.3))
        if net=="PLUS":rail=rail.union(box(8.,-6.87,18.34,23.82))
        rings=[]
        for n,(u,v) in enumerate(terms):
            seen=[]
            pts=sorted((math.hypot(i,j),i,j) for i,j in product(range(-6,7),repeat=2))
            p0=m[0,net]
            foreign=unary_union([g for (l,n1),g in m.items() if n1!=net])
            prior=unary_union([Point(via["x"],via["y"]) for via in b['vias']])
            for _,i,j in pts:
                pos=Point(round(u+i*.31,4),round(v+j*.31,4))
                if p0.boundary.distance(pos)<.187 or not p0.contains(pos):continue
                if not rail.buffer(-.2).contains(pos) or foreign.distance(pos)<.322:continue
                if prior.distance(pos)<.551:continue
                if any(pos.distance(old)<.55 for old in seen):continue
                seen.append(pos)
                if len(seen)==(5 if len(terms)<3 or n==0 else 3):break
            print(net,u,v,"vias",len(seen))
            if not seen:raise ValueError(("vias",net,u,v))
            b["link_banks"][f"{net}.{n}"]=[(q.x,q.y) for q in seen]
            b["vias"]+=[dict(net=net,x=q.x,y=q.y,d=.36,drill=.18,bank=n) for q in seen]
            rings+=seen
        for k in range(6):
            any_old=m.get((k,net),Polygon())
            v=unary_union([q.buffer(.178,quad_segs=3) for q in rings])
            copper=any_old.union(v)
            if k in ([1,4,bot] if net in ("MINUS","PLUS") else [4,bot]):
                keepout=unary_union([g for (l,n1),g in m.items() if l==k and n1!=net])
                ch=rail.difference(keepout.buffer(.155,quad_segs=3))
                g=[p for p in shapes(ch) if all(p.contains(q) for q in rings)]
                if not g:print("split",net,k)
                else:
                    copper=copper.union(g[0])
                    groups=[b["link_banks"][f"{net}.{n}"] for n in range(len(terms))]
                    def bridges(d):
                        for shape in shapes(g[0].buffer(-d)):
                            s=shape.buffer(d+.001)
                            if all(any(s.intersects(Point(*xy)) for xy in group) for group in groups):return True
                        return False
                    print(net,k,"neck",max([d*.2 for d in range(1,25) if bridges(d*.1)] or [0.]))
            m[k,net]=copper
    if make_graph(m,b,True):raise ValueError("bank continuity")
    out=serialize(m)
    after=recover(out)
    if make_graph(after,b,True):raise ValueError("bad export")
    b["copper"]=out


if __name__=="__main__":
    path=OUTPUT/"gauge_4s.json"
    b=json.loads(path.read_text("utf8"))
    if "link_banks" not in b:plane(b,recover(b['copper']))
    persist(b,WORK/"bank_trial.json")
