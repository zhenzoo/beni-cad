import time
import json
import hashlib
import argparse
import subprocess
import cv2
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from optic_camera import load_drive,WORK
from drive_camera import frame_at,compose,DURATION


def digest(p):
    with p.open("rb") as h:
        return hashlib.file_digest(h,"sha256").hexdigest()


def shutter(t):
    return 3 if any(start<t<end for start,end in ((4.58,5.05),(7.04,7.56),(10.12,11.41),(13.43,13.92),(16.64,17.24),(18.24,19.55))) else 1


def plate(camera,t,make,fps,count=1):
    if count==1:
        return camera.snapshot(make(t))
    first=camera.snapshot(make(t-.135/fps))
    center=camera.snapshot(make(t))
    last=camera.snapshot(make(t+.135/fps))
    a=cv2.addWeighted(np.asarray(first),.5,np.asarray(last),.5,0.)
    return Image.fromarray(cv2.addWeighted(np.asarray(center),.53,a,.47,0.))


def put(im,filename):
    pixels=np.asarray(im)
    bgr=cv2.cvtColor(pixels,cv2.COLOR_RGB2BGR)
    if not cv2.imwrite(str(filename),bgr,[cv2.IMWRITE_PNG_COMPRESSION,1]):
        raise OSError(filename)


def review_frame(im,make,label,t):
    scene=make(t)
    lettering=label(t,im,scene)
    return lettering.image,{"regions":lettering.regions,"leaders":lettering.leaders,"issues":lettering.diagnostics}


def render(folder,camera,make,label,start,end,fps,shutter_count):
    folder.mkdir(exist_ok=True,parents=True)
    starttime=time.perf_counter()
    errors=0
    with ThreadPoolExecutor(max_workers=2) as pool,(folder/"geometry.jsonl").open("w",encoding="utf8") as log:
        tasks=[]
        for n in range(start,end):
            t=n/fps
            count=shutter_count(t)
            image=plate(camera,t,make,fps,count)
            tasks.append(pool.submit(put,image,folder/f"{n:05d}.png"))
            if len(tasks)>3:
                tasks.pop(0).result()
            try:
                final,review=review_frame(image,make,label,t)
            except ValueError as ex:
                review={"issues":[str(ex)]}
            if review["issues"]:
                print("Check",n,t,review["issues"],flush=True)
                errors+=1
            cost=time.perf_counter()-starttime
            if n%20==0 or n+1==end:
                print("Frame",n,round(cost,2),"s",round((end-n-1)*cost/(n+1-start)),"s remain",flush=True)
            log.write(json.dumps(dict(n=n,t=t,exposures=count,elapsed=cost,**review),ensure_ascii=False,default=float)+"\n")
            log.flush()
        for future in tasks:
            future.result()
    print("Plates",start,end,"diagnostics",errors,flush=True)


def encode(folder,file,sound,make,label,width,height,fps,count,crf=15):
    cmd=["ffmpeg","-hide_banner","-loglevel","warning","-y","-f","rawvideo","-pix_fmt","rgb24","-video_size",str(width)+"x"+str(height),"-framerate",str(fps),"-i","pipe:0"]
    if sound:
        cmd+=[ "-i",str(sound),"-c:a","aac","-b:a","224k","-ar","48000"]
    cmd+=["-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p","-c:v","libx264","-crf",str(crf),"-preset","fast","-threads","6","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-movflags","+faststart",str(file)]
    frames=0
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe,(folder/"layout.jsonl").open("w",encoding="utf8") as log:
        try:
            for n in range(count):
                path=folder/f"{n:05d}.png"
                im=cv2.imread(str(path))
                if im is None or im.shape!=(height,width,3):
                    raise ValueError(("Missing raster",n))
                im=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB))
                final,detail=review_frame(im,make,label,n/fps)
                if detail["issues"]:
                    raise ValueError(("Titles overlap",n,detail))
                log.write(json.dumps({"index":n,"time":n/fps,"frame":digest(path),**detail},ensure_ascii=False,default=float)+"\n")
                pipe.stdin.write(final.tobytes())
                if n%120==0:
                    print("Composed",n,flush=True)
                frames+=1
        finally:
            pipe.stdin.close()
        if pipe.wait()!=0 or frames!=count:
            raise RuntimeError(cmd)
    print("Muxed",frames,file,flush=True)


def parse():
    cli=argparse.ArgumentParser()
    cli.add_argument("job")
    cli.add_argument("folder")
    cli.add_argument("--width",type=int,default=1920)
    cli.add_argument("--scale",type=float,default=1.5)
    cli.add_argument("--fps",type=int,default=30)
    cli.add_argument("--quality",type=int,default=1)
    cli.add_argument("--start",type=int,default=0)
    cli.add_argument("--end",type=int,default=0)
    cli.add_argument("--encode",default="")
    cli.add_argument("--audio",default="")
    cli.add_argument("--no-shutter",action="store_true")
    return cli.parse_args()


def film(args,make,label,duration,setup,exposures):
    f=WORK/args.job/args.folder
    end=round(duration*args.fps)
    if args.encode:
        encode(f,args.encode,args.audio,make,label,args.width,round(args.width*9./16.),args.fps,end)
    else:
        a=setup(args.job,args.width,args.scale,args.quality)
        render(f,a,make,label,args.start,args.end or end,args.fps,(lambda t:1) if args.no_shutter else exposures)


if __name__=="__main__":
    film(parse(),frame_at,compose,DURATION,load_drive,shutter)
