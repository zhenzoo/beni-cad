from drive_fit import *
from yaw_mates import gather
import axis_bus as bus
import clock_roll as cr
import hashlib,z3 as z
from scipy.spatial import cKDTree

SAVE=WORK/"clock01"
LOOM=WORK/"pigtail01"
def pins():
    b=json.loads((cr.C/"head"/"CPU.json").read_text("utf8"))
    rows=[p for p in b["pads"] if p["ref"]=="JB" and str(p["pin"]).isdigit()]
    rows.sort(key=lambda q:int(q["pin"]))
    if [p["net"] for p in rows]!=["VSENSE" if n=="PACK" else n for n in cr.BUSBAR]:raise ValueError("signal swap")
    wanted={"PDB_JX_Contacts","PDB_Leads","PCB_CPU_JB_Fingers","PCB_CPU_Set_B_joint_Wet_Pattern","PCB_Yaw_Set_F_joint_Wet_Pattern"}
    seq=["trunk02","nest02","yawpcb03","clock01","pigtail01"]
    from cranial_fit import take
    bank,verts,orig,meta,digest=take(seq,lambda k:k in wanted or k.startswith(("Head_Flex_Roller","Head_Power_")))
    if not wanted.issubset(set(verts)):raise ValueError(wanted-set(verts))
    def teeth(k,order):
        s=manifold(*verts[k])
        if s.status()!=mf.Error.NoError:raise ValueError(k)
        boxes=[t.bounding_box() for t in s.decompose()]
        if len(boxes)!=60:raise ValueError((k,len(boxes)))
        return np.asarray(sorted(boxes,key=lambda d:d[1],reverse=order))
    dest=teeth("PCB_CPU_JB_Fingers",False)
    feed=teeth("PDB_JX_Contacts",True)
    def film_points(label,end):
        k="Head_Flex_Roller"+label+"_Lanes"
        v,i=verts[k]
        m=60 if label in ("Root","Roll") else 30
        if len(i)==0:raise ValueError(k)
        vertices=v.reshape(-1,m,2,2,3)
        f=vertices[end]
        return f
    a0=film_points("Root",0)
    a1=film_points("Root",-1)
    b0=film_points("Roll",0)
    b1=film_points("Roll",-1)
    c0=np.concatenate([film_points(n,0) for n in ["Port","Starboard"]])
    c1=np.concatenate([film_points(n,-1) for n in ["Port","Starboard"]])
    seam=max(np.max(abs(a1-b0)),np.max(abs(b1-c0)))
    if seam>.00005:raise ValueError(("bad seam",seam))
    error1=abs((feed[:,1]+feed[:,4])*.5-a0[:,:,:,1].mean((1,2)))
    error2=abs((dest[:,1]+dest[:,4])*.5-c1[:,:,:,1].mean((1,2)))
    offset=max(error1.max(),error2.max(),abs(a0[:,:,:,0].min((1,2))-feed[:,3]).max(),abs(c1[:,:,:,2].max((1,2))-dest[:,2]).max())
    if offset>.00004:raise ValueError(("contacts",offset))
    def touches(k,a):
        q=manifold(*verts[k])
        if q.status()!=mf.Error.NoError:raise ValueError(k)
        return q.min_gap(a,.3)
    spring=manifold(*verts["PDB_JX_Contacts"])
    wet=manifold(*verts["PDB_Leads"])
    if wet.min_gap(spring,.3)>.0001:raise ValueError("spring lead")
    endpoints={}
    for net in ["Bus","Return"]:
        g="Head_Power_"
        metal=[manifold(*verts[g+k+"_"+net]) for k in ["Root","Swing","Link"]]
        gaps=[touches("PCB_Yaw_Set_F_joint_Wet_Pattern",metal[0]),touches("PCB_CPU_Set_B_joint_Wet_Pattern",metal[2])]
        gaps+=[metal[i].min_gap(metal[i+1],.3) for i in (0,1)]
        if max(gaps)>.00008:raise RuntimeError((net,gaps))
        endpoints[net]=gaps
    x=feed[:,1:2]+.068
    rx=float(np.max(abs((feed[:,1]+feed[:,4])*.5-a0[::-1,:,:,1].mean((1,2)))))
    if rx<20.:raise ValueError("mirror is invisible")
    return dict(digests=digest,net_order=cr.BUSBAR,width_mm=cr.WIRE,contacts=len(a0),end_errors_mm=float(offset),roll_splice_mm=float(seam),
        reversed_offset_mm=rx,dc_contacts_mm=endpoints,span="CAD simultaneous center and contact planes plus 60 matched lanes. Solder continuity and ZIF contact resistance in silicon not measured.")

def lengths():
    allrows=np.zeros((60,))
    for tag in cr.SECT:
        left=30 if tag=="Starboard" else 0
        right=30 if tag=="Port" else 60
        if tag=="Roll":allrows+=cr.BASE_LENGTH;continue
        q=cr.channels(tag,cr.NORM[left:right]*cr.P)
        allrows[left:right]+=np.linalg.norm(np.diff(q,axis=0),axis=2).sum(0)
    pairs=[]
    for i,n in enumerate(cr.BUSBAR):
        if n.endswith("+") or (n.startswith("RS_") and n.endswith("A")):
            other=n[:-1]+("-" if n.endswith("+") else "B")
            if cr.BUSBAR[i+1]!=other:raise RuntimeError((i,n))
            delta=abs(float(allrows[i]-allrows[i+1]))
            pairs.append(dict(plus=n,minus=other,delta_mm=delta,skew_at_150mm_ns_ps=delta/.15))
    lengths=sum(sum(bus.running(bus.guides(j,k)) for k in ("Root","Swing","Link")) for j in range(2))
    board=json.loads((WORK/"yw03"/"commutation.json").read_text("utf8"))
    y=board["demand"]
    R=lengths*1.724e-5/(math.pi*bus.RC**2)
    return dict(lanes_mm=allrows.tolist(),geometry_only=pairs,per_trace_20C_ohm=(allrows*1.724e-5/(cr.WIRE*cr.THICK)).tolist(),
      power_pair_mm=lengths,power_loop_20C_ohm=R,upper_board_and_pair_at_2A_mV=(y["exit_milliohm"]+R*1000.)*2.,
      unverified="This excludes BC tail, contacts and solder. The head load is on the pair. Flex V5 and 3V3 branches require current and sink checks. Impedance, MIPI skew on the boards, reflections, bending life, radiated emissions and SI unproven.")

def torsion():
    q=np.linspace(0.,1.,193)
    r=[]
    for t in np.linspace(0.,math.pi*1.5,271):
        a=bus.slack(t)
        c=bus.relief(0,t,a,q)
        target=bus.relief(1,t,a,q)
        length=bus.running(c)
        gap=float(cKDTree(c).query(target)[0].min())-2.*bus.R
        outer=float(np.linalg.norm(c[:,:2],axis=1).max())+bus.R
        velocity=np.gradient(c,axis=0)
        dv=np.gradient(velocity,axis=0)
        radius=(np.linalg.norm(velocity,axis=1)**3/np.maximum(1.e-11,np.linalg.norm(np.cross(velocity,dv),axis=1)))
        r.append([t,a,length,gap,outer,float(radius.min())])
    rows=np.array(r)
    error=float(np.max(abs(rows[:,2]-bus.L0)))
    if error>.001 or min(rows[:,3])<.06 or max(rows[:,4])>cr.INNER-.2:raise ValueError("helix sweep")
    np.save(SAVE/"power_sweep.npy",rows)
    return dict(poses_each_direction=len(rows),conserved_error_mm=error,min_gap_mm=float(min(rows[:,3])),sweep_R_mm=float(max(rows[:,4])),min_bend_mm=float(min(rows[:,5])),
          base_length_mm=bus.L0,scope="Axial helix, symmetric rotation, 193 samples per wire, nominal outside diameter.")
def storage():
    t=np.linspace(-270.,270.,1081)
    row=np.array([cr.scan(a) for a in np.radians(t)])
    error=float(np.max(abs(row[:,2]-cr.BASE_LENGTH)))
    gap=float(row[:,4].min()-cr.MASK*2.-cr.THICK)
    bend=float(row[:,5].min())
    if gap<.09 or error>.00005 or bend<2.6 or np.min(row[:,3])<0.:raise ValueError((gap,error,bend))
    high=cr.THICK*.5/bend
    np.save(SAVE/"ribbon_sweep.npy",row)
    m=1081
    nodes=np.linspace(0.,1.,m)
    data=[]
    EI=110000.*60*cr.WIRE*cr.THICK**3/12+2500.*cr.WIDTH*(.05**3-.012**3)/12
    for a,h in row[:,:2]:
        q,w,d=cr.spiral(a,nodes,h)
        s=np.hypot(d,w*(cr.ZERO+a))
        rate=d/(cr.ZERO+a)
        acc=np.gradient(rate,q)
        curvature=(w*w+2.*rate*rate-w*acc)/(w*w+rate*rate)**1.5
        data.append(float(.5*EI*np.trapezoid(s*curvature**2,nodes)))
    dE=np.gradient(data,row[:,0])
    neg=float(cr.length(math.radians(270.),0.)-cr.BASE_LENGTH)
    if neg<2.:raise ArithmeticError(neg)
    return dict(poses=len(row),min_separation_screen_mm=gap,bend_R_mm=bend,thickness_mm=cr.MASK*2+cr.THICK,base_length_mm=cr.BASE_LENGTH,
       max_relative_motion_error_mm=error,outer_copper_strain_screen=high,flat_linear_EI_Nmm2=EI,flex_moment_mNm=float(max(abs(dE))),
       rigid_no_payout_length_error_mm=neg,scope="Analytic free length; sampled projected radial spacing near end turns, ideal midplane, no fatigue or preload certification.")
def prove():
    a=z.Real("yaw_deg")
    t=z.Real("radius")
    delta=z.Real("deformation")
    query=z.Solver()
    query.add(z.Abs(a)<=270,t>=0,t<=1,z.Abs(delta)<=1.33)
    derivative=z.Real("offset_derivative")
    query.add(z.Abs(derivative)<=3.142*z.Abs(delta))
    query.add(z.Or(cr.OUTER-cr.INNER-derivative<=0,cr.OUTER+.025>=cr.SHAFT,cr.INNER-.025<=2.56))
    (SAVE/"radial.smt2").write_text(query.to_smt2(),"utf8")
    if query.check()!=z.unsat:raise ValueError("annulus")
    bound=z.Solver()
    bound.add(cr.INNER-.025<=2.94)
    if bound.check()!=z.sat:raise ValueError("outsized wire not detected")
    return dict(non_monotone_or_radial_escape="unsat",large_bundle="sat",contract="Conditional on fitted amplitude at most 1.33 mm, analytic roll law, center bundle envelope 2.56 mm and shaft ID 17.22 mm.")
def main():
    out=dict(pins=pins(),lanes=lengths(),roll=storage(),pair=torsion(),proof=prove())
    roll=np.load(SAVE/"ribbon_sweep.npy")
    if max(abs(roll[:,1]))>1.33 or out["pair"]["sweep_R_mm"]>2.56:raise AssertionError("bound")
    print(out["roll"],out["pair"],out["pins"]["end_errors_mm"],out["lanes"]["upper_board_and_pair_at_2A_mV"])
    out["sources"]={f:digest for f,digest in [(str(q.name),hashlib.sha256(q.read_bytes()).hexdigest()) for q in [Path(cr.__file__),Path(bus.__file__),Path(__file__)]]}
    (SAVE/"review.json").write_text(json.dumps(out,indent=1),"utf8")
if __name__=="__main__":main()
