import json,sys,math
import hashlib,time
from pathlib import Path
from collections import Counter
from pack_solver import estimate,timing,recover,make_graph
from body_io import SIDES,side_name,mate,BLADE_NAMES,SENSE01,SENSE02
import z3


def terminal(b,ref,net,pins=()):
    a=[ref+"."+str(p["pin"]) for p in b["pads"] if p["ref"]==ref and p["net"]==net and
       (not pins or p["pin"] in pins)]
    if not a:raise ValueError((ref,net))
    return a


def grid(b,m,folder,h):
    def run(name,net,a,c,f=(),t=()):
        base=time.monotonic()
        ports=terminal(b,a,net,f),terminal(b,c,net,t)
        result=estimate(b,m,net,h,ports)
        storage[name]=dict(net=net,terminals=ports,**result)
        print(name,round(result["milliohm"],4),round(time.monotonic()-base,3),flush=True)
        (folder/f"dc_{h:.3f}.json").write_text(json.dumps(storage,indent=2),"utf8")
    storage={}
    for role in SIDES:
        label="J"+side_name(role)
        run(role,"PACK","JB",label)
    run("V5","V5","U3","JX",[7,8,9,10,12,13,14,15,30])
    run("sensing","VBUS","JC","U1")
    run("USB","VBUS","JC","Q1")
    run("isolation","VIO","Q1","R2")
    run("switching","VIO_P","R2","U1",(),[1,2,57,61])
    run("converter","PACK","JB","U3",(),[3,4,18,19])
    run("chg+","BAT_P","U1","R4",[13,14,15,19,64])
    run("chg-","PACK","R4","JB")
    run("ret5","GND","JX","U3",list(range(1,10)),[5,6,16,17,27,28,29])
    for role in SIDES:
        run("return "+role,"GND","J"+side_name(role),"JB",[3])
    run("retusb","GND","JC","U1")
    run("retin","GND","U3","JB")
    run("retchg","GND","U1","JB")
    return storage


def read(folder):
    path=Path(folder)/"bc2.json"
    b=json.loads(path.read_text("utf8"))
    m=recover(b["copper"])
    return b,m,hashlib.sha256(path.read_bytes()).hexdigest()


if __name__=="__main__":
    p=Path(sys.argv[1])
    b,m,d=read(p)
    x=grid(b,m,p,float(sys.argv[2]))
