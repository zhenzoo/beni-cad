from __future__ import annotations
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from types import SimpleNamespace
from bs4 import BeautifulSoup
from assemble_program import FILENAME,TITLES,SOURCE,PUBLISHED,ROOT,FPS
from stage_mesh import ensure,read,digest
from review_program import header,equal
from review import must,Reject
from inspect_sections import coded
from review_revision import verify_revision
from review_circuit import verify_circuit


def verify_menu(rows,items):
    must(len(rows)==len(items)==len(TITLES),"menu-count",0,len(items))
    split=0
    for j,(row,button) in enumerate(zip(rows,items,strict=True)):
        code=f"A{j:02}" if 0<j<len(rows)-1 else "A00"
        must(row["code"]==code and row["title"]==TITLES[j],"order",j,row["code"])
        must(row["start"]==split and row["stop"]-split==row["frames"]==row["end"]-row["first"],"span",j,split)
        movie=row["source"] if code!="A00" else FILENAME
        must(button.get("data-show")==movie and button.get("data-record")==code,"link",j,movie)
        must(float(button["data-begin"])*FPS==split,"cue",j,button["data-begin"])
        split=row["stop"]
    return split


def test(rows,items):
    cases=[]
    for tag,i,fields in (("span",4,dict(first=rows[4]["first"]+1)),("order",8,dict(code="A09"))):
        variant=list(rows)
        variant[i]=dict(rows[i],**fields)
        cases.append((tag,variant,items))
    for key,tag,value in (("data-begin","cue","0"),("data-show","link",rows[1]["source"])):
        changed=list(items)
        changed[5]={**items[5],key:value}
        cases.append((tag,rows,changed))
    for tag,r,buttons in cases:
        try:
            verify_menu(r,buttons)
        except Reject as ex:
            if ex.args[0][0]!=tag:
                raise
        else:
            raise ValueError("undetected "+tag)
    return [q[0] for q in cases]


def verify_counts(data,ledger):
    a=data["measured"]
    facts=ledger["details"]
    rows=ledger["records"]
    sec=a["sections"]
    names={"assembly","drive","flex","battery","body","board","optics","ears","grass"}
    must(names==set(rows)==set(sec)==set(facts),"scope",0,list(rows))
    paths=set()
    for name,batch in rows.items():
        block=sec[name]
        must(len(batch)==block["count"] and 0<len(batch)<=block["pool"],"images",0,name)
        expected=block["pool"] if name=="assembly" else facts[name]["frames"]
        must(expected==block["pool"],"pool",0,name)
        for i,q in enumerate(batch):
            p=q["file"]
            must(p.startswith("engineering/") and p.endswith(".png") and ".." not in p and p not in paths,"duplicate",i,p)
            paths.add(p)
            must(q["size"]>0 and len(q["sha256"])==64 and q["check"],"original",i,p)
        must(sum(x["size"] for x in batch)==block["size"],"bytes",0,name)
    for k in ("size","count"):
        must(sum(v[k] for v in sec.values())==a[k],"total",0,k)
    must(abs(a["mean_bytes"]*a["count"]-a["size"])<.001,"mean",0,a["mean_bytes"])
    for i,row in enumerate(rows["drive"]):
        check=row["check"]
        must(check["frame"]==row["index"]+1 and check["max_error"]<=facts["drive"]["belt_limit_mm"],"drive",i,check["frame"])
    board=rows["board"]
    must(len(board)==2*facts["board"]["pairs"],"pairs",0,len(board))
    for i in range(0,len(board),2):
        x,y=[r["check"] for r in board[i:i+2]]
        must((x["layer"],y["layer"])==("foil","isp") and x["pose"]==y["pose"] and x["clock"]==y["clock"],"layer",i,y["pose"])
    z=facts["battery"]
    pair=[x["check"] for x in rows["battery"] if x["check"]["frame"]==z["miss"]["frame"]]
    must(pair==[z["hit"]] and z["hit"]["first"]=="Battery_QuickRelease_Latch_Right"
         and z["miss"]["hit"]=="Battery_Pack_Housing" and z["miss"]["rejected"],"latch",0,z["miss"]["hit"])
    ears=Counter(r["check"]["layer"] for r in rows["ears"])
    must(ears=={k:facts["ears"]["layers"][k] for k in ("array","mic","bore")},"mic",0,ears)
    for i,row in enumerate(rows["grass"]):
        t,road,axle,center,_=facts["grass"]["heights"][i]
        must(row["index"]==t and row["check"]==dict(road=road,axle=axle,center=center),"terrain",i,t)
    for name in rows:
        h=hashlib.sha256(json.dumps(rows[name],sort_keys=True).encode()).hexdigest()
        must(h==sec[name]["digest"],"ledger",0,name)
    must(ledger["summary"]==a,"binding",0,"readset")


def verify_behind(doc,deep):
    m=read(SOURCE/"A11.json")
    file=PUBLISHED/"A11-behind-the-frames.mp4"
    ensure(m["name"]==file.name and m["bytes"]==file.stat().st_size and m["sha256"]==digest(file),"A11 file")
    ensure(len(doc.select(f'#film a[href="../deliveries/modules/{file.name}"]'))==1,"A11 link")
    n=m["picture"]["decoded"]
    ensure(n==m["seconds"]*FPS==sum(m["scenes"].values()) and m["fps"]==FPS,"A11 clock")
    if deep:
        coded(file,n)
    data=m["facts"]
    ledger=read(SOURCE/"A11/readset.json")
    verify_counts(data,ledger)
    a=data["measured"]
    detail=ledger["details"]
    expected=set(a["sections"])|{"memory","closing","opening"}
    ensure(set(m["scenes"])==expected-{"assembly"},"A11 scenes")
    for lang in ("zh","en"):
        post=m["publication"][lang]
        values=[f"{i:,}" for i in (a["count"],sum(x["pool"] for x in a["sections"].values()),
                detail["drive"]["frames"],a["sections"]["drive"]["count"],detail["flex"]["poses"],
                detail["ears"]["frames"],a["sections"]["ears"]["count"])]
        values.extend([f"{a['mean_bytes']/1e6:.4f}",f"{a['size']/1e9:.2f}",f"{detail['flex']['min_mm']:.2f}",
                       f"{max(detail['ears']['peak']):.2f}"])
        ensure(all(x in post for x in values),lang+" A11 numbers")
    cases={
        "scope":("records","review",[]),
        "images":("records","flex",ledger["records"]["flex"][:-1]),
        "bytes":("records","assembly",0,"size",ledger["records"]["assembly"][1]["size"]+1),
        "duplicate":("records","battery",0,"file",ledger["records"]["battery"][1]["file"]),
        "drive":("records","drive",1,"check","frame",1),
        "layer":("records","board",1,"check","layer","foil"),
        "latch":("details","battery","hit","first",detail["battery"]["miss"]["hit"]),
        "mic":("records","ears",0,"check","layer","shell"),
        "terrain":("records","grass",0,"check","center",detail["grass"]["heights"][1][3]),
        "ledger":("records","flex",0,"sha256",ledger["records"]["flex"][1]["sha256"]),
    }
    for tag,patch in cases.items():
        wrong=deepcopy(ledger)
        v=wrong
        for k in patch[:-2]:
            v=v[k]
        v[patch[-2]]=patch[-1]
        ensure(ledger!=wrong,"null mutation "+tag)
        try:
            verify_counts(data,wrong)
        except Reject as ex:
            if ex.args[0][0]!=tag:
                raise
        else:
            raise ValueError("undetected "+tag)
    print("A11",n,"frames",a["count"],"images",a["size"],"bytes","negative",list(cases))
    return file.name


def verify(deep):
    meta=read(SOURCE/"A00.json")
    rows=meta["chapters"]
    doc=BeautifulSoup((ROOT/"docs/ARCH-010-beni-engineering-map.html").read_text("utf8"),"html.parser")
    buttons=[r.attrs for r in doc.select("#film button[data-begin]")]
    n=verify_menu(rows,buttons)
    tests=test(rows,buttons)
    main=PUBLISHED/FILENAME
    ensure(meta["name"]==FILENAME and meta["picture"]["decoded"]==n and meta["sha256"]==digest(main),"master changed")
    ensure(doc.select_one("video#engineering-film")["src"]=="../deliveries/modules/"+FILENAME,"player")
    header(main,[SimpleNamespace(title=q["title"],at=q["start"],out=q["stop"]) for q in rows])
    cue={float(q["data-audio"]) for q in doc.select("#film [data-audio]")}
    ensure(cue==set(i[0] for i in meta["sound"]["mic_correlation"]) and len(cue)==3,"audio markers")
    seen={main.name}
    if deep:
        master,keys=coded(main,n)
        ensure({r["start"] for r in rows}<=set(keys),"non-key chapters")
    total=0
    for r in rows[1:-1]:
        item=read(SOURCE/(r["code"]+".json"))
        file=PUBLISHED/item["name"]
        ensure(file.name==r["source"] and file.name not in seen and file.parent==PUBLISHED,r["code"])
        ensure((item["intro"],item["outro"])==(r["first"],r["end"]) and item["sha256"]==r["sha256"]==digest(file),file.name)
        if deep:
            source,_=coded(file,item["picture"]["decoded"])
            equal(master[r["start"]:r["stop"]],source[r["first"]:r["end"]],"original",r["start"])
        total+=r["frames"]
        seen.add(file.name)
    seen.add(verify_behind(doc,deep))
    seen.add(verify_revision(doc,deep))
    seen.add(verify_circuit(doc,deep))
    known={x.name for x in PUBLISHED.glob("A[0-9][0-9]-*.mp4")}
    ensure(seen==known,("edition set",seen^known))
    ensure(meta["comparison"]["matched_packets"]==n and total==rows[-1]["start"]-rows[0]["stop"],"sum")
    counts={file:read(SOURCE/(file[:3]+".json"))["picture"]["decoded"] for file in seen}
    ensure(all(type(v) is int and v>0 for v in counts.values()),"invalid frame counts")
    print("published",len(seen),"files",sum(counts.values()),"frames including repeated footage")
    print("A00 master",n,"frames",n/FPS,"seconds",len(rows),"chapters",
          sorted(cue),"negative",tests,"packet comparison",total if deep else "skipped")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--deep",action="store_true")
    verify(cli.parse_args().deep)
