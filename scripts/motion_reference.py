from launch_frames import *
sys.path.insert(0,str(ROOT/"cad"))
from assembly_sources import get,sha,dump
G=9.80665
LANDMARKS=[
 (4533,881,709,550,"cruise"),
 (4538,877,731,570,"lower"),
 (4541,881,785,624,"compressed"),
 (4543,883,754,597,"extend"),
 (4544,882,712,548,"drive"),
 (4545,886,648,494,"release"),
 (4546,856,567,422,"air"),
 (4547,783,512,362,"pull"),
 (4549,613,453,291,"tuck"),
 (4553,447,343,182,"tuck"),
 (4556,414,290,130,"crest"),
 (4557,428,281,119,"crest"),
 (4558,449,282,115,"extend"),
 (4561,552,286,121,"extend"),
 (4564,635,366,207,"extend"),
 (4567,734,515,353,"fall"),
 (4569,853,646,481,"fall"),
 (4570,878,701,537,"catch"),
 (4571,881,740,580,"loading"),
 (4573,882,771,609,"compressed"),
 (4575,881,767,609,"rebound"),
 (4578,881,742,590,"rebound"),
 (4581,881,726,580,"rebound"),
 (4585,881,728,571,"settle")]
PULL=[(3251,"park"),(3254,"unlock"),(3257,"rise"),(3260,"over"),(3266,"touch"),(3278,"nose"),(3302,"load"),(3314,"lift"),(3335,"settle")]
def read():
    p=TAPE/"reference"
    ref=get(p/"bounce.json")
    demo=ROOT/ref["source"]
    cap=cv2.VideoCapture(str(demo))
    hz=cap.get(5)
    if abs(hz-ref["fps"])>1e-6:raise ValueError("source")
    marks=[]
    for f,w,b,h,name in LANDMARKS:
        img=cv2.imread(str(p/"bounce"/f"{f:05}.jpg"))
        if img.shape!=(1080,1920,3):raise ValueError(f)
        for z in (w,b,h):
            if z<0 or z>=img.shape[0]:raise ValueError(f)
        marks.append(dict(frame=f,source_s=f/hz,phase=name,tire_bottom_y=w,near_body_sensor_y=b,lens_y=h))
    cap.release()
    dt=(4570-4545)/hz
    spec=dict(source="reference/official/Beni_ZH_V1.1.pdf E.1",concrete_m_s=8,grass_m_s=5,follow_m_s=6,jump_m=.25,step_m=[.10,.20],standing_mm=[166,215,218],stowed_mm=[166,215,165],mass_kg=1.8)
    data=dict(reference=ref["source"],sha256=sha(demo),fps=hz,landmarks=marks,frame_axis="image y down at 1920 x 1080, manual centre and tread estimates, shutter blur. No camera intrinsics, rectification or metre conversion.",
        launch=dict(source=str(launch().relative_to(ROOT)),slow_jump=[938,999],tread_samples_px=[[943,979],[949,795],[955,765],[963,723],[974,766],[985,825],[992,868],[997,922]],sprint=[4604,4637],scope="moving viewpoint, edit timing only"),
        rise=[dict(frame=f,elapsed=(f-PULL[0][0])/hz,phase=key) for f,key in PULL],
        righting=dict(contact=8128,recovered=8182,alternative_side=8326),
        folding=[8884,8926],jump=dict(air_s=dt,uncertainty_s=2./hz,tire_crest=4556,lens_crest=4558,drive_s=(4545-4541)/hz,
        equal_com_release_and_landing_ideal_gain_m=.125*G*dt*dt,compression_s=(4573-4570)/hz),
        spec=spec)
    if not (0<dt<.5 and marks[2]["lens_y"]>marks[0]["lens_y"] and marks[3]["lens_y"]<marks[2]["lens_y"] and
       min(marks,key=lambda a:a["tire_bottom_y"])["frame"]<min(marks,key=lambda a:a["lens_y"])["frame"]):raise ValueError("phases")
    dump(TAPE/"timing.json",data)
    print(data["jump"],flush=True)
if __name__=="__main__":read()
