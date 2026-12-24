from rig_pair import *
from build_module import group
from shop import Assembly
from knee_planet import install
import argparse

def make(job,both):
    started=time.monotonic()
    d=App.newDocument("Beni_Planet")
    base=group(d,"Beni_Assembly")
    reg=PartRegistry(d)
    for side,sign in [("Left",1),("Right",-1)][:2 if both else 1]:
        g=group(d,side+"_Thigh_"+side[0]+"1",base)
        install(Assembly(reg,g,side,sign))
        print(side,len(reg.items),time.monotonic()-started,flush=True)
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),started)
if __name__=="__main__":
    par=argparse.ArgumentParser()
    par.add_argument("job")
    par.add_argument("--both",action="store_true")
    args=par.parse_args()
    make(args.job,args.both)
