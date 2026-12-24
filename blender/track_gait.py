from pathlib import Path
import sys,math,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender")]
from track_actor import *
from mathutils import Quaternion

def channels(sc,rig):
    a,b=active(rig,"run")
    book=[]
    for k in range(int(a),int(b)+1):
        sc.frame_set(k)
        book.append([bone.matrix_basis.copy() for bone in rig.pose.bones])
    rig.animation_data.action=None
    return book
def pose(rig,bank,key):
    idx=int(math.floor(key))
    for bone,x,y in zip(rig.pose.bones,bank[idx%len(bank)],bank[(idx+1)%len(bank)]):
        bone.matrix_basis=x.lerp(y,key-idx)
    bpy.context.view_layer.update()
def footprint(p1,p2,g1,g2):
    low=(p1[:,2]-g1+p2[:,2]-g2)*.5
    idx=np.where(low<.0032)[0]
    if not len(idx):idx=np.asarray([np.argmin(low)])
    drift=p2[idx,:2]-p1[idx,:2]
    return np.average(drift,axis=0,weights=np.exp(-low[idx]/.0013))
def model(sc,rig,body,save=True):
    bank=channels(sc,rig)
    assert len(bank)==16
    master=json.loads((OUT/"run.json").read_text("utf8"))
    strikes=master["acoustics"]["emitted_s"]
    velocity=master["acoustics"]["velocity_m_s"]
    first="R"
    result={}
    for side,start,finish in [("R",12.25,15.34),("L",4.7,7.56)]:
        rows=[]
        last=None
        offset=np.zeros(2)
        for v in np.linspace(start,finish,40):
            pose(rig,bank,float(v))
            pts=surface(body)
            floor=float(pts[:,2].min())
            if last is not None:
                drift=footprint(last,pts,previous,floor)
                offset-=drift
            n=pts[pts[:,2]<floor+.003].mean(0)
            rows.append([v,*offset,-floor,n[0],n[1]])
            previous=floor
            last=pts
        rows=np.asarray(rows)
        if (rows[:,4].mean()>0.)!=(side=="L"):raise ArithmeticError("wrong leg")
        result[side]=rows
    summary={}
    for name,rows in result.items():
        runout=-rows[-1,2]
        ds=-np.diff(rows[:,2])
        stance=runout/velocity
        print("stride",name,round(stance,4),round(runout,4),ds.min(),ds.max(),rows[[0,-1],1:4].tolist(),flush=True)
        if not .06<stance<min(np.diff(strikes))-.04 or ds.min()<-.004:raise AssertionError("turn or speed in support")
        breaks=np.cumsum(np.r_[0.,np.maximum(ds,.00021)])
        t=stance*(.56*breaks/breaks[-1]+.44*np.linspace(0.,1.,len(breaks)))
        summary[name]=dict(contact_s=float(stance),nominal_ground_m=float(runout),delay=t.tolist(),samples=rows.tolist())
    ret=dict(contacts=strikes,sequence=master["source"]["sides"],cycle=summary,rate_m_per_s=velocity,
      model=rig["source"],license=rig["license"],mesh=rig["hash"],inputs=master["acoustics"]["clock"],
      scope="Scale reference rig retimed to audio. World translation fits the lowest moving vertices under stance. Airborne sole lift derived from flight duration. Foot placement constrained, not whole-body inverse dynamics.")
    return bank,ret
def evaluate(sc,rig,body,bank,info,t):
    vel=info["rate_m_per_s"]
    tt=info["contacts"]
    s=int(np.clip(np.searchsorted(tt,t,"right")-1,0,len(tt)-2))
    a,b=tt[s:s+2]
    mark=info["sequence"][s]
    cycle=info["cycle"][mark]
    next_cycle=info["cycle"][info["sequence"][s+1]]
    rows=np.asarray(cycle["samples"])
    after=np.asarray(next_cycle["samples"])
    dt=t-a
    end=cycle["contact_s"]
    slide=0.
    if dt<=end:
        key,tx,ty,_=[np.interp(dt,cycle["delay"],rows[:,i]) for i in range(4)]
        x=tx-.5*rows[-1,1]
        y=ty-a*vel
        lift=0.
    else:
        g=b-a-end
        w=np.clip((dt-end)/g,0.,1.)
        blend=w*w*(3.-2.*w)
        next_key=after[0,0]
        if next_key<=rows[-1,0]:next_key+=len(bank)
        key=rows[-1,0]+(next_key-rows[-1,0])*w
        x=rows[-1,1]*.5*(1.-blend)-after[-1,1]*.5*blend
        y=-t*vel
        lift=.5*9.80665*g*g*w*(1.-w)
    rig.location=Vector((x,y,0.))
    pose(rig,bank,float(key))
    pts=surface(body)
    dz=lift-pts[:,2].min()
    rig.location.z=float(dz)
    bpy.context.view_layer.update()
    return dict(side=mark,lift=lift,phase=float(key),position=list(rig.location))
def run(sc):
    rig,body=read(sc)
    bank,info=model(sc,rig,body)
    strikes=info["contacts"]
    curves=[]
    last=None
    drift=[]
    error=[]
    for t in np.linspace(strikes[0],strikes[-1],121):
        state=evaluate(sc,rig,body,bank,info,float(t))
        pts=surface(body)
        minimum=float(pts[:,2].min())
        error.append(abs(minimum-state["lift"]))
        if last is not None and minimum<.0001 and low<.0001:
            drift.append(float(np.linalg.norm(footprint(last,pts,low,minimum))))
        last=pts
        low=minimum
        curves.append(dict(**state,t=float(t),floor=minimum,height=float(pts[:,2].max())))
    print("contact error",max(error),"peak drift",max(drift),"air",max(s["lift"] for s in curves),flush=True)
    if max(error)>.0001:raise ValueError("foot height")
    info.update(motion=curves,sample_rate=120./(strikes[-1]-strikes[0]),max_slip_sample_m=max(drift),max_z_error_m=max(error))
    (OUT/"stride.json").write_text(json.dumps(info,indent=1),"utf8")
if __name__=="__main__":run(bpy.context.scene)
