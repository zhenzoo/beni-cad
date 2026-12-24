from yaw_clearance import *
from fold_pose import *
from pathlib import Path

def sample():
    if not np.allclose(RETRACT,PACKED) or tuple(HOME)!=tuple(UPRIGHT):raise ArithmeticError("different poses")
    readings=json.loads((SAVE/"lift_park.json").read_text("utf8"))
    slack=readings["proof"]["lift"]["minima"]
    bound=min(a[0] for a in slack.values())
    if readings["park_deg"]!=degrees(RELEASE) or bound<=0.:raise ValueError((bound,sorted(slack.items(),key=lambda s:s[1][0])[:4]))
    if readings["proof"]["reverse"]["uncertain"]==0:raise ValueError("reverse arc")
    fails=[]
    for a,w,grip in [(3.,0.,True),(-30.,0.,True),(0.,3.,True),(0.,0.,False),(float("nan"),0.,True)]:
        try:setpoint(1.,0.,False,radians(a),radians(w),grip)
        except ValueError as e:
            if str(e)!="hold joints":raise
            fails.append((str(a),w,grip))
        else:raise ValueError("unsafe transfer")
    for a in [-270.,-90.,0.,120.,270.]:
        for opening in [False,True]:
            p=radians(a)
            grid=np.linspace(0.,recenter(p)+TRAVEL,816)
            m=np.array([setpoint(t,p,opening)[:3] for t in grid])
            vel=np.diff(m,axis=0)/np.diff(grid)[:,None]
            if np.max(abs(vel[:,2]))>SPEED+1.e-6:raise ValueError("overspeed")
            if np.any((abs(vel[:,0])>.001)&(abs(m[:-1,2])>RELEASE)):raise ValueError("guard")
            if abs(m[-1,2])>.000001 or not np.allclose(m[-1,:2],UPRIGHT if opening else RETRACT):raise ValueError("seat")
    r=dict(park_deg=readings["park_deg"],bound_mm=bound,rejected=fails,open_close_poses=10*len(grid),hashes=readings["head"],
           scope="Supported folding route and nominal commands. Sampled head to left limb bounding boxes, no floor, self-righting, actuator tracking or fatigue claim.")
    (SAVE/"interlock.json").write_text(json.dumps(r,indent=1),"utf8")
    print(bound,len(fails),len(grid))
if __name__=="__main__":sample()
