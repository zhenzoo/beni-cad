from __future__ import annotations
from pathlib import Path
import argparse
from collections import defaultdict
import hashlib
import io
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from PIL import Image
from stage_mesh import WORK, ROOT, digest, dump, read, ensure, cv2, np
import engineering_paths as ep

AREA = Path(os.environ.get("BENI_BEHIND",WORK/"behind-ca00644d"))

ENG = ep.archive()
ASM = ENG/"assembly02"
DOC = ROOT/"docs/assets/engineering"



def inventory():
    AREA.mkdir(parents=True,exist_ok=True)
    rows=[]
    stacks=defaultdict(list)
    for q,name,s in ep.frame_files():
        rows.append([name,s.st_size,s.st_mtime_ns])
        if q.suffix.lower() in (".png",".jpg"):
            stacks[Path(name).parent.as_posix()].append(name)
    dump(AREA/"d-inventory.json",rows)
    grouped=sorted(stacks.items(),key=lambda pair:(-len(pair[1]),pair[0]))
    dump(AREA/"folders.json",grouped)
    def stamp(row):
        name,n,t=row
        path=ep.frame(name)
        st=path.stat()
        ensure(st.st_size==n and st.st_mtime_ns==t,"file changed during audit")
        b=path.read_bytes()
        with Image.open(io.BytesIO(b)) as im:
            return [name,n,t,*im.size,im.format,hashlib.sha256(b).hexdigest(),f"{st.st_dev}/{st.st_ino}",st.st_nlink]
    with ThreadPoolExecutor(max_workers=3) as pool,(AREA/"pixel-counts.jsonl").open("w",encoding="utf8") as dst:
        for sample in pool.map(stamp,(r for r in rows if r[0].lower().endswith((".png",".jpg")))):
            dst.write(json.dumps(sample,ensure_ascii=False)+"\n")


def plates():
    from a11 import WALL_IDS, RIBBON
    groups=read(AREA/"folders.json")
    dest=AREA/"cache"
    dest.mkdir(exist_ok=True)
    selections=[(55,0,118),(2,466,584),(7,0,599),(34,0,191),(21,0,347),(5,120,239),
                (8,166,231),(29,82,133),(0,660,951),(15,120,206),(0,1190,1264)]
    keys={(k,i) for k,first,last in selections for i in range(first,last+1)}
    keys.update((k,round(j*(len(groups[k][1])-1)/11)) for k in WALL_IDS for j in range(12))
    keys.update((2,round(j*(len(groups[2][1])-1)/8)) for j in range(9))
    keys.update(RIBBON)
    ensure(groups[7][0]=="engineering/drive09/shootA" and groups[34][0]=="engineering/flex01/film" and
           groups[0][1][1222].endswith("take00056_1167.png"),"wrong working archive")
    def write(pair):
        k,i=pair
        path=ep.frame(groups[k][1][i])
        img=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        ensure(img is not None,path.name)
        put(dest,k,i,img)
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(write,sorted(keys)))


def workbench(blender):
    for path in ("drive09/transmission.blend","flex01/knee_section.blend","leg04/leg_shell.blend"):
        env=dict(os.environ,BENI_BEHIND=str(AREA))
        subprocess.run([str(blender),"-b","--factory-startup","--disable-autoexec","-t","4",str(ENG/path),
                        "--python-exit-code","6","--python",str(ROOT/"blender/behind_workbench.py")],env=env,check=True)





def archive(rows,counts):
    by_path={f:(b,ts) for f,b,ts in rows if Path(f).suffix.lower() in (".jpg",".png")}
    ensure(len(counts)==len(by_path) and set(by_path)=={q[0] for q in counts},"incomplete inventory")
    unique={}
    for name,n,t,w,h,kind,key,inode,links in counts:
        ensure((n,t)==by_path[name] and min(w,h)>0 and kind in ("JPEG","PNG") and len(key)==64,"image record")
        ensure(inode and links>=1,"file identity")
        ensure(unique.setdefault(inode,(key,n))==(key,n),"ambiguous file")
    images=sum(n for n,t in by_path.values())
    sets={}
    for code in ("","engineering/","engineering/assembly02/","engineering/assembly02/feature/"):
        data=[(f,b) for f,b,t in rows if f.startswith(code)]
        pics=[n for f,n in data if f in by_path]
        sets[code or "video1_frames"]=dict(files=len(data),bytes=sum(b for f,b in data),images=len(pics),image_bytes=sum(pics))
    totals={}
    for ext in (".png",".jpg",".mp4",".blend",".fcstd",".npz",".npy"):
        files=[b for name,b,t in rows if name.lower().endswith(ext)]
        totals[ext]=[len(files),sum(files)]
    shots={}
    for q in (ASM/"feature").glob("*/shots.json"):
        info=read(q)
        for meta in info.get("frames",{}).values():
            if not re.fullmatch(r"F\d+\.png",meta.get("file","")):
                continue
            name=ep.frame_id(q.parent/meta["file"])
            if name in by_path:
                shots[name]=meta["sha"]
    matches=[x for x in counts if shots.get(x[0])==x[6]]
    ensure(len(matches)==len(shots) and len(shots)>0,"shot integrity")
    return dict(folder=sets,types=totals,pictures=len(counts),image_bytes=images,mean_bytes=images/len(counts),
                unique_digests=len({q[6] for q in counts}),file_instances=len(unique),
                instance_bytes=sum(b for h,b in unique.values()),linked_paths=len(counts)-len(unique),
                feature_matches=len(matches),feature_bytes=sum(x[1] for x in matches),
                size_1080p=sum(x[3:5]==[1920,1080] for x in counts))


def collect(groups,counts):
    from exhibits import payload
    from roll_path import THICKNESS
    ordered={}
    byname={r[0]:r for r in counts}
    records=defaultdict(list)
    source_hashes={}
    details={}
    def take(path):
        name=ep.stored(path)
        source_hashes[name]=digest(path)
        return read(path)
    def index(k,file):
        directory,names=groups[k]
        lookup={Path(n).name:i for i,n in enumerate(names)}
        raw=take(ep.frame(directory)/file)["frames"]
        out={lookup[r["file"]]:r for r in raw.values()}
        ensure(len(out)==len(raw)==len(names),("rows",directory))
        for j,r in out.items():
            ensure(byname[names[j]][6]==r["sha"],("wrong plate",k,j))
        ordered[k]=dict(sorted(out.items()))
        return ordered[k]
    def select(label,k,j,**evidence):
        key=groups[k][1][j]
        row=byname[key]
        ensure(row[5]=="PNG" and row[3]*9==row[4]*16 and len(evidence)>0,("plate",key))
        records[label].append(dict(group=k,index=j,file=key,size=row[1],sha256=row[6],check=evidence))
    assembly=index(2,"shots.json")
    for j,a in assembly.items():
        v=a["readback"]
        ensure(v["visible"] and set(v["visible"])<=set(v["locations"]),"assembly targets")
        ensure(0<=v["mount_error"]<.001 and 0<=v["screen_error"]<=.04,"assembly deviation")
        select("assembly",2,j,pose=v["clock"],layer=v["layer"],mount_mm=v["mount_error"],targets=v["visible"])
    details["assembly"]=dict(max_mm=max(x["readback"]["mount_error"] for x in assembly.values()),
                             layers=len({x["readback"]["layer"] for x in assembly.values()}))
    drive=take(ENG/"drive09/blender_motion.json")
    ensure(drive["cad_source"]==digest(ENG/"drive09/assembly.FCStd") and drive["sha256"]==digest(ENG/"drive09/transmission.blend"),"drive masters")
    ensure(len(groups[7][1])==drive["frames"]+1 and groups[7][1][-1].endswith("screening.jpg"),"drive images")
    for v in drive["readback"]:
        j=v["frame"]-1
        ensure(groups[7][1][j].endswith(f"/{j:05}.png") and abs(j/drive["fps"]-v["t"])<1e-8,"drive timing")
        ensure(v["hidden"]+v["active"]==drive["count"] and v["camera_mm"]<=.0003,"camera")
        ensure(all(x<=.004 for x in v["deformed"].values()),"drive deformation")
        select("drive",7,j,**v)
    details["drive"]=dict(count=drive["count"],frames=drive["frames"],belt_limit_mm=.004,
                          belt_samples=sum(any("Belt" in k for k in x["deformed"]) for x in drive["readback"]))
    knee=take(ENG/"flex01/motion_receipt.json")
    bend=take(ENG/"flex01/roll_audit.json")
    check=take(ENG/"flex01/knee_section.receipt.json")
    ensure(check["freecad_sha256"]==bend["sha256"]==digest(ENG/"flex01/assembly.FCStd"),"flex origin")
    series=sorted(bend["samples"],key=lambda s:s["deg"])
    ensure(len(series)==len(set(z["deg"] for z in series)) and not bend["issues"],"pose series")
    smallest=min(series,key=lambda r:r["min_radius"])
    ensure(abs(smallest["min_radius"]-THICKNESS*.5-bend["min_bend_mm"])<1.e-9,"radius correction")
    for v in knee:
        j=v["frame"]-1
        ensure(groups[34][1][j].endswith(f"/{j:04}.png") and v["error_mm"]<.001 and v["transform_error"]<.001,"flex replay")
        select("flex",34,j,**v)
    details["flex"]=dict(poses=len(series),degrees=[r["deg"] for r in series],bend=[r["min_radius"]-THICKNESS*.5 for r in series],
                         worst=smallest["deg"],min_mm=bend["min_bend_mm"],thickness_mm=THICKNESS,
                         length_mm=round(smallest["roll_length"],3),center_mm=smallest["min_radius"],frames=len(groups[34][1]))
    targets=take(ENG/"pack09/projected_labels.json")
    selected=take(ENG/"pack09/selected_takes.json")
    fit=take(ENG/"pack09/fit_inside.json")
    ensure(not fit["hits"] and targets["source"]==fit["source"]==digest(ENG/"pack09/assembly.FCStd"),"pack version")
    ensure(targets["frames"]==len(selected)==len(groups[21][1]) and not targets["issues"],"pack sequence")
    ensure(len(targets["negatives"])==len(targets["by_label"]) and all(r["rejected"] for r in targets["negatives"].values()),"labels")
    for r in targets["results"]:
        j=r["frame"]
        f=groups[21][1][j]
        ensure(f.endswith(f"/{j:04}.png") and selected[j]["digest"]==byname[f][6] and r["visible"],"pack take")
        ensure(0<r["tip"][0]<1920 and 0<r["tip"][1]<1080 and r["first"],"ray")
        select("battery",21,j,**r)
    neg=targets["negatives"]["PINCH RELEASE"]
    pos=next(r for r in targets["results"] if r["frame"]==neg["frame"])
    ensure(neg["hit"]=="Battery_Pack_Housing" and pos["first"]=="Battery_QuickRelease_Latch_Right","latch example")
    details["battery"]=dict(labels=targets["by_label"],miss=neg,hit=pos,frames=len(selected),pairs=fit["pairs"],hits=len(fit["hits"]))
    body=index(5,"render.json")
    fit=take(DOC/"A06.json")["content"]["fit"]["insertion"]
    ensure(all(s[-1]==0 for s in fit) and fit[-1][0]==0,"withdrawal")
    for j,r in sorted(body.items(),key=lambda q:q[1]["pose"]["j"]):
        v=r["state"]
        if r["layer"]!="service" or r["pose"]["name"]!="rear" or not 0<v["out"]<=fit[0][0]:
            continue
        l=v["pieces"]["Battery_QuickRelease_Latch"]
        b=v["pieces"]["Battery_QuickRelease_Latch_Right"]
        ensure(np.max(abs(np.array(l+b)-[-v["out"],-v["stroke"],0,-v["out"],v["stroke"],0]))<.0002,"latch pose")
        select("body",5,j,pose=r["pose"]["j"],stroke=v["stroke"],travel=v["out"])
    details["body"]=dict(frames=len(body),poses=len(fit),travel_mm=fit[0][0],step_mm=fit[0][0]-fit[1][0])
    board=index(8,"render.json")
    isp=take(DOC/"A07.json")["content"]["networks"]["stats"]["ISP"]
    ensure(isp["reachable"]==isp["islands"] and isp["vias"]>0,"copper networks")
    for j,x in board.items():
        if x["layer"]!="foil":
            continue
        y=board[j+1]
        ensure(y["pose"]==x["pose"] and y["layer"]=="isp" and "PCB_ISP_U1_Case" in y["state"]["pieces"],"pose pair")
        for n in (j,j+1):
            select("board",8,n,layer=board[n]["layer"],pose=x["pose"]["j"],clock=x["pose"]["clock"])
    details["board"]=dict(frames=len(board),pairs=len(records["board"])//2,**isp)
    optics=index(29,"shots.json")
    sim=take(DOC/"A08.json")["content"]
    for j,r in optics.items():
        q=r["readback"]
        pt=q["anchors"].get("Head_Prime_Glass_4")
        if pt:
            x,y=pt["pixel"]
            ensure(pt["visible"] and 0<x<1920 and 0<y<1080,"projected lens")
            select("optics",29,j,pixel=pt["pixel"],section=q["section"],ray=q["ray"])
    cases=sim["upper"]["cases"][:3]
    ensure([v["name"] for v in cases]==["lens03","lens04","lens05"],"optical cases")
    details["optics"]=dict(frames=len(optics),rays=[x["upper"] for x in cases],blocks=[x["blockers"] for x in cases])
    head=index(0,"render.json")
    layers=defaultdict(int)
    for j,r in head.items():
        layer=r["layer"]
        layers[layer]+=1
        if layer not in ("mic","array","bore"):
            continue
        parts=r["state"]["pieces"]
        ensure("Head_Mic1_Inlet" in parts and ("PCB_Mic1_U1_Diaphragm" in parts)==(layer!="array"),"mic target")
        ensure(r["aim_error"]<.04,"mic projection")
        v=r["pose"]["view"]
        select("ears",0,j,layer=layer,name=r["pose"]["name"],pose=r["pose"]["j"],focus=[v["u"],v["v"]])
    file=payload("senses","sound.npz")
    source_hashes["senses/sound.npz"]=digest(file)
    with np.load(file) as db:
        m=(db["hz"]>=100)&(db["hz"]<=6000)
        hz=db["hz"][m]
        dbs=db["channels"][:,m]
        peak=np.max(abs(dbs),axis=1)
        ensure(np.allclose(peak,sim["acoustics"]["max_abs_db"]),"mic response")
        details["ears"]=dict(layers=dict(layers),frames=len(head),hz=hz.tolist(),db=dbs.tolist(),peak=peak.tolist())
    field=index(15,"shots.json")
    survey=take(DOC/"A10.json")["content"]
    heights=take(ROOT/"web/assets/models/checks/film_program.json")["story"]["07-motion"]["heights_mm"]
    ensure([r[0] for r in heights]==list(range(survey["survey"]["first"],survey["survey"]["last"]+1)),"sampling")
    for j,road,axle,cm,locked in heights:
        a=field[j]
        v=a["readback"]
        ensure(a["file"]==f"F{j+1:04}.png" and v["tire"]=="offroad" and abs(v["axis"][2]-axle)<1e-6,"terrain frame")
        select("grass",15,j,axle=axle,center=cm,road=road)
    spans=np.ptp(np.asarray(heights)[:,1:],axis=0)
    ensure(np.allclose(spans,survey["reference_mm"]),"height spans")
    details["grass"]=dict(heights=heights,axle=spans[1],center=spans[2],frames=len(field))
    unique={}
    sections={}
    pools={"assembly":len(assembly),"drive":drive["frames"],"flex":len(groups[34][1]),"battery":len(selected),
           "body":len(body),"board":len(board),"optics":len(optics),"ears":len(head),"grass":len(field)}
    for code,items in records.items():
        for x in items:
            f=byname[x["file"]]
            ensure(f[7] not in unique and x["size"]>0 and len(x["sha256"])==64,"repeated source")
            unique[f[7]]=f[1]
        sections[code]=dict(pool=pools[code],count=len(items),size=sum(x["size"] for x in items),
                            digest=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest())
    sizes=sum(unique.values())
    aggregate=dict(sections=sections,count=len(unique),size=sizes,mean_bytes=sizes/len(unique),sources=source_hashes)
    return dict(records=dict(records),details=details,summary=aggregate)


def read_samples(samples,groups,write_cache=True):
    checks=[x for values in samples["records"].values() for x in values]
    target=AREA/"cache"
    if write_cache:
        target.mkdir(exist_ok=True)
    cv2.setNumThreads(1)
    def verify(c):
        path=ep.frame(c["file"])
        k,j=c["group"],c["index"]
        ensure(groups[k][1][j]==c["file"],"misplaced image")
        data=path.read_bytes()
        ensure(len(data)==c["size"] and hashlib.sha256(data).hexdigest()==c["sha256"],path.name)
        pixels=cv2.imdecode(np.frombuffer(data,"u1"),cv2.IMREAD_COLOR)
        ensure(pixels is not None and pixels.shape[0]*16==pixels.shape[1]*9,path.name)
        screen=cv2.resize(pixels,(192,108),interpolation=cv2.INTER_AREA)
        ensure(np.ptp(screen)>15,("empty plate",k,j))
        if write_cache:
            put(target,k,j,pixels)
        return len(data)
    with ThreadPoolExecutor(max_workers=3) as pool:
        sizes=list(pool.map(verify,checks))
    ensure(sum(sizes)==samples["summary"]["size"] and len(sizes)==samples["summary"]["count"],"original plate count")
    return samples


def put(dest,k,i,img):
    h,w=img.shape[:2]
    f=min(1600/w,900/h)
    if f<1.:
        img=cv2.resize(img,None,fx=f,fy=f,interpolation=cv2.INTER_AREA)
    ok,jpg=cv2.imencode(".jpg",img,[1,96])
    ensure(ok,"cache encoding")
    (dest/f"{k}-{i}.jpg").write_bytes(jpg.tobytes())


def render_memory():
    src=ASM/"rev12/headRoute01.log"
    data=src.read_bytes()
    log=data.decode("utf16" if data[:2] in (b"\xff\xfe",b"\xfe\xff") else "utf8",errors="replace")
    lines=re.findall(r"^Fra:(\d+) Mem:[\d.]+M \(Peak ([\d.]+)M\).*Rendering",log,re.MULTILINE)
    peak=max(float(p) for f,p in lines)
    head=read(ASM/"rev12/headRoute01/render.json")
    sample="take00056_1167.png"
    match=next(v for v in head["frames"].values() if v["file"]==sample)
    ensure(("1167",str(peak)) in lines and digest(ASM/"rev12/headRoute01"/sample)==match["sha"],"peak frame")
    return dict(source=src.name,sha256=digest(src),label=f"Peak {peak:.2f}M",peak_M=peak,frame=1167,plate=sample,
                frames=len(set(f for f,p in lines)),scope="Blender headRoute01 log only")


def verify_archive():
    samples=read(DOC/"A11/readset.json")
    known=read(AREA/"d-inventory.json")
    files={name:(size,ns) for name,size,ns in known}
    ensure(len(files)==len(known),"duplicate path")
    groups=defaultdict(list)
    observed={}
    for q,name,st in ep.frame_files():
        ensure(name not in observed and ep.frame(name)==q,"path mismatch")
        observed[name]=(st.st_size,st.st_mtime_ns)
        if q.suffix.lower() in (".jpg",".png"):
            groups[Path(name).parent.as_posix()].append(name)
    ensure(observed==files,"archive size or timestamp changed")
    stack=sorted(groups.items(),key=lambda pair:(-len(pair[1]),pair[0]))
    ensure([[k,v] for k,v in stack]==read(AREA/"folders.json"),"frame grouping changed")
    counts=[json.loads(s) for s in (AREA/"pixel-counts.jsonl").read_bytes().splitlines()]
    ensure(collect(stack,counts)==samples,"moved inputs differ")
    ensure(render_memory()==read(AREA/"study.json")["memory"],"memory trace")
    read_samples(samples,stack,write_cache=False)
    data=samples["summary"]
    print("archive",len(observed),"samples",data["count"],"bytes",data["size"],"scopes",len(data["sections"]))


def audit(refresh=False):
    rows=read(AREA/"d-inventory.json")
    counts=[json.loads(s) for s in (AREA/"pixel-counts.jsonl").read_bytes().splitlines()]
    groups=read(AREA/"folders.json")
    source=archive(rows,counts)
    samples=collect(groups,counts)
    if refresh or not (AREA/"readset.json").exists():
        read_samples(samples,groups)
        dump(AREA/"readset.json",samples)
    else:
        ensure(samples==read(AREA/"readset.json"),"regenerate samples with --read-images")
    report=samples["summary"]
    ensure(source["file_instances"]>=report["count"] and source["instance_bytes"]>=report["size"],"source coverage")
    models={}
    for name in ("drive09/transmission","flex01/knee_section"):
        path=ENG/(name+".blend")
        item=read(AREA/"workbench"/path.stem/"scene.json")
        ensure(item["name"]==path.name,"workbench version")
        item["sha256"]=digest(path)
        models[path.stem]=item
    memory=render_memory()
    dump(AREA/"study.json",dict(measured=report,blender=models,memory=memory))
    print("samples",report["count"],"original bytes",report["size"],"scopes",len(report["sections"]))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--scan",action="store_true")
    cli.add_argument("--plates",action="store_true")
    cli.add_argument("--read-images",action="store_true")
    cli.add_argument("--blender",type=Path)
    cli.add_argument("--export-study",action="store_true")
    cli.add_argument("--verify-archive",action="store_true")
    args=cli.parse_args()
    if args.verify_archive:
        ensure(not any((args.scan,args.plates,args.read_images,args.blender,args.export_study)),"read-only verification")
        verify_archive()
        raise SystemExit(0)
    AREA.mkdir(parents=True,exist_ok=True)
    if args.scan:
        inventory()
    if args.plates:
        plates()
    if args.blender:
        workbench(args.blender)
    audit(args.read_images or args.scan)
    if args.export_study:
        (DOC/"A11").mkdir(exist_ok=True)
        dump(DOC/"A11/readset.json",read(AREA/"readset.json"))
