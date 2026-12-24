from prime_fit import *
from prime_shift import shift
import prime_fit as fitlib

def refine(source,name):
    shift(.937)
    x=np.load(SAVE/(source+".npy"))
    for i,ref in enumerate([(55.17,.00325,.003,.043,83),(55.294,.002,.002,.041,78),(55.394,.0008,.0008,.033,142),(55.394,.00038,.00042,.021,149)]):
        outer,blur,aim,stop,cap=ref
        fields=fieldset([8,10,11,13][i],13)
        fields[0][:]=1.-(1.-fields[0])**1.21
        def residual(y):
            z=x.copy()
            z[:67]=y
            t,p,q=fields
            a=shoot(stack(faces(z)),emitter(z,t,p,q))
            end=a[:,-1]
            v=end[:,1:3]+end[:,4:6]*np.maximum(.0,57.345-end[:,:1])/np.maximum(.14,end[:,3:4])
            clear=12.44-np.linalg.norm(v,axis=1)
            return np.r_[merit(z,fields,blur,aim,stop,.007,outer),np.maximum(0.,-clear)/.04,plus(.11-SCALE[-1]+np.linalg.norm(end[:,1:3],axis=1))/.023,(a[(p==0)&(q==0),12,1])/.008]
        start=time.time()
        best=least_squares(residual,x[:67],method="lm",x_scale=1.,max_nfev=cap)
        x[:67]=best.x
        print(name,i,best.nfev,best.cost,round(time.time()-start,2))
        merit(x,fields,external=outer,info=True)
        np.save(SAVE/f"{name}_{i}.npy",x)
        np.save(SAVE/f"{name}.npy",x)
if __name__=="__main__":refine(*sys.argv[1:])
