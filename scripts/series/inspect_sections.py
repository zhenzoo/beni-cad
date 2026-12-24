from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from assemble_program import DIR,SOURCE,PUBLISHED,TIMEBASE,FPS
from stage_mesh import read,dump,digest,ensure,np,cv2
from review import must,stream,image_changes


def coded(file,n):
    data=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","packet=pts,dts,duration,flags,data_hash","-show_data_hash","sha256","-of","json",str(file)])
    source=json.loads(data)["packets"]
    must(len(source)==n,"frames",0,len(source))
    ordered=sorted(source,key=lambda x:x["pts"])
    hashes=[]
    keys=[]
    for i,(r,s) in enumerate(zip(ordered,source,strict=True)):
        must(r["pts"]==i*TIMEBASE//FPS and r["duration"]==TIMEBASE//FPS,"clock",i,r["pts"])
        must(s["dts"]==(i-2)*TIMEBASE//FPS,"decode-order",i,s["dts"])
        hashes.append(bytes.fromhex(r["data_hash"].removeprefix("SHA256:")))
        if "K" in r["flags"]:
            keys.append(i)
    return np.frombuffer(b"".join(hashes),"u1").reshape(n,32),np.array(keys,"i4")


def decoded(file,n):
    proc=stream(file)
    frames=[]
    differences=[]
    last=None
    first=[]
    count=0
    try:
        while count<n:
            length=min(n-count,96)
            data=proc.stdout.read(length*108*192*3)
            must(len(data)==length*108*192*3,"partial",count,len(data))
            images=np.frombuffer(data,np.uint8).reshape(length,108,192,3)
            part=images[:,13:,65:,:]
            gray=part.max(axis=(1,2,3))
            must(gray.min()>=47,"dark",count+int(gray.argmin()),int(gray.min()))
            logo=(images[:,3:12,8:60].mean(axis=3)>115.).sum(axis=(1,2))
            must(logo.min()>34,"mark",count+int(logo.argmin()),int(logo.min()))
            first.append([int(logo.min()),int(gray.min())])
            delta=np.diff(part.astype("i2"),axis=0,prepend=part[:1] if last is None else last)
            differences.extend(np.abs(delta).mean(axis=(1,2,3)).tolist())
            last=part[-1:].copy()
            frames.extend(hashlib.sha256(a).digest() for a in images)
            count+=length
        must(not proc.stdout.read(1),"extra-frame",count,file.name)
    finally:
        proc.stdout.close()
        if sys.exc_info()[0] is not None:
            proc.terminate()
        rc=proc.wait()
    ensure(rc==0,"decoder exit")
    logo,peak=np.min(first,axis=0).tolist()
    return np.frombuffer(b"".join(frames),"u1").reshape(n,32),np.asarray(differences),dict(decoded=n,logo_min=logo,
        scene_peak_min=peak,**image_changes(differences))


def inspect(file,meta,folder):
    n=meta["picture"]["decoded"]
    ensure(digest(file)==meta["sha256"],file.name)
    k=meta["code"]
    c,keys=coded(file,n)
    must({0,meta["intro"],meta["outro"]}<=set(keys),"key",0,file.name)
    h,delta,quality=decoded(file,n)
    ensure(meta["picture"]["change_p50_p95_p99_peak"]==quality["change_p50_p95_p99_peak"],file.name+" motion")
    target=folder/(k+".npz")
    np.savez(target,coded=c,images=h,differences=delta)
    dump(folder/(k+".json"),dict(source=meta["sha256"],vectors=digest(target),inspector=digest(Path(__file__)),**quality))
    print(k,quality,flush=True)


if __name__=="__main__":
    cv2.setNumThreads(2)
    out=DIR/sys.argv[1]/"compare"
    out.mkdir(parents=True,exist_ok=True)
    for key in sys.argv[2:]:
        m=read(SOURCE/(key+".json"))
        inspect(PUBLISHED/m["name"],m,out)
