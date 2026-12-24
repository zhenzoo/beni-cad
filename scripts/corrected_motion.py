from running_edit import *
from running_comparison import make
cv2.setNumThreads(2)
d=TAPE/"fix-hip"
old=TAPE/"fix-backup"
old.mkdir(exist_ok=True)
def archive(p):
    q=old/p.name
    if not q.exists():
        shutil.copyfile(p,q)
        if digest(p)!=digest(q):raise ValueError(p)
def collect(frames):
    log=[]
    for i in frames:
        p=d/f"{i:04}.png"
        q=SHOTS/p.name
        if read(p.with_suffix(".json"))!=SEQ[i] or read(q.with_suffix(".json"))!=SEQ[i]:raise ValueError(i)
        m=cv2.imread(str(p))
        if m.shape!=(954,1696,3) or np.std(m)<9.:raise ValueError(i)
        archive(q)
        prior=old/p.name
        diff=cv2.absdiff(m,cv2.imread(str(prior)))
        log.append([i,digest(prior),digest(p),int((diff.max(axis=2)>8).sum()),int(diff.max())])
        shutil.copyfile(p,q)
        if digest(p)!=digest(q):raise ValueError(i)
    (old/(str(frames[0])+".json")).write_text(json.dumps(log),"utf8")
    print(len(log),max(log,key=lambda r:r[3]),flush=True)
if "ends" in sys.argv:
    collect([*range(46,64),*range(442,480)])
    make()
if "poster" in sys.argv:
    q=MOVIE.with_suffix(".jpg")
    p=TAPE/"motion_figure.jpg"
    archive(q)
    if digest(p)!=read(p.with_suffix(".json"))["product_sha256"]:raise ValueError(p)
    print("poster change",digest(p)!=digest(q),flush=True)
    shutil.copyfile(p,q)
    if digest(p)!=digest(q):raise ValueError(p)
if "running" in sys.argv:collect(list(range(64,120)))
