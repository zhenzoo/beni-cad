from pathlib import Path
import sys,subprocess,json,hashlib
import numpy as np
import cv2
ROOT=Path(__file__).resolve().parents[1]
def audio(path):
    return subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(path),"-map","0:a:0","-c:a","copy","-f","adts","-"])
def mobile(source,name,rate,quality=17):
    out=ROOT/"deliveries/video1_frames/engineering"/name/"private"
    out.mkdir(exist_ok=True,parents=True)
    target=out/source.name
    cv2.setNumThreads(1)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(source),"-c:v","libx264","-preset","fast","-threads","4","-crf",str(quality),
       "-maxrate",str(rate)+"k","-bufsize",str(rate*2)+"k","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(target)],check=True)
    if audio(target)!=audio(source):raise ArithmeticError("changed sound")
    readers=[cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]) for p in (source,target)]
    info=lambda r:tuple(r.get(p) for p in (3,4,5,7))
    basis=info(readers[0])
    if basis!=info(readers[1]) or basis[3]<=0:raise ValueError(basis)
    print(basis,target.stat().st_size,flush=True)
    scores=[]
    for i in range(int(basis[3])):
        a,b=[c.read()[1] for c in readers]
        scores.append(cv2.PSNR(a,b))
    for r in readers:
        if r.read()[0]:raise AssertionError("extra")
        r.release()
    res=dict(sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in [source,target]],pixels=basis[:2],frames=len(scores),fps=basis[2],worst=int(np.argmin(scores)),
        min_psnr=min(scores),mean_psnr=float(np.mean(scores)),bytes=target.stat().st_size)
    target.with_suffix(".json").write_text(json.dumps(res,indent=1),"utf8")
    print(res)
    if min(scores)<30. or np.mean(scores)<37.:raise ValueError("image")
if __name__=="__main__":mobile(ROOT/sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]) if len(sys.argv)>4 else 17)
