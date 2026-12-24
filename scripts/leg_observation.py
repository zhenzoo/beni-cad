from pathlib import Path
import numpy as np
import math
import hashlib
import cv2
import json
import sys
from calibrate_drive import urdf_chain,ASSETS,VIDEO,EVIDENCE,ROOT,REPORT
from scipy.spatial.transform import Rotation
import xml.etree.ElementTree as ET

TRAVEL=[
    (490.,(613,190),(250,200),(422,263),(668,269)),
    (490.66,(617,161),(267,177),(437,226),(514,207)),
    (491.90,(604,122),(245,155),(429,210),(668,191)),
    (493.60,(622,167),(270,180),(442,235),(516,210))
]
BENCH=[[374,199],[392,131],[422,109],[472,95],[520,99],[764,157],[879,187],[913,209],[940,242],[956,295],[943,345],[920,363],[801,340],[765,333],[728,334],[699,344],[463,279],[420,261],[779,186],[898,215],[910,329],[754,296],[884,235],[841,272],[860,257],[466,226],[243,540]]
SIDE=[[270,378],[244,362],[258,306],[277,287],[315,279],[408,310],[551,353],[580,397],[580,443],[553,461],[520,467],[365,418],[273,359],[286,305],[310,299],[369,321],[354,381],[307,314],[356,582]]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def track():
    src=cv2.VideoCapture(str(VIDEO))
    rows=[]
    for t,k,shoulder,collar,pin in TRAVEL:
        src.set(cv2.CAP_PROP_POS_MSEC,t*1000.)
        ok,frame=src.read()
        if not ok:
            raise OSError(t)
        crop=frame[280:850,525:1560]
        if crop.shape[:2]!=(570,1035):
            raise ValueError(crop.shape)
        tones=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        x,y=pin
        if np.percentile(tones[y-7:y+7,x-10:x+10],50)>147:
            raise RuntimeError(("Check fastener pick",t))
        scale=k[0]-shoulder[0]
        rows.append(dict(time=t,sha256=hashlib.sha256(crop.tobytes()).hexdigest(),knee=k,
            shoulder=shoulder,outer_collar=collar,small_eye=pin,
            eye_relative=(pin[0]-k[0])/scale,collar_relative=(collar[0]-k[0])/scale,
            eye_to_collar=(pin[0]-collar[0])/scale))
    src.release()
    a,b,c=[np.ptp([r[field] for r in rows]).item() for field in ("eye_relative","collar_relative","eye_to_collar")]
    if b>=.12*a or c<.37:
        raise ValueError((a,b,c))
    return dict(roi=[525,280,1560,850],manual_points=rows,
        eye_range=a,body_range=b,stroke_range=c,unit="projected horizontal length between thigh opening and knee",
        comparison="External spring sleeve is nearly stationary relative to swinging shin eye. Does not support the previous short-stroke driven sleeve.",
        limit="Occluded proximal joint, upper link and spring composition inferred. Perspective prevents obtaining exact axial stroke here.")


def scale_2d(file,rect,knuckle,hip,sign,points,idx):
    img=cv2.imdecode(np.fromfile(file,dtype=np.uint8),0)
    if rect:
        x,y,w,h,n,m=rect
        img=cv2.resize(img[y:y+h,x:x+w],(n,m),interpolation=cv2.INTER_AREA)
        if np.percentile(img[knuckle[1]-2:knuckle[1]+2,knuckle[0]-2:knuckle[0]+2],50)>170:
            raise ValueError(("Knee center",knuckle))
    d=np.subtract(hip,knuckle)
    dist=np.linalg.norm(d)
    R=np.array([d,[d[1]*sign,-d[0]*sign]])/dist
    m=(np.asarray(points)-knuckle)@R.T*(70./dist)-[70.,0.]
    wheel=m[-1]+[70.,0.]
    link=math.hypot(*wheel)
    if not 71.<link<79.:
        raise RuntimeError(("Wheel projection",link))
    return dict(file=str(file.relative_to(ROOT)),sha256=sha(file),crop_xywh=rect,hip=hip,knee=knuckle,
        pixels_per_mm=dist/70.,mm_to_px=(R*dist/70.).tolist(),knee_wheel_projection_mm=link,
        corners_px=points,section_xz_mm=m[:idx].round(3).tolist(),details_xz_mm=m[idx:].round(3).tolist(),
        knee_angle_estimate_rad=math.atan2(wheel[0],-wheel[1]),hip_angle_estimate_rad=math.atan2(-d[1],d[0]*sign))


def hull():
    visual=ET.parse(ASSETS/"urdf/beni.urdf").find(".//link[@name='L1_Link']/visual")
    o=visual.find("origin")
    mesh=ASSETS/"urdf"/visual.find("geometry/mesh").get("filename")
    vertices=np.array([np.fromstring(s[2:],sep=" ") for s in mesh.open() if s.startswith("v ")])
    q=(Rotation.from_euler("xyz",np.fromstring(o.get("rpy"),sep=" ")).apply(vertices)+np.fromstring(o.get("xyz"),sep=" "))*1000.
    end=q[np.abs(q[:,0]+70)<8]
    return dict(mesh=mesh.name,sha256=sha(mesh),vertices=len(q),knee_limits=np.round([end.min(0),end.max(0)],3).tolist(),
                usage="Sparse hull cross-check only. The mass properties and collision box do not describe the finished industrial surfaces.")


def record():
    rig=urdf_chain()
    bench=scale_2d(EVIDENCE/"td_055.jpg",[140,30,1610,1040,1130,730],(458,223),(799,315),1,BENCH,18)
    plain=scale_2d(ROOT/"reference/user_images_20261212/user_img_06.jpg",[390,740,1490,1500,715,720],(518,436),(324,376),-1,SIDE,12)
    motion=track()
    findings=dict(rig=rig,bench=bench,profile=plain,motion=motion,hull=hull(),landmarks="Ordered picked visible edges, then access window and wheel. All depths estimated unless directly given by rig.",
        interpretation="Double-link reconstruction. Upper crank with rigid parallel control link inferred from inspection hatch. Lower sleeve anchored at proximal bearing plate. Working joint shapes are editable assumptions.",
        access="One dark countersunk fastener at the high corner, one circular knee axle cap and rear hex nut. No row of four exterior bolts.")
    print(motion,bench["details_xz_mm"],plain["details_xz_mm"],findings["hull"])
    (REPORT/"leg_observation.json").write_text(json.dumps(findings,indent=2),encoding="utf8")


if __name__=="__main__":
    record()
