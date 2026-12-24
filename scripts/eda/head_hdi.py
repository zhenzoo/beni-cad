from collections import Counter, defaultdict
from copy import deepcopy
import math

import sexpdata

from coupon import require
from editor_probe import measure
from head_check import compare_sheet, readback
from head_geometry import RING, VIA_CLEAR, TOL, conductors, inspect_board
from head_layout import Layout
from head_review import copy_project, read


def split_vias(source,diameter,drill):
    b=deepcopy(source)
    require(len(b["layers"])==8 and b["id"]=="Sensor", "study covers eight-layer camera only")
    b["vias"]=[]
    stubs=[]
    for v in source["vias"]:
        lo,hi=v["lo"],v["hi"]
        if v["technology"]!="filled stacked" or hi-lo==1:
            b["vias"].append(v)
            continue
        if 2<lo<5 or 2<hi<5:
            require(v["net"]=="AV_2V8" and (lo,hi)==(4,7),"unexpected buried tap")
            stubs.append([v["x"],v["y"]])
            lo=2
        path=[x for x in (0,1,2,5,6,7) if lo<=x<=hi]
        require((path[0],path[-1])==(lo,hi), "dropped capture layer")
        for a,c in zip(path,path[1:]):
            inner=(a,c)==(2,5)
            b["vias"].append(dict(v,lo=a,hi=c,d=diameter if inner else v["d"],drill=drill if inner else v["drill"]))
    return b,stubs


def adjust(b):
    import heapq
    import numpy as np
    import shapely as sh
    from shapely.geometry import Point,LineString,Polygon
    corrections=[]
    for row in b["routes"]:
        layer=row["layer"]
        if layer not in (2,5):
            continue
        line=LineString(row["pts"])
        holes=[v for v in b["vias"] if v["lo"]<=layer<=v["hi"] and v["net"]!=row["net"]]
        discs=[(Point(v["x"],v["y"]),.5*(v["d"]+row["w"])+VIA_CLEAR) for v in holes]
        if all(line.distance(pt)>=margin-TOL for pt,margin in discs):
            continue
        require(row["net"] in ("DV_1V2","AV_2V8"),"unreviewed power line")
        barriers=discs+[(LineString(s["pts"]),.5*(s["w"]+row["w"])+RING) for s in b["routes"]
                        if s["net"]!=row["net"] and s["layer"]==layer]
        def snap(p):
            q=tuple(round(v*20) for v in p)
            require(math.dist([v/20 for v in q],p)<TOL,"off grid")
            return q
        a,t=snap(row["pts"][0]),snap(row["pts"][-1])
        x0,y0,x1,y1=line.bounds
        x,y=np.mgrid[math.floor(x0*20)-8:math.ceil(x1*20)+9,math.floor(y0*20)-8:math.ceil(y1*20)+9]
        dots=sh.points(x/20,y/20)
        free=(sh.distance(line,dots)<=.4)&sh.contains(Polygon(b["outline"]).buffer(-.24),dots)
        for pos,r in barriers:
            if line.distance(pos)<r+.41:
                free &= sh.distance(pos,dots)>=r+.002
        usable=set(zip(x[free].tolist(),y[free].tolist()))
        require(a in usable and t in usable,"fixed points blocked")
        costs={(a,(0,0)):0.}
        queue=[(0.,0.,a,(0,0),[a])]
        while queue:
            _,cost,p,prev,path=heapq.heappop(queue)
            if p==t:
                break
            if cost>costs[(p,prev)]:
                continue
            for dx,dy in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                q=(p[0]+dx,p[1]+dy)
                if q not in usable or q in path or dx*prev[0]+dy*prev[1]<0:
                    continue
                d=(dx,dy)
                price=cost+math.hypot(dx,dy)+(0. if d==prev or p==a else 3.)
                if price>=costs.get((q,d),math.inf):
                    continue
                costs[q,d]=price
                heapq.heappush(queue,(price+math.dist(q,t),price,q,d,path+[q]))
        else:
            raise ValueError("no local power route")
        bends=[a]+[j for i,j,k in zip(path,path[1:],path[2:]) if (j[0]-i[0],j[1]-i[1])!=(k[0]-j[0],k[1]-j[1])]+[t]
        moved=[[x/20,y/20] for x,y in bends]
        geom=LineString(moved)
        require(geom.is_simple and all(geom.distance(pos)>=r-TOL for pos,r in barriers),"continuous edge check")
        corrections.append(dict(layer=layer,net=row["net"],before=row["pts"],after=moved,
                                length_delta_mm=round(geom.length-line.length,6)))
        row["pts"]=moved
    return corrections


def stacking(vias,report):
    via_map={v.uid:v for v in vias}
    columns=defaultdict(list)
    for v in vias:
        columns[v.xy].append(v)
    adjacency=set()
    for column in columns.values():
        ordered=sorted(column,key=lambda h:h.start)
        for left,right in zip(ordered,ordered[1:]):
            require(left.net==right.net and left.end==right.start,"bad vertical join")
            adjacency.add(tuple(sorted([left.uid,right.uid])))
    reported={tuple(sorted(k["uuid"] for k in r["items"])) for r in report["violations"]
              if r["type"]=="holes_co_located" and r["severity"]=="warning"}
    require(reported and reported<=adjacency,"unexplained hole overlap")
    occupied={xy for xy,items in columns.items() if len(items)>1}
    require(occupied=={via_map[ids[0]].xy for ids in reported},"missing stacked site")
    require(len(adjacency)==len(vias)-len(columns),"incomplete vertical graph")
    return dict(columns=len(columns),adjacent_joins=len(adjacency),stacked_sites=len(occupied),
                reported_pairs=len(reported),
                segment_counts={f"L{a+1}-L{b+1}":c for (a,b),c in sorted(Counter((v.start,v.end) for v in vias).items())})


def exercise(cli,work,out,model,native):
    evidence={}
    for name,diameter,hole in (("large",.328,.166),("compact",.303,.15),("detour",.303,.15)):
        b,taps=split_vias(model.data,diameter,hole)
        changes=adjust(b) if name=="detour" else []
        card=Layout(b)
        folder=work/("core-"+name)
        state=native(cli,folder,card)
        pcb=sexpdata.loads((folder/"Sensor.kicad_pcb").read_text("utf8"))
        profile,weak=inspect_board(folder,card)
        traces,holes=conductors(pcb,card.layers)
        report=read(folder/"refill.json")
        joins=stacking(holes,report)
        require(joins["reported_pairs"]==state["warnings"]["warning.holes_co_located"],"duplicate hole reports")
        breaches=[v for v in report["violations"] if v["severity"]=="error"]
        sample=sorted({v["description"] for v in breaches})
        evidence[name]=dict(diameter_mm=diameter,drill_mm=hole,drc=state,detours=changes,
                            via_track_events=len(weak),violations=weak[:8],taps=taps,
                            segments=len(traces),vias=len(holes),**joins,examples=sample[:3])
        require(not state["open_items"] and not state["parity"],"unexpected change in connectivity")
        if name=="large":
            require(state["errors"].get("clearance") and weak,"bore failure not detected")
        elif name=="compact":
            require(not breaches and weak,"expected independent screen failure")
        else:
            require(not breaches and not weak and changes,"power detour failed")
            require(not profile["thin_segments"] and not profile["undersize_rings"],"wrong rule settings")
    electrical=measure(cli,folder,"Sensor","U1",True,all_tracks=True)
    native_join=stacking(holes,read(folder/"drc.json"))
    outside=lambda record:{k:v for k,v in record.items() if k!="warning.holes_co_located"}
    require(native_join["reported_pairs"]==electrical["drc"]["warning.holes_co_located"],"pair mismatch")
    require(not electrical["erc"] and not electrical["unconnected"] and not electrical["parity"]
            and outside(electrical["drc"])==outside(state["warnings"]),"HDI release check drift")
    pins=compare_sheet(card,folder/"readback.xml")
    pads=readback(cli,card,folder)
    require(pins["terminals"]>pads["pads"]>0 and pins["named"]==len(card.data["nets"]),"HDI netlist drift")
    copy_project(folder,out)
    verified,weak=inspect_board(out,card)
    require(not weak and profile==verified,"copied stack changed")
    return profile,evidence,dict(pins=pins,pads=pads,drc=state,second_run=native_join)
