from drive_fit import WORK
from pose_catalog import *
from assembled_interfaces import read,terminals,netcheck
from collections import deque
import z3 as z
import math,sys
from copy import deepcopy

def insist(flag,msg):
    if not flag:raise ValueError(msg)

def linked(cards,joins,flex,entries):
    pins=terminals(cards)
    edges=[]
    for k in ("left","right"):
        board="foc_8323_"+k
        for a,n in list(pins.items()):
            if a.startswith(board+"."):
                pins[a.replace(board,"wheel_"+k)]=n
    for bridge,(x,y) in joins.items():
        a,b=bridge.split(" > ")
        if a.startswith("foc_knee_"):b=b.replace("foc_8323_","wheel_")
        edges.append((a,b,x,y,"interface"))
    rotary=[e[2] for e in flex[0]["terminals"]]
    lane={}
    for part in ("Root","Roll","Port","Starboard"):
        item=entries["Head_Flex_Roller"+part+"_Lanes"][1]
        lane[part]=item["detail"]["order"]
        insist(len(lane[part])==item["solid_count"]==item["detail"]["circuit_count"],part)
    insist(rotary==lane["Root"]==lane["Roll"]==lane["Port"]+lane["Starboard"],"rotary lanes")
    films=["Image","Bridge","Ranging","LightL","LightR","Mic1","Mic2","Mic3"]
    counts=[len(f["terminals"]) for f in flex]
    insist([60,28,27,8,5,5,5,5,5,2]==counts,"cable length")
    for f,i in zip(films,[2,1,3,4,5,6,7,8]):
        r=entries["Head_Flex_"+f+"_Lanes"][1]
        insist(r["solid_count"]==r["detail"]["circuit_count"]==counts[i],f)
    for k,n in (("Stereo_Flex_Left_Track",16),("Stereo_Flex_Right_Track",16),("USB_Flex_Copper",16),("Inertial_Lines",12),("Vision_Lines",20)):
        insist(entries[k][1]["solid_count"]==n,(k,entries[k][1]["solid_count"],n))
    insist([r[0] for r in flex[-1]["terminals"]]==["Yaw.JV.1","Yaw.JV.2"],"missing gimbal feedthrough")
    for pole in ["Bus","Return"]:
        for span in ["Root","Swing","Link"]:
            lead=entries["Head_Power_"+span+"_"+pole][1]
            insist(set(lead["mating_targets"])=={"PCB_Yaw_Core","PCB_CPU_Core"} and lead["valid"],"feedthrough "+pole)
    for f in flex:
        for a,b,x,y in f["terminals"]:
            insist(x==y or x=="PACK" and y=="VSENSE" and b in ("CPU.JB.58","CPU.JB.59"),(a,b,x,y))
            edges.append((a.replace("BC.","bc2."),b,x,y,f["id"]))
    for i,n in enumerate(["PH_A","PH_B","PH_C","HALL_A","HALL_B","HALL_C","YAW_3V3","GND"]):
        a="Yaw.JP."+str(i+1) if i<3 else "Yaw.JH."+str(i-2)
        b="Encoder.J"+str(i+1)+".1"
        edges.append((a,b,n,n,"Head_Yaw_Wire_"+["U","V","W","H1","H2","H3","HB","HG"][i]))
        insist(edges[-1][-1] in entries,edges[-1])
    for a,b in (("CPU.R137","mic.clock"),("CPU.R138","mic.data0"),("CPU.R139","mic.data1"),("ISP.R116","cam.clock"),("ISP.R119","x5.clock")):
        edges.append((a+".1",a+".2",pins[a+".1"],pins[a+".2"],b))
    for a,b,x,y,k in edges:
        insist(pins[a]==x and pins[b]==y,(k,a,b,x,y,pins[a],pins[b]))
    return pins,edges

def routes(pins,edges):
    graph=defaultdict(list)
    for t,v in pins.items():
        if not v or v.startswith(("NC","OPEN")):continue
        group=t.split(".")[0]+":"+v
        graph[t].append(group)
        graph[group].append(t)
    for a,b,x,y,k in edges:
        if pins.get(a)!=x or pins.get(b)!=y:continue
        graph[a].append(b)
        graph[b].append(a)
    records={}
    missed={}
    def route(key,a,b):
        todo=deque([a])
        seen={a:None}
        while todo:
            t=todo.popleft()
            if t==b:break
            for k in graph[t]:
                if k not in seen:
                    seen[k]=t
                    todo.append(k)
        if b not in seen:
            missed[key]=[a,b]
            return
        t=b
        trail=[]
        while t is not None:
            trail.append(t)
            t=seen[t]
        records[key]=list(reversed(trail))
    def unique(b,n):
        choices=[k for k,a in pins.items() if k.startswith(b+".") and a==n]
        insist(len(choices)==1,("end",b,n,choices[:4]))
        return choices[0]
    for k in ["CPU.U8.1","CPU.U9.1","bc2.U3.2","Yaw.U2.9","CPU.R145.1"]:
        route("bus."+k,"gauge_4s.P.6",k)
    for k in ["CPU.U1.BND101","Yaw.JG.3","CPU.R146.2","Sensor.JF.1","ISP.JX.1","Fan.UF.2","Encoder.J8.1"]:
        route("return."+k,"gauge_4s.P.2",k)
    for name,a,b in [
        ("aux5","bc2.U3.7","CPU.U11.1"),("sense","CPU.R145.2","CPU.U1.BND175"),
        ("ready","bc2.U3.26","CPU.U1.BND153"),("fan","CPU.U8.7","Fan.UF.1"),
        ("image","CPU.U8.7","ISP.U4.A2"),("logic","CPU.U9.7","CPU.U7L.8"),
        ("exposure","ISP.U1.BND135","Sensor.U1.BND1"),("osc","CPU.U1.BND148","ISP.U1.BND138"),
        ("memory","CPU.U1.BND121","CPU.U3.A3"),("mclk","CPU.U1.BND113","CPU.U3.M6"),
        ("gimbal.rx","Yaw.U3.1","Yaw.U1.3"),("gimbal.tx","CPU.U1.BND92","CPU.U7H.4")]:
        route(name,a,b)
    for k,n in enumerate(["AV_2V8","CAM_1V8","DV_1V2"]):
        route("bias."+n,unique("ISP.U4",n),unique("Sensor.U1",n))
    for side in ["L","R"]:
        for d in ("D+","D-","C+","C-"):
            n=side+d
            route("stereo."+n,unique("EyeCam"+side+".S1",n),unique("CPU.U1",n))
        for n in ("AVDD","DVDD","DOVDD"):
            source={"AVDD":"U1","DOVDD":"U2","DVDD":"U3"}[n]
            cells=[k for k,v in pins.items() if k.startswith("EyeCam"+side+".S1.") and v==n]
            insist(len(cells)=={"AVDD":2,"DVDD":3,"DOVDD":1+int(side=="R")}[n],"stereo rails")
            for node in cells:route(node+"."+n,"Pair."+source+".1",node)
    for n in ("MISO","MOSI","SS","CLK","IRQ"):
        route(n,unique("IMU.U1","IMU_"+n),unique("CPU.U1","IMU_"+n))
    for p in ("+","-"):
        for n in ["D0","D1","D2","D3","CLK"]:
            route("image."+n+p,unique("Sensor.U1",n+p),unique("ISP.U1",n+p))
        route("isp."+p,unique("ISP.U1","XUSB"+p),unique("CPU.U1","XUSB"+p))
    for mic in (1,2,3):
        node="Mic"+str(mic)+".U1."
        for suffix,k,sock in [("data",1,"CPU.U1.BND"+str(186 if mic==3 else 185)),("clk",6,"CPU.U1.BND184"),("bias",7,"CPU.U4.1"),("return",3,"gauge_4s.P.2")]:
            route(node+suffix,node+str(k),sock)
    for i in range(3):
        route("hall."+str(i),"Encoder.J"+str(i+4)+".1",unique("Yaw.U1","HALL_"+"ABC"[i]))
        route("bridge."+str(i),unique("Yaw.U1","IN"+str(i+1)),unique("Yaw.U2","IN"+str(i+1)))
        route("yaw."+str(i),unique("Yaw.U2","PH_"+"ABC"[i]),"Encoder.J"+str(i+1)+".1")
    for i in ("6","7"):route("yaw.rs"+i,"CPU.U7H."+i,"Yaw.U3."+i)
    for side in ["left","right"]:
        t=side.upper()[0]
        cpu="CPU.U7"+t+"."
        route("transmit."+side,unique("CPU.U1","TX"+t),cpu+"4")
        route("direction."+side,unique("CPU.U1","DIR"+t),cpu+"3")
        for part in ("foc_8323_","foc_knee_","wheel_"):
            base=part+side+"."
            for n,a,b in [("rail","gauge_4s.P.6","U1.6"),("return","gauge_4s.P.2","U1.2"),("RS_A",cpu+"6","U3.6"),("RS_B",cpu+"7","U3.7"),("logic",base+"U1.26","U2.1"),("signal",base+"U3.1","U2.30"),("vcc",base+"U1.26","U3.8")]:
                route(base+n,a,base+b)
            for i,s in enumerate("UVW"):
                def drive(n,a,b):route(base+s+"."+n,base+a,base+b)
                drive("control","U2."+str(i+18),"U1."+str(37+i*2))
                for j,g in enumerate(("G","L")):
                    fet="Q"+str(1+i*2+j)+"."
                    drive(g,unique(base+"U1",g+s).removeprefix(base),fet+"4")
                    drive("out"+str(j),fet+("8" if j else "1"),"J2."+str(1+i))
    return records,missed

AXES={
    "driver":["Hip_Rotor_Cup","Hip_Drive_Shaft","Hip_Pinion"],
    "pulley":["Hip_Driven_Pulley"],"belt":["Hip_Timing_Belt_Teeth"],
    "thigh":["Thigh_Carrier","Hip_Journal","Hip_Flange","Knee_Spring_Pin"],
    "rod":["Knee_Spring_Suspension","Knee_Big_End_Bush","Knee_Guide_Collar"],
    "slider":["Knee_Slider","Knee_Small_End_Bush"],"coil":["Knee_Coil"],"rocker":["Knee_Rocker_Pin"],
    "coupler":["Knee_Drive_Link"],"crank":["Knee_Hollow_Spindle","Knee_Drive_Crank"],
    "knee_motor":["Knee_Coaxial_Motor_Rotor"],"hub":["Wheel_Hub_Rotor_Cup"],
    "wheel":["Wheel_Standard_Hub","Wheel_OffRoad_Hub"],"knee_feed":["Knee_Drop_Solder"],
    "shin":["Knee_Rocker","Shin_Metal_Link","Wheel_Hub_Shaft"]}
PATHS=[
    "Hip_Rotor_Cup Hip_Drive_Shaft Hip_Pinion Hip_Timing_Belt_Teeth Hip_Driven_Pulley Hip_Journal Hip_Flange Thigh_Carrier",
    "Knee_Hollow_Spindle Knee_Drive_Crank Knee_Crank_Pin Knee_Link_Input_Bush Knee_Drive_Link Knee_Link_Output_Bush Knee_Control_Pin Knee_Rocker Shin_Metal_Link Wheel_Hub_Shaft",
    "Thigh_Carrier Knee_Spring_Pin Knee_Big_End_Bush Knee_Spring_Suspension Knee_Coil Knee_Slider Knee_Small_End_Bush Knee_Rocker_Pin Knee_Rocker",
    *["Knee_Coaxial_Motor_Rotor Knee_Sun_Shaft Knee_Sun Knee_Planet"+str(i)+" Knee_Gear_Bearings Knee_Carrier_Shafts Knee_Follower_Plate Knee_Hollow_Spindle" for i in range(1,5)],
    *["Wheel_Hub_Rotor_Cup Wheel_Quick_Plate Wheel_"+t+"_Hub Wheel_"+t+"_Tire Wheel_"+t+"_Tread" for t in ["Standard","OffRoad"]]]

def mechanical(entries,board):
    faults=[]
    routes=[]
    pins={}
    for k,v in board.items():
        if k not in entries or not v["mates"] or set(v["mates"])!=set(entries[k][1]["mating_targets"]):faults.append("board:"+k)
        for m in v["mates"]:
            if m not in entries or k not in entries or m not in entries[k][1]["mating_targets"]:faults.append("missing:"+m)
    for side in ("Left","Right"):
        def ref(k):return k+"_"+side
        for role,bodies in AXES.items():
            for item in bodies:
                k=ref(item)
                if k not in entries or entries[k][1]["motion"]!=role:faults.append("role:"+k)
        for key in PATHS:
            chain=[ref(t) for t in key.split()]
            for x,y in zip(chain,chain[1:]):
                if x not in entries or y not in entries or (x not in entries[y][1]["mating_targets"] and y not in entries[x][1]["mating_targets"]):faults.append(x+" > "+y)
            routes.append(chain)
        for p in ("Hip_Drop","Knee_Drop","Knee_Spool","Shin_Harness","Hip_Phase","Knee_Phase","Wheel_Power"):
            for phase in ("UVW" if "Phase" in p or "Power" in p else ("GND","VM","A","B")):
                node=ref(p+"_"+phase)
                if node not in entries or not entries[node][1]["valid"]:faults.append("lead:"+node)
                if p=="Knee_Drop" and node not in entries[ref("Knee_Drop_Solder")][1]["mating_targets"]:faults.append("land:"+node)
        pins[side]=len(routes)
    for axle in ("Hip_Pinion","Hip_Driven_Pulley","Knee_Crank_Pin","Thigh_Carrier","Wheel_Hub_Shaft","Shin_Metal_Link","Knee_Drive_Link","Wheel_Standard_Tire","Wheel_OffRoad_Tire"):
        left,right=[entries[axle+"_"+n][1] for n in ("Left","Right")]
        if abs(left["mass_g"]-right["mass_g"])>max(.01,left["mass_g"]*.005):faults.append("unequal:"+axle)
    return faults,routes

def mechanics_test(entries,board):
    faults,links=mechanical(entries,board)
    insist(not faults,faults)
    detected={}
    for k,var,bad,reason in [("Head_Post3_M2","missing",None,"missing:Head_Post3_M2"),("Wheel_Hub_Rotor_Cup_Right","motion","shin","role:Wheel_Hub_Rotor_Cup_Right"),("Knee_Drive_Link_Left","mass_g",2.,"unequal:Knee_Drive_Link"),("Knee_Hollow_Spindle_Right","motion","knee_motor","role:Knee_Hollow_Spindle_Right"),("Knee_Spool_VM_Right","missing",None,"lead:Knee_Spool_VM_Right")]:
        temp=entries.copy()
        j,r=temp[k]
        if var=="missing":del temp[k]
        else:temp[k]=(j,{**r,var:bad if var!="mass_g" else r[var]*bad})
        insist(temp!=entries,k)
        errors,_=mechanical(temp,board)
        insist(reason in errors,(k,errors))
        detected[k]=errors
    return dict(paths=links,roles=AXES,negative=detected)

def negative_wiring(pins,edges):
    cuts={}
    for label,match,reject in [
        ("return",("bc2.JL_KNEE.3","foc_knee_left.J1.1"),["foc_knee_left.return","wheel_left.return"]),
        ("stereo",("EyeCamR.FT.6","Pair.JR.6"),["stereo.RD-"]),
        ("topology",("foc_knee_right.J1.3","wheel_right.J1.3"),["wheel_right.RS_A"]),
        ("microphone",("CPU.JM2.4","Mic3.JP.4"),["Mic3.U1.data"]),
        ("differential",("CPU.JI.27","ISP.JX.2"),["isp.+"]),
        ("motor",("Yaw.JP.2","Encoder.J2.1"),["yaw.1"])]:
        sim=[r for r in edges if r[:2]!=match]
        insist(len(sim)==len(edges)-1,match)
        _,gaps=routes(pins,sim)
        insist(sorted(gaps)==sorted(reject),(label,gaps))
        cuts[label]=dict(edge=match,failed=list(gaps))
    for name,key,bad,expect in [
        ("gate","wheel_left.Q1.4","GV","wheel_left.U.G"),
        ("cis","Sensor.JF.23","D1+","image.D0+"),
        ("phase","foc_8323_right.J2.3","V","foc_8323_right.W.out0"),
        ("polarity","CPU.JHV.1","GND","bus.CPU.U9.1")]:
        copy=pins.copy()
        copy[key]=bad
        insist(copy!=pins,key)
        _,broken=routes(copy,edges)
        if name=="polarity":
            insist(expect in broken and pins[key]!=copy[key] and any(k==key and v!=copy[key] for _,k,_,v,_ in edges),key)
            cuts[name]=dict(pin=key,bad=bad,violates="HV supply pin polarity",alternate_paths=sorted(set([expect])-set(broken)))
        else:
            insist(expect in broken,(name,expect,list(broken)))
            cuts[name]=dict(pin=key,bad=bad,failed=list(broken))
    return cuts

def bounded(rail,signals,actuators,light,sound,yaw_gate,motion,mutant=None):
    from kinematics import DRIVE,DRIVER,DRIVEN
    from axis_ratio import RATIO,ZS,ZP,ZR,N
    s=z.Solver()
    ok,awake,record,armed,ready,crc,seq,watch,muted,medium,requested,leak,fold,rx,clamped=z.Bools("ok awake record armed ready crc seq watch muted medium requested leak fold rx clamped")
    left,right=z.Bools("left right")
    yaw,amps,driver_angle,hip,arm,ring,planet,carrier,sun,mic=z.Reals("yaw amps driver_angle hip arm ring planet carrier sun mic")
    age,mode,slots=z.Ints("age mode slots")
    runs=list(motion)
    s.add(age>=0,mode>=0,mode<len(runs),yaw>=-270,yaw<=270,slots>=0,slots<=3,mic>=0,mic<=1)
    for i,k in enumerate(runs):s.add(z.Implies(mode==i,amps==z.RealVal(str(motion[k]["energy"]["peak_A"]))))
    s.add(hip>=-8,hip<=8,carrier>=-8,carrier<=8,arm==hip)
    s.add(driver_angle==arm*z.RealVal(str(DRIVE.ratio))*(-1 if mutant=="drive" else 1))
    s.add(ring==0,sun==carrier*z.RealVal(str(RATIO)),planet==carrier*(1-z.RealVal(ZR)/ZP))
    connection=z.And(rail,signals,actuators,ready,clamped)
    s.add(awake==z.And(connection,ok,True if mutant=="supply" else z.Not(leak)))
    acoustic=z.And(sound,slots==3,mic>0,rx,medium,requested)
    s.add(record==z.And(awake,acoustic,True if mutant=="mute" else z.Not(muted)))
    s.add(watch==z.And(seq,crc,age<3000))
    stow=z.And(z.Abs(yaw)<=z.RealVal(str(yaw_gate)),z.Not(armed))
    fold_req=z.Bool("fold_request")
    s.add(fold==z.And(awake,fold_req,True if mutant=="yaw" else stow))
    motion_command=z.And(armed,awake,light,z.Not(fold_req),True if mutant=="watch" else watch,True if mutant=="over" else amps<=15)
    s.add(left==motion_command,right==(z.And(motion_command,mode!=0) if mutant=="asymmetric" else motion_command))
    assertions={
        "drive":z.And(driver_angle*DRIVER==hip*DRIVEN,(sun-carrier)*ZS+(ring-carrier)*ZR==0,(sun-carrier)*ZS+(planet-carrier)*ZP==0,(ring-carrier)*ZR==(planet-carrier)*ZP,(ZR+ZS)%N==0,DRIVE.n==DRIVER,DRIVE.N==DRIVEN,ZS+2*ZP==ZR),
        "supply":z.Implies(z.Or(left,right,fold,record),z.And(ok,ready,clamped,z.Not(leak))),
        "watch":z.Implies(z.Or(left,right),z.And(age<3000,crc,seq,armed)),
        "mute":z.Implies(z.Or(muted,z.Not(medium),z.Not(requested),z.Not(rx),mic==0,slots<3),z.Not(record)),
        "asymmetric":left==right,
        "yaw":z.Implies(fold,z.And(z.Abs(yaw)<=z.RealVal(str(yaw_gate)),z.Not(left),z.Not(right),z.Not(armed))),
        "over":z.Implies(amps>15,z.And(z.Not(left),z.Not(right)))}
    def ask(q):
        s.push()
        s.add(q)
        res=s.check()
        witness={str(k):str(s.model()[k]) for k in [age,yaw,mode,amps,armed,left,right,muted,record,fold,hip,driver_angle]} if res==z.sat else {}
        s.pop()
        return str(res),witness
    if mutant:
        status,val=ask(z.Not(assertions[mutant]))
        insist(status=="sat",mutant)
        return val
    cases={label:ask(c)[0] for label,c in {"live":z.And(left,record,hip!=0,carrier!=0),"fold":z.And(fold,yaw!=0),"blocked_jump":z.And(armed,awake,watch,z.Not(fold_req),amps>15,z.Not(left)),"muted_motion":z.And(left,muted,z.Not(record)),"gate_at_3ms":z.And(awake,seq,crc,armed,age==3000,z.Not(fold_req),amps<=15,z.Not(left))}.items()}
    failure={label:ask(z.Not(c))[0] for label,c in assertions.items()}
    insist(all(v=="sat" for v in cases.values()) and all(v=="unsat" for v in failure.values()),(cases,failure))
    return dict(reachable=cases,violations=failure,mode=runs,control="Proposed straight-line diagnostic. Trip at >15 A predicted peak, not an OEM BMS model. Fold with drive off and centered yaw. Inner command timeout does not refer to camera frame interval. Speed coordinates local to each stage.",drive=dict(hip_teeth=[DRIVER,DRIVEN],transmission=DRIVE.ratio,sun=ZS,planet=ZP,ring=ZR,reduction=RATIO))

def sensors(evidence,paths):
    data,source=evidence
    rays=data["rays"]
    ports=data["aperture"]
    digital=data["digital"]
    sound=data["capture"]
    speaker=data["electroacoustics"]
    graph=data["assembly_check"]["model"]
    cfg=data["interfaces"]["boards"]
    insist(all(rays["hashes"][n]==graph[n] for n in ["lens05","visor03","nest03","cap03","iris01","ears05","roof04"]),"optical revision")
    insist(ports["sha"]==speaker["file_hashes"]==graph,"port revision")
    insist(all(source[name[:-5]]==s for name,s in sound["origins"].items()),"recording revision")
    insist(source["aperture"]==data["response"]["sha256"] and digital["verification_hash"]==source["flow_timing"],"acoustic revision")
    insist(all(cfg[k]==v for k,v in digital["hashes"].items()),"mic pin source")
    bytestream=sound["codec"]
    insist(bytestream["file_sha"]==sha(AS_BUILT/"capture.m4a") and bytestream["pcm_sha"]==sha(AS_BUILT/"capture.wav"),"audio checksum")
    mic_logic=digital["proof"]
    enabled=mic_logic["can_record"]["status"]=="sat" and all(mic_logic[n]["status"]=="unsat" for n in ("no_clock","muted","slot","no_media"))
    channels=ports["units"]
    insist(len(channels)==len(data["response"]["ports"])==3,"channels")
    active=[r["r_free"]>0 and r["clear_segments"]>0 and r["misaligned_edge_paths"]>0 for r in channels]
    names=[r["board"] for r in channels]
    recording=bytestream["info"]
    audio=(all(active) and enabled and sound["enabled"] and recording["channels"]==2 and int(recording["sample_rate"])==48000
           and recording["duration_ts"]==sound["seconds"]*48000 and sound["pdm_samples"]==3072000*sound["seconds"]
           and sound["rejection_db"]<-20. and abs(bytestream["lag_samples"])<1 and bytestream["error_db"]<-25
           and sound["input"]["differential_us"]<=sound["input"]["aperture_limit_us"] and sound["approach_db"]>0
           and all(k+".U1.data" in paths and k+".U1.clk" in paths for k in names))
    raysums=[sum(r["frequencies"]) for r in rays["coverage"]]
    clear=all(t["clear_chief"] and min(t["frequencies"])==rays["aperture_stations"] for t in rays["coverage"])
    channels_optical=all("image."+k+s in paths for k in ["D0","D1","D2","D3","CLK"] for s in "+-")
    light=(clear and rays["reverse_max_mm"]<1.e-3 and rays["reversals_over_1um"]==0 and min(rays["lens_clearance_mm"])>0
           and rays["occluded_all"] and rays["offset_obstructed"]>0 and channels_optical and len(raysums)>=4)
    insist(light and audio,("sensors",light,audio))
    return dict(light=light,audio=audio,units=names,simulated_pdm=sound["pdm_samples"],file_data=bytestream,mic_inlet_mm=[r["r_free"] for r in channels],
        dynamic_dB=sound["approach_db"],delay_us=sound["input"]["differential_us"],limit_us=sound["input"]["aperture_limit_us"],
        pupil=rays["source_points"],sectors=rays["coverage"],admitted_rays=sum(raysums),dark_control=rays["occluded_all"],decenter=rays["offset_obstructed"],
        limits=["588 nm optical trial. Sampled pupil only. No MTF or full-spectrum calibration.",
        "Acoustic ports with modeled impedance. No chamber SPL, speaker distortion, wind or real-array beam data.",
        "Recorded PCM and AAC derived from a simulated scene. No OEM speech localization behavior inferred."])

def running(data,source):
    geometry=data["assembly_check"]
    mech=data["motion_audit"]
    load=data["loads"]
    groups=data["trajectories"]
    stamp=sha(AS_BUILT/"pieces.json")
    insist(groups["geometry"]==geometry["source"]==mech["sha256"]==load["basis"]==stamp,"mass basis")
    insist(groups["yaw"]==source["swing"] and not mech["excluded"],"travel")
    for k,digest in groups["files"].items():insist(sha(AS_BUILT/(k+".npz"))==digest,k)
    insist(set(groups["files"])==set(mech["run"])|{"bend02"},"trajectory order")
    results={}
    modes={}
    for k,rec in mech["run"].items():
        insist(rec["source"]==stamp and rec["joint_closure_mm"]<1.e-4 and rec["ground_after_mm"]>=-.001,k)
        if rec["tire"]=="standard" and k!="sprint19":insist(abs(rec["mass"]-geometry["upright"]["kg"])<1.e-6,k)
        if "energy" not in rec:
            results[k]=dict(contact=rec["events"],scope=rec["scope"])
            continue
        modes[k]=rec
        motor=rec["motor"]
        energy=rec["energy"]
        demand=energy["peak_A"]
        alarms=energy["faults"]
        result=dict(peak_A=demand,above_ms=energy["above_15A_ms"],discharge_margin_A=15.-demand,hardware_clearance=False,screen="within comparison" if demand<=15 else "pulse envelope unknown",
            torque_margin_Nm=motor["torque_reserve_Nm"],motor_speed_margin_rad_s=motor["speed_reserve_rad_s"],drive_order=motor["order"],terminal_V=energy["inverter_margin_V"],tire=rec["tire"],weight_kg=rec["mass"])
        insist(min(result["torque_margin_Nm"]+result["motor_speed_margin_rad_s"]+result["terminal_V"])>0.,(k,motor))
        insist(not set(alarms)-{"above_15A_design_envelope"} and (demand>15)==("above_15A_design_envelope" in alarms),(k,alarms))
        if rec["flight"]:
            result.update(flight=rec["flight"],wheel_bottom_mm=rec["max_wheel_bottom_mm"])
            insist(rec["flight"]["ballistic_max_error_mm"]<.01 and rec["flight"]["lift"]<rec["flight"]["wheel_apex"]<rec["flight"]["land"],k)
        if k in load["runs"]:
            r=load["runs"][k]
            joint=r["mechanism"]
            insist(abs(demand-r["power"]["reading_A"])<.001 and joint["static_factor"]>1. and joint["axle_clearance_est_mm"]>0.,k)
            result.update(pulses=r["power"]["pulses"],static_factor=joint["static_factor"],shaft_clearance_mm=joint["axle_clearance_est_mm"],
                reduced_support={n:d["unseated_new"]["peak_ratio"] for n,d in joint["pin_support"].items()},belt_tension_N=joint["belt_min_initial_tension_N"],spring_shear_MPa=joint["link_peak_shear_spring_MPa"])
        results[k]=result
    return modes,results

def mounts(data,raw):
    checker=data["assembly_check"]
    wheels=data["hub_contacts"]
    seats=data["contact_spacing"]
    items=data["board_register"]["boards"]
    insist(wheels["source"]==checker["assembled_geometry"],"wheel revision")
    insist(seats["sources"]==checker["model"] and seats["register"]==raw["board_register"],"spacing source")
    actual={(m["board"],m["seat"]) for m in seats["seats"]}
    insist(actual=={(k,n) for k,c in items.items() for n in c["mates"]},"missing paired contact")
    insist(seats["displaced"]>seats["nominal"]+5,"loosened clamp")
    values=defaultdict(list)
    for item in wheels["wheel"]:
        first,last=item["witness"]
        gap=math.dist(first,last)
        insist(abs(gap-item["gap_mm"])<1.e-4,item["a"])
        values[item["path"]].append(gap)
    insist({k:len(v) for k,v in values.items()}==dict(bearing=16,quick=12,nonadjacent=4,pivot=4,jaw=8,fork=2),"wheel pairs")
    insist(max(values["quick"])<min(values["nonadjacent"]) and wheels["displaced_mm"]>max(values["quick"])+3.,"hub path")
    insist(max(values["bearing"]+values["pivot"])<=.021 and max(values["fork"])<.0002,"bearing seats")
    insist(max(values["jaw"])<.1601 and min(values["jaw"])>.1599,"latch clearance")
    operations={}
    for side in ("Left","Right"):
        report=data["release_"+side]
        insist(report["configuration"]==side.lower() and report["cad_sha256"]==checker["model"]["trunk02"],"tire source")
        for family in ["Wheel_Standard_","Wheel_OffRoad_"]:
            stages=report["cases"][family]
            controls=report["tests"][family]
            axial=controls["locked_axial_1p06_mm"]
            twist=controls["rotated_9deg"]
            insist(not stages["overlap"] and stages["samples"]>80 and len(axial)==2 and min(axial.values())>0 and max(twist.values())>0,(side,family))
            operations[family+side]=dict(unlock_deg=report["release_deg_each"],sweep_samples=stages["samples"],pull_before_squeeze_mm3=list(axial.values()),miskey_mm3=max(twist.values()))
    return dict(seats=len(actual),substrate_only=seats["scope"],wheel_gaps_mm={k:[min(g),max(g)] for k,g in values.items()},tire_checks=operations,displacement_control_mm=wheels["displaced_mm"])

def evaluate():
    files="assembly_check board_register copper_audit flow_timing interfaces trajectories motion_audit swing loads digital capture aperture response electroacoustics rays hub_contacts release_Left release_Right contact_spacing pupil_clearance shield".split()
    data={}
    source={}
    for k in files:
        f=AS_BUILT/(k+".json")
        data[k]=get(f)
        source[k]=sha(f)
    entries,docs,_,posture=model()
    board=data["board_register"]["boards"]
    checker=data["assembly_check"]
    timing=data["flow_timing"]
    pinspec=data["interfaces"]
    copper=data["copper_audit"]
    insist(checker["assembled_geometry"]=={j:r["sha256"] for j,r in docs.items()} and posture==checker["upright"],"posed revision")
    insist(checker["model"]==pinspec["installation"]==copper["assembly"]==data["swing"]["assembly"],"circuits")
    cards,hashes=read()
    insist(pinspec["boards"]==hashes and all(hashes[k]==v for k,v in timing["input_hashes"].items()),"card file")
    insist(timing["domain"]=="sat" and timing["violation_search"]=="unsat" and all(timing["claims"].values()),"timing")
    insist(set(board)==set(copper["boards"]) and len(board)==checker["board_physical"],"PCB")
    for k,c in board.items():
        insist(c["art"] and sha(ROOT/c["source"])==c["sha"],k)
    for k,c in copper["systems"].items():
        insist(c["islands"]==c["reachable"] and c["solder"] and c["minimum_copper_mm"]>0. and c["sha"]==hashes[k],k)
    for k,c in copper["chassis"].items():
        insist(c["copper_regions"]>0 and c["vias"]>0 and c["minimum_gap_mm"][0]>0 and c["terminals"]>0,k)
    raw=terminals(cards)
    links,expect=netcheck(raw)
    insist(links==pinspec["links"] and expect==pinspec["checked"],"harness")
    pins,edges=linked(cards,links,copper["links"],entries)
    records,missed=routes(pins,edges)
    insist(not missed,missed)
    cuts=negative_wiring(pins,edges)
    motor=mechanics_test(entries,board)
    mount=mounts(data,source)
    sensor=sensors((data,source),records)
    motion,sim=running(data,source)
    args=(all(any(x.startswith("bus.") for x in records) and k+".return" in records for k in ["foc_8323_left","foc_8323_right","wheel_left","wheel_right","foc_knee_left","foc_knee_right"]),
          not missed and all(timing["claims"].values()),len(motor["paths"])==18 and len(mount["tire_checks"])==4,
          sensor["light"],sensor["audio"],data["swing"]["sweep"]["yaw_gate_deg"],motion)
    checks=bounded(*args)
    checks["controls"]={k:bounded(*args,mutant=k) for k in checks["violations"]}
    candidate=data["rays"]
    original=get(WORK/"assembly01/rays.json")
    insist(original["hashes"]["lens05"]==candidate["hashes"]["lens05"] and not all(c["clear_chief"] for c in original["coverage"]),"corner reference")
    clear=data["pupil_clearance"]
    insist(all(q["document"]==candidate["hashes"][q["job"]] for q in clear["files"]) and clear["rays"]==sha(AS_BUILT/"rays.npz"),"aperture revision")
    insist(min(clear["inner_mm"])>0 and min(x["normal_mm"] for x in clear["radii"].values())>0 and clear["axis_sensitivity"][0][2]==0 and clear["axis_sensitivity"][-1][2]>0,"aperture motion")
    shield=data["shield"]
    insist(shield["assembly"]==checker["model"] and set(shield["direct_paths"])=={"R","L"},"eyes")
    for hand,arm in shield["direct_paths"].items():
        insist(arm["forward_open"]==arm["chamber_open"]==arm["samples"]>0 and arm["emitters_to_lens"]==arm["samples"]*shield["entrance_samples"],"lamp "+hand)
        insist(sum(arm["opaque_parts"].values())==arm["emitters_to_lens"] and arm["direct"]==arm["diffuser_clear"]==0 and arm["diffuser_to_lens"]>0 and arm["removed_shield_open"]>0,"shield "+hand)
    sensor["shield"]=shield["direct_paths"]
    sensor["limits"].append(shield["scope"])
    sensor["exit_guard"]=clear
    sensor["before"]=original["mechanical_blockers"]
    old=get(AS_BUILT/"legacy_structural.json")
    old_gate=get(AS_BUILT/"legacy_fv.json")
    baseline=dict(original=sha(AS_BUILT/"prior/beni_assembly.FCStd"),metadata=old_gate["overall_pass"],passed_structure=old["overall_passed"],
        failures=old["connectivity"]["offroad_floating"],legacy_cases=old["fem_static_analysis"]["cases_passed"],
        reason="Legacy assumes the interchangeable hub sits on the spindle. Current force path includes a drive plate, rotor cup and the two bearings. Legacy self-weight cases do not bound the moving assembly.")
    results=dict(revision=checker["assembled_geometry"],mechanics=motor,installation=mount,pupil_and_sound=sensor,paths=records,actuators=sim,baseline=baseline,
        safety_model=checks,checksums=source,inputs=dict(boards=len(board),contact_map=len(edges),pads=len(pins),connector_pairs=len(links),terminal_checks=len(expect),paths=len(records),timing=len(timing["claims"])),
        missing_sources=data["board_register"]["unconfirmed"],wire_faults=cuts,solver=z.get_version_string(),scope=[
        "Finite requirements model, not device firmware. Reachability is over proposed copper nets and harness maps. Logic blocks and resistors terminate path segments. Unavailable BGA maps are logical ports.",
        "Clearance and dynamic histories are sampled numerical screens. No drop, environmental, pulse current, EMC, full-load thermal or production clearance approval.",
        "Traction motors use distinct hip and wheel instances. Duplicated artwork identifiers denote one design, never a shared physical driver. Current limit used for conservative comparison only."],
        unbounded=["OEM schematic and IC pads","connector force and vibration","seal rating","sensor calibration","motor saturation and control"],hardware_release=False)
    dump(AS_BUILT/"installed_fv.json",results)
    print(results["inputs"],flush=True)
    print("FV",checks["violations"],"aperture",sensor["admitted_rays"],"motion",[(k,round(q["energy"]["peak_A"],3)) for k,q in motion.items()],flush=True)
    return results
if __name__=="__main__":evaluate()
