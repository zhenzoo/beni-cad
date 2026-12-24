from rig_pair import *
from build_module import group
from head_fixture import Fixture,GROUP
import argparse

def build(job,sets):
    start=time.monotonic()
    if (WORK/job/"assembly.FCStd").exists():raise FileExistsError(job)
    d=App.newDocument("Beni_Head_Carrier")
    root=group(d,"Beni_Assembly")
    head=group(d,GROUP,root)
    reg=PartRegistry(d)
    design=Fixture(d,reg,group(d,"Head_Interconnects",head))
    for key in sets:
        getattr(design,key)()
        print(key,len(reg.items),time.monotonic()-start,flush=True)
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),start)
    (WORK/job/"paths.json").write_text(json.dumps(design.links,ensure_ascii=False,indent=1),"utf8")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("set",nargs="*")
    a=p.parse_args()
    build(a.job,a.set or ["fixture","thermal","fan","signal","aerial","power"])
