import sys
import argparse
from stage_mesh import WIDTH, HEIGHT, WORK, FPS, np, cv2, dump, ensure
from proof import load_episode, Meshes, Studio
from review import checks, image_changes, validate_text


def sample(film,engine,first,last,save):
    out=WORK/"rushes"/save
    out.mkdir(exist_ok=True,parents=True)
    left=round(first*FPS)
    right=round((last or film.duration)*FPS)
    prior=None
    prior_full=None
    rows=[]
    change=[]
    dark=[]
    log=[]
    for i in range(left,right):
        frame,tiny,item=film.frame(engine,i/FPS)
        validate_text(item["text"],i)
        rows.append(item)
        scene=tiny[13:,65:,:3]
        value=int(scene.max())
        dark.append(value)
        if prior is not None:
            a=float(cv2.absdiff(scene,prior).mean())
            change.append(a)
            if (a>8. or value<52) and len(log)<70:
                pic=np.concatenate((prior_full,frame),axis=1)
                name=f"{i:05}.jpg"
                cv2.imwrite(str(out/name),cv2.cvtColor(pic,cv2.COLOR_RGBA2BGR))
                log.append([i,round(i/FPS-film.start,3),value,round(a,3),item["key"]])
        prior=scene
        prior_full=frame
        if i%1000==0:
            print(i,"/",right,flush=True)
    dif=np.array(change)
    d=dif[2:-2]-.25*(dif[:-4]+dif[1:-3]+dif[3:-1]+dif[4:])
    pos=int(d.argmax()+left+3)
    spikes=[(j+left+3,round((j+left+3)/FPS-film.start,3),round(d[j],3)) for j in np.where(d>2.5)[0]]
    result=dict(count=len(rows),start=left,end=right,
                dark_min=min(dark),dark_frame=left+int(np.argmin(dark)),
                scene_peak=max(change),peak=left+int(dif.argmax())+1,
                isolated=float(d.max()),isolated_frame=pos,events=log,spikes=spikes)
    print({k:v for k,v in result.items() if k!="events"},log[:6],flush=True)
    dump(out/"screen.json",result)
    if not first and not last:
        stamp=dict(frames=round(film.duration*FPS),phases=film.phases,head=round(film.start*FPS),
                   end=round((film.start+film.runtime)*FPS))
        checks(rows,stamp)
    ensure(min(dark)>=47,"lost subject")
    image_changes(change)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("code")
    p.add_argument("dest")
    p.add_argument("--first",type=float,default=0.)
    p.add_argument("--last",type=float)
    p.add_argument("--width",type=int,default=448)
    args=p.parse_args()
    cv2.setNumThreads(1)
    geo=Meshes()
    job=load_episode(args.code,geo)
    sample(job,Studio(geo,1.24,args.width),args.first,args.last,args.dest)
