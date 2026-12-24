import sys
import math
import json
import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"cad"))
import kinematics as K

EVIDENCE = ROOT/"reference/videos/kpopRC_teardown_detail"
ASSETS = ROOT/"reference/repos/Open-Beni/assets/beni_base"
REPORT = ROOT/"deliveries/video1_frames/engineering"
VIDEO = ROOT/"reference/videos/kpopRC_teardown/kpoprc_teardown.mp4"
TRACK = [
    (492.2, [220,0,860,610], 600, [34,40,47,56,65,76,89,102,117,133,150,168,186,205,225,245,265,285,305,324,344,362,380,398,414,430,444,457,470,482,492,501,509,515,521]),
    (517.1, [335,0,1600,1010], 950, [122,138,149,162,178,196,215,236,259,283,308,335,363,392,421,450,480,510,539,575,603,630,656,680,704,726,747,767,783,799,810,822,832,844]),
]


def urdf_chain():
    root = ET.parse(ASSETS/"urdf/beni.urdf")
    sim = ET.parse(ASSETS/"mjcf/beni.xml")
    paths = {}
    for name in ["L1","R1","L2","R2","LW","RW"]:
        joint = root.find(f".//joint[@name='{name}']")
        body = sim.find(f".//body[@name='{joint.find('child').get('link')}']")
        a = np.fromstring(joint.find("origin").get("xyz"),sep=" ")*1000
        b = np.fromstring(body.get("pos"),sep=" ")*1000
        np.testing.assert_allclose(a,b,atol=1e-6)
        assert joint.find("axis").get("xyz") == "0 -1 0"
        limit = joint.find("limit")
        paths[name] = dict(origin_mm=a.tolist(),side_pitch_mm=float(np.linalg.norm(a[[0,2]])),
            spatial_distance_mm=float(np.linalg.norm(a)), torque_Nm=float(limit.get("effort")),
            speed_rad_s=float(limit.get("velocity")))
    for key in ["1","2","W"]:
        np.testing.assert_allclose(np.array(paths["L"+key]["origin_mm"])*[1,-1,1],paths["R"+key]["origin_mm"])
    assert paths["L2"]["side_pitch_mm"]==K.L1 and paths["LW"]["side_pitch_mm"]==K.L2
    return paths


def pinion():
    p = EVIDENCE/"td_054.jpg"
    frame = cv2.imread(str(p),cv2.IMREAD_GRAYSCALE)
    angles = np.linspace(0,math.tau,720,endpoint=False)[:,None]
    radius = np.arange(40,61)[None,:]
    x = 1132+radius*np.cos(angles)
    y = 422+radius*np.sin(angles)
    ring = cv2.remap(frame,x.astype("float32"),y.astype("float32"),cv2.INTER_CUBIC)
    scores = []
    for threshold in (50,65,80,95):
        spectrum = abs(np.fft.rfft((ring>threshold).sum(axis=1)))[8:30]
        dominant = np.argsort(spectrum)[::-1][:2]
        scores.append(dict(threshold=threshold,harmonic=int(dominant[0]+8),contrast=float(spectrum[dominant[0]]/spectrum[dominant[1]])))
    if not all(s["harmonic"] == K.DRIVER for s in scores):
        raise ValueError("Driver tooth count inconsistent")
    return dict(frame=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),center=[1132,422],radii_px=[40,60],samples=scores)


def fit_grooves(obs,n):
    x = np.array(obs)
    def residual(q):
        center,r,k,d = q
        angle = (np.arange(len(x))-d)*math.tau/n
        return center + r*np.sin(angle)/(1-k*np.cos(angle))-x
    fit = least_squares(residual,[x.mean(),np.ptp(x)/2,.1,17],
        bounds=([0,0,.01,13],[900,525,.3,21]),loss="soft_l1")
    return dict(mae_px=round(float(np.mean(abs(fit.fun))),3), depth_ratio=round(float(fit.x[2]),4))


def tracked():
    result = []
    v = cv2.VideoCapture(str(VIDEO))
    if not v.isOpened():
        raise FileNotFoundError(VIDEO)
    for t,rect,w,obs in TRACK:
        v.set(cv2.CAP_PROP_POS_MSEC,t*1000)
        ok,frame = v.read()
        assert ok
        x,y,r,b = rect
        crop = cv2.resize(frame[y:b,x:r],(w,round(w*(b-y)/(r-x))),interpolation=cv2.INTER_AREA)
        result.append(dict(t=t,roi=rect,width=w,frame_hash=hashlib.sha256(crop.tobytes()).hexdigest(),
            manual_landmarks_px=obs, projected_pitch_fit={n:fit_grooves(obs,n) for n in (36,44,80,84,88,90,92,96)}))
    v.release()
    return result


def record():
    REPORT.mkdir(parents=True,exist_ok=True)
    data = json.loads((REPORT/"pre_refinement.json").read_text(encoding="utf-8"))
    previous = {p["id"]:p for p in data["items"]}
    featured = {k:previous[k]["dimensions_local_mm"] for k in ("Thigh_Fairing_Left","Thigh_Outer_Shell_Left","Shin_Metal_Link_Left","Knee_Spring_Suspension_Left")}
    pulley = K.DRIVE
    old = math.hypot(39,12)
    records = dict(assembly=data["model_sha"],members=data["solids"],groups=data["part_groups"],
        old_envelopes_mm=featured,frames="https://www.youtube.com/watch?v=Ds3sKpndzTA",
        ux_side_view_pixels=dict(hip=[322,380],knee=[518,435],wheel=[357,581],wheel_od=290),
        orthographic_approximation_mm=dict(hip_knee=math.hypot(196,55)/2.9,knee_wheel=math.hypot(161,146)/2.9,
            wheel_datum="100 mm off-road design assumption",case_lower_radius=135/(2*2.9)),
        disassembled_face=dict(source="td_055.jpg",hip_knee_px=math.hypot(334,88),knee_axle_px=math.hypot(236,318),
            cover_to_hip_span_ratio=257/math.hypot(334,88),knee_cap_to_hip_span_ratio=53/math.hypot(334,88)),
        rig=urdf_chain(), driver=pinion(), driven=tracked(),
        marking=dict(frame="td_043.jpg",rect=[337,208,744,368],legible="2M-210",width_mm_assumed=K.BELT_WIDTH),
        estimated=dict(driven_teeth=K.DRIVEN,trial_spacing_mm=pulley.center,nominal_mm=K.BELT_LENGTH,
            driver_teeth=K.DRIVER,belt_teeth=pulley.teeth,ratio=pulley.ratio,old_spacing_mm=old,
            slack_at_prior_axes_mm=pulley.loop-K.pitch_perimeter(old,pulley.large,pulley.small),
            rigidity="inextensible neutral pitch line",motor_xz_mm=pulley.axis,
            wrap_deg=math.degrees(pulley.short_arc/pulley.small), engaged_pitches=pulley.short_arc/K.PITCH,
            uncertainty="Pitch and total length interpreted from marking. Partial arc does not uniquely resolve tooth count or tension."))
    assert max(track["projected_pitch_fit"][K.DRIVEN]["mae_px"] for track in records["driven"])<2.0
    assert min(track["projected_pitch_fit"][44]["mae_px"] for track in records["driven"])>2.0
    (REPORT/"calibration.json").write_text(json.dumps(records,indent=2,ensure_ascii=False), encoding="utf-8")
    print(records["estimated"],records["orthographic_approximation_mm"],featured)


if __name__ == "__main__":
    record()
