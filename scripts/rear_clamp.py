from candidate_mesh import WORK,read_module,App,Part,V
from frame_bolts import void
from head_skin import counterbore,HOLD
import math,json,hashlib,sys
def audit(tag):
    d,r=read_module(tag)
    a={}
    for j,(_,y) in enumerate(HOLD[:2],1):
        key="Head_Bed"+str(j)
        marker,axis,tube=counterbore(y)
        shell=d.getObject("Head_Cowl_Ventral").Shape
        bolt=d.getObject(key+"_Screw").Shape
        lower=d.getObject(key).Shape
        tap=d.getObject(key+"_Tap").Shape
        upper=d.getObject(key+"_Upper").Shape
        def extent(shape):
            ts=tuple((p.Point-marker).dot(axis) for p in shape.Vertexes)
            return min(ts),max(ts)
        lengths=[extent(q) for q in [bolt,tap]]
        thread=lengths[1][1]-lengths[0][0]
        snub=lengths[0][0]-lengths[1][0]
        bearing=void(tube(1.737,4.728,4.762).cut(tube(1.123,4.4,4.992)),lower)/.034
        goal=math.pi*(1.737**2-1.123**2)
        sweep=tube(1.924,4.762,16.66)
        hits=[void(sweep,q) for q in [shell,lower,tap,upper]]
        close=void(tube(2.354,4.762,16.66),lower)+void(tube(2.354,4.762,16.66),shell)
        print(j,thread,snub,bearing,goal,hits,close,flush=True)
        if thread<3. or snub<.48 or max(hits)>.00001 or close<.2 or bearing<.99*goal:raise AssertionError(key)
        a[j]=dict(overlap_mm=thread,insert_end_gap_mm=snub,access_mm3=hits,oversized_mm3=close,bearing_mm2=bearing,center_mm=tuple(marker+axis*7.22),axis=tuple(axis))
    App.closeDocument(d.Name)
    out=WORK/tag
    a["sha"]=hashlib.sha256((out/"assembly.FCStd").read_bytes()).hexdigest()
    a["scope"]="Nominal cylindrical threads and axial insertion. Strength, torque, resin creep and tool standard unqualified."
    (out/"rear_clamp.json").write_text(json.dumps(a,indent=1),"utf8")
if __name__=="__main__":audit(sys.argv[1])
