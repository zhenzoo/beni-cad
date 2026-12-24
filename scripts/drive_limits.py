import math,json,sys,hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from functools import lru_cache
from itertools import product
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from axis_ratio import RATIO
from kinematics import DRIVE
from wheel_em import winding
WORK=ROOT/"deliveries/video1_frames/engineering"
OPEN=ROOT/"reference/repos/Open-Beni/assets/beni_base/mjcf/beni.xml"
FET="DRV8323RS"
INTEGRATED="DRV8316R"
SITES={"Hip":"Hip_Drive_Winding","Knee":"Knee_Motor_Copper_Stator","Wheel":"Wheel_Hub_Motor_Core"}
PRIOR={"Hip":(7,.37,.172),"Knee":(9,.51,.269),"Wheel":(30,.34,.8750437901220095)}
PROPS={
    "Hip":(.01176,.0091,6,3,math.sin(math.pi/3),DRIVE.ratio,.923,"L1",1.7e-5),
    "Knee":(.01898,.0099,7,4,winding()[0],RATIO,.911,"L2",2.7e-5),
    "Wheel":(.01926,.00873,7,4,winding()[0],1.,1.,"LW",3.8e-5)}
BOARD={
    INTEGRATED:dict(peak=8.,r=.0475*1.57,shunt=0.,source="TI DRV8316R: 95 mΩ typical HS + LS at 25 C. 8 A peak."),
    FET:dict(peak=32.,r=.0023*1.65,shunt=.002,source="TI DRV8323RS, 6 x CSD17575Q3 2.3 mΩ max at 10 V 25 C. Design peak from sense span, not a rating.")}
def read(folder,name):
    return json.loads((WORK/folder/(name+".json")).read_text("utf8"))

def hot(t):return 1.+.00393*(t-20.)

class RecordedDrive:
    def __init__(self, capture):
        self.hardware = capture["model"]
        self.limits = capture["torque_limits"]


@lru_cache(None)
def hardware(stage):
    if isinstance(stage, RecordedDrive):
        return stage.hardware
    old={p["id"]:p for p in read("trunk02","assembly")["parts"]}
    newer={p["id"]:p for p in read(stage,"assembly")["parts"]}
    old.update({p["id"]:p for p in read("tails01","assembly")["parts"]})
    pcbr={}
    for side in ["Left","Right"]:
        data=read("drive_check01","copper_"+side)
        if data["sha256"]!=hashlib.sha256((ROOT/"cad/mfg_parts"/("foc_8323_"+side.lower()+".json")).read_bytes()).hexdigest():raise ValueError(("drive PCB",side))
        pcbr[side]=max(v["equivalent_mohm"] for grid in data['resistance'].values() for v in grid.values())*.001
    dc=read("circuit04","dc_0.060")
    power=read("pack09","dc_timing")["power"]
    flex=read("flex02","roll_audit")["section"]
    def line(k):
        q=old[k]
        d=q["detail"]
        length=d["length_mm"]
        area=math.pi*d["core_mm"]**2*.25 if "core_mm" in d else q["volume_mm3"]/length
        if abs(length*area-q["volume_mm3"])>.09:raise ValueError((k,area,length))
        return .01724*length*.001/area
    def dc_line(label,s):
        return sum(line(label+"_"+net+"_"+s) for net in ("VM","GND"))
    feeders={}
    phase={}
    coils={}
    for k,label in SITES.items():
        q=newer[label+"_Left"]["detail"]
        coils[k]=[q["turns"],q["conductor_d_mm"],q["single_length_mm"]*.001]
        phase[k]=max(line(("Wheel_Power" if k=="Wheel" else k+"_Phase")+"_"+n+"_Left") for n in "UVW")
    for s in ("Left","Right"):
        feed={}
        for key in ("Hip","Knee"):
            role=s[0]+"-"+key.upper()
            feed[key]=sum(dc[tag]["milliohm"] for tag in [role,"return "+role])*.001+dc_line(key+"_Drop",s)
        feed["Wheel"]=dc_line("Shin_Harness",s)+dc_line("Knee_Pass",s)+flex["resistance_roundtrip_20C"]
        feeders[s]=feed
    return dict(coils=coils,feeders=feeders,phase=phase,pcb=pcbr,foil=flex["resistance_roundtrip_20C"],
        pack=power["modeled_sum_mohm"]*.001,section=flex["cross_section_mm2"],reflected=read("planet01","motion_fit")["armature"])

@lru_cache(None)
def motor(stage,k,field=.75,temp=80.,legacy=False,style=FET,inductor=1.):
    hw=hardware(stage)
    radius,stack,poles,tooth,kw,ratio,eta,axis,L=PROPS[k]
    if legacy and k=="Knee":ratio=1.;eta=1.
    turns,d,length=PRIOR[k] if legacy else hw["coils"][k]
    area=math.pi*d*d*.25
    length_phase=length*tooth
    r=.01724*hot(temp)*length_phase/area
    lam=2.*radius*stack*field*kw*turns*tooth/poles
    kt=1.5*poles*lam
    out=kt*ratio*eta
    if isinstance(stage, RecordedDrive):
        goal = stage.limits[axis]
    else:
        goal=float(ET.parse(OPEN).find(".//joint[@name='"+axis+"']").get("actuatorfrcrange").split()[1])
    board=BOARD[style]
    wire=hw["phase"][k]*hot(temp)
    copper=(max(hw["pcb"].values()) if style==FET else .004)*hot(temp)
    rl=r+wire+board["r"]+board["shunt"]*.5+copper
    cap=area*length_phase*3*8.96*.385
    return dict(axis=k,driver=style,turns=turns,conductor_mm=d,winding_K=kw,active_coils_in_series=tooth,one_coil_m=length,
       winding_ohm=r,lead_ohm=wire,esc_copper_ohm=copper,path_ohm=rl,copper_heat_capacity_J_K=cap,ratio=ratio,pairs=poles,efficiency=eta,
       target=goal,lambda_Wb=lam,kt=kt,output_kt=out,inductance=L*inductor*(turns/hw["coils"][k][0])**2,peak=board["peak"],request_A=goal/out)

def load(m,omega,tau):
    ratio=m["ratio"]
    w=ratio*omega
    rev=tau*omega<0.
    iq=tau/m["output_kt"]*(m["efficiency"]**2 if rev else 1.)
    elec=w*m["pairs"]
    vq=elec*m["lambda_Wb"]+iq*m["path_ohm"]
    vd=-elec*m["inductance"]*iq
    heat=1.5*iq*iq*m["winding_ohm"]
    losses=1.5*iq*iq*(m["path_ohm"]-m["winding_ohm"])
    gate_loss=3.*(abs(iq)*.5)*16.8*60.e-9*25000.+.31 if abs(iq)>1.e-8 else .117
    pv=1.5*vq*iq
    return dict(omega=omega,tau=tau,iq=iq,emf=elec*m["lambda_Wb"],vd=vd,vq=vq,voltage=math.hypot(vd,vq),
        dc_W=pv+gate_loss,winding_W=heat,circuit_W=losses,switching_est_W=gate_loss,
        rise_rate_K_s=heat/m["copper_heat_capacity_J_K"],axis_limit=m["target"],phase_limit=m["peak"],
        mechanical_W=omega*tau,gear_W=1.5*iq*elec*m["lambda_Wb"]-omega*tau)

def solve(stage,loads,ocv=14.4,aux=10.,bus_temp=50.,cell=.022,pack=True):
    h=hardware(stage)
    r0=h["pack"]+4.*cell if pack else 0.
    lines={s:{k:v*hot(bus_temp) for k,v in row.items()} for s,row in h["feeders"].items()}
    volts={key:ocv for key in loads}
    bus=ocv
    reasons=[]
    for i in range(99):
        if min([bus]+list(volts.values()))<3.:break
        idc={k:q["dc_W"]/volts[k] for k,q in loads.items()}
        sum_i=sum(idc.values())+aux/bus
        src=ocv-r0*sum_i
        nextv={}
        for key,amps in idc.items():
            s,role=key
            via=lines[s]
            own=via["Hip"]*amps if role=="Hip" else via["Knee"]*sum(idc.get((s,k),0.) for k in ("Wheel","Knee"))
            if role=="Wheel":own+=via["Wheel"]*amps
            nextv[key]=src-(own if pack else 0.)
        error=max([abs(bus-src)]+[abs(volts[k]-v) for k,v in nextv.items()])
        bus=src
        volts=nextv
        if error<1.e-7:
            rows={}
            for k,q in loads.items():
                limit=volts[k]*.953/math.sqrt(3.)
                label=k[0]+"_"+k[1]
                if q["voltage"]>limit+1.e-6:reasons.append(label+":modulation")
                if abs(q["iq"])>q["phase_limit"]+1.e-6:reasons.append(label+":phase")
                if abs(q["tau"])>q["axis_limit"]+.00001:reasons.append(label+":simulation")
                if min(volts[k],bus)<6.1:reasons.append(label+":undervoltage")
                if max(volts[k],bus)>16.801:reasons.append(label+":regeneration")
                roll=idc[k] if k[1]=="Wheel" else 0.
                rows[label]=dict(q,dc_A=idc[k],dc_V=volts[k],phase_margin=limit-q["voltage"],flex_W=roll**2*h["foil"]*hot(bus_temp),
                            flex_drop=roll*h["foil"]*hot(bus_temp))
            if sum_i>15.0 and pack:reasons.append("above_15A_design_envelope")
            if sum_i<-.01 and pack:reasons.append("unverified_regen")
            return dict(valid=not reasons,faults=reasons,bus_V=bus,pack_A=sum_i,pack_loss_W=sum_i**2*r0,channels=rows,iterations=i+1)
    return dict(valid=False,faults=["DC_equilibrium_unavailable"],channels={},iterations=i+1)

def operating(stage,commands,ocv=14.4,temp=80.,field=.75,style=FET,legacy=False,cell=.022,inductor=1.,**extra):
    q={}
    for label,args in commands.items():
        for s in (["Left","Right"] if "_" not in label else [label.split("_")[0]]):
            k=label.split("_")[-1]
            q[s,k]=load(motor(stage,k,field,temp,legacy,style,inductor),*args)
    return solve(stage,q,ocv=ocv,cell=cell,**extra)

def limit(stage,k,w,dual=True,**params):
    key=k if dual else "Left_"+k
    def try_at(t):
        return operating(stage,{key:(w,t)},**params)
    maximum=motor(stage,k)["target"]
    a,b=0.,maximum
    if try_at(b)["valid"]:return b,[]
    if not try_at(0.)["valid"]:return None,try_at(0.)["faults"]
    for _ in range(27):
        c=.5*(a+b)
        if try_at(c)["valid"]:a=c
        else:b=c
    return a,try_at(b)["faults"]

def pulse(stage,segments,hz=250,ocv=14.4,field=.75,style=FET,cell=.022,temp=50.):
    h=hardware(stage)
    dt=1./hz
    start_roll=temp
    start_coil=temp
    heat={}
    foil_rise=dict(Left=0.,Right=0.)
    clock=0
    capacity=.25828*h['section']*8.96*.385
    errors=[]
    peaks={}
    energy=0.
    for span,cmd in segments:
        for _ in range(round(span*hz)):
            x=operating(stage,cmd,ocv=ocv,temp=max([start_coil]+[start_coil+i for i in heat.values()]),field=field,style=style,
               cell=cell,bus_temp=start_roll+max(foil_rise.values()))
            if x["faults"] and (not errors or errors[-1]["why"]!=x["faults"]):errors.append(dict(t=clock,why=x["faults"]))
            if "pack_A" not in x:return dict(resolved=False,events=errors)
            energy+=x["pack_A"]*ocv*dt
            peaks["bus_A"]=max(x["pack_A"],peaks.get("bus_A",0.))
            for label,u in x["channels"].items():
                side=label.split("_")[0]
                heat[label]=heat.get(label,0.)+u["rise_rate_K_s"]*dt
                foil_rise[side]+=u["flex_W"]*dt/capacity
                for quantity in ("iq","dc_A","winding_W","flex_drop","flex_W"):
                    peaks[label+"_"+quantity]=max(abs(u[quantity]),peaks.get(label+"_"+quantity,0.))
            clock+=dt
    return dict(resolved=True,s=clock,peaks=peaks,energy_J=energy,coil_delta_K=heat,flex_delta_K=foil_rise,events=errors)

def report(stage):
    out=WORK/stage
    hardware_data=hardware(stage)
    motors={}
    cases=[]
    for k,legacy,style in product(SITES,(True,False),BOARD):
        motors[k+("_single_" if legacy else "_revised_")+style]=motor(stage,k,.75,80.,legacy,style)
        for field,u in product([.55,.75,.95],[12.,14.4,16.8]):
            for w in {"Hip":[0.,10.,20.,30.],"Knee":[0.,12.,24.,36.],"Wheel":[0.,80.,160.,200.]}[k]:
                a,fail=limit(stage,k,w,style=style,legacy=legacy,ocv=u,field=field)
                alone,_=limit(stage,k,w,False,style=style,legacy=legacy,ocv=u,field=field)
                cases.append(dict(axis=k,legacy=legacy,controller=style,field=field,ocv=u,omega=w,paired_each_Nm=a,single_Nm=alone,limiting=fail))
    for k in SITES:
        print(k,"paired 14.4 V, hot",[(r["controller"],r["legacy"],r["omega"],round(r["paired_each_Nm"],4) if r["paired_each_Nm"] is not None else None) for r in cases if r["axis"]==k and r["ocv"]==14.4 and r["field"]==.75 and (not r["legacy"] and r["controller"]==FET or r["omega"]==0.)])
    sweeps={}
    for k in SITES:
        sweeps[k]=[dict(cell=r,L=m,torque=limit(stage,k,20. if k!="Wheel" else 160.,cell=r,inductor=m)[0]) for r,m in product([.012,.022,.04],[.5,1.,2.])]
    trials={"launch":pulse(stage,[(.16,{"Wheel":(33.,.132)}),(.16,{"Wheel":(88.,.132)}),(.16,{"Wheel":(160.,.109)})]),
            "leg":pulse(stage,[(.04,{"Hip":(2.,.41),"Knee":(5.,.99)}),(.08,{"Hip":(9.,.481),"Knee":(17.,1.19)})]),
            "overload":pulse(stage,[(.1,{"Hip":(20.,1.375),"Knee":(0.,3.6),"Wheel":(200.,.6)})])}
    if not trials["overload"]["events"]:raise ArithmeticError("full simultaneous overload")
    expected=read("power02","winding_estimate")["samples"]
    trace=[]
    for q in expected:
        if q["series_turns"]!=120:continue
        m=motor(stage,"Wheel",q["airgap_T"],80.,True,INTEGRATED)
        for key1,key2 in [("winding_ohm","resistance_ohm"),("kt","torque_per_peak_amp")]:
            if abs(m[key1]-q[key2])>1.e-7:raise ValueError((m[key1],q[key2]))
        trace.append([q["airgap_T"],m["request_A"],m["winding_ohm"]])
    print("trials",[(k,v["events"][:1])for k,v in trials.items()])
    q=dict(geometry=hardware_data,driver=BOARD,estimates=motors,curves=cases,sensitivity=sweeps,reference=trace,synthetic_loads=trials,
       model="Sinusoidal fundamental. Constant L at each sensitivity point, peak q-axis current and zero d-axis. SI units. DC voltage solves bus and two-level knee and wheel feeder jointly. Worst of both PCB layouts and two discretizations. FET bridge duty-average copper ignores phase cancellation, uses separate DC solutions of half-bridge paths. Legacy board copper 4mOhm assumed. Shared upstream PCB overlap and connector losses not separately solved. Flexible copper heat from branch DC over time, no cooling. No rotor loss map or reverse charge model.",
       limits="15 A total comparison only, 10 W electronics assumed. Saturation, flux, Ld/Lq, thermal resistance, power device transients, dwell, pack ID, temperature, pack management thresholds and fuse response unverified. 32 A peak from candidate current-sense range, not an operating instruction. Speed and torque extrema are separate simulation constraints.",
       sources=["reference/repos/Open-Beni/python/beni_rl/beni_robot.py","reference/official/drv8316.pdf","reference/official/drv8323.pdf","reference/official/csd17575q3.pdf","reference/official/p22s.pdf: 22 mΩ DC at 50% SOC used for sensitivity only, not an assertion of cell type.","https://www.littelfuse.com/assetdocs/battery-protectors-itv4030l1415-product-specification?assetguid=35fa1b33-cab1-4716-ad93-b07ad8296f43","Beni manual 94, 2210 mAh, 31.83 Wh"])
    (out/"drive_limits.json").write_text(json.dumps(q,indent=1,allow_nan=False),"utf8")
if __name__=="__main__":report(sys.argv[1])
