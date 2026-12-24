from continuity_media import *
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
from urllib.request import url2pathname
from base64 import b64decode

def play(job,base=False):
    home=ROOT/"web/index.html"
    if base:
        name=job
        origin(name)
        folder=OUT/"baseline"
        folder.mkdir(exist_ok=True)
        record=get(OUT/(name+".json"))
        stamp=get(OUT/"before.json")[name+".mp4"]["sha"]
        length=record["n"]/record["fps"]
        join=length*.5
    else:
        folder=safe_job(job)
        check=get(folder/"verification.json")
        name=check["name"]
        stamp=check["sha"]
        length=check["duration"]
        join=min(length*.6,check["prefix"]/RATE)
    src=CURRENT/(name+".mp4")
    if sha(src)!=stamp:raise ValueError("revision not installed")
    report=dict(sha=stamp,page=sha(home),seeks={})
    errors=[]
    with sync_playwright() as runner:
        b=runner.chromium.launch(headless=True,channel="msedge",args=["--enable-webgl","--ignore-gpu-blocklist","--use-angle=swiftshader","--enable-unsafe-swiftshader","--allow-file-access-from-files"])
        page=b.new_page(viewport={"width":1456,"height":882},device_scale_factor=1)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(home.as_uri(),wait_until="domcontentloaded",timeout=130000)
        for mode in ("desktop","phone"):
            if mode=="phone":page.set_viewport_size(dict(width=412,height=876))
            link=page.locator('#assembly-films a[href$="/'+name+'.mp4"]').first
            link.scroll_into_view_if_needed(timeout=38000)
            link.click(timeout=29000)
            page.wait_for_function("()=>filmViewer.open && film.readyState>=2 && !film.paused && film.currentTime>0.05",timeout=34000)
            now=page.evaluate("""()=>{film.pause()
                return [film.currentSrc,film.videoWidth,film.videoHeight,film.duration,document.getElementById('film-file').href]}""")
            if Path(url2pathname(urlsplit(now[0]).path))!=src or now[0]!=now[-1] or now[1:3]!=[1920,1080] or abs(now[3]-length)>.002:raise ValueError(now)
            samples=[]
            for t in (0.,join-.065,join+.065,length-.16):
                page.evaluate("t=>{film.currentTime=t}",t)
                page.wait_for_function("t=>!film.seeking && film.paused && film.readyState>=2 && Math.abs(film.currentTime-t)<.025",arg=t,timeout=30000)
                dim,png=page.evaluate("""()=>{
                    const r=film.getBoundingClientRect(),f=filmViewer.getBoundingClientRect()
                    const c=document.createElement('canvas')
                    c.width=480
                    c.height=270
                    c.getContext('2d').drawImage(film,0,0,c.width,c.height)
                    return [[film.currentTime,filmError.hidden,r.width,r.height,f.left,f.top,innerWidth-f.right,innerHeight-f.bottom],c.toDataURL('image/png').split(',')[1]]
                }""")
                img=cv2.imdecode(np.frombuffer(b64decode(png),np.uint8),cv2.IMREAD_COLOR)
                if not dim[1] or min(dim[4:])<-.1 or min(dim[2:4])<128. or img.std()<4.:raise ValueError((mode,dim))
                if not samples:
                    y=cv2.resize(next(video_frames(src)),(480,270),interpolation=cv2.INTER_AREA)
                    err=float(cv2.absdiff(img,y).mean())
                    if err>12:raise ValueError(("wrong cover",err))
                    page.screenshot(path=folder/(name+"-"+mode+".png"))
                samples.append(dict(at=t,time=dim[0],actual_size=dim[2:4],brightness=float(img.mean())))
            page.evaluate("()=>film.play()")
            page.wait_for_function("()=>film.ended",timeout=25000)
            if mode=="desktop":page.keyboard.press("Escape")
            else:page.locator("#film-close").click(timeout=20000)
            page.wait_for_function("()=>!filmViewer.open && !film.getAttribute('src') && film.paused")
            report["seeks"][mode]=samples
            print(mode,name,length,"first frame difference",round(err,3),flush=True)
        b.close()
    if errors:raise ValueError(errors[:4])
    dump(folder/(name+"-browser.json"),report)

if __name__=="__main__":play(sys.argv[1],"--before" in sys.argv)
