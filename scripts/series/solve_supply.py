import json,sys
from pathlib import Path
import numpy as np
from archive_jump import DATA,PACK,CHECK,ROOT,read,sha

sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
from drive_limits import RecordedDrive,operating,hardware
from exhibits import payload

ORDER=("Hip","Knee","Wheel")


def scan(label,model,series,params):
    u,torque=series["rate"],series["tau"]
    signals=[]
    for v,w in zip(u.T,torque.T,strict=True):
        commands=dict(zip(ORDER,zip(v.tolist(),w.tolist()),strict=True))
        r=operating(model,commands,**params)
        assert len(r["channels"])==6 and r["iterations"]<99
        ch=r["channels"]
        electrical=np.array([ch["Left_"+k]["dc_W"] for k in ORDER])
        total=sum(s["dc_W"] for s in ch.values())+params["aux"]
        loss=sum(s["dc_A"]*(r["bus_V"]-s["dc_V"]) for s in ch.values())
        actual=r["pack_A"]*r["bus_V"]
        delta=abs(actual-total-loss)
        assert delta<1.e-4 and loss>-.0001,(label,actual,total,loss)
        p=r["pack_loss_W"]
        assert abs(r["pack_A"]*params["ocv"]-actual-p)<1.e-4,"pack loss"
        signals.append([r["pack_A"],r["bus_V"],r["iterations"],p,loss,delta,*electrical])
    return np.asarray(signals)


def run(dest):
    z=np.load(PACK)
    seed=json.loads(str(z["meta"]))
    model=RecordedDrive(read(DATA/"drive.json"))
    assert sha(DATA/"drive.json")==seed["hardware"]
    currents=payload("jump","current.npz")
    compare=np.load(currents)
    data={}
    trace=read(CHECK/"supply_window.json")["traces"]
    ref=dict(source=sha(PACK),current=sha(currents),pack_ohm=hardware(model)["pack"])
    common=None
    for tag in ("take20","eco05"):
        series=dict(np.load(DATA/(tag+".npz")))
        test=next(g for g in trace if g["case"]==tag)
        setup=next(g["spec"] for g in test["cases"] if g["assumption"]=="common")
        params=dict(temp=setup["temp"],cell=setup["cell"],ocv=setup["voltage"],field=setup["field"],aux=setup["load"],bus_temp=setup["bus_temp"])
        assert common is None or common==params
        common=params
        out=scan(tag,model,series,params)
        i=int(out[:,0].argmax())
        assert np.allclose(out[:,0],compare[tag+"_common"],atol=1.e-9,rtol=0.)
        hi=series["tau"][:,i]*series["rate"][:,i]*2.
        assert all(out[i,6:]*2.-hi>0.)
        ref[tag]=dict(index=i,bus=out[i,1],peak=out[i,0],t=series["t"][i],n=int(out[i,2]),dc_left=out[i,6:],
                      shaft_pair=hi,drop=out[i,3],lines=out[i,4],error=out[:,5].max(),energy_J=np.trapezoid(out[:,0]*out[:,1],series["t"]))
        data[tag]=out
        print(tag,ref[tag],flush=True)
    grid=np.empty((9,9))
    temps=np.linspace(45.,65.,len(grid))
    cells=np.linspace(.017,.021,len(grid))
    for i,temp in enumerate(temps):
        for j,cell in enumerate(cells):
            amps=scan((i,j),model,series,dict(common,temp=temp,cell=cell))[:,0]
            grid[i,j]=amps.max()
        print("temperature",temp,"peaks",grid[i,[0,-1]],flush=True)
    for i,j,label in ((0,0,"common"),(-1,0,"winding_65"),(0,-1,"cell_21"),(-1,-1,"both")):
        assert abs(grid[i,j]-compare["eco05_"+label].max())<1.e-7
    assert np.all(np.diff(grid,axis=0)>0.) and np.all(np.diff(grid,axis=1)>0.)
    assert grid[-1,0]<15. and grid[0,-1]<15.<grid[-1,-1]
    bad=np.where(grid>15.)
    ref.update(outside=len(bad[0]),spec=common,count=grid.size)
    data.update(amps=grid,cell=cells,temp=temps)
    data["meta"]=np.array(json.dumps(ref,allow_nan=False,default=lambda x:x.tolist()))
    with dest.open("xb") as fp:
        np.savez_compressed(fp,**data)
    print(len(bad[0]),"over 15 A",flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
