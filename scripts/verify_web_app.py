from pathlib import Path
import argparse,sys,time,hashlib,json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"web"
MAIN=APP/"index.html"
STAGE=ROOT/"deliveries/video1_frames/engineering/assembly02/web_tool"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def local_deltas(rows):
    import numpy as np
    from assembly_web import get,CATALOG,PARTS,side,X,motion_frames
    pose=get(CATALOG)["pose"]
    tags={}
    for r in get(PARTS)["parts"]:
        k=r["id"]
        group=pose["pegs"][k]
        if group in rows[0]["actual"]:tags.setdefault(group,(side(k),r["motion"]))
    if tags.keys()!=rows[0]["actual"].keys():raise ValueError("incomplete motion sample")
    worst={}
    for row in rows:
        expected={d:motion_frames(row["h"],row["b"],spin=row["s"],side=d) for d in [1,-1]}
        for g,data in row["actual"].items():
            value=np.array(data).reshape(4,4).T
            ref=expected[tags[g][0]][tags[g][1]]
            delta=np.linalg.norm(X@ref[:3,3]-value[:3,3]*1000.)
            direction=np.linalg.norm(X@ref[:3,:3]@X.T-value[:3,:3],ord=2)
            error=delta+direction*100
            if g not in worst or worst[g][0]<error:worst[g]=(float(error),row["mode"],row["t"],float(delta),float(direction))
    return worst

def service_check(js):
    from assembly_playback import service,revision,X,np,take
    names=["Hip_"+kind+"_"+side for side in ("Left","Right") for kind in ("Flange","Flange_Screws","Journal_Clip","Driven_Pulley","Timing_Belt","Bearing_Clamp","Dust_Cowl")]
    timeline=[0,39,40,41,42,44,45,46,47,49,50,59,71,82,100,69,53,46,44,41,40,0]
    samples=js("""()=>{
        const names="""+json.dumps(names)+"""
        const ticks="""+json.dumps(timeline)+"""
        const samples=[]
        for(const wheel of ['std','offroad']){
            setWheelType(wheel)
            for(const tick of ticks){
                setExplode(tick)
                beniContainer.updateMatrixWorld(true)
                let rows=[]
                for(const name of names){
                    const rec=partNodes.get(name)
                    const local=rec.obj.matrix.clone().multiply(rec.baseMatrix.clone().invert())
                    if(rec.obj.visible!==Boolean(tick>0||rec.obj.userData.body))throw Error('drive visibility '+tick+' '+name)
                    rows.push([local.elements,rec.flex?rec.flex.weight:null])
                }
                samples.push([wheel,tick,rows])
            }
        }
        setWheelType('std')
        setExplode(0)
        return {samples,release:BENI_RIG.exploded.drive_release}
    }""")
    if samples["release"]!=revision():raise ValueError("unverified browser motion")
    controls=service.origin.hardware()
    current=service.tracks()
    worst=max_old=clip_error=0.
    count=0
    ids=[]
    for wheel,tick,rows in samples["samples"]:
        ids.append((wheel,tick))
        if len(rows)!=len(names):raise ValueError("drive coverage")
        for k,(values,flex) in zip(names,rows):
            t=tick/100.
            observed=np.array(values).reshape(4,4).T
            ref=service.m.rack()[1][k]
            mat=np.eye(4)
            mat[:3,:3]=X.T@observed[:3,:3]@X
            mat[:3,3]=X.T@observed[:3,3]*1000.
            def error(track):
                d=mat-take.local(track[k],t,ref)
                return float(max(np.max(abs(d[:3,:3]))*160.,np.max(abs(d[:3,3]))))
            worst=max(worst,error(current))
            max_old=max(max_old,error(controls))
            if k.startswith(service.CLIP):
                if flex is None:raise ValueError("missing retainer motion")
                clip_error=max(clip_error,abs(flex-take.ease(t,.436,.456)))
            count+=1
    if ids!=[(v,t) for v in ("std","offroad") for t in timeline]:raise ValueError("timeline coverage")
    if worst>.001 or clip_error>1.e-6 or max_old<5.:raise ValueError(("drive mismatch",worst,clip_error,max_old))
    return dict(poses=count,mm=worst,clip_error=clip_error,prior_mm=max_old,revision=revision())

def actions(js,snap,page,job,all_views):
    out={}
    def read(fn):
        return js("()=>{"+fn+"}")
    out["table"]=read("""
      const m=window.BENI_MANIFEST
      const names=new Set(m.parts.map(v=>v.id))
      const missing=m.parts.filter(v=>!partNodes.has(v.id)||partNodes.get(v.id).meta!==v)
      const extra=[...partNodes.keys()].filter(v=>!names.has(v))
      const tex=[...partNodes.values()].filter(x=>x.mat.map)
      const duplicates=m.parts.length-names.size
      const lookup=Object.values(m.old_manifest.lookup).filter(r=>r.selection.some(k=>!partNodes.has(k)))
      return {missing:missing.length,extra,duplicates,count:m.parts.length,materials:new Set(m.parts.map(v=>v.material_key)).size,atlas:new Set(tex.map(x=>x.mat.map.uuid)).size,coverage:lookup.length,
          loaded:tex.every(o=>o.mat.map.image.width>0&&o.mat.map.image.height>0)}
    """)
    assert out["table"]["missing"]==out["table"]["duplicates"]==out["table"]["coverage"]==0 and not out["table"]["extra"] and out["table"]["loaded"]
    js("resetBeni()")
    def check_state(tire):
        state=read("""
          const v=wheelType==='std'?'standard':'offroad'
          const variant=BENI_MANIFEST.variants[v]
          const other=[...partNodes.values()].filter(r=>r.obj.visible&&r.meta.variant!=='common'&&r.meta.variant!==v)
          const live=[...partNodes.values()].filter(r=>r.meta.variant==='common'||r.meta.variant===v)
          const top=live.reduce((a,r)=>a+r.meta.mass_g,0)
          const key=wheelType==='std'?'Standard':'OffRoad'
          stepPhysics(1./60)
          beniContainer.updateMatrixWorld(true)
          const wheels=['Left','Right'].map(side=>{
              const mesh=partNodes.get('Wheel_'+key+'_Tread_'+side).obj
              const g=mesh.geometry.attributes.position
              const p=new THREE.Vector3()
              let floor=Infinity
              for(let i=0;i<g.count;i++)floor=Math.min(floor,p.fromBufferAttribute(g,i).applyMatrix4(mesh.matrixWorld).y)
              return floor*1000
          })
          return {tire:v,member:live.length,expected:variant.members,other:other.length,mass:top,error_g:Math.abs(top-variant.kg*1000),floor_mm:wheels}
        """)
        assert state["member"]==state["expected"] and state["other"]==0 and state["tire"]==tire and state["error_g"]<.001 and max(map(abs,state["floor_mm"]))<.015,state
        return state
    js("setWheelType('std')")
    out["standard"]=check_state("standard")
    js("setWheelType('offroad')")
    out["offroad"]=check_state("offroad")
    js("setWheelType('std')")
    out["exploded"]=read("""
      const sel=['Battery_Pack_Housing','Head_Cowl_Dorsal','Wheel_Standard_Tread_Left','Wheel_Standard_Tread_Right','Thigh_Outer_Shell_Left','Fastener_Base_1_Left','PCB_CPU_U1_Case']
      function sample(t) {
        setExplode(t)
        beniContainer.updateMatrixWorld(true)
        const entries=sel.map(k=>{
          const r=partNodes.get(k)
          return [k,r.obj.getWorldPosition(new THREE.Vector3()).toArray()]
        })
        return {entries,total:Assembly.visible}
      }
      const a=sample(0),b=sample(48),c=sample(100),d=sample(0)
      let residual=0
      for(const r of partNodes.values()){
        const m=r.obj.matrix.elements
        residual=Math.max(residual,...m.map((v,i)=>Math.abs(v-r.baseMatrix.elements[i])))
      }
      return {a,b,c,d,residual}
    """)
    e=out["exploded"]
    assert e["a"]==e["d"] and e["b"]!=e["a"] and e["c"]["total"]==out["standard"]["member"] and e["residual"]<1.e-7,e
    out["cinema"]=read("""
        const clip=BENI_RIG.exploded
        const raw=new Map()
        const min=new THREE.Matrix4(), max=new THREE.Matrix4()
        let seen=0,baseError=0,flexError=0,count=0,shifts=0
        const refs=new Map()
        for(const [name,set] of Object.entries(clip.paths))raw.set(name,new Float32Array(b64ToArrayBuffer(set.matrices)))
        for(const [name,rec] of partNodes){
            if(!clip.objects[name])throw Error('cinema id '+name)
            if(rec.flex)refs.set(name,rec.flex.position.array.slice())
        }
        for(const time of [...Array.from({length:101},(_,i)=>i),51,32,78,9,0]){
            setExplode(time)
            beniContainer.updateMatrixWorld(true)
            for(const [k,rec] of partNodes){
                const key=clip.objects[k],data=clip.paths[key]
                min.fromArray(raw.get(key),time*16)
                max.multiplyMatrices(min,rec.baseMatrix)
                const orig=rec.obj.matrix.elements,tgt=max.elements
                for(let i=0;i<16;i++)baseError=Math.max(baseError,Math.abs(orig[i]-tgt[i]))
                seen++
                if(rec.flex){
                    const pos=rec.obj.geometry.getAttribute("position")
                    const sample=pos.array
                    const start=refs.get(k),vec=rec.flex.delta
                    const param=data.weight[time]
                    for(let i=0;i<vec.length;i+=3){
                        for(let n=i;n<i+3;n++){
                            const dist=Math.abs(sample[n]-start[n]-vec[n]*param)
                            flexError=Math.max(flexError,dist*rec.obj.scale.x*1000)
                            if(time===0 && sample[n]!==start[n])throw Error('not restored '+k)
                        }
                    }
                    if(param>0 && vec.some((p,j)=>Math.abs(sample[j]-start[j])>.01))shifts++
                }
            }
            count++
        }
        return {count,seen,baseError,flexError,shifts,source:clip.take,objects:refs.size}
    """)
    g=out["cinema"]
    from assembly_playback import STAGE as SEQUENCE
    receipt=json.loads((SEQUENCE/"clearance_validation.json").read_text("utf8"))
    assert g["source"]==receipt["current"] and g["objects"]==len(json.loads((STAGE/"projection.json").read_text("utf8"))["bends"])
    assert g["seen"]==g["count"]*out["table"]["count"] and g["baseError"]<1e-6 and g["flexError"]<.002 and g["shifts"]>g["objects"],g
    out["drive_release"]=service_check(js)
    print("cinema",g,out["drive_release"],flush=True)
    out["views"]=read("""
        const cases={}
        for(const key of Object.keys(ISOLATE_PRESETS)) {
          isolatePreset(key)
          const shown=[...partNodes.values()].filter(r=>r.obj.visible)
          if(!shown.length||shown.some(r=>!isolatePartIds.has(r.meta.id)))throw Error('isolate '+key)
          cases[key]=shown.length
          exitIsolate()
        }
        return cases
    """)
    print("revisions",out["table"],"floor",out["standard"]["floor_mm"],out["offroad"]["floor_mm"],flush=True)
    out["motion"]=read("""
      const motions={}
      const axisTest=[]
      const groups=Object.keys(BENI_RIG.drive.groups).map(g=>beniRoot.getObjectByName(g))
      const state=new THREE.Matrix4()
      const axes=new THREE.Matrix4()
      for(const [mode,wheel] of [['jump','std'],['sprint','std'],['sprint','offroad'],['recover','offroad'],['recover','std'],['unfold','std'],['fold','std'],['eco','std'],['full_demo','std']]) {
        setWheelType(wheel)
        setAction(mode)
        const end = Assembly.active.time
        let vmax=0,top=0,worst=0,slope=0,frame=0,aim=0,slot=0
        const tire=wheel==='std'?.04:.05
        const rows=Math.ceil(end*48)
        for(let i=0;i<=rows;i++) {
          const t=i/rows
          Assembly.scrub(t)
          const now=PHYS.t,pose=Assembly.active
          controls.update()
          camera.updateMatrixWorld(true)
          for(const o of [joints.lw,joints.rw]){
             const loc=o.getWorldPosition(new THREE.Vector3())
             worst=Math.max(worst,Math.abs(loc.y-tire-PHYS.clearance)*1000)
             const ndc=loc.project(camera)
             aim=Math.max(aim,Math.abs(ndc.x),Math.abs(ndc.y))
          }
          if(i===0||i===rows||i%9===0){
              const actual={}
              beniContainer.updateMatrixWorld(true)
              state.copy(beniContainer.matrixWorld).invert()
              for(const node of groups) actual[node.name]=axes.multiplyMatrices(state,node.matrixWorld).toArray()
              axisTest.push({mode,wheel,t,h:PHYS.l1,b:PHYS.l2,s:PHYS.wheelAngle,actual})
          }
          if(PHYS.clearance>top) {top=PHYS.clearance;frame=t}
          if(Math.abs(PHYS.vx)>vmax) {vmax=Math.abs(PHYS.vx);slot=t}
          slope=Math.max(slope,Math.abs(PHYS.pitch))
          if(!Number.isFinite(PHYS.y+PHYS.x+PHYS.wheelAngle)) throw Error('non-finite pose')
        }
        motions[mode+'/'+wheel]={vmax,end,top,worst,slope,frame,aim,slot}
        resetBeni()
      }
      return {motions,axisTest}
    """)
    out["moving"]=local_deltas(out["motion"].pop("axisTest"))
    out["motion"]=out["motion"]["motions"]
    worst=max(x[0] for x in out["moving"].values())
    print("motion bounds",worst,max(x["worst"] for x in out["motion"].values()),flush=True)
    if worst>.035:raise ValueError({n:v for n,v in out["moving"].items() if v[0]>.035})
    for name,c in out["motion"].items():
        if c["worst"]>.015 or c["aim"]>.92:raise ValueError((name,c))
    assert abs(out["motion"]["jump/std"]["top"]-.25)<.001
    assert abs(out["motion"]["sprint/std"]["vmax"]-8.)<.002 and abs(out["motion"]["sprint/offroad"]["vmax"]-5.)<.002
    for m in ['jump','sprint','recover','fold']:
        c=out["motion"][m+'/std']
        t=c['frame'] if m=='jump' else c['slot'] if m=='sprint' else .39 if m=='recover' else 1.
        snap(m,"()=>{setAction('"+m+"');Assembly.scrub("+str(t)+")}")
    js("resetBeni()")
    if all_views:
        for k in ['front','rear','head','thigh','hub','isp','lens','battery','shin']:
            snap(k,"isolatePreset('"+k+"')")
        snap('isoedge',"()=>{isolatePreset('front'); setCadEdges(true)}")
        snap('section',"()=>{exitIsolate();setCadEdges(false);setSliceAxis('y');setSlicePos(-4)}")
        snap('transparent',"()=>{setSliceAxis('off');presetOpacity(17)}")
        snap('skin',"()=>{presetOpacity(0)}")
        snap('cad',"()=>{presetOpacity(100);setCadEdges(true)}")
        snap('fem',"()=>{setCadEdges(false);setFemMode('1g')}")
        snap('find',"()=>{setFemMode('off');document.getElementById('part-lookup').value='PCB_CPU_U1_Case';Assembly.find();Assembly.readPart(true)}")
        out["search"]=read("return [selectedPartId,isolateMode,document.getElementById('pp-eng-text').textContent]")
        assert out["search"][0]=='PCB_CPU_U1_Case',out["search"]
        read("closePartPopup();exitIsolate();")
        for item in ('street','park','coastal','court','dance'):
            js("setEnv('"+item+"')")
            page.wait_for_function("()=>envLoaded[envMode]===true",timeout=55000)
            snap(item)
        read("setEnv('studio');switchTab('spec')")
        page.wait_for_timeout(340)
        out["images"]=read("""return [...document.querySelectorAll('#view-spec img')].filter(el=>el.complete&&el.naturalWidth===0).map(n=>n.getAttribute('src'))""")
        read("switchTab('3d');resetBeni()")
        snap("return")
    return out

def compare_studio(job,name):
    from PIL import Image
    import numpy as np
    def sample(tag):
        p=Image.open(job/(tag+".png")).convert("RGB")
        ratio=p.width/(p.height+1)
        x=p.width*.5 if ratio<1 else (p.width+316)*.5
        h=p.height*.56 if ratio<1 else p.height
        return np.asarray(p.crop((round(x-h*.27),round(.16*h),round(x+h*.27),round(.85*h))),float)
    a,b=sample("studio"),sample(name)
    original=float(np.mean(np.min(a,2)>145))
    replay=float(np.mean(np.min(b,2)>145))
    err=float(np.mean(np.abs(a-b)))
    metrics=dict(original=original,replay=replay,diff=err)
    print("Return",name,metrics,flush=True)
    if not original>.05 or not (.91<replay/original<1.09) or err>6:raise ValueError(("lost view",metrics))
    return metrics

def click_test(js,snap,page,job):
    def click(name):
        page.locator("#"+name).click(timeout=20000)
    def wait(expr):page.wait_for_function("()=>"+expr,timeout=20000)
    click("env-dance")
    wait("envLoaded.dance===true")
    wait("Math.abs(beniContainer.position.x)>1")
    click("env-studio")
    click("btn-tab-spec")
    click("btn-tab-3d")
    click("btn-reset-beni")
    snap("restored")
    compare_studio(job,"restored")
    click("whl-off")
    click("iso-hub")
    wait("isolateMode==='hub'")
    click("iso-all")
    click("whl-std")
    click("act-jump")
    page.locator("#motion-range").press("End")
    wait("Assembly.active.paused")
    click("motion-toggle")
    wait("!Assembly.active.paused")
    click("btn-reset-beni")
    js("""()=>{
        window.rateSamples=[]
        window.before=0
        const old=Assembly.update
        Assembly.update=dt=>{
            const p=PHYS.headYaw
            const ok=old(dt)
            if(dt>1e-6 && Math.abs(p-PHYS.headYaw)>1e-7)rateSamples.push(Math.abs(p-PHYS.headYaw)/dt)
            return ok
        }
    }""")
    page.locator("#rng-yaw").press("End")
    wait("Math.abs(PHYS.headYaw-1.5*Math.PI)<.0001")
    snap("rightstop")
    page.locator("#rng-yaw").press("Home")
    wait("Math.abs(PHYS.headYaw+1.5*Math.PI)<.0001")
    snap("leftstop")
    result=js("Math.max(...rateSamples)")
    if not 4.99<result<5.001:raise ValueError(("yaw",result))
    click("btn-cam-reset-yaw")
    wait("Math.abs(PHYS.headYaw)<.0001")
    click("btn-reset-cam")
    click("env-studio")
    snap("restore2")
    compare_studio(job,"restore2")
    page.set_viewport_size(dict(width=412,height=882))
    click("btn-reset-cam")
    page.locator(".sidebar-body").evaluate("el=>el.scrollTop=0")
    snap("phone",delay=480)
    click("iso-cpu")
    snap("phone_cpu",delay=400)
    click("iso-all")
    page.locator("#rng-explode").press("End")
    snap("phone_open",delay=420)
    page.locator("#rng-explode").press("Home")
    click("btn-tab-spec")
    snap("phone_spec",delay=300)
    click("btn-tab-3d")
    return dict(yaw_rate=result)

def chapter_check(page,mode,movie):
    import cv2,numpy as np,base64
    sys.path.insert(0,str(ROOT/"cad"))
    from film_edition import MARK,RATE,LENGTH,timecode
    SECONDS=LENGTH/RATE
    location=STAGE.parent
    registry=json.loads((location/"publication.json").read_text("utf8"))
    item=registry[movie.relative_to(ROOT).as_posix()]
    folder=(ROOT/item["source"]).parent
    review=json.loads((folder/"screening.json").read_text("utf8"))
    ref=folder/"reference.npy"
    if item["sha"]!=review["sha256"] or digest(movie)!=item["sha"] or digest(ref)!=review["reference"]:
        raise ValueError("chapter references")
    screens=np.load(ref,mmap_mode="r")
    chapter=page.locator("#film-chapters")
    choices=chapter.locator("option").evaluate_all("els=>els.map(e=>[Number(e.value),e.textContent.trim()])")
    scenes="stand follow step isp pack switch dash flight pinch trail screws whole".split()
    if len(choices)!=len(scenes) or not chapter.is_visible() or not chapter.is_enabled():raise ValueError((mode,choices))
    info=page.evaluate("""()=>{
        film.pause()
        const items=Array.from(document.querySelectorAll('#film-viewer .film-top>*')).map(x=>x.getBoundingClientRect())
        const bar=filmViewer.getBoundingClientRect()
        return [film.duration,items.every((b,i)=>b.left>=bar.left-1&&b.right<=bar.right+1&&(!i||b.left>=items[i-1].right-1)),film.currentSrc]
    }""")
    if not info[1] or abs(info[0]-SECONDS)>.04 or info[2]!=movie.as_uri():raise ValueError((mode,info,movie.as_uri()))
    seeks=[]
    for n in list(range(1,len(choices)))+[0]:
        sec,name=choices[n]
        target=MARK[scenes[n]]
        if abs(target/RATE-sec)>1e-6 or not name.startswith(timecode(target)+"　"):raise ValueError(name)
        chapter.select_option(index=n)
        page.wait_for_function("s=>film.paused && !film.seeking && film.readyState>=2 && film.currentTime>=s && film.currentTime<s+0.04",arg=sec,timeout=12000)
        current,idx,url=page.evaluate("""async()=>{
            await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
            const c=document.createElement('canvas')
            c.width=320
            c.height=180
            const ctx=c.getContext('2d')
            ctx.imageSmoothingQuality='high'
            ctx.drawImage(film,0,0,c.width,c.height)
            return [film.currentTime,filmChapters.selectedIndex,c.toDataURL('image/png').split(',')[1]]
        }""")
        frame=cv2.imdecode(np.frombuffer(base64.b64decode(url),np.uint8),cv2.IMREAD_COLOR)
        raw=screens[target]
        mse=cv2.PSNR(cv2.GaussianBlur(frame,(5,5),1.),cv2.GaussianBlur(raw,(5,5),1.))
        if idx!=n or not 0<=(current*RATE-target)<1 or mse<24:raise ValueError((mode,name,current,idx,mse))
        seeks.append([name,target,current,mse])
    print("chapters",mode,len(seeks),round(min(r[-1] for r in seeks),2),flush=True)
    return seeks

def power_test(js,page,job,mode):
    manifest=json.loads((APP/"assets/models/parts_manifest.json").read_text("utf8"))
    data=manifest["power"]["profile"]
    report=STAGE.parent/"installed_fv.json"
    if digest(report)!=manifest["sources"]["report"]:raise ValueError("incorrect test records")
    reference=json.loads(report.read_text("utf8"))["actuators"]
    box=page.locator("#power-compare")
    box.locator("summary").click(timeout=13000)
    dims=js("""()=>{
        const p=document.querySelector('#power-compare'),r=p.getBoundingClientRect(),u=p.querySelector('table').getBoundingClientRect()
        return [p.open,r.width,u.width,Array.from(p.querySelectorAll('tbody tr')).map(t=>[t.dataset.run,...Array.from(t.cells,e=>e.textContent)])]
    }""")
    if not dims[0] or dims[1]<150 or dims[2]>dims[1]+2 or {r[0] for r in dims[3]}!=set(data):raise ValueError(("current table",dims))
    for key,story,peak,span in dims[3]:
        r=reference[key]
        if not story.strip() or peak!=f'{r["peak_A"]:.2f} A' or span!=f'{r["above_ms"]:.1f} ms':raise ValueError(("current profile",key,peak,span))
    power=json.loads((APP/"assets/models/jump_power.json").read_text("utf8"))
    trial=STAGE.parent/"supply_window.json"
    if digest(trial)!=power["study"] or manifest["sources"]["cad"]!=power["cad"]:raise ValueError("power version")
    snapshot=json.loads(trial.read_text("utf8"))
    body=box.inner_text()
    if not js("""()=>{const panel=document.getElementById('power-compare');return panel.scrollWidth<=panel.clientWidth+1}"""):raise ValueError("power overflow")
    for trace in snapshot["traces"]:
        key=trace["case"]+"_trace"
        if key not in power["profiles"]:continue
        profile=power["profiles"][key]
        if trace["trace"]!=profile["digest"]:raise ValueError("power input")
        for source in trace["cases"]:
            if source["assumption"] not in ("recorded","both"):continue
            s=source["spec"]
            for value in (f'{s["temp"]:g} °C',f'{s["voltage"]:g} V',f'{1000*s["cell"]:g} mΩ',f'{source["recalculated"]["peak_A"]:.2f} A'):
                if value not in body:raise ValueError(("power projection",key,value))
    box.screenshot(path=job/("current_"+mode+".png"))
    box.locator("summary").click()
    return dims

def cover_sample(page,src,mode):
    import cv2,base64,numpy as np
    page.evaluate("()=>{film.pause();film.currentTime=0}")
    page.wait_for_function("()=>film.paused && film.readyState>=2 && !film.seeking && film.currentTime<.002",timeout=20000)
    raw=page.evaluate("""async()=>{
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
        const c=document.createElement('canvas')
        c.width=480
        c.height=270
        c.getContext('2d').drawImage(film,0,0,c.width,c.height)
        return c.toDataURL('image/png').split(',')[1]
    }""")
    decoded=cv2.imdecode(np.frombuffer(base64.b64decode(raw),np.uint8),cv2.IMREAD_COLOR)
    cap=cv2.VideoCapture(str(src))
    try:ok,first=cap.read()
    finally:cap.release()
    if not ok or first.shape!=(1080,1920,3):raise ValueError(("opening frame",src.name))
    ref=cv2.resize(first,(480,270),interpolation=cv2.INTER_AREA)
    error=float(cv2.absdiff(decoded,ref).mean())
    if error>12. or decoded.std()<5.:raise ValueError(("opening mismatch",mode,src.name,error))
    return error

def films(js,page,job):
    from urllib.parse import urlparse
    from urllib.request import url2pathname
    def check_link(uri):
        src=urlparse(uri)
        src=Path(url2pathname(src.path))
        if not src.is_file():raise FileNotFoundError(str(src))
        return src
    items=js("""()=>Array.from(document.querySelectorAll('#assembly-films a,a[data-film]'),el=>[el.href,el.textContent.trim()])""")
    pictures={}
    power={"desktop":power_test(js,page,job,"desktop")}
    seeks={}
    opening={"desktop":{},"phone":{}}
    for url,label in items:
        src=check_link(url)
        if src.suffix==".jpg":
            info=page.evaluate("""async url=>{
                const tile=new Image()
                tile.src=url
                await tile.decode()
                return [tile.naturalWidth,tile.naturalHeight]
            }""",url)
            if not min(info)>500:raise ValueError(src)
            pictures[src.name]=info
    rows=[]
    def run(name,mode,where):
        link=page.locator(where).first
        link.scroll_into_view_if_needed()
        if name=="08-assembly" and mode=="desktop":
            page.screenshot(path=job/"films_index.png")
        link.click(timeout=18000)
        page.wait_for_function("()=>filmViewer.open && film.readyState>=2 && !film.paused && film.currentTime>0.05",timeout=24000)
        initial=js("""()=>[film.currentSrc,film.videoWidth,film.videoHeight,film.duration,document.getElementById("film-name").textContent,document.getElementById("film-file").href]""")
        src=check_link(initial[0])
        if src.stem!=name or not initial[4].strip() or initial[0]!=initial[5] or initial[1]<960:raise ValueError((mode,name,initial))
        if src.parent!=ROOT/"deliveries/modules":raise ValueError(("location",name))
        if name=="beni_video1_teardown":
            seeks[mode]=chapter_check(page,mode,src)
        elif page.locator("#film-chapters").is_visible():raise ValueError(("unexpected chapters",name))
        if initial[1:3]!=[1920,1080]:raise ValueError("resolution")
        opening[mode][name]=cover_sample(page,src,mode)
        seek=.456 if name=="08-assembly" else .746
        page.evaluate("p=>{film.pause();film.currentTime=film.duration*p}",seek)
        page.wait_for_function("()=>film.paused && film.readyState>=2 && !film.seeking")
        state=js("""()=>{
            const r=film.getBoundingClientRect(),f=filmViewer.getBoundingClientRect()
            const c=document.createElement('canvas')
            const t=c.getContext('2d')
            t.drawImage(film,0,0,160,90)
            const data=t.getImageData(0,0,160,90).data
            return [film.currentTime,filmError.hidden,r.width,r.height,f.left,f.top,innerWidth-f.right,innerHeight-f.bottom,Math.max(...data.filter((x,i)=>i%4===1))]
        }""")
        if not state[1] or min(state[4:8])<-.1 or state[-1]<140 or abs(state[0]-initial[3]*seek)>.09:raise ValueError(state)
        page.screenshot(path=job/(name+"_"+mode+".png"))
        js("()=>{film.currentTime=film.duration-.14;return film.play()}")
        page.wait_for_function("()=>film.ended",timeout=15000)
        if mode=="desktop":page.keyboard.press("Escape")
        else:page.locator("#film-close").click(timeout=15000)
        page.wait_for_function("()=>!filmViewer.open && !film.getAttribute('src') && film.paused")
        print("film",name,initial[1:4],mode,flush=True)
        rows.append([mode,name,*initial[1:5],digest(src)])
    movies=sorted({check_link(u).stem for u,l in items if u.endswith(".mp4")})
    if "beni_video1_teardown" not in movies or len(items)<len(movies)+len(pictures)+1:raise ValueError("missing main film")
    if "08-assembly" not in movies or "08-assembly.jpg" not in pictures:raise ValueError("missing assembly pair")
    for name in movies:
        run(name,"desktop",'#assembly-films a[href$="'+name+'.mp4"]')
    page.set_viewport_size(dict(width=412,height=882))
    power["phone"]=power_test(js,page,job,"phone")
    for name in movies:
        run(name,"phone",'#open-feature' if name=="beni_video1_teardown" else 'a[href$="'+name+'.mp4"]')
    page.locator("#rng-explode").press("End",timeout=24000)
    page.wait_for_function("()=>explodeFactor>.99")
    page.locator("#rng-explode").press("Home")
    page.wait_for_function("()=>explodeFactor==0")
    return dict(links=rows,images=pictures,chapters=seeks,profiles=power,cover_delta=opening)

def check(args):
    job=STAGE/args.job
    job.mkdir(exist_ok=True,parents=True)
    index=STAGE/"index.html" if args.review else MAIN
    bundle=STAGE/"models_bundle.js" if args.review else APP/"assets/models/models_bundle.js"
    client=STAGE/"assembly.js" if args.review and (STAGE/"assembly.js").is_file() else APP/"assets/assembly.js"
    errors=[]
    warnings=[]
    shots={}
    review={}
    with sync_playwright() as runner:
        opts=["--enable-webgl","--ignore-gpu-blocklist","--use-angle="+("swiftshader" if args.cpu else "d3d11"),"--enable-unsafe-swiftshader","--enable-gpu","--allow-file-access-from-files"]
        b=runner.chromium.launch(headless=True,args=opts,channel="msedge")
        page=b.new_page(viewport=dict(width=args.width,height=args.height),device_scale_factor=1)
        page.on("pageerror",lambda e:errors.append(str(e)))
        def log(msg):
            if msg.type=="error":
                errors.append(msg.text[:880])
                print("browser error",msg.text[:650],flush=True)
            if msg.type=="warning":warnings.append(msg.text[:132])
        page.on("console",log)
        if args.review:
            source=index.read_text("utf-8").replace("<head>","<head><base href=\""+APP.as_uri()+"/\">").replace('src="assets/models/models_bundle.js"','src="'+bundle.as_uri()+'"')
            source=source.replace('src="assets/assembly.js"','src="'+client.as_uri()+'"')
            if "<base href=" not in source or client.as_uri() not in source:raise ValueError("missing head or assembly")
            (job/"review.html").write_text(source,encoding="utf-8")
            url=(job/"review.html").as_uri()
        else:url=MAIN.as_uri()
        start=time.perf_counter()
        def js(code):return page.evaluate(code)
        def snap(label,code="",delay=180):
            if code:js(code)
            page.wait_for_timeout(delay)
            js("()=>{controls.update();renderFrameOnly()}")
            page.screenshot(path=job/(label+".png"),timeout=70000)
            state=js("window.__BENI_VERIFY__.getState()")
            state["visible"]=js("Assembly.visible")
            state["model"]=js("()=>[beniContainer.position.toArray(),beniContainer.rotation.toArray(),beniRoot.visible,beniContainer.visible,renderer.info.render.triangles,renderer.clippingPlanes.length,camera.aspect]")
            shots[label]=state
            print(label,state["partCount"],state["visible"],state["isolateMode"],state["envMode"],round(time.perf_counter()-start,2),flush=True)
        try:
            page.goto(url,wait_until="domcontentloaded",timeout=100000)
            print("DOM",time.perf_counter()-start,flush=True)
            deadline=time.perf_counter()+88
            while time.perf_counter()<deadline and not errors:
                if js("()=>!!(window.__BENI_VERIFY__ && __BENI_VERIFY__.getState().loaded)") :break
                page.wait_for_timeout(490)
            if errors:raise RuntimeError(errors[:2])
            if not js("__BENI_VERIFY__.getState().loaded"):raise RuntimeError("did not load assembly")
            print(js("()=>[renderer.getContext().getParameter(renderer.getContext().getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL),renderer.info.render.triangles,renderer.info.programs.length]"))
            snap('studio')
            if not args.quick:
                snap("back","()=>{camera.position.set(-.61,.285,.436);controls.update()}")
                snap("mainboard","isolatePreset('cpu')")
                snap("drive","isolatePreset('esc')")
                snap("open","()=>{exitIsolate();setExplode(100)}")
                snap("reassemble","setExplode(0)")
                snap("rugged","setWheelType('offroad')")
            if args.click:review=click_test(js,snap,page,job)
            if args.sweep:
                review=actions(js,snap,page,job,args.all)
                if args.all:review["returned"]=compare_studio(job,"return")
            if args.sweep and args.all and review["images"]:raise ValueError(review["images"])
            if args.films:review["films"]=films(js,page,job)
            if errors:raise RuntimeError(errors[0])
        finally:
            print("ERR",len(errors),str(errors[:2])[:490],"WARN",len(warnings),warnings[:2],flush=True)
            (job/"browser.json").write_text(json.dumps(dict(errors=errors,warnings=warnings[:20],shots=shots,review=review,app=digest(index),pkg=digest(bundle),client=digest(client),review_page=args.review,program=digest(Path(__file__))),indent=2),encoding="utf-8")
            b.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--review",action="store_true")
    p.add_argument("--films",action="store_true")
    p.add_argument("--quick",action="store_true")
    p.add_argument("--click",action="store_true")
    p.add_argument("--sweep",action="store_true")
    p.add_argument("--all",action="store_true")
    p.add_argument("--job",default="ui01")
    p.add_argument("--cpu",action="store_true")
    p.add_argument("--width",type=int,default=1460)
    p.add_argument("--height",type=int,default=904)
    check(p.parse_args())
