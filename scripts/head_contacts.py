from rig_pair import *
from build_module import group
from head_card import BOARD,Deck,shapes_for,GROUP
from itertools import combinations

def run(job):
    t=time.monotonic()
    d=App.newDocument("Beni_ZIF")
    base=group(d,"Beni_Assembly")
    module=group(d,GROUP,base)
    reg=PartRegistry(d)
    checks={}
    for k in ("CPU","ISP","Sensor"):
        c=json.loads((BOARD/(k+".json")).read_text("utf8"))
        bank=group(d,"Head_Electronics_"+k,module)
        deck=Deck(d,reg,bank,c,None)
        deck.proto={}
        deck.repeated=defaultdict(list)
        for p in c["parts"]:
            if p["pkg"]!="ZIF":continue
            shapes_for(deck,p)
            key="PCB_"+k+"_"+p["ref"]+"_"
            case,latch,fingers=[reg.objs[key+n].Shape for n in ("Case","Latch","Fingers")]
            rows=[case,latch,fingers]
            n=len(fingers.Solids)
            if n!=p["pins"]:raise ValueError(key)
            ov=[max(0.,a.common(b).Volume) for a,b in combinations(rows,2)]
            if max(ov)>.000001:raise ValueError((key,ov))
            checks[key]=dict(contacts=n,pair_overlap=ov,pitch=p["pitch"],layer=p["layer"])
            print(key,n,ov,flush=True)
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),t)
    (WORK/job/"terminal.json").write_text(json.dumps(checks,indent=1),"utf8")
if __name__=="__main__":
    from collections import defaultdict
    run(sys.argv[1])
