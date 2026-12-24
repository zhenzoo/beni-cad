from mount_results import *
from kinematics import REST
def mount(p,F=200.,first=False,clear=False):
    pt=REST.input_pin if first else REST.output_pin
    w=34.8-p[:,1] if first else p[:,1]
    hold=annulus(p,1.49,pt)&(w>24.08)
    if not clear:hold|=annulus(p,1.86,pt)&(w>20.61)&(w<23.60)
    ring=annulus(p,1.994,pt)&(abs(w-17.4)<2.33)
    fx=sector_load(p,ring,[pt[0],17.4,pt[1]],[F,0.,0.])
    return hold,fx,ring
def input_old(p):
    c=REST.input_pin
    _,fx,probe=stud(p)
    return annulus(p,1.49,c)&(p[:,1]<=10.8),fx,probe
def check(job,sample,name):
    first=name.startswith("input")
    label="Input" if first else "Output"
    if name=="baseline":
        return readcase(export_case("Knee_Crank_Pin_Left",sample,input_old,"free"))
    k=label+"_Stud_"+job
    def bind(p):return mount(p,first=first,clear=name.endswith("loose"))
    return readcase(export_case(k,sample,bind,"loose" if name.endswith("loose") else "piloted"))
if __name__=="__main__":
    for key in sys.argv[2:]:
        h,name=key.split("=")
        check(sys.argv[1],float(h),name)
