from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_stage import *
import opening_balance as framing

TITLE=(526.,684.819347,8,33)

def project(objects,view):
    limits=[]
    basis=np.array(view.basis())
    for o in objects:
        t=np.array(o.matrix_world)
        xyz=(field(o.data.vertices,"co","f4",3)@t[:3,:3].T+t[:3,3])/U
        p=(xyz-view.target)@basis.T
        scale=1080./(view.height_mm-p[:,2]*20.25/view.lens)
        x=view.u+scale*p[:,0]
        y=view.v-scale*p[:,1]
        limits.append([x.min(),y.min(),1920.-x.max(),1080.-y.max()])
    return np.min(limits,axis=0)

def render(a):
    doc=get(DATA/"road.json")
    if doc["manifest"]!=sha(DOC) or doc["program"]!=sha(ROOT/"scripts/feature_road.py"):raise ValueError("motion source")
    if any(sha(AS_BUILT/(k+".npz"))!=v for k,v in doc["sources"].items()):raise ValueError("trajectory source")
    rows=doc["shots"]["stand"]["sequence"]
    shots=selections(a,dict(stand=rows))
    if abs(a.shutter-.135)>.00001 or a.samples!=10:raise ValueError("road05 exposure")
    sc,assets,parts,rig,pose=read()
    floor=prepare(sc,a)
    pilot=Walker(sc,assets,parts,"standard")
    track=TrackFloor(floor,"standard")
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=a.shutter
    if hasattr(sc.eevee,"motion_blur_steps"):sc.eevee.motion_blur_steps=1
    pilot.pose(rows[0])
    initial=View(**rows[0]["view"])
    left=float(project(pilot.members,initial)[0])
    if abs(left-TITLE[1])>.01:raise ValueError(("screen left",left))
    def draw(row,delta):
        item=interpolate(rows,row,delta,a.shutter)
        view=framing.adjust(View(**item["view"]),row["local"]+delta,TITLE)
        lens(sc,view)
        pilot.pose(item)
        track.trace(item)
    def check(row):
        i=row["local"]
        pilot.pose(row)
        default=View(**row["view"])
        v=framing.adjust(default,i,TITLE)
        shift=framing.correction(i,TITLE)
        if abs(default.u-v.u-shift)>.0001 or v.target!=default.target or i>=33 and v!=default:raise ValueError("camera drift")
        data=dict(pilot.readback(row),shift_px=shift,view=vars(v),initial_left=left,shutter=a.shutter)
        if i in (0,8,16,26,32,33):
            edge=project(pilot.members,v)
            data.update(margins=edge.tolist())
            if min(edge)<42. or edge[0]-TITLE[0]<74.:raise ValueError(("border",i,edge))
            if i==0 and abs(edge[0]-TITLE[0]-(left-TITLE[0])*.5)>.5:raise ValueError("cover spacing")
        return data
    sources=[DATA/"road.json",Path(__file__),Path(framing.__file__),ROOT/"blender/shot_design.py",ROOT/"blender/feature_ground.py",ROOT/"blender/product_studio.py"]
    publish(sc,a,shots,sources,draw,check)

if __name__=="__main__":render(options())
