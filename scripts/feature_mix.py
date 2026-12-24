from pathlib import Path
import sys,subprocess,math,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender"),str(ROOT/"scripts")]
import numpy as np
from scipy.io import wavfile
from scipy import signal,ndimage
from beni_audio import FS,SOURCES,load,db,rms,ramp,capture,verify
from assembly_mix import excerpt,Foley
from feature_field_mix import scene_audio
from feature_timeline import *

BASE=DATA
FIELD_DIR=BASE/"field"
STEP=FS//RATE
LENGTH=STEP*FRAMES
LISTEN=slice(FIELD*STEP,SHOTS["ears"].start*STEP)

def frame(name,local=0.):return SHOTS[name].start+local

def score():
    accents=dict(stand=.6,scale=.38,follow=.78,glass=.65,silicon=.5,isp=.76,x5=1.,keep=.26,pack=.8,switch=.8,belt=1.,gear=.43,attach=1.,dash=1.,flight=.71,swap=.66,trail=1.,recover=.75,inventory=.83,whole=1.,out=1.29)
    cues=[(SHOTS[k].time(),w) for k,w in accents.items()]
    t0=[frame("flight",i) for i in get(BASE/"direction.json")["freeze"]]
    cues.extend([((frame("flight")+91)/RATE,1.12),((frame("dash")+97)/RATE,1.2),((frame("attach")+31)/RATE,.93)])
    dry,t,start=excerpt(SECONDS,cues,1.15)
    if len(t)!=LENGTH or len(dry)!=LENGTH:raise ValueError(len(t))
    dry*=.056/rms(dry)
    u=t*RATE
    fade=ramp(u,0.,16.)*(1.-ramp(u,FRAMES-54.,FRAMES))
    def gate(a,b,c,d):return ramp(u,a,b)*(1.-ramp(u,c,d))
    voice=gate(FIELD-34.,FIELD,frame("pdm",43),frame("isp",21))
    lock=gate(frame("pack",12),frame("pack",25),frame("pack",35),frame("supply",6))
    change=gate(frame("pinch",4),frame("pinch",18),frame("swap",57),frame("trail",9))
    sprint=gate(frame("dash",85),frame("dash",100),frame("dash",146),frame("dash",159))
    hang=gate(frame("flight",32),t0[0],t0[1],frame("flight",96))
    drift=gate(frame("recover",8),frame("recover",16),frame("recover",35),frame("recover",48))
    drop=16.*voice+3.*lock+4.*change+7.2*sprint+9.1*hang+4.*drift
    bed=dry*(fade*10.**(-drop/20.))[:,None]
    sample=dry[LISTEN].copy()
    return bed,sample,start

def location():
    original,details=capture(6*FS,FIELD_DIR)
    v=scene_audio(original,FS)
    def level(z,band):
        a=signal.sosfilt(signal.butter(3,band,btype="bandpass",fs=FS,output="sos"),z.T)
        return rms(a[:,-60000:])
    balance={k:db(level(v,b),level(original,b)) for k,b in (("foot",(40,230)),("whistle",(1400,3400)))}
    if abs(balance["foot"])>.08 or balance["whistle"]>-10.:raise ValueError(balance)
    details["edit"]=balance
    a=get(FIELD_DIR/"run.json")
    contacts=get(BASE/"direction.json")["cues"]
    if details["aac_sha"]!=a["acoustics"]["actual_file"]:raise ValueError("capture checksum")
    if len(contacts)!=len(a["acoustics"]["peak_s"]):raise ValueError("events")
    meta=[]
    for j,p,e in zip(contacts,a["acoustics"]["peak_s"],a["acoustics"]["emitted_s"]):
        dt=e-(j-FIELD)/RATE
        if abs(dt)>.5/RATE or p<e:raise ValueError((j,p,e))
        meta.append(dict(frame=j,emitted_error_ms=dt*1000.,arrival_ms=1000.*(p-e)))
    out=np.zeros((LENGTH,2))
    top=LISTEN.stop-LISTEN.start
    out[LISTEN]=v[:top]
    replay=signal.resample_poly(v[top:],2,1,axis=0)
    n=len(replay)
    replay*=1.-ramp(np.arange(n),n-STEP*6,n)[:,None]
    k=LISTEN.stop
    out[k:k+n]=replay
    a0=84*STEP
    n=SHOTS["pdm"].frames*STEP
    env=ramp(np.arange(n),0.,3.*STEP)*(1.-ramp(np.arange(n),n-STEP*6,n))
    k=SHOTS["pdm"].start*STEP
    out[k:k+n]=v[a0:a0+n]*(.684*env)[:,None]
    return out,details,meta

def mapped(samples,x):
    return np.interp(x,np.arange(len(samples)),np.asarray(samples,dtype=float))

def actuator_angles(q):
    from feature_linkage import STAND_HIP,STAND_KNEE,RATIO,DRIVE
    from module_transmission import closure
    h,k=q[3],q[4]
    return dict(motor_hip=(h-STAND_HIP)*DRIVE.ratio,motor_knee=(k-STAND_KNEE)*RATIO,
                compression=closure(k).compression,spin=q[5]-q[2]-h-k+STAND_HIP+STAND_KNEE)

def actuators():
    import feature_train as train
    supplied=get(BASE/"drive.json")["sequence"]
    result={}
    for name,frames in supplied.items():
        group=[]
        for j,src in enumerate(frames):
            if src["local"]!=j or src["group"]!=name:raise ValueError(("drive time",j))
            for k,v in actuator_angles(src["q"]).items():
                if abs(v-src[k])>1.e-6:raise ValueError(("motor convention",name,j,k))
            sample=train.profile(SHOTS[name].start+j-train.FIRST)
            if sample["name"]!=name or sample["local"]!=j or sample["clock"]!=src["time"]:raise ValueError(("drive edit",name,j))
            group.append(dict(frame=frame(name,j),**actuator_angles(sample["q"])))
        result[name]=group
    return result

def sync_motion(tracks,picture):
    for name,series in tracks.items():
        if len(series)!=SHOTS[name].frames:raise ValueError(("actuator length",name))
        for j,angles in enumerate(series):
            r=picture[(name,j)]
            if r["scene"]!=name or r["index"]!=j or angles["frame"]!=frame(name,j):raise ValueError(("motor order",name,j))
            shot=actuator_angles(r["q"])
            if abs(r["compression"]-shot["compression"])>1.e-5:raise ValueError(("spring",j))
            for key,value in shot.items():
                if abs(value-angles[key])>1.e-6:raise ValueError(("actuator sync",name,j,key))

def verify_motors(tracks,picture):
    from copy import deepcopy
    sync_motion(tracks,picture)
    bad=deepcopy(tracks)
    bad["hub"][37]["spin"]=bad["hub"][36]["spin"]
    if bad==tracks:raise ValueError("static control")
    try:sync_motion(bad,picture)
    except ValueError as e:
        if e.args[0]!=("actuator sync","hub",37,"spin"):raise
    else:raise ValueError("motor sound drift")

def roads(fx,drive):
    record=get(BASE/"road.json")["shots"]
    hits=[]
    def struck(at,pitch,gain,pan,material):
        t=np.arange(round(.471*FS))/FS
        env=(1.-np.exp(-t/.00072))*np.exp(-t/(.052 if material=="rubber" else .031))
        q=math.tau*pitch*(t+.006*(1.-np.exp(-t/.009)))
        body=.64*np.sin(q)+.232*np.sin(1.623*q)+.123*np.sin(3.23*q)
        contact=env*(body+.23*fx.texture(len(t),(122,521)))+env**2*.128*fx.texture(len(t),(617,3717))
        fx.add(gain*contact,at/RATE,pan,material)
        hits.append([at,material])
    def moving(name,rows,first=0,kind="road"):
        n=len(rows)
        if SHOTS[name].frames!=n:raise ValueError(name)
        u=np.arange(n*STEP)/STEP
        def speed(path):
            return abs(mapped(ndimage.gaussian_filter1d(np.gradient(path)*RATE,.66),u))
        if kind=="road":
            a=speed([z["q"][3] for z in rows])
            b=speed([z["q"][4] for z in rows])
            head=speed([z["head"] for z in rows])
            spin=speed([np.mean(z["spin"]) for z in rows])
            if spin.max()>540.:raise ValueError((name,spin.max()))
            grip=mapped([float(min(r["bottom"])<.2) for r in rows],u)
            r=a+.71*b+.43*head
            pitch=113.+330.*np.minimum(1.,r/8.)
            motor=np.minimum((r/7.)**.65,1.37)
            surface=(np.minimum(spin/198.,1.)**.57)*grip
            grain=fx.texture(len(u),(105,632))+.33*fx.texture(len(u),(718,4255))
            poles=np.cumsum(53.*spin/FS)
            sound=(.021 if name!="trail" else .027)*surface*(grain+.41*np.sin(poles))
        else:
            rot=dict(switch="motor_hip",belt="motor_hip",gear="motor_knee",spring="compression",hub="spin")[name]
            quantity=np.array([r[rot] for r in rows])
            turn_rate=speed(quantity)
            r=turn_rate/max(float(np.quantile(turn_rate,.928)),.01)
            pitch=137.+np.minimum(1.,r)*197.
            motor=np.minimum(r**.71,1.2)
            cyclic=mapped(quantity,u)
            freq={"belt":16.,"gear":19.,"spring":2.1,"hub":14.,"switch":4.}[name]
            sound=.006*motor*np.sin(cyclic*freq)
        ph=np.cumsum(math.tau*pitch/FS)
        tone=.009*np.sin(ph)+.0039*np.sin(ph*2.006)
        servo=motor*(.0106*fx.texture(len(u),(385.,1961.))+tone)
        gate=ramp(u,first,first+1.8)*(1.-ramp(u,n-1.96,n))
        fx.add((servo+sound)*gate,SHOTS[name].time(),.126,kind)
    for name,doc in record.items():moving(name,doc["sequence"])
    for name,series in drive.items():moving(name,series,15 if name=="switch" else 0,"actuator")
    for name in ["stand","recover"]:
        rows=record[name]["sequence"]
        d=get(AS_BUILT/(rows[0]["source"]+".json"))
        for v in d["events"][1:]:
            if v["time"]>=rows[-1]["local_s"]-.002:continue
            at=np.interp(v["time"],[r["local_s"] for r in rows],np.arange(len(rows)))
            rubber=v["support"]=="wheel"
            struck(frame(name,float(at)),113. if rubber else 173.,.163 if rubber else .208,.09,"rubber" if rubber else "shell")
    t=record["flight"]["sequence"]
    lift,_,land,_=t[0]["flight"]
    for x,y in [(lift,0),(land,1)]:
        pos=frame("flight",float(np.interp(x,[z["clock_s"] for z in t],np.arange(len(t)))))
        if y:
            struck(pos,86.,.345,.118,"rubber")
            struck(pos+1.51,198.,.11,.086,"bump")
        else:
            struck(pos-1.21,213.,.129,.18,"spring")
            fx.glide((pos-2.)/RATE,(pos+4.)/RATE,.06,.41,.021,(142,1115))
    return hits

def transitions(fx):
    def gl(name,a,b,p,q,level,band):
        fx.glide(frame(name,a)/RATE,frame(name,b)/RATE,p,q,level,band)
    def click(name,f,pos,power,freq,length=.024,weight=.6):
        fx.click(frame(name,f)/RATE,pos,power,freq,length,weight)
    click("stand",6.,.14,.065,410.)
    click("stand",47.,.16,.074,280.,.032)
    gl("scale",22.,42.,-.2,.24,.013,(175,1288))
    gl("follow",1.,28.,.17,.29,.005,(226,623))
    gl("window",13.,33.,.29,-.05,.011,(116,833))
    gl("glass",25.,41.,-.2,.41,.0067,(460,2223))
    click("silicon",5.,.17,.036,1652.,.014,.21)
    gl("x5",2.,22.,.07,.37,.011,(161,813))
    click("keep",6.,.19,.118,724.)
    click("keep",18.,.1,.124,1258.,.018)
    gl("keep",17.,39.,.17,-.23,.0134,(465,2332))
    gl("yaw",1.,41.,-.22,.32,.014,(292,1227))
    for v in (.27,-.17):click("pack",8.7+.44*v,v,.127,689.+153.*v)
    gl("pack",10.,34.,.16,-.46,.023,(113,816))
    click("pack",27.4,-.23,.077,402.,.032)
    for i in [3.1,5.8,7.,9.6]:click("supply",i,.06,.049,746.+39.*i,.021)
    gl("supply",5.,24.,.14,-.18,.017,(200,956))
    click("socket",24.,.06,.127,1357.,.017)
    click("socket",26.3,.12,.086,989.,.016)
    gl("switch",0.,14.,-.24,.44,.021,(96,656))
    gl("gear",1.,7.,.14,-.18,.011,(226,803))
    gl("spring",29.,49.,-.07,.31,.016,(206,720))
    gl("attach",0.,29.,-.42,.19,.021,(119,510))
    click("attach",18.,.24,.107,491.,.031)
    click("attach",27.6,.07,.162,355.,.03,.42)
    gl("dash",89.,102.,-.1,.39,.036,(136,1316))
    gl("dash",102.,142.,-.21,.16,.005,(103,433))
    gl("dash",142.,154.,-.35,.29,.029,(187,1471))
    gl("flight",35.,43.,-.17,.37,.017,(156,946))
    gl("flight",42.,84.,-.21,.33,.004,(91,356))
    gl("flight",83.,91.,-.23,.29,.022,(147,1386))
    for n in (0.,.69):click("pinch",27.+n,.18-.16*n,.116,972.-n*261.,.018)
    gl("pinch",28.,51.,.07,-.38,.022,(262,867))
    gl("swap",12.,36.,.39,-.34,.019,(112,659))
    gl("swap",37.,53.,-.43,.16,.020,(118,840))
    click("swap",52.2,.14,.166,453.)
    click("swap",61.8,.03,.114,818.,.018)
    gl("screws",8.,33.,.07,.28,.0091,(324,1631))
    gl("inventory",6.,58.,.12,-.1,.017,(68,773))
    gl("whole",1.,54.,-.54,.16,.027,(75,912))
    gl("whole",9.,64.,.63,-.28,.021,(125,731))
    record=get(BASE/"return.json")["frames"]
    phase=[r["phase"] for r in record]
    for q,p,w,f in [(.76,.27,.069,717.),(.66,-.31,.083,711.),(.591,.33,.076,488.),(.464,-.34,.142,354.),(.413,.4,.086,323.),(.316,.11,.072,967.),(.204,-.22,.118,503.),(.061,.03,.189,303.)]:
        tick=float(np.interp(-q,-np.array(phase),np.arange(len(phase))))
        click("whole",tick,p,w,f,.031,.52)

def provenance():
    items=[Path(__file__),ROOT/"scripts/feature_field_mix.py",ROOT/"scripts/assembly_mix.py",ROOT/"scripts/beni_audio.py",ROOT/"cad/feature_timeline.py",ROOT/"cad/feature_train.py",ROOT/"cad/assembly_service.py",ROOT/"cad/feature_linkage.py",ROOT/"cad/module_transmission.py",ROOT/"cad/rig_motion.py",ROOT/"cad/axis_ratio.py",ROOT/"cad/kinematics.py",BASE/"program.json",BASE/"road.json",BASE/"direction.json",BASE/"drive.json",BASE/"return.json",FIELD_DIR/"run.json",FIELD_DIR/"capture.json",FIELD_DIR/"spatial.npz",SOURCES/"tracks_analysis.json",SOURCES/"spec.wav",SOURCES/"run1236.wav"]
    return {p.relative_to(ROOT).as_posix():sha(p) for p in items}

def test(q,ref,background,steps):
    e=q[LISTEN]
    sample=verify(e,ref,background,steps)
    if not all(sample["checks"].values()):raise ValueError(sample)
    results={}
    for name,f,flag in [("missing",background,"audible_steps"),("full_music",ref+steps,"duck"),("late",background+np.roll(steps,4*STEP,axis=0),"matches_mix")]:
        bad=verify(f,ref,background,steps)
        if bad["checks"][flag] or np.array_equal(f,e):raise ValueError(name)
        results[name]=bad[flag if flag in bad else {"audible_steps":"projected_footsteps","duck":"music_drop_db","matches_mix":"microphone_mix_error_db"}[flag]]
    return dict(voice=sample,controls=results)

def build():
    bed,ref,start=score()
    footsteps,info,cues=location()
    fx=Foley(LENGTH,173367)
    motors=actuators()
    hits=roads(fx,motors)
    transitions(fx)
    if np.max(abs(fx.layers[LISTEN]))>1.e-7:raise ValueError("masked field")
    fx.layers[LISTEN]=0.
    combined=bed+fx.layers+footsteps
    scale=min(1.,.8/np.abs(combined).max())
    combined*=scale
    if not np.isfinite(combined).all() or combined.shape!=(LENGTH,2):raise ValueError("invalid audio")
    target=BASE/"inside.wav"
    wavfile.write(target,FS,np.rint(combined*32767.).astype("<i2"))
    ref*=scale
    snippet=bed[LISTEN]*scale
    focus=footsteps[LISTEN]*scale
    stats=test(combined,ref,snippet,focus)
    np.savez(BASE/"focus.npz",dry=ref,quiet=snippet,foot=focus)
    data=get(SOURCES/"tracks_analysis.json")["spec"]
    post=slice(round(frame("isp",25)*STEP),round(frame("x5",31)*STEP))
    props=dict(sha=sha(target),reference=sha(BASE/"focus.npz"),inputs=provenance(),music=data["title"],artist=data["author"],source=data["url"],usage="https://mixkit.co/license/",steps="https://assets.mixkit.co/active_storage/sfx/1236/1236.wav",capture=info["aac_sha"],timbre_db=info["edit"],field_scope=info["scope"],in_s=start,seconds=SECONDS,rate=FS,frames=FRAMES,contacts=cues,stereo_rms=[db(rms(c)) for c in combined.T],music_rms_db=db(rms(bed)*scale),post_rms_db=db(rms(bed[post])*scale),transients_rms_db=db(rms(fx.layers)*scale),rms_db=db(rms(combined)),peak_db=db(np.max(np.abs(combined))),events=fx.events,hits=hits,audit=stats,motors=motors)
    dump(BASE/"sound.json",props)
    print(data["title"],start,len(hits),props["rms_db"],props["peak_db"],stats,flush=True)

def decoded(movie):
    f=get(BASE/"sound.json")
    wav=BASE/"inside.wav"
    if (f["sha"]!=sha(wav) or f["reference"]!=sha(BASE/"focus.npz") or f["inputs"]!=provenance()):raise ValueError("picture lock or track changed")
    fs,d=wavfile.read(wav)
    raw=d.astype("f4")/32768.
    cmd=["ffmpeg","-loglevel","error","-i",str(movie),"-map","0:a:0","-f","f32le","-ac","2","-ar",str(FS),"pipe:1"]
    q=np.frombuffer(subprocess.check_output(cmd),dtype="<f4").reshape((-1,2))
    if not 0<=len(q)-len(raw)<1024 or fs!=FS:raise ValueError((q.shape,d.shape))
    q=q[:len(raw)]
    snr=db(rms(raw),rms(q-raw))
    channels=[db(rms(a),rms(a-b)) for a,b in zip(raw.T,q.T)]
    peak=db(np.max(np.abs(q)))
    if snr<21. or peak>-.8 or min(channels)<21.:raise ValueError((snr,peak,channels))
    with np.load(BASE/"focus.npz") as samples:
        verify_voice=test(q,samples["dry"],samples["quiet"],samples["foot"])
    item="sound_readback.json" if Path(movie).suffix==".mp4" else "preflight.json"
    if f["motors"]!=actuators():raise ValueError("motor profile")
    if item=="sound_readback.json":
        from feature_master import piece
        picture={}
        for name in f["motors"]:
            track=SHOTS[name]
            file=piece(track.start,track.end)
            rows=get(file.with_suffix(".json"))
            if rows["output"]!=sha(file):raise ValueError("motor picture")
            for j,v in enumerate(rows["frames"]):
                if v["frame"]!=track.start+j:raise ValueError("motor timing")
                picture[name,j]=v["motion"]
        verify_motors(f["motors"],picture)
    dump(BASE/item,dict(difference_db=-snr,peak_db=peak,sha=sha(movie),seconds=len(q)/FS,channel_snr_db=channels,location=verify_voice,angles=sum(len(part) for part in f["motors"].values()),mix=sha(BASE/"sound.json")))
    print("Decoded",len(q),snr,peak,channels,verify_voice["voice"],flush=True)

if __name__=="__main__":
    build()
    probe=BASE/"inside.m4a"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",str(BASE/"inside.wav"),"-c:a","aac","-b:a","288k",str(probe)],check=True)
    decoded(probe)
