from mount_mesh import *
from kinematics import REST
from scipy.spatial import ConvexHull

def annulus(z,r,o):
    return np.abs(np.linalg.norm(z[:,[0,2]]-np.asarray(o),axis=1)-r)<2.e-4
def sector_load(points,mask,pivot,f,width=None,normal=None):
    force=np.asarray(f,dtype=float)
    load=np.linalg.norm(force)
    u=force/load
    origin=np.asarray(pivot)
    dot=(points-origin)@u
    if normal is None:normal=-1
    ids=np.flatnonzero(mask&(dot*normal>.001))
    if len(ids)<7:raise ValueError(("patch",len(ids)))
    vec=points[ids]-origin
    plane=np.column_stack((vec[:,1],vec@np.cross(u,[0.,1.,0.])))
    radial=normal*(vec@u)
    x=np.column_stack([np.ones(len(ids)),plane])
    weights=radial/np.sum(radial)
    w=weights*(x@np.linalg.solve((x.T*weights)@x,np.r_[1.,0.,0.]))
    if w.min()<=0 or abs(w.sum()-1)>1.e-9:raise ValueError(("patch shape",w.min(),w.sum()))
    result=np.zeros_like(points)
    result[ids]=w[:,None]*force
    if np.linalg.norm(np.cross(points-origin,result).sum(0))>.00001:raise ArithmeticError("load eccentricity")
    return result
def axle(p,F=100.,offset=29.,angle=0.):
    inside,outside=-1.18,7.86
    v=np.array([math.sin(angle),0.,math.cos(angle)])
    hold=(p[:,1]<-4.25)&((np.hypot(p[:,0],p[:,2]+75.)>4.995)|(abs(p[:,0]-4.39)<.0001))
    bearing=annulus(p,4.,[0.,-75.])
    load=np.zeros_like(p)
    for yc,force in [(inside,F*(outside-offset)/(outside-inside)),(outside,F*(offset-inside)/(outside-inside))]:
        load+=sector_load(p,bearing&(abs(p[:,1]-yc)<2.2),[0.,yc,-75.],force*v)
    read=bearing&(abs(p[:,1]-outside)<2.)
    return hold,load,read
def beam(p,F=200.):
    left,right=REST.input_pin,REST.output_pin
    hold=annulus(p,2.514,left)
    ring=annulus(p,2.514,right)
    fx=sector_load(p,ring,[right[0],17.4,right[1]],[-F,0.,0.],normal=1.)
    return hold,fx,ring
def stud(p,F=200.,output=False):
    c=REST.output_pin if output else REST.input_pin
    hold=annulus(p,1.49,c)&((p[:,1]>=24.) if output else (p[:,1]<=14.48))
    ring=annulus(p,1.994,c)&(abs(p[:,1]-17.4)<2.33)
    fx=sector_load(p,ring,[c[0],17.4,c[1]],[F,0.,0.])
    return hold,fx,ring
def numbers(arr):return [",".join(map(str,arr[i:i+12])) for i in range(0,len(arr),12)]
def export_case(k,h,f,slug,order=2):
    tag,points,el,vol=mesh(k,h,order)
    name=tag+slug
    source={"Output_Stud_brace01":"Knee_Control_Pin_Left","Output_Boss_brace01":"Knee_Link_Output_Spacer_Left"}
    job="trunk02"
    if k.startswith(("Input_","Output_")):
        job=k.split("_")[-1]
        source.update({"Input_Stud_"+job:"Knee_Crank_Pin_Left","Output_Stud_"+job:"Knee_Control_Pin_Left",
             "Input_Boss_"+job:"Knee_Link_Input_Spacer_Left","Output_Boss_"+job:"Knee_Link_Output_Spacer_Left"})
    row=next(r for r in get(WORK/job/"assembly.json")["parts"] if r["id"]==source.get(k,k))
    row=dict(row,id=k)
    if abs(vol.sum()/row["volume_mm3"]-1)>.04:raise ValueError("wrong body")
    fixed,loads,probe=f(points)
    mask=np.linalg.norm(loads,axis=1)>1.e-11
    if np.any(fixed&mask) or np.sum(fixed)<10 or np.sum(probe)<5:raise ValueError("selection")
    lines=["*HEADING",k,"*NODE,NSET=NALL"]
    lines+=["%d,%.10g,%.10g,%.10g"%(i,*xyz) for i,xyz in enumerate(points,1)]
    lines+=["*ELEMENT,TYPE=C3D"+str(el.shape[1])+",ELSET=BODY"]
    lines+=[str(i)+","+",".join(map(str,row1)) for i,row1 in enumerate(el,1)]
    lines+=["*NSET,NSET=ROOT",*numbers((np.flatnonzero(fixed)+1).tolist()),"*MATERIAL,NAME=METAL","*ELASTIC",str(row["E_MPa"])+","+str(.30 if row["E_MPa"]>1.e5 else .33),"*SOLID SECTION,ELSET=BODY,MATERIAL=METAL","*BOUNDARY","ROOT,1,3","*STEP","*STATIC","*CLOAD"]
    lines+=["%d,%d,%.10g"%(i+1,j+1,loads[i,j]) for i,j in zip(*np.where(abs(loads)>1.e-11))]
    lines+=["*NODE PRINT,NSET=NALL","U","*NODE PRINT,NSET=ROOT","RF","*EL PRINT,ELSET=BODY","S","*END STEP",""]
    inputfile=STUDY/(name+".inp")
    payload="\n".join(lines)
    if not (STUDY/(name+".dat")).exists() or not inputfile.exists() or inputfile.read_text("utf8")!=payload or "Job finished" not in (STUDY/(name+".log")).read_text("utf8",errors="replace"):
        inputfile.write_text(payload,"utf8")
        print(name,"fixed",fixed.sum(),"applied",mask.sum(),"probe",probe.sum(),"load",loads.sum(0),"moment",np.cross(points,loads).sum(0),flush=True)
        run(name,["ccx","-i",name])
    return name,row,points,el,vol,loads,fixed,probe
def upgraded(p,F=200.,start=21.42):
    c=REST.output_pin
    hold=annulus(p,1.49,c)&(p[:,1]>=start)
    ring=annulus(p,1.994,c)&(abs(p[:,1]-17.4)<2.33)
    fx=sector_load(p,ring,[c[0],17.4,c[1]],[F,0.,0.])
    return hold,fx,ring
PARTS={"seated":("Output_Stud_brace01",upgraded),"axle":("Wheel_Hub_Shaft_Left",axle),"pin":("Knee_Crank_Pin_Left",stud),"link":("Knee_Drive_Link_Left",beam),"outer":("Knee_Control_Pin_Left",lambda p:stud(p,output=True))}
if __name__=="__main__":
    for k in sys.argv[1:]:
        key,f=PARTS[k]
        export_case(key,.96,f,"base")
