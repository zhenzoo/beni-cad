from prime_readout import load,endpoint,CAD,WORK,digest,ROOT
from pathlib import Path
from copy import deepcopy
import math,sys,json
import numpy as np
import z3 as z

def integrity(mode="base",nest_job="nest02",timing="head01"):
    source=load(WORK/timing/"flow_timing.json")
    nest=load(WORK/nest_job/"assembly.json")
    data=load(WORK/"head01"/"binding.json")
    caps=["Mic1","Mic2","Mic3"]
    cards={}
    digests={}
    for key in ["CPU",*caps]:
        fp=CAD/(key+".json")
        board=load(fp)
        crypt=digest(fp)
        assert crypt==nest["pcbs"]["boards"]["PCB_"+key+"_Core"]["digest"]==source["input_hashes"][key]
        copper=board["copper_report"]
        assert copper["reachable"]==copper["islands"]>0
        cards[key]=board
        digests[key]=crypt
    def pad(card,t):
        return endpoint(cards[card],t)["net"]
    def component(card,ref):
        return next(p for p in cards[card]["parts"] if p["ref"]==ref)
    def test(card,term,net):
        if pad(card,term)!=net:raise AssertionError((card,term,net))
    if mode=="cut":endpoint(cards["Mic2"],"JP.4")["net"]="OPEN_LINE"
    if mode=="phase":endpoint(cards["Mic2"],"U1.2")["net"]="GND"
    if mode=="invert":endpoint(cards["CPU"],"U6.F5")["net"]="SP_A"
    if mode=="pull":endpoint(cards["Mic1"],"C101.2")["net"]="PDM0"
    entries=[]
    for j,k in enumerate(caps):
        dc=pad(k,"U1.2")
        if dc not in ["GND","IO_1V8"]:raise ValueError("select")
        pin=pad(k,"U1.1")
        for pos,name in [(1,pin),(3,"GND"),(4,"OPEN_U1_4"),(5,"OPEN_U1_5"),(6,"PDM_CLK"),(7,"IO_1V8")]:test(k,"U1."+str(pos),name)
        if component(k,"U1")["pkg"]!="T5838" or component(k,"C101")["label"]!="100n":raise ValueError("silicon")
        if {pad(k,"C101.1"),pad(k,"C101.2")}!={"IO_1V8","GND"}:raise ValueError("bypass")
        cables=next(a["terminals"] for a in data["links"] if a["id"]=="F"+str(7+j))
        assembly=next(row for row in nest["parts"] if row["id"]=="Head_Flex_"+k)["detail"]
        if assembly["circuit_count"]!=len(cables) or len(cables)!=5:raise ValueError("harness")
        for (lhs,rhs,a,b),net in zip(cables,["GND","IO_1V8","PDM_CLK",pin,"GND"]):
            left=lhs.rsplit(".",1)[0]
            right=rhs.rsplit(".",1)[0]
            if [left,right]!=assembly["endpoints"] or a!=net or b!=net:raise ValueError("tail")
            test("CPU",lhs[4:],a)
            test(k,rhs.split(".",1)[1],b)
        lane=["PDM0","PDM1"].index(pin)
        edge=int(dc=="IO_1V8")
        entries.append(dict(capsule=k,lane=lane,edge=edge,field=lane*2+edge,select=dc,tail_mm=assembly["length_mm"],
            pins=cables,host=cables[2][0],receiver=cables[3][0]))
    slots=[t["field"] for t in entries]
    if len(set(slots))!=3:raise ValueError("drive conflict")
    for i,name in enumerate(["PDM_CLK","PDM0","PDM1"]):
        ref="R"+str(137+i)
        if component("CPU",ref)["label"]!="22R":raise ValueError("series")
        test("CPU",ref+".1",name);test("CPU",ref+".2","X_"+name)
        test("CPU","U1.BND"+str(i+184),"X_"+name)
    if source["domain"]!="sat" or source["violation_search"]!="unsat":raise ValueError("no timing proof")
    amp={"A1":"PA_CLK","A2":"PA_D","A3":"BCK","A4":"WCK","B5":"PA_DI","C1":"IO_1V8","C5":"PA_NRST","D1":"IO_1V8",
        "D5":"HEAD_5V","D3":"GND","E2":"GND","E3":"GND","E4":"GND","E5":"GND","F1":"PA_LX","F2":"PA_B","F3":"SP_A","F4":"PA_B","F5":"SP_B"}
    for pin,net in amp.items():test("CPU","U6."+pin,net)
    for pin,net in [(1,"SP_A"),(2,"SP_B")]:test("CPU","JSP."+str(pin),net)
    if component("CPU","U6")["pkg"]!="AW88166":raise ValueError("U6")
    if mode!="base":raise RuntimeError("fault not detected")
    return dict(tails=entries,verification_hash=digest(WORK/timing/"flow_timing.json"),amp=amp,hashes=digests,bus_address="0x35",
        scope="PDM and loudspeaker nets as routed. X5 boundaries logical. No claim on OEM ball functions or speaker polarity.")

def modes():
    res={}
    stream,bt,record,sd,clock,rx,packer,tx,mute,read,arm,source=z.Bools("enabled bt record media clock rx pack tx mute input arm select")
    ns=z.Int("noise")
    encoded=z.Int("frames")
    events=z.Int("sample_count")
    payload=z.Int("bits")
    f=z.Int("frame")
    b=z.Int("bit")
    mic=z.Int("mic")
    def proof(n,premise,q,exp):
        s=z.Solver();s.add(*premise,q)
        v=str(s.check())
        if v!=exp:raise ValueError((n,v,exp))
        res[n]=dict(status=v)
        if v=="sat":res[n]["example"]=str(s.model())
    for bad in [False,True]:
        c=[ns>=0,ns<4,source==z.And(bt,stream),rx==z.And(stream,clock,z.Not(bt)),arm==z.Or(rx,source),
           read==z.And(arm,z.Not(mute)),packer==z.And(record,read),tx==z.And(sd,packer),events>=1,
           events<=48000*600,encoded==z.If(tx,(events+1023)/1024,0),payload==z.If(tx,events*16*2,0)]
        if bad:
            c[6]=tx==z.And(sd,record)
            proof("unintended_record",c,z.And(z.Not(stream),encoded>0),"sat")
            continue
        proof("disabled",c,z.And(z.Not(stream),z.Or(payload>0,encoded>0)),"unsat")
        proof("can_record",c,z.And(tx,rx,encoded>0,payload>0),"sat")
        proof("no_media",c,z.And(z.Not(sd),encoded>0),"unsat")
        proof("muted",c,z.And(mute,encoded>0),"unsat")
        proof("one_source",c,z.And(rx,source),"unsat")
        proof("bluetooth",c,z.And(tx,source,z.Not(rx)),"sat")
        proof("no_clock",c,z.And(z.Not(source),z.Not(clock),tx),"unsat")
        proof("trim_boundary",c,z.And(tx,z.Or(encoded*1024<events,(encoded-1)*1024>=events)),"unsat")
        for i in range(4):proof("noise_"+str(i),c,z.And(tx,rx,ns==i),"sat")
    p=[f>=0,f<48000,b>=0,b<64,mic>=0,mic<3]
    q=2*(64*f+b)+mic%2
    clocknum=3072000
    proof("slot",p,z.Or(q<0,q>=clocknum*2,(q/2)/64!=f,(q/2)%64!=b,q%2!=mic%2),"unsat")
    proof("missed_clock",p,(((q+2)/2)/64!=f),"sat")
    return res

def main(job,nest_job="nest02",timing="head01"):
    base=WORK/job
    d=integrity("base",nest_job,timing)
    d["proof"]=modes()
    d["faults"]={}
    for bad,needle in [("phase","drive conflict"),("cut","JP.4"),("invert","U6.F5"),("pull","bypass")]:
        try:integrity(bad,nest_job,timing)
        except (AssertionError,ValueError) as e:
            if needle not in str(e):raise
            d["faults"][bad]=str(e)
        else:raise AssertionError("missed "+bad)
    print([t["field"] for t in d["tails"]],d["faults"],[k for k,v in d["proof"].items() if v["status"]=="sat"])
    (base/"digital.json").write_text(json.dumps(d,indent=1),"utf8")
if __name__=="__main__":main(sys.argv[1])
