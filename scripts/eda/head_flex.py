import math

import numpy as np


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def unit(x):
    size=np.linalg.norm(x)
    need(size>1.e-8,"zero length edge")
    return x/size


def bend_reference(bridge):
    points=np.array(bridge["controls"])
    result=[]
    for a,b,c in zip(points,points[1:],points[2:]):
        cut=.47*min(np.linalg.norm(b-a),np.linalg.norm(c-b))
        i,j=(unit(v)[[0,2]] for v in (b-a,c-b))
        q=-i.dot(j-i)/(j-i).dot(j-i)
        det=i[0]*j[1]-i[1]*j[0]
        need(0<q<1 and abs(det)>.8,"revisit legacy fillet")
        radius=2*cut*np.linalg.norm((1-q)*i+q*j)**3/abs(det)
        result.append(dict(radius=round(float(radius),7),inner=round(float(radius-(.066 if det>0 else .062)),7),
                           station=round(float(q),6)))
    return result


def copper_width(source,bridge):
    v=source["Head_Flex_Bridge_Lanes_v"]
    c=bridge["controls"][0]
    tip=v[(abs(v[:,0]-c[0])<.00002)&(abs(v[:,2]-c[2])<.1)]
    edges=np.unique(np.round(tip[:,1],5))
    width=np.diff(edges)[::2]
    need(len(width)==bridge["pins"] and np.ptp(width)<.00003,"trace width")
    return round(float(np.mean(width)),5)


def solve_corner(native):
    bridge=native["bridge"]
    inner=round(sum(bridge["gauges"])*10,6)
    mouth=native["parts"]["PCB_ISP_JX_Case"]["bounds"][0]
    obstacle=native["parts"]["PCB_ISP_JS_Case"]["bounds"][3]
    offset=round(bridge["controls"][-1][2]-native["contacts"]["PCB_ISP_JX_Fingers"][0][2]+bridge["gauges"][2],6)
    slack=round((mouth-obstacle-inner-2*offset)/3,6)
    x=round(obstacle+offset+slack,6)
    r=round(inner+offset+slack,6)
    need(slack>0 and 2*r<bridge["controls"][-3][2]-bridge["controls"][-2][2],"no elbow corridor")
    return dict(x=x,r=r,min_inside=inner,slack=slack,x_sd=obstacle,x_mouth=mouth,outer=offset)


def profile(native,setting,count):
    src=native["bridge"]
    p=np.array(src["controls"])
    radius=np.array([2.60,2.60,setting["r"],setting["r"]])
    p[3:5,0]=setting["x"]
    ends=[float(p[i][0]-native["parts"][k+"_Case"]["bounds"][0]) for i,k in ((0,"PCB_CPU_JI"),(-1,"PCB_ISP_JX"))]
    z=setting["outer"]
    thick=sum(src["gauges"])
    need(abs(p[0,2]+z-src["gauges"][2]-native["contacts"]["PCB_CPU_JI_Fingers"][0][2])<1.e-7,
         "changed contact plane")
    lateral=np.array([0.,1.,0.])
    points=[]
    def add(v,d):
        length=0 if not points else points[-1][-1]+np.linalg.norm(v-points[-1][0])
        need(not points or length>points[-1][-1],"folded centre path")
        points.append((v,d,lateral,unit(np.cross(d,lateral)),float(length)))
    first=unit(p[1]-p[0])
    last=unit(p[-1]-p[-2])
    straight=[float(np.linalg.norm(p[i]-p[j])-r) for i,j,r in ((1,0,radius[0]),(-1,-2,radius[-1]))]
    add(p[0],first)
    add(p[0]+first*ends[0],first)
    bends=[]
    for index,(a,b,c,r) in enumerate(zip(p,p[1:],p[2:],radius)):
        i,j=(unit(d-lateral*d[1]) for d in (b-a,c-b))
        need(abs(i.dot(j))<1.e-8,"non-orthogonal bend")
        sign=np.cross(i,lateral).dot(j)
        bends.append(dict(centre=(b+(j-i)*r).tolist(),r=float(r),inside=round(float(r-(thick-z if sign>0 else z)),7)))
        if index==2:
            start=points[-1][0]
            step=b-r*i-start
            need(step[0]>0,"impossible flat jog")
            for q in np.linspace(0.,1.,count+1)[1:-1]:
                add(start+step*np.array([q,3*q*q-2*q**3,q]),i)
        for t in np.linspace(0.,math.pi*.5,count+1):
            add(b+(math.sin(t)-1)*r*i+(1-math.cos(t))*r*j,math.cos(t)*i+math.sin(t)*j)
    need(straight[0]>ends[0] and straight[1]>ends[1],"bend enters socket")
    add(p[-1]-last*ends[1],last)
    add(p[-1],last)
    x=np.array([q[0] for q in points])
    delta=np.diff(x,axis=0)
    length=np.linalg.norm(delta,axis=1)
    actual_width=np.linalg.norm(delta[:,[0,2]],axis=1)/length
    cu=-z+src["gauges"][2]+.5*src["gauges"][1]
    path=x+cu*np.array([q[3] for q in points])
    lengths=np.linalg.norm(np.diff(path,axis=0),axis=1)
    centre_path=path.copy()
    tips=[]
    for end,k in ((0,"PCB_CPU_JI"),(-1,"PCB_ISP_JX")):
        spring=native["contacts"][k+"_Fingers"][0]
        middle=.5*(spring[0]+spring[3])
        centre_path[end,0]=middle
        tips.append(round(abs(middle-p[end][0]),6))
    working=np.linalg.norm(np.diff(centre_path,axis=0),axis=1)
    report=dict(bends=bends,length=round(points[-1][-1],7),copper=round(float(lengths.sum()),7),
                between_contacts=round(float(working.sum()),7),tip_offsets=tips,
                equivalent_length=round(float((working/actual_width).sum()),7),min_width_factor=round(float(actual_width.min()),7),
                embedded=ends,straight=straight,past_mouth=np.round(np.subtract(straight,ends),7).tolist(),
                input_controls=p.tolist(),stations=x.tolist(),chord_error=round(float((max(radius)+z)*(1.-math.cos(math.pi/(4*count)))),8))
    return points,report


def build_samples(native,archive,folder):
    from head_fixture import laminate,frames
    bridge=native["bridge"]
    s=solve_corner(native)
    w=copper_width(archive,bridge)
    n=bridge["pins"]
    width=bridge["width"]
    pitch=bridge["pitch"]
    core,cu,seal=bridge["gauges"]
    cols=[-width*.5]+[pitch*(j-(n-1)*.5)+side*w*.5 for j in range(n) for side in [-1,1]]+[width*.5]
    store={}
    variants={}
    for name,setting,count in [("facing",s,6),("slot",{**s,"x":round(s["x_sd"]-.1,6)},18),
                               ("coarse",s,12),("candidate",s,36),("fine",s,72)]:
        low=-s["outer"]
        front=low+seal
        edge=front+cu
        if name=="facing":
            controls=bridge["controls"]
            raw,_=frames(controls,[0,1,0])
            y=np.array([0.,1.,0.])
            pts=[(p,t,y,unit(np.cross(t,y)),a) for p,t,u,v,a in raw]
            dimensions=dict(length=pts[-1][-1],stations=[p.tolist() for p,t,u,v,a in pts])
            for end,step in ((0,1),(-1,-1)):
                p,t,u,v,a=pts[end]
                x=p[0]-2.0
                q=p.copy()
                q[0]=x
                need(min(p[0],pts[end+step][0][0])<x<max(p[0],pts[end+step][0][0]),"old socket bend")
                pts.insert(1 if not end else -1,(q,t,u,v,a+step*(p[0]-x)))
        else:
            pts,dimensions=profile(native,setting,count)
        variants[name]=dimensions
        for part,lo,hi,sites in (("Core",edge,edge+core,pts),("Copper",front,edge,pts),("Seal",low,front,pts[1:-1])):
            v,f,num=laminate(sites,cols if part=="Copper" else [-width*.5,width*.5],lo,hi,part=="Copper")
            need(num==(n if part=="Copper" else 1),"changed copper split")
            store[name+"_"+part+"_v"]=v
            store[name+"_"+part+"_f"]=f
    np.savez(folder/"alternates.npz",**store)
    return dict(width=w,legacy=bend_reference(bridge),settings=s,variants=variants)


def manifold(meshes,key):
    import manifold3d as mf
    m=mf.Mesh64(np.ascontiguousarray(meshes[key+"_v"],dtype="f8"),np.ascontiguousarray(meshes[key+"_f"],dtype="u8"))
    body=mf.Manifold(m)
    if body.status()!=mf.Error.NoError:
        m.merge()
        body=mf.Manifold(m)
    need(body.status()==mf.Error.NoError and not body.is_empty() and body.volume()>0,"mesh reconstruction "+key)
    return body


def lower_bound(a,b):
    return float(np.linalg.norm(np.maximum(0,np.maximum(np.array(a[0:3])-b[3:6],np.array(b[:3])-a[3:]))))


def inspect(part,scene,limit):
    result={}
    bb=part.bounding_box()
    for k,shape in scene.items():
        if lower_bound(shape.bounding_box(),bb)>=limit:
            continue
        g=part.min_gap(shape,limit)
        if g<limit:
            vol=0.
            if g<.00004:
                overlap=part^shape
                need(overlap.status()==part.status(),"failed intersection "+k)
                vol=overlap.volume()
            result[k]=[round(g,7),round(vol,8)]
    return result


def assemblies(native,store):
    scene={}
    for k,v in native["parts"].items():
        if v.get("triangles") and v["active"] and not k.startswith("Head_Flex_Bridge"):
            scene[k]=manifold(store,k)
    return scene


def split(m):
    return sorted(m.decompose(),key=lambda q:q.bounding_box()[1])


def continuity(lanes,fingers,index):
    need(len(fingers)==len(lanes)==len(index),"conductor count")
    valid=[]
    near=1.
    distances=[]
    for i,t in enumerate(fingers):
        wire=lanes[index[i]]
        gap=t.min_gap(wire,.5)
        distances.append(round(gap,7))
        if gap<.00003:
            valid.append(i)
        for other in (i-1,i+1):
            if 0<=other<len(lanes):
                near=min(near,t.min_gap(lanes[index[other]],1.))
    return dict(count=len(valid),min_mm=min(distances),max_mm=max(distances),adjacent_mm=round(near,7))


def verified_ends(records,n):
    need(set(records)=={"CPU","ISP"},"missing terminal readback")
    for k,t in records.items():
        need(t["count"]==n and t["max_mm"]<.00003,k+" open strip")
        need(t["adjacent_mm"]>.00003,k+" touches adjacent")


def scan(native,base,scene,options,flex):
    from head_review import negative
    n=native["bridge"]["pins"]
    fing={"CPU":"PCB_CPU_JI_Fingers","ISP":"PCB_ISP_JX_Fingers"}
    fingers={k:split(scene[r]) for k,r in fing.items()}
    result={}
    faults=[]
    for name in ("legacy","facing","slot","coarse","candidate","fine"):
        meshes=base if name=="legacy" else options
        prefix="Head_Flex_Bridge"
        fields=dict(Core=prefix,Copper=prefix+"_Lanes",Seal=prefix+"_Seal") if name=="legacy" else {
            k:name+"_"+k for k in ("Core","Copper","Seal")}
        bodies={k:manifold(meshes,t) for k,t in fields.items()}
        lanes=split(bodies["Copper"])
        need(all(len(split(bodies[q]))==1 for q in ("Core","Seal")),"broken laminate")
        contacts={k:continuity(lanes,f,list(range(n))) for k,f in fingers.items()}
        if name=="legacy":
            faults.append(negative("legacy copper side",lambda:verified_ends(contacts,n),"CPU open strip"))
            need(all(t["count"]==0 and abs(t["min_mm"]-.110)<.00003 for t in contacts.values()),"legacy contact change")
        else:
            verified_ends(contacts,n)
        if name=="candidate":
            err=dict(contacts)
            err["ISP"]=continuity(lanes,fingers["ISP"],list(reversed(range(n))))
            faults.append(negative("mirror ISP contact order",lambda:verified_ends(err,n),"ISP open strip"))
            missing={"CPU":contacts["CPU"]}
            faults.append(negative("ignored ISP",lambda:verified_ends(missing,n),"missing terminal readback"))
        clear={k:inspect(body,scene,1.) for k,body in bodies.items()}
        collisions=[dict(layer=k,object=j,mm3=q[1]) for k,m in clear.items() for j,q in m.items() if q[1]>.000001]
        need(bool(collisions)==(name=="slot"),"unexpected interference "+name+" "+str(collisions))
        if name=="slot":
            need({t["object"] for t in collisions}=={"PCB_ISP_JS_Case"},"wrong obstacle")
        if name=="facing":
            bends=[t["radius"]-b for t,b in zip(flex["legacy"],(.052,.052,.076,.052))]
        elif name=="legacy":
            bends=[t["inner"] for t in flex["legacy"]]
        else:
            bends=[t["inside"] for t in flex["variants"][name]["bends"]]
        threshold=flex["settings"]["min_inside"]
        need((min(bends)>=threshold)==(name not in ("legacy","facing")),"radius witness "+name)
        outside=[(q[0],layer,j) for layer,m in clear.items() for j,q in m.items() if j not in fing.values()]
        sd=min(m["PCB_ISP_JS_Case"][0] for m in clear.values())
        result[name]=dict(contacts=contacts,collisions=collisions,closest=min(outside),sd_mm=sd,
                          min_inside=round(min(bends),6),probe=clear)
    series=[flex["variants"][t] for t in ("coarse","candidate","fine")]
    near=[result[t]["sd_mm"] for t in ("coarse","candidate","fine")]
    need(abs(near[1]-near[2])<.001 and abs(series[1]["length"]-series[2]["length"])<.002,
         "arc discretization")
    need(abs(near[1]-near[2])<=abs(near[0]-near[2]),"clearance convergence")
    return result,faults


def insertion(scene,native):
    import manifold3d as mf
    result={}
    for key,idx in (("PCB_CPU_JI",0),("PCB_ISP_JX",-1)):
        bridge=native["bridge"]
        x,y,z=bridge["controls"][idx]
        mouth=scene[key+"_Case"].bounding_box()[0]
        depth=x-mouth
        height=sum(bridge["gauges"][:2])
        side=1 if idx==0 else -1
        tip=native["contacts"][key+"_Fingers"][0][2]
        base=min(tip,tip-side*height)
        width=bridge["width"]
        length=depth+1.
        def interval(start,end):
            shape=mf.Manifold.cube((length+end-start,width,height)).translate((mouth+start-length,y-width*.5,base))
            return {k:v[1] for k,v in inspect(shape,scene,.001).items() if v[1]>.000001}
        steps=[dict(mm=round(float(at),6),collides=interval(at,at)) for at in np.linspace(0,depth,11)]
        swept=interval(0.,depth)
        need(not steps[-1]["collides"],"straight end overlaps")
        if idx:
            need("PCB_ISP_JS_Case" in steps[0]["collides"] and "PCB_ISP_JS_Case" in swept,"missing slot interference")
        else:
            need(not swept,"unexpected JI obstruction")
        result[key]=dict(depth=round(depth,6),height=height,section=round(length,6),steps=steps,swept=swept,
                         latch_sweep=None,stiffener=None,force=None)
    return result


def access(native,scene,hands):
    import manifold3d as mf
    driver=[]
    for i in range(1,5):
        name="Head_Post"+str(i)+"_M2"
        x,y=native["axes"][name][0][:2]
        top=native["parts"][name]["bounds"][5]
        tool=mf.Manifold.cylinder(102.-top,1.,1.,128).translate((x,y,top))
        block={k:v[1] for k,v in inspect(tool,scene,.001).items() if v[1]>.000001}
        need(set(block)=={"Head_Cowl_Dorsal"},"driver obstruction")
        driver.append(dict(screw=name,start=top,end=102.,radius=1.,obstacles=block))
    scans={}
    for side in ("CPU","ISP"):
        for kind in ("P50","P95"):
            label=side+"_"+kind
            blocks={}
            for part in ("thumb","index"):
                tip=manifold(hands,label+"_"+part)
                result=inspect(tip,scene,.001)
                blocks[part]={k:v[1] for k,v in result.items() if v[1]>.000001}
            witness="Head_RF1_Cable" if side=="CPU" else "PCB_ISP_Core"
            need(any(witness in c for c in blocks.values()),"grip challenge")
            scans[label]=blocks
    return dict(driver=driver,grips=scans,scope="Local interference witnesses. No driver engagement or full hand reach.")



def feed_shapes(native,s,folder,count=48):
    from head_fixture import laminate
    src=native["bridge"]
    _,y,z=src["controls"][-1]
    edge=s["x_mouth"]
    depth=src["controls"][-1][0]-edge
    x=s["x"]
    r=s["r"]
    free=edge-x-r
    upright=src["controls"][-3][2]-z-2*r
    span=free+depth+math.pi*r/2+upright
    width=src["width"]*.5
    lo=-s["outer"]
    hi=lo+sum(src["gauges"])
    face=lo+src["gauges"][2]
    lateral=np.array([0.,1.,0.])
    need(free>0 and upright>0,"no preform")
    models={}
    frames=[]
    def curve(u):
        if u<=0:
            a=0.
            p=(x,y,z+r-u)
        elif u>=math.pi*r/2:
            a=math.pi/2
            p=(x+r+u-math.pi*r/2,y,z)
        else:
            a=u/r
            p=(x+r-r*math.cos(a),y,z+r-r*math.sin(a))
        d=np.array([math.sin(a),0.,-math.cos(a)])
        return np.array(p),d,lateral,np.cross(d,lateral),float(u)
    def band(tag,a,b,lower,upper):
        sites=[curve(a)]+[curve(t) for t in np.linspace(0.,math.pi*r/2,count+1) if a+1.e-7<t<b-1.e-7]+[curve(b)]
        v,f,_=laminate(sites,[-width,width],lower,upper,False)
        models[tag+"_v"],models[tag+"_f"]=v,f
        return sites
    for j,t in enumerate(np.linspace(0,depth,11)):
        label="advance"+str(j)
        end=math.pi*r/2+free+t
        sites=band(label,end-span,end,face,hi)
        band(label+"_seal",end-span,end-depth,lo,face)
        length=sum(np.linalg.norm(q[0]-p[0]) for p,q in zip(sites,sites[1:]))
        need(abs(length-span)<.0002 and abs(sites[-1][0][0]-edge-t)<1.e-6,"invalid pay-in")
        frames.append(dict(label=label,advance=round(float(t),6),start=sites[0][0].tolist(),tip=sites[-1][0].tolist(),
                           section=round(length,7),bent_exposed=round(max(0.,depth-free-t),7)))
    band("union",-depth-upright,math.pi*r/2+free+depth,face,hi)
    band("union_seal",-depth-upright,math.pi*r/2+free,lo,face)
    np.savez(folder/"feed.npz",**models)
    return dict(length_mm=round(span,7),initial_straight=round(free,7),r_mm=r,inside_mm=round(r-hi,7),
                feed_states=frames,angle_deg=90.,stiffener_allowed_mm=round(free,7),release=False)


def guided_path(scene,archive,task):
    positions=task["feed_states"]
    need(len(positions)==11 and abs(positions[0]["advance"])<.00001 and positions[0]["bent_exposed"]>0,
         "missing curved tip case")
    need(abs(positions[-1]["tip"][0]-positions[0]["tip"][0]-positions[-1]["advance"])<.00001,"wrong pay-in")
    for row in positions+[{"label":"union"}]:
        minima=[]
        for suffix in ("","_seal"):
            name=row["label"]+suffix
            strip=manifold(archive,name)
            v=inspect(strip,scene,.7)
            need(not any(p[1]>.000001 for p in v.values()),"guide intersects "+name+" "+str(v))
            minima.append(v["PCB_ISP_JS_Case"][0])
        row["sd_gap_mm"]=min(minima)
    fixed=task["initial_straight"]
    need(fixed>0 and fixed<positions[-1]["advance"],"stiffener control")
    task["min_sd_mm"]=min(q["sd_gap_mm"] for q in positions)
    task["constraint"]="Local 90 degree path without stiffener. Tip material traverses bend. No latch, tooling, strain, pressure or fatigue proof."
    return task
