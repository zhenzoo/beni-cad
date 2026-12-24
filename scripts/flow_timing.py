from pathlib import Path
from collections import defaultdict
import z3 as z
import json,hashlib
from head_binding import bridge,OUTPUT
from layout_esc import WORK,ROOT

DEST=WORK/"head01"
def read(p):
    return json.loads(p.read_text("utf8"))
def read_cards():
    paths={p.stem:p for p in (OUTPUT/"head").glob("*.json")}
    paths.update({k:OUTPUT/(k+".json") for k in ("bc2","foc_8323_left","foc_8323_right")})
    return {k:read(p) for k,p in paths.items()},{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()}
def physical(boards):
    links,errors=bridge(boards)
    if errors:raise ValueError(errors)
    contacts=defaultdict(list)
    pins={}
    for name,b in boards.items():
        for p in b["pads"]:
            contacts[name,p["net"]].append(p["ref"]+"."+str(p["pin"]))
            pins[name,p["ref"],str(p["pin"])]=p["net"]
    report={}
    def check(name,net,*parts):
        found=contacts[name,net]
        if not all(any(x.startswith(y+".") or x==y for x in found) for y in parts):raise ValueError((name,net,parts,found))
        report[name+"."+net]=found
    def res(name,ref,label,a,b):
        r=next(q for q in boards[name]["parts"] if q["ref"]==ref)
        if r["label"]!=label:raise ValueError((r,label))
        check(name,a,ref+".1")
        check(name,b,ref+".2")
    for n in ["D"+str(i) for i in range(4)]+["CLK"]:
        for s in "+-":
            for k in ["ISP","Sensor"]:check(k,n+s,"U1","JF")
    for s in "+-":
        check("ISP","XUSB"+s,"U1","JX")
        check("CPU","XUSB"+s,"U1","JI")
    for n in ["SD_D"+str(i) for i in range(4)]+["SD_CMD"]:
        check("CPU",n,"U1","U5")
        check("ISP",n,"U1","JS")
    res("ISP","R113","33R","A_CLK","SD_CLK")
    check("ISP","A_CLK","U1")
    check("ISP","SD_CLK","JS")
    check("CPU","SD_CLK","U1","U5")
    for n in ("A3_NRST","A3_FSYNC","X_TX","X_RX"):
        check("ISP",n,"U1","JX")
        check("CPU",n,"U1","JI")
    for i,n in enumerate(["PDM_CLK","PDM0","PDM1"]):
        res("CPU","R"+str(137+i),"22R",n,"X_"+n)
        check("CPU","X_"+n,"U1")
    slots={}
    for i in range(1,4):
        k="Mic"+str(i)
        rail=pins[k,"U1","2"]
        if rail not in ("GND","IO_1V8"):raise ValueError(k)
        wire=pins[k,"U1","1"]
        slot=wire+(".rise" if rail=="GND" else ".fall")
        if slot in slots:raise ValueError(("PDM contention",slot,k,slots[slot]))
        slots[slot]=k
        for n in ("IO_1V8","PDM_CLK",wire,"GND"):check(k,n,"U1","JP")
        check("CPU",wire,"JM"+str((1,0,2)[i-1]))
    for s in ("L","R","H"):
        for p in ("A","B"):
            net="RS_"+s+"_"+p
            check("CPU",net,"U7"+s+"."+("6" if p=="A" else "7"),"JB")
            j=["JGIM"] if s=="H" else ["J"+s+"_HIP","J"+s+"_KNEE"]
            check("bc2",net,"JX",*(k+(".1" if p=="A" else ".2") for k in j))
        if s=="H":continue
        k="foc_8323_"+("left" if s=="L" else "right")
        for n,idx in zip(("A","B","GND","VM"),(3,2,1,4)):check(k,n,"J1."+str(idx),"U1" if n=="VM" else "U3")
        for n in ("DIR","TX","RX"):check(k,n,"U2","U3")
        for n in ("CS","CK","SO","DI","ENABLE","FAULT","EN","HA","HB","HC","IA","IB","IC"):check(k,n,"U1","U2")
        for n in ("U","V","W"):check(k,n,"U1","J2")
    return dict(contacts=report,microphone_slots=slots,matched_pins=sum(len(p["terminals"]) for p in links),
        limits=["U1 on CPU, ISP and Sensor terminates at logical ports, not a manufacturer ball map",
        "FPC mating order is modeled. Equality across the flex tail does not demonstrate signal quality.",
        "Knee to wheel branch and gimbal terminate at harness model or connector, no gimbal board IC pin table"])
def bound(v,a,b):
    return z.And(a<=v,v<=b)
def scenario(inject=None):
    t=z.Real
    d={};facts=[];rules={}
    def between(n,a,b):
        d[n]=t(n)
        facts.append(bound(d[n],a,b))
        return d[n]
    def prop(n,expr):rules[n]=expr
    period=z.Q(1000000,3072)
    duty=between("mark_percent",45,55)
    skew=between("pdm_skew_ns",-5 if inject=="pdm_skew" else -2,2)
    clock_rise=between("pdm_tr_ns",3,19)
    release=between("disabled_ns",5,18)
    valid=between("enable_ns",30,70)
    prop("HQ_clock",z.And(period>=208,period<=2500,clock_rise<=25,period*2<=1000,period*37>=10000))
    for side,dur in [("rise",100-duty),("fall",duty)]:
        prop("pdm_"+side,z.And(dur*period/100-valid-skew>=6,release+skew>=2,valid-release-2*skew>0))
    hi=between("sclk_high_ns",93,107)
    lo=200-hi
    out=between("drv_sdo_ns",0,30)
    st=between("mcu_launch_ns",1,12)
    diff=between("spi_skew_ns",-5,5)
    prop("spi_half",z.And(hi>=50,lo>=50,lo+hi>=100))
    prop("spi_data",z.And(hi-st-diff>=20,lo+st+diff>=30,hi-out+diff>=9))
    prop("spi_select",z.And(100-diff>=50,100+diff>=50,500-diff>=400,500-diff>=10))
    edges=15 if inject=="incomplete" else 16
    bits=z.BitVec("spi_word",16)
    facts.append(bits==(2<<11)|(1<<5))
    prop("spi_word",z.And(z.Extract(15,11,bits)==2,z.Extract(6,5,bits)==1,edges==16))
    sdio=between("sdio_high_ns",9.5,10.5)
    sd_skew=between("sd_skew_ns",-.45,.45)
    tCO=between("sd_host_launch_ns",.3,4.6 if inject=="sd_setup" else 2.6)
    prop("sdio_drive",z.And(20-sdio-tCO-sd_skew>=6,sdio+tCO+sd_skew>=2))
    prop("sdio_read",z.And(20-14+sd_skew>=3,2.5-sd_skew>=1.5))
    prop("sdio_clock",z.And(sdio>=7,20-sdio>=7,between("sd_rise_ns",1,2.9)<=3))
    raw=3840*2160*60*10
    line=1000 if inject=="lane" else 2000
    prop("raw_lane",4*line*10**6>=raw*1.2)
    record=120e6
    transport=record+256000+24e6
    prop("media_path",z.And((raw if inject=="raw_on_usb" else transport)<=480e6*.60,record+256000<=30e6*8))
    prop("wifi_path",20e6*8<=4*50e6*(.75 if inject=="sdio_payload" else .82))
    supply=between("power_good_us",3200,5100)
    en=between("drive_enable_us",5300,6630)
    ready=between("spi_begin_us",8000,8900)
    reset=between("reset_release_us",19900,20300) if inject=="reset" else between("reset_release_us",10000,10900)
    capture=between("video_start_us",17900,18000)
    prop("boot",z.And(supply<=reset,reset+5000<=capture,capture-supply>=6000,en>=supply,ready-en>=1000))
    baud=3e6
    motion=3*(2*24*10/baud*1e6+2*12)
    prop("leg_uart",motion<=1000)
    drift=between("uart_skew_percent",-2.,2.)
    prop("leg_sample",z.And(9.5*drift/100+.0625<.5,9.5*drift/100-.0625>-.5))
    pwm=between("pwm_start_us",0,2000) if inject=="early" else between("pwm_start_us",20000,24000)
    prop("drive_after_init",z.And(pwm>ready+4*(16*.2+.7),pwm>en,pwm>supply))
    for j in range(4):
        a=z.Q(50000,3)*j+capture
        seq=j-1 if inject=="drop" and j==2 else j
        readout=between(f"readout{j}",12100,16666)
        compute=between(f"isp{j}",1350,3900)
        xfer=between(f"preview{j}",1400,3200)
        vision=between(f"decision{j}",2400,7600)
        tick=between(f"schedule{j}",0,1000)
        c=a+readout+compute+xfer+vision
        end=c+tick+motion+50
        prop("deadline_"+str(j),z.And(end-a<=33333,pwm<=end,seq==j,end-c<=2000))
    age=between("stale_us",0,65535)
    seqgood,validcrc,fault=z.Bools("seqgood crc driver_fault")
    gate=z.And(validcrc,seqgood,z.Not(fault)) if inject=="watchdog" else z.And(validcrc,seqgood,age<3000,z.Not(fault))
    prop("watchdog",z.Implies(z.Or(age>=3000,z.Not(validcrc),z.Not(seqgood),fault),z.Not(gate)))
    prop("live",z.Implies(z.And(age<=2000,validcrc,seqgood,z.Not(fault)),gate))
    s=z.Solver()
    s.add(*facts)
    if s.check()!=z.sat:raise ValueError("inconsistent assumptions")
    bad={}
    for k,v in rules.items():
        s.push()
        s.add(z.Not(v))
        f=s.check()
        if f==z.sat:
            m=s.model()
            bad[k]={str(x):str(m[x]) for x in m.decls() if str(x) in str(v)}
        if f==z.unknown:raise ValueError(s.reason_unknown())
        s.pop()
    return bad,rules,facts

def run(dest=DEST):
    import copy
    cards,hashes=read_cards()
    wires=physical(cards)
    fault={}
    for test,k,pin,ref,net in [("phase","Mic2","2","U1","GND"),("polarity","bc2","1","JR_HIP","RS_R_B")]:
        corrupted=copy.deepcopy(cards)
        item=next(p for p in corrupted[k]["pads"] if p["ref"]==ref and str(p["pin"])==pin)
        if item["net"]==net:raise ValueError("injection")
        item["net"]=net
        try:physical(corrupted)
        except ValueError as e:
            if not (("PDM contention" if test=="phase" else "JR_HIP.1") in str(e)):raise
            fault[test]=str(e)
        else:raise ValueError(test)
    failures,rules,facts=scenario()
    if failures:raise ValueError(failures)
    for test,rule in dict(pdm_skew="pdm_rise",incomplete="spi_word",sd_setup="sdio_drive",lane="raw_lane",raw_on_usb="media_path",sdio_payload="wifi_path",reset="boot",drop="deadline_2",early="drive_after_init",watchdog="watchdog").items():
        bad,_,_=scenario(test)
        if rule not in bad:raise ValueError(test)
        fault[test]=bad
    s=z.Solver()
    s.add(*facts)
    s.add(z.Not(z.And(*rules.values())))
    if s.check()!=z.unsat:raise ValueError(s.check())
    def smt(e):return e.sexpr() if isinstance(e,z.AstRef) else str(e)
    (dest/"timing.smt2").write_text(s.to_smt2().replace("; benchmark generated from python API\n",""),"utf8")
    src=["Beni_ZH_V1.1.pdf pp85-86","T5838 DS-000383 1.2 pp8,33,34,table 26",
         "AIC8800D40X2 p17 table 14","drv8323 sec 8.5.1, timing p19 and table 8-15","open_ineb/docs/hardware.md sec 3"]
    budget=dict(model="proposed. Terminal evidence and declarations are separate from vendor electrical sign-off.",
        PDM="3.072 MHz, 64:1 to 48 kHz, 16-bit x 3 PCM. 1.8 V. 54 pF fixture. Assumed host setup/hold 6/2 ns and skew ±2 ns. 6 ms typical wake, not a maximum.",
        SPI="DRV8323RS 3.3 V digital. Mode 1, 5 MHz, launch rising capture falling, clock idle low, CS 100/100/500 ns. Control 0x1020.",
        SDIO="AIC at 1.8 V I/O, negotiated HS 50 MHz x 4. Output captured on following edge. Assumed host setup/hold 3/1.5 ns, slew <3 ns. 20 MB/s only above or at 80% utilization.",
        microSD="3.3 V domain. V30 card. 120 Mbit/s candidate target plus 256 kbit/s audio, media bandwidth only. Not bench throughput.",
        raw="4K60 RAW10 with 20% blanking and overhead needs 5.97 Gbit/s, 4 x 2.0 Gbit/s assumed. Source bit depth not implied by HEVC format.",
        transport="Hypothetical USB2 HS carrying encoded stream and 24 Mbit/s preview. Clock-domain handoff assumes buffered frames, not direct sampling of asynchronous data.",
        controls="3 Mbaud 8N1 parallel left/right. Assumed 24-byte requests and replies, 12 us gaps, three addresses per 1 ms. 100 us is not a valid slot for the entire bus.",
        deadlines="4 frames. 2-frame camera-to-command budget. Bounded buffered processing and 20 kHz PWM latch. 3 ms stale on low-level command, independent of video frame rate. No mechanical response estimate.",
        boot="startup order relative to a ready host in simulation only, not cold boot latency. Firmware and active reset hold not demonstrated.",
        gaps=["X5, A350, OV50H balls","installed SD/eMMC and DDR timing","codec peak burst, FIFO crossing and synchronizers","SI, impedance, jitter, crosstalk and power rail transients","OEM register dump and measured latency"])
    q=dict(input_hashes=hashes,sources=src,interfaces=wires,model=budget,solver=z.get_version_string(),domain=str(z.Solver().check(*facts)),
           violation_search=str(s.check()),claims={k:smt(v) for k,v in rules.items()},negative_controls=fault)
    (dest/"flow_timing.json").write_text(json.dumps(q,ensure_ascii=False,indent=1),"utf8")
    print(wires["microphone_slots"],len(wires["contacts"]),len(rules),len(fault),q["domain"],q["violation_search"])
if __name__=="__main__":run()
