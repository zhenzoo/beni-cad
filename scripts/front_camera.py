from torso_unit import group,record,PartRegistry,PcbLayerCatalog,App,WORK
from torso_vision import *
import sys


def module(job,options):
    folder=WORK/job
    folder.mkdir(exist_ok=True)
    d=App.newDocument("Chest")
    main=group(d,"Beni_Assembly")
    g={k:group(d,k,main) for k in (PDB_GROUP,GROUP)}
    b=Torso(PartRegistry(d),g,PcbLayerCatalog())
    if "lens" in options:
        for i in [1,-1]:
            glass_module(b,i)
            print("sensor",i,len(b.reg.items),flush=True)
    if "bar" in options:
        from torso_rigid_flex import cameras
        cameras(b)
    if "charge" in options:
        from torso_port_flex import power
        power(b)
    record(d,folder,b.reg.items,b.catalog)


if __name__=="__main__":module(sys.argv[1],sys.argv[2:])
