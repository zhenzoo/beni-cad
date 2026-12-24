from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import json,math,sys
import cv2
import numpy as np
import z3

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
CAD=ROOT/"cad/mfg_parts/head"
CLIPS=ROOT/"reference/media/athletics"
SPEC="https://docs.kernel.org/userspace-api/media/v4l/pixfmt-srggb10p.html"

def digest(path):
    return sha256(path.read_bytes()).hexdigest()
def load(f):
    return json.loads(f.read_text("utf8"))
def encode(sensor):
    if np.max(sensor)>1023 or sensor.ndim!=2 or sensor.shape[1]%4:raise ValueError("range")
    g=sensor.reshape(len(sensor),-1,4)
    result=np.empty(g.shape[:2]+(5,),np.uint8)
    result[:,:,:4]=(g>>2).astype(np.uint8)
    result[:,:,4]=np.bitwise_or.reduce((g&3)<<np.arange(0,8,2,dtype=np.uint16),axis=2)
    return result.reshape(len(sensor),-1)
def decode(src):
    row=src.reshape(len(src),-1,5)
    y=np.zeros((len(src),row.shape[1],4),np.uint16)
    for j in range(4):
        y[:,:,j]=row[:,:,j].astype(np.uint16)*4+((row[:,:,4]//(4**j))%4)
    return y.reshape(len(src),-1)
def theorem():
    source=[z3.BitVec("P"+str(i),10) for i in range(4)]
    tail=z3.Concat(*[z3.Extract(1,0,k) for k in source[::-1]])
    modes=[]
    for a in (tail,z3.RotateLeft(tail,2)):
        s=z3.Solver()
        s.add(z3.Or(*[z3.Concat(z3.Extract(9,2,v),z3.Extract(i*2+1,i*2,a))!=v for i,v in enumerate(source)]))
        modes.append(str(s.check()))
    if modes!=["unsat","sat"]:raise ValueError(modes)
    return modes

def endpoint(b,point):
    ref,pin=point.split(".")
    return next(k for k in b["pads"] if k["ref"]==ref and str(k["pin"])==pin)

def pathcheck():
    network=load(WORK/"head01"/"flow_timing.json")
    loom=load(WORK/"nest02"/"assembly.json")
    bind=load(WORK/"head01"/"binding.json")
    if network["violation_search"]!="unsat" or network["domain"]!="sat":raise AssertionError("timing")
    rows={r["id"]:r["detail"] for r in loom["parts"]}
    banks={}
    limits=network["interfaces"]["contacts"]
    for k in ["Sensor","CPU","ISP"]:
        path=CAD/(k+".json")
        banks[k]=load(path)
        if digest(path)!=network["input_hashes"][k] or digest(path)!=loom["pcbs"]["boards"]["PCB_"+k+"_Core"]["digest"]:raise ValueError("board digest")
    links={}
    for ident,code,nets in [("F2","Bridge",["XUSB"]),("F3","Image",["CLK","D0","D1","D2","D3"])]:
        node=rows["Head_Flex_"+code]
        wires=next(a["terminals"] for a in bind["links"] if a["id"]==ident)
        if len(wires)!=node["circuit_count"]:raise ValueError(ident)
        table={}
        for l,r,a,b in wires:
            tags=[l.rsplit(".",1)[0],r.rsplit(".",1)[0]]
            if tags!=node["endpoints"] or a!=b:raise ValueError("map")
            for t in (l,r):
                j,point=t.split(".",1)
                if endpoint(banks[j],point)["net"]!=a:raise ValueError("pin")
            if a[:-1] not in nets or a[-1] not in "+-":continue
            path=[]
            for t in (l,r):
                j,p=t.split(".",1)
                unit=limits[j+"."+a]
                if not (p in unit and any(k.startswith("U1.") for k in unit)):raise ValueError(unit)
                traces=[v for v in banks[j]["routes"] if v["net"]==a]
                length=sum(sum(math.dist(m,n) for m,n in zip(v["pts"],v["pts"][1:])) for v in traces)
                if length<=0.:raise ValueError("open segment")
                path.append(dict(board=j,contacts=unit,planar_mm=length))
            table[a]=path
        if sorted(table)!=sorted(n+s for n in nets for s in "+-"):raise ValueError(sorted(table))
        lengths={n:abs(sum(layer["planar_mm"] for layer in table[n+"+"])-sum(layer["planar_mm"] for layer in table[n+"-"])) for n in nets}
        links[code]=dict(socket=node["endpoints"],terminals=len(wires),tail_length_mm=node["length_mm"],links=table,planar_skew_mm=lengths)
    return dict(board_hashes={k:network["input_hashes"][k] for k in banks},flex=links,limits="Candidate net labels and routed exterior copper. No ball map for the three principal chips, package paths, calibrated impedance or signals measured on hardware.")

def test(path,frame=32):
    cv2.setNumThreads(2)
    data=load(path.with_suffix(".json"))
    if digest(path)!=data["sha256"]:raise ValueError("master")
    v=cv2.VideoCapture(str(path))
    v.set(1,frame)
    ok,shot=v.read()
    if not ok or int(v.get(1))!=frame+1:raise ValueError(frame)
    v.release()
    w,h=3840,2160
    luma=cv2.resize(shot,(w,h),interpolation=cv2.INTER_LINEAR)
    raw=np.empty((h,w),dtype=np.uint16)
    for x,y,c in [(0,0,2),(1,0,1),(0,1,1),(1,1,0)]:
        raw[y::2,x::2]=np.rint(1023.*(luma[::-1,::-1][y::2,x::2,c]/255.)**2.2).astype(np.uint16)
    stream=encode(raw)
    lanes=stream.reshape(h,-1,4).copy()
    if lanes.shape!=(h,w*10//32,4):raise ValueError(lanes.shape)
    restored=decode(lanes.reshape(h,-1))
    lost=decode(lanes[:,:,[2,1,0,3]].reshape(h,-1))
    missing=decode(lanes[:-1].reshape(h-1,-1))
    changed=int(np.count_nonzero(lost!=raw))
    if not np.array_equal(restored,raw) or not changed or missing.shape==raw.shape:raise ValueError("striping")
    demosaic=cv2.cvtColor(restored,cv2.COLOR_BayerRGGB2BGR)
    display=np.rint(255.*np.minimum(1.,demosaic/1023.)**(1./2.2)).astype(np.uint8)
    correct=cv2.PSNR(luma,display[::-1,::-1])
    wrong=cv2.PSNR(luma,display[:,::-1])
    if correct<=35. or wrong>=correct-5.:raise AssertionError((correct,wrong))
    return dict(origin=data["source"],source_hash=data["sha256"],index=frame,original=list(shot.shape),simulation_size=[w,h],
        raw_total_bytes=stream.size,per_lane_line_bytes=lanes.shape[1],swapped_lane_samples=changed,missing_height=missing.shape[0],bit_exact=True,
        synthetic_to_display_dB=correct,wrong_vertical_dB=wrong,packing=SPEC,scope="Assumed 10-bit RGGB packing and byte striping with a resized 8-bit licensed scene. No actual Beni sensor input, native 4K optical detail or MIPI packet certification.")
def run(job):
    folder=WORK/job
    result=dict(media=test(CLIPS/"runner32799.mp4"),packing=theorem(),data=pathcheck())
    print(result["media"],result["packing"])
    print([v["planar_skew_mm"] for v in result["data"]["flex"].values()])
    (folder/"readout.json").write_text(json.dumps(result,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":run(sys.argv[1])
