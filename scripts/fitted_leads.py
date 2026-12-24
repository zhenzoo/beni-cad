from loom_verification import *
from cable_bend import Terminal
from kinematics import STAND_HIP
def build(name,tag):
    cv,L,angles,src=read(name)
    v,w=quadrature(16)
    pack=dict(power=cv.c,angles=angles,end=cv(STAND_HIP)[:,-1],V=v,w=w,indices=ID,length=L,source=src,basis=B(np.linspace(0.,1.,123)))
    constrained=Terminal(pack)
    test=[]
    for t in np.linspace(angles.min(),angles.max(),251):
        a=constrained(t)
        test.append(verify(a,L))
    print(name,np.max(test,axis=0)[0],np.min(test,axis=0)[1:],flush=True)
    np.savez(AS_BUILT/(tag+".npz"),**pack)
def portrait(src,target,h):
    data=dict(angle=h,curves={},versions={})
    for hand,sign in [("Left",1),("Right",-1)]:
        path=AS_BUILT/(src+"_"+hand+".npz")
        with np.load(path) as samples:
            term=Terminal(samples)
            ctrl=term(h)*np.array([1.,sign,1.])
            data["versions"][hand]=sha(path)
            data["curves"][hand]=dict(zip(NETS,ctrl))
    dump(AS_BUILT/(target+".json"),data)
def route(src,dst):
    for hand in MIRROR:
        build(src+"_"+hand,dst+"_"+hand)
    portrait(dst,"leads_neutral",STAND_HIP)
if __name__=="__main__":
    if sys.argv[1]=="poses":
        h=get(AS_BUILT/"physical.json")["shots"]["standard"]["poses"]["upright"]["joints_rad"][0]
        portrait(sys.argv[2],"leads_upright",h)
    else:route(*sys.argv[1:])
