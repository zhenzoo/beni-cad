from pathlib import Path
import argparse,base64,hashlib,json,struct,sys
import numpy as np
from assembly_web import AS_BUILT,PARTS,ROOT,MODELS,sha,get,dump
SOURCES={
    "sprint":["launch14","sprint02","brake08"],
    "rugged":["sprint51","brake05"],
    "jump":["launch14","take20_trace","brake01"],
    "eco":["launch14","eco05_trace","brake01"],
    "recover":["contact03b"],
    "ruggedRecover":["contact03c"],
    "unfold":["contact03u"]
}

def inspect_glb(p):
    raw=p.read_bytes()
    header,ver,n,chunk,tag=struct.unpack_from("<4sIII4s",raw)
    if (header,ver,n,tag)!=(b"glTF",2,len(raw),b"JSON"):raise ValueError(p)
    doc=json.loads(raw[20:20+chunk])
    return doc,raw

def playback():
    records={}
    summary={}
    verified=get(AS_BUILT/"trajectories.json")["files"]
    for k in dict.fromkeys(x for seq in SOURCES.values() for x in seq):
        p=AS_BUILT/(k+".npz")
        digest=sha(p)
        if k in verified and verified[k]!=digest:raise ValueError("source: "+k)
        src=np.load(p)
        t,q,v,root=map(lambda x:src[x],("t","q","v","root"))
        n=int(np.ceil(t[-1]*144.))
        var=np.mgrid[0:t[-1]:complex(n+1)]
        rows=np.array([np.interp(var,t,x) for x in [*q,v[0],*root]])
        if rows.shape!=(9,n+1) or not np.isfinite(rows).all() or np.any(np.diff(t)<=0.):raise ValueError(k)
        revision=hashlib.sha256(rows.round(8).tobytes()).hexdigest()
        records[k]=dict(end=t[-1],values=rows.round(8).T.tolist())
        summary[k]=dict(t=t[-1],sha=digest,data=revision,n=n,speed=float(max(abs(v[0]))),endpoint=q[:,-1].tolist())
    gaps={}
    for action,seq in SOURCES.items():
        prior=None
        for name in seq:
            track=records[name]["values"]
            if prior is not None:
                gap=np.max(np.abs(np.array(track[0])[1:5]-np.array(prior)[1:5]))
                gap=max(gap,abs(track[0][6]-prior[6]))
                gaps[action+":"+name]=float(gap)
                if gap>1.e-5:raise ValueError((name,gap))
            prior=track[-1]
    return dict(clips=records,sequence=SOURCES),dict(motion=summary,max_gap=max(gaps.values()))

def pack(directory):
    doc,model=inspect_glb(directory/"beni_full.glb")
    streetdoc,street=inspect_glb(MODELS/"street_scene.glb")
    data=get(PARTS)
    layers=get(directory/"pcb_layers.json")
    rig=get(directory/"rig.json")
    from assembly_playback import attach
    path_data=attach(rig,directory/"beni_full.glb",{p["id"]:p for p in data["parts"]},get(AS_BUILT/"studio02/catalog.json")["pose"])
    dump(directory/"projection.json",path_data)
    audit=get(directory/"web_scene_audit.json")
    keys={p["id"] for p in data["parts"]}
    if set(audit["models"])!=keys or len(keys)!=len(doc["meshes"]) or keys!={n["name"] for n in doc["nodes"] if "mesh" in n}:raise ValueError("missing part")
    if sha(PARTS)!=layers["manifest"] or hashlib.sha256(model).hexdigest()!=audit["glb"]:raise ValueError("revision")
    if set(rig["exploded"]["objects"])-keys:raise ValueError("unknown disassembly target")
    motion,info=playback()
    edges=get(directory/"edges.json")
    if edges["source"]!=audit["glb"] or set(edges["parts"])!=keys:raise ValueError("edges")
    shade=get(directory/"shade.json")
    if shade["source"]!=audit["glb"]:raise ValueError("shade revision")
    for k,t in shade["parts"].items():
        if len(base64.b64decode(t))!=audit["models"][k]["n"]:raise ValueError(("occlusion",k))
    tread=get(directory/"treads.json")
    if tread["source"]!=sha(PARTS):raise ValueError("footprint source")
    rig.update(motion,edges=edges["parts"],shade=shade["parts"],imprint=tread["textures"])
    road=get(MODELS/"street_colliders.json")
    f=directory/"models_bundle.js"
    with f.open("w",encoding="utf-8",newline="\n") as dst:
        for name,values in (("BENI_MANIFEST",data),("BENI_PCB_LAYERS",layers),("BENI_RIG",rig),("STREET_COLLIDERS",road),("BENI_GLB_B64",model),("STREET_GLB_B64",street)):
            dst.write("window."+name+"=")
            if type(values)==bytes:dst.write('"'+base64.b64encode(values).decode("ascii")+'"')
            else:json.dump(values,dst,ensure_ascii=False,allow_nan=False,separators=(",",":"))
            dst.write(";\n")
    info.update(drive_release=path_data["drive_release"],bundle=sha(f),cad=data["sources"]["cad"],glb=audit["glb"],manifest=sha(PARTS),street=sha(MODELS/"street_scene.glb"),
        pcb=sha(directory/"pcb_layers.json"),parts=len(keys),articulated=len(rig["drive"]["groups"]),groups=len(rig["exploded"]["paths"]))
    dump(directory/"packed_check.json",info)
    print(f.name,f.stat().st_size,len(keys),info["groups"],info["max_gap"])

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,default=AS_BUILT/"web_tool")
    pack(parser.parse_args().source)
