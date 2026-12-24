from rig_pair import *
from build_module import group,CMF_PALETTE
from head_card import Deck,MODELS,SOURCE,DESIGN,BOARD,GROUP,populate,FILES
from pathlib import Path
import argparse

def boards(d,root,reg,names):
    reports={}
    for k in names:
        start=time.monotonic()
        file=BOARD/(k+".json")
        c=json.loads(file.read_text("utf8"))
        deck=Deck(d,reg,group(d,"Head_Electronics_"+k,root),c,CMF_PALETTE)
        populate(deck)
        print(k,len(reg.items),round(time.monotonic()-start,2),flush=True)
        reports["PCB_"+k+"_Core"]=dict(plane="XY" if c["orient"]=="Z" else "YZ",origin_mm=c["loc"],
            frame="u=Y,v=-X" if c["orient"]=="Z" else "u=Y,v=Z",datum="center",size_mm=[c["width"],c["height"],c["thickness"]],components=len(c["parts"]),
            package_source="cad/mfg_parts/head/"+file.name,digest=hashlib.sha256(file.read_bytes()).hexdigest(),layer_stack=c["layers"],scope=DESIGN)
    return reports

def build(job,names):
    if (WORK/job/"assembly.FCStd").exists():raise FileExistsError(job)
    start=time.monotonic()
    d=App.newDocument("Beni_Camera_Stack")
    root=group(d,"Beni_Assembly")
    head=group(d,GROUP,root)
    reg=PartRegistry(d)
    reports=boards(d,head,reg,names)
    print("parts",len(reg.items),"boards",len(reports),"seconds",time.monotonic()-start,flush=True)
    finish(d,reg.items,dict(boards=reports,board_count=len(reports)),job,{},set(),start)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("card",nargs="*")
    args=p.parse_args()
    build(args.job,args.card or list(MODELS))
