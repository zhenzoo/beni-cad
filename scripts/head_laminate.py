from head_process import *
from drive_fit import mf
from shapely.geometry.polygon import orient

LAM=SOURCE/"laminate"
def clean(q):
    return sh.orient_polygons(sh.remove_repeated_points(q,tolerance=.00014))

def mesh(g,z0,z1,idn):
    if z1<=z0:raise ValueError((idn,z0,z1))
    n=0
    pts=[]
    faces=[]
    volumes=[]
    for poly in g:
        poly=clean(poly)
        if not poly.is_valid:raise ValueError((idn,'profile',poly.bounds))
        paths=[np.asarray(q.coords[:-1]) for q in [poly.exterior,*poly.interiors]]
        data=np.concatenate(paths)
        if len(data)<3:continue
        top=np.asarray(mf.triangulate(paths,epsilon=1.e-8,allow_convex=False),np.int32)
        if len(top)==0:raise ValueError(("triangulation",idn,poly.bounds))
        m=len(data)
        a=np.arange(m,dtype=np.int32)
        b=np.roll(a,-1)
        start=0
        for p in paths:
            b[start+len(p)-1]=start
            start+=len(p)
        twice=np.concatenate((top+m,top[:,::-1],np.column_stack((a,b,a+m)),np.column_stack((a+m,b,b+m))),axis=0)
        vertices=np.vstack((np.column_stack((data,np.ones(m)*z0)),np.column_stack((data,np.ones(m)*z1))))
        pts.append(vertices)
        faces.append(twice+n)
        n+=m*2
        volumes.append(poly.area*(z1-z0))
    if n==0:raise ValueError(idn)
    v,i=np.vstack(pts),np.vstack(faces)
    vol=np.einsum("ij,ij->",v[i[:,0]],np.cross(v[i[:,1]],v[i[:,2]]))/6
    if abs(vol-sum(volumes))>.00001:raise ValueError((idn,"volume",vol,sum(volumes)))
    return v,i,vol,len(volumes)

def native(c):
    k=c["id"]
    syscount=len(c["layers"])
    out={}
    meta={}
    holes=defaultdict(list)
    gap_drill=defaultdict(list)
    gap_fill=defaultdict(list)
    for v in c["vias"]:
        pt=Point(v["x"],v["y"])
        body=v["drill"]*.5
        bore=pt.buffer(body,quad_segs=3)
        if v["role"]=="stitch":
            for l in range(syscount):holes[l].append(bore)
            wall=pt.buffer(body+.022,quad_segs=3)
            pillar=wall.difference(bore)
        else:wall=bore;pillar=bore
        for l in range(v["lo"],v["hi"]):
            gap_drill[l].append(wall)
            gap_fill[l].append(pillar)
    edge=Polygon(c['outline'])
    holes0=[Point(x,y).buffer(r,quad_segs=16) for x,y,r in c["holes"]+c.get("acoustic",[])+c.get("radio_holes",[])]
    base=edge.difference(sh.union_all(holes0))
    def emit(name,material,desc,process,sections,**details):
        pts=[];faces=[];total=0.;solids=0;count=0
        for pieces,z0,z1 in sections:
            v,i,r,a=mesh(pieces,z0,z1,name)
            pts.append(v);faces.append(i+count)
            count+=len(v);solids+=a;total+=r
        v=np.vstack(pts);i=np.vstack(faces)
        if c["orient"]=="Z":v=np.column_stack((-v[:,1],v[:,0],v[:,2]))
        else:v=v[:,[2,0,1]]
        v+=np.array(c["loc"],float)
        out[name+"v"]=v.astype('float32')
        out[name+"i"]=i
        meta[name]=dict(mat=material,title=desc,process=process,native_volume_mm3=round(total,8),solid_count=solids,**details)
    plies=[]
    fill=[]
    def layer(i):return c["foil_z"][i]-c["layers"][i]*.5,c["foil_z"][i]+c["layers"][i]*.5
    for i in range(syscount):
        z0,z1=layer(i)
        rows=[row for row in c["copper"] if row["layer"]==i]
        cuts=sh.union_all(holes[i])
        slices=[]
        for q in rows:
            profile=Polygon(q["boundary"],q["cutouts"])
            if q["net"]==GND:profile=profile.difference(cuts)
            slices.extend(shapes(profile))
        emit("Copper_%02d"%(i+1),"CU_ED","铜箔 L"+str(i+1),"内层蚀刻与外层图形电镀",[(slices,z0,z1)],layer=i+1,net_count=len(set(q["net"] for q in rows)))
        if i==syscount-1:break
        low=layer(i+1)[1]
        core=base.difference(sh.union_all(gap_drill[i]))
        plies.append((list(shapes(core)),low,z0))
        if gap_fill[i]:fill.append((gap_fill[i],low,z0))
    emit("Core","PCB_GLASS","玻纤板芯与层间介质","分层压合与钻孔",plies,stack=c["stack_daylight"])
    if fill:emit("Vias","CU_ED","铜填孔与孔壁","盲孔填铜与贯穿孔电镀",fill,count=len(c["vias"]))
    for l,t in [(0,"F"),(syscount-1,"B")]:
        z0,z1=layer(l)
        a,b=(z1,c["thickness"]*.5) if not l else (-c["thickness"]*.5,z0)
        sign=-1 if l else 1
        opened=[footprint(p) for p in c["pads"] if p["layer"]==l and p["mask_open"]]
        coated=base.difference(sh.union_all(opened+holes[l]))
        emit("Mask_"+t,"SOLDER_GREEN","感光阻焊 "+t,"涂覆、曝光与显影",[(list(shapes(coated)),a,b)],face=t)
        gold=[land_shape(p) for p in c["pads"] if p["layer"]==l and p["mask_open"]]
        if gold:
            al,ah=(z1,z1+.00408) if not l else (z0-.00408,z0)
            emit("Lands_"+t,"ENIG","焊盘镀层 "+t,"化学镍与浸金",[(gold,al,ah)],face=t)
    return meta,out

def build(k):
    t=time.monotonic()
    src=ASSEMBLY/(k+".json")
    b=json.loads(src.read_text("utf8"))
    data,m=native(b)
    LAM.mkdir(exist_ok=True)
    np.savez(LAM/(k+".npz"),**m)
    report=dict(items=data,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest())
    (LAM/(k+".json")).write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")
    print(k,len(data),sum(len(v) for name,v in m.items() if name.endswith("i")),round(time.monotonic()-t,2),flush=True)

if __name__=="__main__":
    for k in sys.argv[1:] or list(json.loads(RAW.read_text("utf8"))):build(k)
