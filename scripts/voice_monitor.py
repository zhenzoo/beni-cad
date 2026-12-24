from voice_aperture import *
from prime_readout import CAD,endpoint
import z3 as z

def limits(recommended=True):
    zr=z.Real
    amplifier,load,gain=zr("amp_V"),zr("coil_R"),zr("gain")
    s=z.Solver()
    s.add(load>=z.Q(64,10),load<=z.Q(96,10),gain>=z.Q(97,100),gain<=z.Q(103,100),amplifier>=0.)
    if recommended:s.add(amplifier<=z.Q(245,100))
    else:s.add(amplifier<=z.Q(283,100))
    domain=str(s.check())
    s.add((gain*amplifier)**2>load)
    violation=str(s.check())
    proof=dict(domain=domain,over_one=violation)
    if violation=="sat":proof.update(example=str(s.model()))
    if domain!="sat" or violation!=("unsat" if recommended else "sat"):raise ArithmeticError(proof)
    return proof
def mechanics(job,folder,nest_job="nest02",cap_job="cap02",installed=None):
    shape=load(WORK/job/"fit.json") if installed is None else installed
    control=load(WORK/folder/"digital.json")
    assert not any(shape[k] for k in ["hits","invalid","unresolved","unknown"])
    if installed is None:assert folder in shape["digests"]
    else:
        if any(k not in shape["digests"] for k in (nest_job,cap_job,job,"ears05")):raise ValueError("incomplete installation")
    for tag,d in shape["digests"].items():
        if sha(WORK/tag/"assembly.FCStd")!=d:raise ValueError(tag)
    source=WORK/job
    meta=load(source/"assembly.json")
    pack=load(source/"details.json")
    bank={r["id"][13:]:r for r in meta["parts"]}
    if any("Head_Speaker_"+k!=r["id"] for k,r in bank.items()):raise AssertionError("index")
    items=load(WORK/nest_job/"assembly.json")
    cpu=load(CAD/"CPU.json")
    table=items["pcbs"]["boards"]["PCB_CPU_Core"]
    if sha(CAD/"CPU.json")!=table["digest"] or table["digest"]!=control["hashes"]["CPU"]:raise ValueError("stale")
    caps=load(WORK/cap_job/"assembly.json")
    with np.load(WORK/nest_job/"assembly.npz") as xp,np.load(WORK/cap_job/"assembly.npz") as cp,np.load(source/"assembly.npz") as mp:
        def triangles(r,b=mp):
            p=r["prefix"]
            return b[p+"v"][b[p+"i"]]
        def sheet(target,rows,kit):
            return triangles(next(p for p in rows["parts"] if p["id"]==target),kit)
        gold=sheet("PCB_CPU_Lands_F",items,xp)
        wet=sheet("PCB_CPU_Set_F_joint_Wet_Pattern",items,xp)
        case=sheet("Head_Cowl_Ventral",caps,cp)
        chip=pack["speaker"]
        terminals=[]
        for j,(label,pin,terminal) in enumerate(zip("AB",("F3","F5"),pack["voice_lines"])):
            key="Line_"+label
            wire=bank[key]["detail"]
            pad=endpoint(cpu,"JSP."+str(j+1))
            net=endpoint(cpu,"U6."+pin)["net"]
            assert net==pad["net"]==wire["net"]==bank["Terminal_"+label]["detail"]["net"]
            trail=np.array(wire["path_mm"])
            start=trail[0];end=trail[-1]
            anchor=np.array(table["origin_mm"][:2])+[-pad["y"],pad["x"]]
            if abs(start[:2]-anchor).max()>.0001 or start.tolist()!=terminal["start"] or end.tolist()!=terminal["end"]:raise ValueError("wire")
            def station(surface,p,sign,shrink=.065):
                u=annuli(*p[:2],shrink,17,p[-1]+sign*.14,p[-1]-sign*.14)
                index,d=cast(surface,u)
                if min(index)<0:raise ArithmeticError((label,index))
                return float((p[-1]+sign*(.14-.28*d)).mean())
            top=station(wet,start,1)
            foot=station(gold,start,1)
            ref=station(triangles(bank[key]),start,-1)
            back=station(triangles(bank["Terminal_"+label]),end,1)
            point=station(triangles(bank[key]),end,-1)
            if abs(top-ref)>.0001 or abs(back-point)>.0001 or abs((top-foot)-.07192)>.003:raise AssertionError((top,ref,foot,back,point))
            terminal["ohm_20"]=.01724*terminal["length_mm"]*.001/(math.pi*(terminal["d"]*.5)**2)
            terminal["contact_gap_um"]=[abs(top-ref)*1000,abs(back-point)*1000]
            terminal["pad_stack_z"]=[foot,top]
            terminal["pin_path"]=["CPU.U6."+pin,*wire["endpoints"]]
            terminals.append(terminal)
        mass_keys=["Braid_A","Braid_B","Frame","Cone","Dome","Suspension","Former","Coil","Magnet","Pole","Yoke","Rim","Terminal_A","Terminal_B"]
        model_mass=sum(bank[k]["mass_g"] for k in mass_keys)
        close=[]
        for key in mass_keys:
            close.append(triangles(bank[key]))
        bounds=np.concatenate(close).reshape(-1,3)
        dim=np.ptp(bounds,axis=0)
        if abs(dim-[11.,15.,2.5]).max()>.001:raise ValueError(dim)
        ignore=["Grille"]
        first=np.concatenate([case]+[triangles(r) for k,r in bank.items() if k not in ignore and k in ["Mount","Foam","Tray","Dome","Cone","Suspension","Frame"]])
        probe=np.concatenate([annuli(30.21+rad*math.sin(i*math.pi/3),rad*math.cos(i*math.pi/3),.287,30,53.,58.049) for i,rad in enumerate([4.68]*6+[0.])])
        index,d=cast(first,probe)
        if np.any(index>=0):raise ValueError((int((index>=0).sum()),probe[index>=0][:2]))
        blocked=cast(np.concatenate([first,triangles(bank["Grille"])]),probe)[0]
        if min(blocked)<len(first):raise ArithmeticError("screen")
    resistance=sum(l["ohm_20"] for l in terminals)
    result=dict(file_hashes=shape["digests"],speaker=chip,terminals=terminals,geometry=dict(mass_g=model_mass,nominal_drawing_g=1.5,size_mm=dim.tolist(),
       plenum_points=len(probe),pores="Woven media homogenized, CAD first intersection to plenum only."),amp=dict(address=control["bus_address"],source=(ROOT/"reference/official/AW88166.pdf.url").read_text("utf8").strip(),
       pair_R_20_ohm=resistance,vrms=2.45,fixture=limits(),uncapped=limits(False),nominal_w=2.45**2*8/(8+resistance)**2,
       maximum_w=(2.45*1.03)**2/6.4,max_current_A=2.45*1.03/6.4),
       scope="Resistive 6.4-9.6 ohm load bracket from 2 kHz spec and illustrative ±3% voltage uncertainty. Without amp limiter feedback, speaker sweep or lab evidence. Internal braid and polarity candidate.")
    print(result["geometry"],result["amp"],terminals)
    ((source if installed is None else WORK/folder)/"electroacoustics.json").write_text(json.dumps(result,indent=1),"utf8")
if __name__=="__main__":mechanics(*sys.argv[1:])
