from pathlib import Path
import json,math,sys,hashlib
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy import signal
from beni_audio import digest,FS
from voice_line import WORK,ROOT,SPEED
from prime_readout import CLIPS
import cv2

STORY=WORK/"ears03"/"story"
CONTACT=np.asarray([11,65,122,176,234])
SIZE=24
DATE0=447
PROBE="pose_estimation_mediapipe_2023mar.onnx"
MODEL="https://github.com/opencv/opencv_zoo/tree/main/models/pose_estimation_mediapipe"
HASH="9d89c599319a18fb7d2e28451a883476164543182bafca5f09eb2cf767ed2f3f"
def poses():
    import onnxruntime as ort
    a=CLIPS
    if digest(a/PROBE)!=HASH:raise ValueError("model")
    meta=json.loads((a/"runner32809.json").read_text("utf8"))
    if digest(a/"runner32809.mp4")!=meta["sha256"]:raise ValueError("runner")
    cv2.setNumThreads(2)
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    opt.inter_op_num_threads=1
    opt.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    s=ort.InferenceSession(str(a/"pose_estimation_mediapipe_2023mar.onnx"),sess_options=opt,providers=['CPUExecutionProvider'])
    v=cv2.VideoCapture(str(a/'runner32809.mp4'))
    samples=[]
    for t in range(214):
        ok,im=v.read()
        h=int(np.interp(t,[0,60,100,140,175,190,211],[715,889,1066,1398,1877,2203,2595]))
        row=int(np.interp(t,[0,60,100,140,175,190,211],[1699,1710,1718,1734,1762,1762,1804]))
        col=566 if t<170 else 592
        st=256./(h*1.28)
        mat=np.array([[st,0,128-col*st],[0,st,128-(row-.49*h)*st]])
        sample=cv2.warpAffine(im,mat,(256,256))
        points,score,mask,conf,world=s.run(None,{'input_1':sample[None,:,:,::-1].astype(np.float32)/255.})
        lm=points.reshape(-1,5)
        uv=lm[:33,:].copy()
        uv[:,:2]=(uv[:,:2]-mat[:,2])/st
        samples.append((uv,world.reshape(-1,3)[:33].copy(),score.item()))
    v.release()
    points,world,quality=map(np.asarray,zip(*samples))
    score=quality[:177]
    feet=points[CONTACT[:4],:,1][:,[31,32]]
    support=np.argmax(feet,axis=1)
    print("poses",round(float(score.min()),4),support,feet.tolist())
    def valid(indices):return np.array_equal(indices,[1,0,1,0])
    if score.min()<.90 or not valid(support) or valid(np.argmax(feet[:,::-1],axis=1)):raise AssertionError("contact side")
    traj=signal.savgol_filter(world,13,3,axis=0)
    np.savez_compressed(STORY/"pose.npz",joints=points,confidence=quality,local_m=traj,raw_m=world)
    return dict(source=meta,network=MODEL,sha256=HASH,frames=len(points),source_contacts=CONTACT.tolist(),sides=["R","L","R","L","R"],
      corroborated=CONTACT[:4].tolist(),minimum_confidence=float(score.min()),pixel_y=feet.tolist(),scope="Contact frames picked from ground crops. First four landings checked against projected ankle and toe order. Near shoe occludes final body. Monocular joints are estimates only.")
def response(x):
    y=signal.sosfilt(signal.butter(2,(40.,230.),btype="bandpass",fs=FS,output="sos"),x)
    e=np.sqrt(np.mean(y.reshape(-1,240)**2,axis=1))
    q=signal.find_peaks(e,distance=53,prominence=e.max()*.041)[0]
    return (q+.5)*.005
def sounded(base=STORY.parent):
    m=json.loads((base/"capture.json").read_text("utf8"))
    if digest(base/"capture.m4a")!=m["codec"]["file_sha"]:raise ValueError("capture")
    sound=np.load(base/"spatial.npz")
    x=sound["decoded"].astype(float)
    t=response(x.mean(1))
    chosen=t[(t>3.3)&(t<5.1)]
    if len(chosen)!=len(CONTACT):raise ArithmeticError(chosen)
    dist=sound["path"][:,np.rint(chosen*1000.).astype(int),2].mean(0)
    emission=chosen-dist/SPEED
    f=np.rint(emission*SIZE).astype(int)
    skew=f/SIZE-emission
    if max(abs(skew))>.5/SIZE or max(abs(skew+1/SIZE))<=.5/SIZE:raise AssertionError(skew)
    master=PchipInterpolator(f,CONTACT,extrapolate=True)
    events=[]
    step=round(FS/SIZE)
    peak=np.max(np.abs(x),axis=1)
    rms=np.sqrt((x*x).reshape(-1,step,2).mean(axis=(1,2)))
    env=signal.lfilter([.843],[1.,-.157],(rms/rms.max())**.671)
    for j in range(6*SIZE):
        tick=master(j).item()
        if 0<=tick<296. and 78<=j<133:
            source=int(round(tick))
            blur=min(2,int(round(master.derivative()(j).item()*.32)))
        else:
            source=None
            blur=0
        events.append(dict(f=DATE0+j,relative=j,source=source,half_width=blur,rms=float(rms[j]),envelope=float(env[j])))
    if not all(events[k]["source"]==v for k,v in zip(f,CONTACT)):raise ArithmeticError("off by one")
    note=dict(actual_file=m["codec"]["file_sha"],footfall_band_Hz=[40,230],velocity_m_s=m["input"]["approach_speed"],peak_s=chosen.tolist(),
       modeled_ranges_m=dist.tolist(),emitted_s=emission.tolist(),clock=(DATE0+f).tolist(),skew_ms=(1000*skew).tolist(),
       scope="Ground contact matched to low-band impact maxima minus modeled sound travel. Licensed picture and foley are different takes, neither captured by Beni.")
    return events,note
def run():
    STORY.mkdir(exist_ok=True)
    work=poses()
    events,audio=sounded()
    print("impacts",audio)
    (STORY/"run.json").write_text(json.dumps(dict(source=work,acoustics=audio,events=events),indent=1),"utf8")
if __name__=="__main__":run()
