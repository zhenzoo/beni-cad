from build_module import App,Part
from assembly_sources import *
import gc,sys,time

def read(j,rows,doc):
    states={}
    t0=time.monotonic()
    data=App.openDocument(str(WORK/j/"assembly.FCStd"))
    for k,(job,a) in rows.items():
        if j!=job:continue
        obj=data.getObject(k)
        if obj is None or obj.MaterialKey!=a["material_key"]:raise ValueError((job,k))
        if obj.TypeId=="Mesh::Feature":
            if a.get("representation")!="laminate":raise ValueError((job,k,"type"))
            n=obj.Mesh.CountFacets
            if n!=a["polygons"]:raise ValueError((j,k,n))
            states[k]=dict(volume_mm3=a["volume_mm3"],geometry="mesh",facets=n)
        else:
            shape=obj.Shape
            items=shape.Solids
            volume=shape.Volume
            if volume<=0 or not items:raise ValueError((job,k,"volume",volume))
            volumes=[float(q.Volume) for q in items]
            if min(volumes)<=0 or abs(sum(volumes)-volume)>max(.0001,volume*.0002):raise ValueError((k,"oriented volume",min(volumes),sum(volumes),volume))
            states[k]=dict(volume_mm3=volume,geometry="brep",solids=volumes,faces=len(shape.Faces))
        if len(states)%160==0:print(j,len(states),round(time.monotonic()-t0,1),flush=True)
    App.closeDocument(data.Name)
    if set(states)!={k for k,(x,a) in rows.items() if x==j}:raise AssertionError(j)
    output=AS_BUILT/"receipts"
    dump(output/(j+".json"),dict(source=doc["sha256"],parts=states,records=sha(WORK/j/"assembly.json")))
    print("closed",j,len(states),round(time.monotonic()-t0,1),flush=True)

def run(picks):
    jobs=JOB_SET+FINAL_JOBS
    expected=dict(OVERWRITE,**{j:len(get(WORK/j/"replacement.json")) for j in FINAL_JOBS})
    a,d,_=catalog(jobs,expected)
    (AS_BUILT/"receipts").mkdir(exist_ok=True,parents=True)
    failed=[]
    for j in (picks or jobs):
        f=AS_BUILT/"receipts"/(j+".json")
        if f.exists():
            doc=get(f)
            if doc["source"]==d[j]["sha256"] and doc["records"]==sha(WORK/j/"assembly.json"):
                active_set={k for k,(q,a1) in a.items() if q==j}
                if active_set.issubset(doc["parts"]):continue
        try:read(j,a,d[j])
        except Exception as e:
            failed.append((j,repr(e)))
            print("failure",j,repr(e),flush=True)
            for name in list(App.listDocuments()):App.closeDocument(name)
        gc.collect()
    if failed:raise ValueError(failed)

if __name__=="__main__":run(sys.argv[1:])
