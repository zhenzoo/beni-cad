from voice_line import *

def sweep(src):
    units=json.loads((WORK/src/"aperture.json").read_text("utf8"))["units"]
    scale=np.arange(20.,20001.,30.)
    R=np.arange(70.,2511.,20.)
    trials=[]
    for pos in [.191,.393,.517,.703,.843,.965,1.163]:
        for r in [.332,.391,.462,.529,.612]:
            for transition in (.348,.431):
                costs=[]
                for unit in [units[0],units[2]]:
                    path=retrieve(unit)
                    label="Head_"+unit["board"]+"_Inlet"
                    last=max(i for i,t in enumerate(path) if t[2]=="membrane")
                    total=unit["depth_mm"]-sum(x[0] for x in path if x[2]==label)-sum(x[0] for x in path if x[2].endswith("_Dorsal"))
                    rim=sum(x[0] for x in path if x[2].endswith("_Dorsal"))
                    tunnel=unit["depth_mm"]-total-rim
                    test=[v for v in path if v[0]>0 and v[2] in {p[2] for p in path[:6]}]+[
                        (sum(q[0] for q in path[6:])-(tunnel+rim),transition,"gum"),(tunnel-pos-.14,.397,label),
                        (.14,r,"Bond"),(0.,.612,"membrane"),(.14,r,"Bond"),(pos-.14,.393,label),(rim,.363,"Shell")]
                    for compliance in [.03,.22]:
                        pre=calc(test,scale,compliance,0.,.0013*(.612/r)**2)
                        post=calc(test,scale,compliance,1200.,.0013*(.612/r)**2)
                        pressure=level(1./(1./pre+(1/post-1/pre)*R[:,None]*(.612/r)**2/1200.))
                        band=abs(pressure[:,scale<6000]).max(axis=1)
                        total=pressure.max(axis=1)
                        rms=(np.mean(pressure[:,scale<6000]**2,axis=1))**.5
                        costs.append([band,total,rms])
                x,y,z=np.array(costs).max(0)
                c=x+.3*y+z*.5
                i=c.argmin()
                trials.append([float(c[i]),pos,r,transition,float(R[i]),float(x[i]),float(y[i]),float(z[i])])
    print("best",sorted(trials)[:6])
    print("large opening",sorted(t for t in trials if t[2]>.45 and t[1]>.38 and t[3]>.4)[:6])
    print("thick wall",sorted(t for t in trials if t[1]>=.843 and t[3]>.4)[:6])
    (WORK/src/"choices.json").write_text(json.dumps(sorted(trials),indent=1),"utf8")

if __name__=="__main__":sweep(sys.argv[1])
