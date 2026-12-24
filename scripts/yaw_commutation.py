import json,math,hashlib,sys
from pathlib import Path
import numpy as np
from head_process import ASSEMBLY,OUTPUT,dc_net,topology,recover
from head_route import OUT,nt
import z3 as z

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
SAVE=WORK/"yw03"
WIRES=WORK/"yw03"
DAT={"CPU":ASSEMBLY/"CPU.json","BC":OUTPUT/"bc2.json","Yaw":ASSEMBLY/"Yaw.json","Encoder":ASSEMBLY/"Encoder.json"}
HI=np.array([[0,1,-1],[1,0,-1],[1,-1,0],[0,-1,1],[-1,0,1],[-1,1,0]],float)
ABC="ABC"
MOTOR="PH_"
R3="YAW_3V3"
NEG="GND"

def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def field(r,z,theta,rem=1.32,steps=16):
    ri,ro=17.72,19.152
    low,high=50.965,56.759
    t,w=np.polynomial.legendre.leggauss(steps)
    half=math.tau/14*.448
    x=r*np.cos(theta)
    y=r*np.sin(theta)
    def annulus(a,dist,cost):
        d2=(x[:,None]-dist*np.cos(a))**2+(y[:,None]-dist*np.sin(a))**2
        return (1./np.sqrt(d2+(z-high)**2)-1./np.sqrt(d2+(z-low)**2))@cost
    a0=math.tau/14
    val=np.zeros_like(x)
    for j in range(14):
        alpha=a0*(j+.25)
        q=annulus(alpha+t*half,ro,ro*w*half*np.cos(t*half))-annulus(alpha+t*half,ri,ri*w*half*np.cos(t*half))
        for s in (-1.,1.):
            q+=annulus(alpha+s*half,(ri+ro)*.5+.5*(ro-ri)*t,-math.sin(half)*w*(ro-ri)*.5)
        val+=q*(-1.)**j
    return val*rem/(4.*math.pi)

def hall_at(b,rotation,rem=1.32,xyz=(0.,0.,0.),k=16,threshold=.005):
    signals=[]
    for i in range(3):
        p=next(p for p in b["parts"] if p["ref"]=="H"+str(i+1))
        x,y=-p["v"]+xyz[0],p["u"]+xyz[1]
        az=math.atan2(y,x)
        r=math.hypot(x,y)
        height=b["loc"][2]+b["thickness"]*.5+.619+xyz[2]
        bz=field(r,height,az-rotation,rem,k)
        signals.append(bz)
    hall=np.array(signals)
    out=np.where(hall>=threshold,0,np.where(hall<=-threshold,1,-1))
    last=np.where(out>=0,np.arange(hall.shape[1]),-1)
    init=last.max(axis=1)
    last=np.maximum.accumulate(last,axis=1)
    last=np.where(last<0,init[:,None],last)
    state=np.take_along_axis(out,last,axis=1)
    return np.array([4,2,1])@state,hall

def coefficient(b,poles=7):
    coils=b["winds"]
    turns=np.array([coils[str(i+1)]["turns"] for i in range(12)])
    signs=[coils[str(i+1)]["sign"] for i in range(12)]
    weights=[]
    for label in ABC:
        e=np.array([(1 if s.isupper() else -1) if s.upper()==label else 0 for s in signs])
        weights.append(np.sum(e*turns*np.exp(1j*poles*np.arange(12)*np.pi/6))*math.sin(poles*math.pi/12))
    return np.asarray(weights)

def rotor(b):
    mech=np.arange(0,720.)*math.pi/360./7.
    hall,bz=hall_at(b,mech)
    _,coarse=hall_at(b,mech,k=8)
    w=coefficient(b)
    if np.ptp(np.abs(w))>1.e-5 or abs(sum(w))>.00001:raise ArithmeticError(w)
    ref=mech*7.+math.pi/4.
    rates=-np.sin(ref[:,None]-np.angle(w)[None,:])*np.abs(w)[None,:]
    moment=rates@HI.T
    mapping={}
    codes=[]
    for code in range(1,7):
        segment=moment[hall==code]
        if not len(segment):raise ValueError(("missing sector",code))
        state=int(np.argmax(segment.min(0)))
        mapping[code]=state
        codes.append(dict(code=code,state=state+1,sector_deg=len(segment)*.5,low=float(segment[:,state].min())))
    if len(set(mapping.values()))!=6:raise ArithmeticError(codes)
    runs=[]
    for dr in [1.,-1.]:
        for dx,dy,dz,br in [(0.,0.,0.,1.32),(.2,.18,-.13,.92),(-.20,-.18,.13,1.44)]:
            h,s=hall_at(b,mech[::int(dr)],rem=br,xyz=(dx,dy,dz))
            if np.isin(h,[0,7]).any():raise ValueError("out of sequence")
            gates=np.array([mapping[t] for t in h])
            sel=moment[::int(dr)][np.arange(len(gates)),gates]
            transitions=np.nonzero(h!=np.roll(h,1))[0]
            if len(transitions)!=6 or sel.min()<=0:raise ValueError((transitions,sel.min()))
            runs.append(dict(direction=int(dr),placement_mm=[dx,dy,dz],remanence_T=br,peak_abs_mT=(1000.*np.max(abs(s),axis=1)).round(3).tolist(),
                  edges=h[transitions].tolist(),peak_deg_longest_step=round(float(np.diff(np.r_[transitions,transitions[0]+len(gates)]).max()*.5/7),4),
                  torque_coeff_min=float(sel.min()),torque_coeff_max=float(sel.max())))
    flipped=HI[:,[1,0,2]]
    bad=rates@flipped.T
    swap=bad[np.arange(len(hall)),[mapping[i] for i in hall]]
    if np.min(swap)>0:raise ValueError("lead reversal undetected")
    return dict(placement="14 constant magnetization sectors in air, sector end and side charges, excluding steel, temperature, leakage through slots and PCB tolerances",
        magnet_centroid_deg=360./56,coil_electrical_deg=np.rad2deg(np.angle(w)).round(5).tolist(),fundamental_turns=np.abs(w).round(4).tolist(),
        Bz_nominal_mT=(1000.*np.max(abs(bz),axis=1)).round(4).tolist(),quadrature_delta_mT=1000.*float(np.max(abs(bz-coarse))),
        sector_selection=codes,scans=runs,reverse_lead_min=float(np.min(swap)),uncalibrated_position_gap_deg=360./42,
        sensor_limit="No absolute yaw or +/-2 degree park guarantee from the three Hall latches. Requires calibration, turn tracking and an independent centering reference."),mapping

def logic(mapping):
    h=z.Int("hall")
    fail,bad,load,pwm,dirn=z.Bools("fault overcurrent awake pulse reverse")
    ok=z.And(h>0,h<7,z.Not(fail),z.Not(bad),load)
    high=[];low=[];active=[]
    for j in range(3):
        pos=z.Or([h==k for k,v in mapping.items() if HI[v,j]==1])
        neg=z.Or([h==k for k,v in mapping.items() if HI[v,j]==-1])
        enable=z.And(ok,z.Or(pos,neg))
        source=z.If(dirn,neg,pos)
        high.append(z.And(enable,source,pwm))
        low.append(z.And(enable,z.Not(z.And(source,pwm))))
        active.append(enable)
    count=lambda values:z.Sum([z.If(q,1,0) for q in values])
    q=z.Solver()
    q.add(z.Or(z.And(z.Not(ok),count(active)>0),
        z.And(ok,z.Or(count(high)!=z.If(pwm,1,0),count(low)!=z.If(pwm,1,2),count(active)!=2)),
        z.Or([z.And(hh,ll) for hh,ll in zip(high,low)])))
    (SAVE/"commutation.smt2").write_text(q.to_smt2(),"utf8")
    assert q.check()==z.unsat
    c=z.Solver()
    defect=[high[0],high[1],z.BoolVal(True)]
    c.add(fail,count(defect)>0)
    assert c.check()==z.sat
    tx_end,tx_enable,delay,a,b=z.Ints("last_tx driver_enable propagation_ns tolerance_a tolerance_b")
    s=z.Solver()
    s.add(tx_end>=0,tx_end<=200,tx_enable>=0,tx_enable<=18000,delay>=0,delay<=40,
          a>=-10000,a<=10000,b>=-10000,b<=10000)
    times=[]
    for before,settle,target in [(24700,23600,"unsat"),(130,200,"sat")]:
        s.push()
        s.add(z.Or(tx_end+delay>before,tx_enable+delay>settle,19*z.Abs(a-b)>840000))
        result=str(s.check())
        times.append([before,settle,result])
        if result!=target:raise ValueError(times)
        s.pop()
    return dict(controller_states="fault and overcurrent decoded separately, invalid Hall and sleep force coast; only selected IN pin mapped to TA1 PWM, synchronous low-side decay",
       forbidden_gate_assignment=str(q.check()),forced_stuck_on=str(c.check()),guard_ns=times,uart="500 kbit/s 8N1; assumed trim within 1% each; 40 ns one-way propagation ceiling. Turnaround budget includes receiver recovery, no real firmware measured.")

def table(boards,leads):
    traces={k:{nt(q):q["net"] for q in b["pads"]} for k,b in boards.items()}
    cpu,bc,yaw,encoder=[traces[k] for k in ["CPU","BC","Yaw","Encoder"]]
    expect={
      "U2":["EN1","IN1","GND","NC","CPL","CPH","VCP","NC","PACK","PH_A","SHUNT","SHUNT","PH_B","NC","PH_C","SHUNT","GND","NC","PACK","GND","SHUNT","VREF","GND","GND","V3P3","AWAKE","AWAKE","TRIP_N","COMP","GND","GND","GND","EN3","IN3","EN2","IN2","GND"],
      "U1":[R3,"COMP","RXH","TXH","ADC_I","TRIP_N","HALL_C","EN1","IN1","IN2","EN2","IN3","EN3","DIRH","AWAKE","RESET_N","TEST","HALL_B","HALL_A","GND"],
      "U3":["RXH","DIRH","DIRH","TXH","GND","RS_H_A","RS_H_B",R3,"GND"],
      "U4":["PG3","PACK","PACK",R3,"NC","NC","NC","AUX",R3,"GND","GND"]}
    for ref,seq in expect.items():
        for i,n in enumerate(seq,1):
            v=yaw[ref+"."+str(i)]
            if v!=("OPEN_"+ref+"_"+str(i) if n=="NC" else n):raise ValueError((ref,i,v))
    assert [cpu["U1.BND"+str(i)] for i in (90,91,92)]==["RXH","DIRH","TXH"]
    assert all(cpu["U7H."+str(j)]==yaw["U3."+str(j)] for j in (1,2,3,4,5,6,7,9))
    terminations=[]
    for k,v in traces.items():
        for p in boards[k]["parts"]:
            r=p["ref"]
            if r.startswith("R") and p["label"]=="120R" and {v[r+".1"],v[r+".2"]}=={"RS_H_A","RS_H_B"}:
                terminations.append(k+"."+r)
    if set(terminations)!={"CPU.R121","Yaw.R111"}:raise ValueError(terminations)
    pair=[]
    for j in range(4):
        ref=str(j+1)
        run=leads["In_"+["A","B","GND","VM"][j]]
        nets=[bc["JGIM."+ref],yaw["JG."+ref],run["net"]]
        if j<2:nets+=[cpu["JB."+str(j+16)],bc["JX."+str(j+16)],yaw["U3."+str(j+6)]]
        if len(set(nets))!=1:raise ValueError((ref,nets))
        pair.append(nets[0])
    for i in [1,2]:
        if yaw["JV."+str(i)]!=cpu["JHV."+str(i)]:raise ValueError("reverse HV")
    for j in "U V W H1 H2 H3 HB HG".split():
        rec=leads[j]
        a,b=rec["ends"]
        if not (rec["net"]==yaw[a[4:]]==encoder[b[8:]]):raise ValueError((a,b,rec))
    for i,t in enumerate(ABC,1):
        assert [encoder["H%d.%d"%(i,j)] for j in (1,2,3)]==[R3,"HALL_"+t,"GND"]
    return dict(terminations=terminations,ports=pair,interface="CPU.U1 BND90/91/92 are logical terminals; no proprietary pad map. UART to CPU.U7H to JB.16/17, BC.JX to BC.JGIM to Yaw.JG to U3 to U1.",
        reference="TI SLVSBA5D 5 and 8.2.1.2.2, SLIS150N 4, SLAS735J 2, SNVSC83C 5-1. RHH 18 left unconnected per Rev D. COMP and nFAULT separate. Confirm comparator polarity on bench.")

def turn_losses(b,leads):
    from yaw_sheet import sheet
    graph=recover(b["copper"])
    wh=json.loads((WORK/"swind01"/"assembly.json").read_text("utf8"))
    coils={int(p["id"][-2:]):p["detail"] for p in wh["parts"]}
    per_phase={}
    for j,s in enumerate(ABC):
        net=MOTOR+s
        cursor="J"+str(j+1)+".1"
        series=[]
        lead=leads["UVW"[j]]
        R=1.724e-5*lead["length_mm"]/(math.pi*(lead["core_d_mm"]*.5)**2)
        foil=0.
        winding=0.
        while net!="STAR":
            target=[int(i) for i,p in b["winds"].items() if p["start"]==net]
            if len(target)!=1:raise ArithmeticError((net,target))
            t=target[0]
            if t in series:raise ValueError("winding loop")
            series.append(t)
            part=coils[t]
            v=b["winds"][str(t)]
            if part["phasing"]!=v["sign"] or part["turns"]!=v["turns"]:raise ArithmeticError(t)
            winding+=1.724e-5*part["length_mm"]/(math.pi*(part["conductor_d_mm"]*.5)**2)
            hit=sheet(b,graph,net,[cursor,"L%02dp.1"%t],.178)
            foil+=hit["R_milliohm"][0][0]*.001
            cursor="L%02dn.1"%t
            net=v["end"]
        if len(series)!=4:raise ValueError(series)
        per_phase[s]=dict(slots=series,interposer_ohm=foil,magnet_wire_ohm=winding,lead_ohm=R,total_ohm=R+foil+winding,star=cursor)
    star=sheet(b,graph,"STAR",[p["star"] for p in per_phase.values()],.153)
    return per_phase,star

def loads(rotor_data,rows,star):
    dyn=json.loads((SAVE/"angle.json").read_text())
    sheet=json.loads((OUT/"Yaw.sheet.json").read_text())
    if sheet["source_sha256"]!=digest(DAT["Yaw"]):raise ValueError("stale copper")
    branch=sheet["mesh"]
    worst_phases=sum(sorted(p["total_ohm"] for p in rows.values())[-2:])
    star_r=np.array(star["R_milliohm"])
    r_link=max(*np.diag(star_r),np.trace(star_r)-2*star_r[0,1])
    copper=worst_phases+(r_link+sum(sorted(branch["PH_"+s][-1]["R_milliohm"][0][0] for s in ABC)[-2:]))*.001
    exit_r=sum(branch[n][-1]["R_milliohm"][0][0] for n in ("PACK","GND"))
    arr=[]
    coef=min(s["torque_coeff_min"] for s in rotor_data["scans"])
    speed=dyn["peak_speed"]
    for peak in (.19,.35,.51):
        for drag in (.0014,.0032):
            k=coef*2.*peak*.017536*.00527
            torque=dyn["moment_inertia_Nm"]+drag
            current=torque/k
            loss=current**2*copper*(1+.00393*65.)
            volts=current*(.78+.1)+k*speed+loss/current
            arr.append(dict(airgap_fundamental_peak_T=peak,bearing_and_flex_Nm=drag,required_Nm=torque,kt_Nm_A=k,phase_A=current,wire_loss_W=loss,driver_V=volts,
                bridge_W_conduction=current**2*.78,shunt_W=current**2*.10,within_1A_target=bool(current<=1.0 and volts<=10.),
                accel_ceiling_at_1A_rads2=float((k-drag)/dyn["motor_kgm2"]),
                feasible_peak_on_540deg_sweep_rads=float(min(speed,1.875*math.sqrt(max(0.,(k-drag)/dyn["motor_kgm2"])*3*math.pi*math.sqrt(3.)/10.)))))
    return dict(worst_line_20C_ohm=copper,exit_milliohm=exit_r,at_2A_mV=exit_r*2.,trial=arr,
        low_trip_A=((3.3*.98*9.9/211.9)-.007-.003)/.101,high_trip_A=((3.3*1.02*10.1/208.1)+.007+.003)/.099,
        sense_voltage="0.10 ohm shunt, 200 k/10 k reference, +/-2% assumed supply, +/-1% resistors, +/-7 mV comparator, +/-3 mV bias allowance",
        limitations="Ideal sinusoidal tooth flux and measured rigid inertia before loom. Swept field and drag are assumed. No magnetic steel FEA, inductance, startup torque, friction test, ADC sampling calibration, winding heat or lifetime signoff.")
def main():
    boards={k:json.loads(q.read_text("utf8")) for k,q in DAT.items()}
    leads=json.loads((WIRES/"details.json").read_text("utf8"))
    route=table(boards,leads)
    nameplate={}
    for k in ("Yaw","Encoder"):
        b=boards[k]
        e,s=topology(b,recover(b["copper"]))
        if e:raise ValueError(e)
        nameplate[k]=s
    model,mapping=rotor(boards["Encoder"])
    checks=logic(mapping)
    rows,star=turn_losses(boards["Encoder"],leads)
    cases=loads(model,rows,star)
    report=dict(hashes={k:digest(f) for k,f in DAT.items()},loom=digest(WIRES/"assembly.FCStd"),design=route,connectivity=nameplate,field=model,gates=checks,coils=rows,star=star,demand=cases)
    prior=json.loads((WORK/"swivel02"/"commutation.json").read_text("utf8"))
    low=lambda a:min(p["torque_coeff_min"] for p in a["field"]["scans"])
    tick=lambda a:max(p["phase_A"] for p in a["demand"]["trial"] if p["airgap_fundamental_peak_T"]==.35)
    report["revision"]=dict(previous_angle=15.,new_angle=boards["Encoder"]["sensor_angles_deg"][0],
        old_worst=low(prior),worst=low(report),before_350mT_A=tick(prior),after_350mT_A=tick(report))
    if low(report)<=low(prior) or tick(report)>=tick(prior):raise ValueError(report["revision"])
    print(report["revision"],flush=True)
    (SAVE/"commutation.json").write_text(json.dumps(report,indent=1),"utf8")
    print(nameplate,checks["forbidden_gate_assignment"],model["Bz_nominal_mT"],cases["exit_milliohm"])
    print(rows)
    for q in cases["trial"]:print(*[round(q[k],5) for k in ("airgap_fundamental_peak_T","bearing_and_flex_Nm","phase_A","wire_loss_W","driver_V")],q["within_1A_target"])
if __name__=="__main__":main()
