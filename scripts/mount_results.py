from support_study import *
from scipy.spatial import cKDTree
def quadratic_lengths(p,el):
    edge=np.array([(0,1),(1,2),(0,2),(0,3),(1,3),(2,3)])
    A=np.vstack([-np.ones(3),np.eye(3)])
    g=.1381966011250105
    tet=np.full((4,4),g)+np.eye(4)*(1.-4*g)
    cells=p[el-1]
    def single(u):
        corner=(4.*u[:,None]-1.)*A
        i,j=edge.T
        edge_g=4.*(u[i,None]*A[j]+u[j,None]*A[i])
        grad=np.vstack((corner,edge_g))
        return np.linalg.det(np.matmul(np.swapaxes(cells,1,2),grad))/24.
    return np.vstack([single(u) for u in tet]).T
def quantile(x,y,q):
    ids=np.argsort(x)
    c=np.cumsum(y[ids])
    return float(x[ids[np.searchsorted(c,c[-1]*q)]])
def values(file,prefix,width):
    group=file.split(prefix,1)
    if len(group)!=2:raise ValueError(prefix)
    body=group[1].split("\n\n",2)[1].strip()
    return np.fromstring(body,sep=" ").reshape(-1,width)
def readcase(work, study=STUDY):
    name,row,x,el,vol,loads,root,probe=work
    n=len(x)
    print("read",name,flush=True)
    fn=study/(name+".dat")
    file=fn.read_text("ascii")
    log=(study/(name+".log")).read_text("utf8",errors="replace")
    if "Job finished" not in log or "negative jacobian" in log.lower():raise ValueError(name)
    u=values(file,"displacements (",4)
    rf=values(file,"forces (",4)
    stress=values(file,"stresses (",8)
    if np.any(u[:,0]!=np.arange(1,n+1)) or np.any(rf[:,0]!=np.flatnonzero(root)+1):raise ArithmeticError(name+" node ids")
    if len(stress)!=4*len(el) or not np.array_equal(stress[:,0].astype(int),np.repeat(np.arange(1,len(el)+1),4)):raise AssertionError("Gauss ids")
    if np.any(~np.isfinite(stress)):raise ArithmeticError(name+" stress")
    stress=stress[:,2:8]
    vm=np.sqrt(.5*np.sum((stress[:,:3]-np.roll(stress[:,:3],1,axis=1))**2,axis=1)+3.*np.sum(stress[:,3:]**2,axis=1))
    dv=quadratic_lengths(x,el)
    if dv.min()<=0:raise ArithmeticError("Jacobian")
    body=abs(dv.sum()/row["volume_mm3"]-1.)
    if body>.0025:raise ValueError((name,"volume error",body))
    disp=u[:,1:]
    point=disp[probe].mean(0)
    output=disp[probe]@loads.sum(0)/np.linalg.norm(loads.sum(0))
    load=loads.sum(0)
    moment=np.cross(x,loads).sum(0)
    balance=np.linalg.norm(load+rf[:,1:].sum(0))
    torque=np.linalg.norm(moment+np.cross(x[root],rf[:,1:]).sum(0))
    if balance>.002 or torque>.08 or np.max(abs(disp[root]))>1.e-10:raise ArithmeticError(("unbalanced",balance,torque))
    centroid=x[el[:,:4]-1].mean(1)
    away=cKDTree(x[root]).query(centroid)[0]
    gauss=dv.flatten()
    mask=np.repeat(away>.55,4)
    g=vm.reshape(-1,4).max(1)
    peak=int(g.argmax())
    energy=np.sum(loads*disp)*.5
    ref=np.linalg.norm(load)
    probe_force=float(disp[probe].mean(0)@load/ref)
    if energy<=0 or probe_force<=0:raise ValueError("orientation")
    area=gauss.sum()
    d=dict(case=name,part=row["id"],material=row["material_key"],yield_MPa=row["yield_MPa"],e_mpa=row["E_MPa"],
         cad_mm3=row["volume_mm3"],volume_mm3=area,volume_rel_error=body,solver_sha=sha(fn),input_sha=sha(fn.with_suffix(".inp")),
         native_brep_sha=sha(study/(row["id"]+".brep")),nodes=len(x),cells=len(el),fixed=int(root.sum()),applied=int((np.linalg.norm(loads,axis=1)>0).sum()),
         jacobian_volume_lo=dv.min(),load_N=load,moment_Nmm=moment,imbalance_N=balance,moment_error_Nmm=torque,
         displacement_mm=point,axial_projection_mm=probe_force,maximum_local_mm=np.linalg.norm(disp,axis=1).max(),
         work_Nmm=energy,stress_p99_MPa=quantile(vm,gauss,.99),stress_p999_MPa=quantile(vm,gauss,.999),stress_peak_MPa=g[peak],
         stress_clear_of_clamp_MPa=vm[mask].max(),fraction_above_yield=gauss[vm>row["yield_MPa"]].sum()/area,
         peak_element_center=centroid[peak],nearest_fixed_node_mm=away[peak])
    dump(study/(name+".json"),d)
    np.savez_compressed(study/(name+".npz"),vert=x,cells=el[:,:4]-1,disp=disp,stress=vm.reshape(-1,4),volume=dv,load=loads,hold=np.flatnonzero(root),reaction=rf[:,1:])
    print(name,"V",round(area,3),"res",round(balance,6),round(torque,4),"d",round(probe_force,6),"S",np.round([d[k] for k in ("stress_p99_MPa","stress_p999_MPa","stress_clear_of_clamp_MPa","stress_peak_MPa","nearest_fixed_node_mm")],3),"at",np.round(d["peak_element_center"],2),flush=True)
    return d
if __name__=="__main__":
    for pair in sys.argv[1:]:
        label,z=pair.split("=")
        k,f=PARTS[label]
        readcase(export_case(k,float(z),f,"base"))
