from drive_fit import WORK
from assembly_sources import *
import os,hashlib
import subprocess
import math
import sys
from pathlib import Path

STUDY=TAPE/"bearing"
BIN=Path(os.environ.get("FREECAD_BIN",Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Programs/FreeCAD 1.1/bin"))
def run(label,cmd):
    with open(STUDY/(label+".log"),"w",encoding="utf8") as fp:
        subprocess.run([str(BIN/(cmd[0]+".exe")),*cmd[1:]],cwd=STUDY,stdout=fp,stderr=subprocess.STDOUT,check=True,env=dict(os.environ,OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",CCX_NPROC_RESULTS="2"))
    txt=(STUDY/(label+".log")).read_text("utf8",errors="replace")
    if "Error   :" in txt or "*ERROR" in txt:raise ValueError((cmd,label,txt[-500:]))
def untangle(p,elt,v):
    e=np.array([(0,1),(1,2),(0,2),(0,3),(1,3),(2,3)])
    A=np.vstack([-np.ones(3),np.eye(3)])
    ids=elt-1
    g=.1381966011250105
    test=np.vstack([np.full((4,4),g)+np.eye(4)*(1.-4*g),np.eye(4)])
    prior=p.copy()
    for it in range(18):
        b=p[ids]
        lower=np.ones(len(v))
        for u in test:
            i,j=e.T
            B=np.vstack(((4.*u[:,None]-1.)*A,4.*(u[i,None]*A[j]+u[j,None]*A[i])))
            det=np.linalg.det(np.matmul(np.swapaxes(b,1,2),B))/(6.*v)
            lower=np.minimum(lower,det)
        if it==0:lowest=lower.min()
        bad=lower<.14
        if not np.any(bad):break
        for i,(j,k) in enumerate(e):
            a=ids[bad,i+4]
            p[a]=.25*p[a]+.375*(p[ids[bad,j]]+p[ids[bad,k]])
    if np.any(bad):raise ValueError(("local jacobian",lower.min()))
    delta=np.linalg.norm(p-prior,axis=1)
    return dict(active=int((delta>1.e-8).sum()),max_shift_mm=delta.max(),min_before=lowest,min_after=lower.min(),passes=it)
def mesh(k,h,order=2):
    opt=0
    tag="m"+k.split("_")[0]+k.split("_")[1][:2]+str(round(100*h))+"n"+str(order)+("o"+str(opt) if opt else "")
    if k.startswith(("Output_","Input_")) and k.split("_")[-1]!="brace01":tag+=k.split("_")[-1]
    source=k+".brep"
    file=STUDY/(tag+".msh")
    doc=STUDY/(tag+".geo")
    config=f"""SetFactory("OpenCASCADE");
Merge "{source}";
Mesh.MeshSizeMin = {h*.6};
Mesh.MeshSizeMax = {h};
Mesh.CharacteristicLengthFromCurvature = 16;
Mesh.Optimize = 1;
Mesh.Algorithm3D = 1;
Mesh.ElementOrder = {order};
Mesh.SecondOrderLinear = 0;
Mesh.MshFileVersion = 2.2;{"" if not opt else chr(10)+"Mesh.HighOrderOptimize = "+str(opt)+";"}
Mesh.Binary = 0;
"""
    if not file.exists() or not doc.exists() or config!=doc.read_text("utf8") or file.stat().st_mtime<(STUDY/source).stat().st_mtime:
        doc.write_text(config,"utf8")
        run(tag,["gmsh",doc.name,"-3","-nt","2","-format","msh2","-o",file.name])
    raw=file.read_text("utf8").splitlines()
    nn=raw.index("$Nodes")
    points=np.array([list(map(float,line.split())) for line in raw[nn+2:nn+2+int(raw[nn+1])]])
    if not np.all(points[:,0]==np.arange(1,len(points)+1)):raise ValueError("ids")
    en=raw.index("$Elements")
    target=11 if order==2 else 4
    lines=[list(map(int,u.split())) for u in raw[en+2:en+2+int(raw[en+1])]]
    inds=np.array([v[3+v[2]:] for v in lines if v[1]==target],dtype=int)
    if order==2:inds[:,[8,9]]=inds[:,[9,8]]
    if len(np.unique(inds))!=len(points):raise ValueError("unused nodes")
    xyz=points[:,1:]
    corners=xyz[inds[:,:4]-1]
    vol=np.linalg.det(corners[:,1:,:]-corners[:,0:1,:])/6.
    if vol.min()<=0:raise ValueError("tet orientation")
    if order==2 and k.startswith(("Knee_Drive","Battery_","Shin_","Output_","Input_")):
        info=untangle(xyz,inds,vol)
        print("local",info,flush=True)
        dump(STUDY/(tag+"_mesh.json"),info)
        tag+="q"
    print(tag,points.shape[0],inds.shape,xyz.min(0),xyz.max(0),round(vol.sum(),3),flush=True)
    return tag,xyz,inds,vol
if __name__=="__main__":
    for k in ["Wheel_Hub_Shaft_Left","Knee_Drive_Link_Left","Knee_Crank_Pin_Left","Knee_Control_Pin_Left"]:
        for size in [.96,.74]:
            mesh(k,size)
