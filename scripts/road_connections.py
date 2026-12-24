from drive_fit import WORK
import assembly_sources as src
src.TAPE=src.AS_BUILT
from road_test import stretch
from assembled_dynamics import AS_BUILT,sha,dump
cases=[("brake08","sprint02",8.,"standard",3.22),("brake01","take20_trace",1.30,"standard",1.17),("brake05","sprint51",5.,"offroad",2.76)]
def solve():
    for job,prev,v,tire,duration in cases:
        stretch(job,0.,v,tire,None,duration,62,continuation=prev)
    stretch("launch14",1.30,0.,"standard",None,1.05,62,handoff="sprint02")
if __name__=="__main__":solve()
