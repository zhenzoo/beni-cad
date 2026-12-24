from prime_fit import *
import prime_fit as fitlib

def shift(mm):
    fitlib.EDGES[:]=base+mm
    fitlib.STOP=50.59+mm

base=EDGES.copy()
def run(name,source):
    x=np.load(SAVE/(source+".npy"))
    op=[(.225,8,9,.0036,.003,.077,.021,61),(.45,8,9,.0036,.003,.077,.021,61),(.69,8,9,.0036,.003,.077,.021,71),(.937,8,9,.0036,.003,.077,.021,72),
        (.937,10,13,.0013,.001,.055,.01,118),(.937,12,13,.00055,.0005,.042,.006,153)]
    for i,(mm,steps,n,d,aim,stop,inc,cap) in enumerate(op):
        shift(mm)
        x=fit(name+f"_{i}",x,[(1.,steps,n,d,aim,stop,inc,cap)],56)
        np.save(SAVE/(name+".npy"),x)
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
