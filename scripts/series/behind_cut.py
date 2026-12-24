from __future__ import annotations
import argparse
import math
import subprocess
import time

from a11 import Cut, Screen, HERE, NAME, WIDTH, HEIGHT, BG, N, FPS, SECONDS, cv2, np
from encode import info, ensure, digest, dump, read
import review
from score import bed, write, grain, smooth, SR

CUES=(("soft",.38),("tap",2.43),("row",3.5),("row",3.92),("rise",4.24),("focus",6.43),("air",7.27),
      ("seat",8.39),("servo",10.01),("tap",11.82),("wheel",13.49),("air",19.31),("seat",20.52),
      ("row",23.74),("spring",26.15),("pulse",28.12),("row",30.68),("air",33.38),("tap",34.32),
      ("fail",36.22),("ok",37.85),("seat",39.6),("servo",41.68),("row",45.15),("focus",47.58),
      ("soft",49.49),("glass",51.42),("air",53.48),("glass",56.01),("row",57.7),("air",60.72),
      ("focus",62.49),("soft",64.55),("wheel",66.69),("air",68.89),("soft",71.76),("row",73.21),
      ("focus",74.86),("seat",76.87),("rise",77.78),("ok",79.48))


def music(folder):
    track=bed(SECONDS,11,CUES)
    rng=np.random.default_rng(309)
    def add(t,data,pan):
        i=int(t*SR)
        track[i:i+len(data)]+=data[:,None]*np.array([math.cos(pan*math.pi/2),math.sin(pan*math.pi/2)])
    for start,end,dirn in ((2.42,3.65,1.),(4.22,6.,-1.),(6.31,8.02,1.),(19.2,20.33,-1.),(33.32,34.37,1.),(60.55,61.7,-1.),(77.55,79.,1.)):
        u=np.linspace(0.,1.,int(SR*(end-start)),endpoint=False)
        noise=grain(rng,u,160,2400)*.018+grain(rng,u,7500,11000)*.0025
        pulse=np.sin(u*math.pi)**3
        data=noise*pulse
        i=round(SR*start)
        track[i:i+len(u),0]+=data*np.sqrt(.5+.42*dirn*(2*u-1))
        track[i:i+len(u),1]+=data*np.sqrt(.5-.42*dirn*(2*u-1))
    for t0,count,level in ((3.21,5,.031),(4.25,8,.023),(14.,25,.044),(23.96,10,.041),(31.,11,.038),
                           (39.93,8,.04),(45.36,10,.043),(51.66,8,.04),(57.89,13,.04),(66.89,9,.04),(73.42,6,.033)):
        for j in range(count):
            k=j/max(1,count-1)
            u=np.arange(int(SR*.058))/SR
            snap=grain(rng,u,1400,5700)*.38+np.sin(2*math.pi*(714+347*k)*u)
            shell=snap*np.exp(-112*u)*smooth(u/.0013)
            add((round(t0*FPS)+5*j)/FPS,level*shell,.18+.64*k)
    return write(folder/"score.wav",track)


def composite(folder,crf):
    cv2.setNumThreads(2)
    movie=Cut()
    folder.mkdir(parents=True,exist_ok=False)
    music(folder)
    out=folder/NAME
    filters="scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=lanczos,format=yuv420p"
    cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgba","-s","1920x1080",
         "-r",str(FPS),"-i","pipe:0","-i",str(folder/"score.wav"),"-filter_threads","3","-vf",filters,
         "-c:v","libx264","-crf",str(crf),"-profile:v","high","-preset","medium","-threads","8",
         "-g","72","-bf","3","-maxrate","20M","-bufsize","36M","-x264-params",
         "aq-mode=3:ref=3:colorprim=bt709:transfer=bt709:colormatrix=bt709",
         "-video_track_timescale","24000","-movflags","+faststart","-c:a","aac","-ar","48000","-b:a","224k",
         "-metadata","title=Beni A11 · Behind the Frames",str(out)]
    start=time.perf_counter()
    process=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    prior=None
    strokes=[]
    phases={}
    chunks=[]
    ref=[]
    points=[]
    try:
        pixels=np.empty((HEIGHT,WIDTH,4),np.uint8)
        for i in range(N):
            t=i/FPS
            pixels.view("<u4").fill(int.from_bytes(bytes((*BG,255)),"little"))
            canvas=Screen(pixels)
            scene=movie.render(canvas,t)
            phases[scene]=phases.get(scene,0)+1
            points.append(len(canvas.lines))
            if i==0:
                ensure(cv2.imwrite(str(folder/"cover.png"),cv2.cvtColor(pixels,cv2.COLOR_RGBA2BGR)),"cover")
            thumb=cv2.resize(pixels,(192,108),interpolation=cv2.INTER_AREA)[:,:,:3].copy()
            diff=0. if prior is None else float(cv2.absdiff(thumb,prior)[13:,65:].mean())
            strokes.append(diff)
            prior=thumb
            ref.append(thumb)
            if len(ref)==288 or i==N-1:
                first=i+1-len(ref)
                chunks.append([first,i+1])
                np.savez(folder/f"{first:06}.npz",data=np.array(ref))
                ref=[]
            ensure(process.stdin.write(memoryview(pixels))==pixels.nbytes,"writer")
            if i%120==0:
                print(i,scene,round(time.perf_counter()-start,2),flush=True)
    finally:
        process.stdin.close()
        rc=process.wait()
    ensure(rc==0,"encoder")
    stamp=dict(frames=N,phases=phases,labels=[min(points),max(points)],chunks=chunks,
               motion=strokes,crf=crf,seconds=round(time.perf_counter()-start,3))
    dump(folder/"timing.json",stamp)
    print("encoded",out.stat().st_size,"max delta",max(strokes),"time",stamp["seconds"],flush=True)


def screen(folder):
    path=folder/NAME
    stamp=read(folder/"timing.json")
    obj=info(path)
    v,a=obj["streams"][:2]
    ensure(v["codec_name"]=="h264" and v["r_frame_rate"]==f"{FPS}/1" and v["pix_fmt"]=="yuv420p","video format")
    ensure(v["color_space"]=="bt709" and (v["width"],v["height"])==(WIDTH,HEIGHT),"video color")
    ensure(int(v["nb_frames"])==N==stamp["frames"] and sum(stamp["phases"].values())==N,"duration")
    ensure(a["codec_name"]=="aac" and a["channels"]==2 and a["sample_rate"]=="48000","audio format")
    image=review.read_images(path,folder,stamp)
    audio=review.sound(path,stamp)
    metrics=read(HERE/"study.json")
    ensure(sum(x["count"] for x in metrics["measured"]["sections"].values())==metrics["measured"]["count"],"reading")
    print("frames",image,"sound",audio,flush=True)
    record=dict(code="A11",name=NAME,seconds=SECONDS,bytes=path.stat().st_size,sha256=digest(path),fps=FPS,
                dimensions=[WIDTH,HEIGHT],picture=image,sound=audio,scenes=stamp["phases"],facts=metrics)
    dump(folder/"A11.json",record)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--crf",type=float,default=16.)
    parser.add_argument("--screen-only",action="store_true")
    args=parser.parse_args()
    dest=HERE/args.folder
    if not args.screen_only:
        composite(dest,args.crf)
    screen(dest)
