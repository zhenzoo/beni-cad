from feature_timeline import *
import math
CHAPTERS=[
    ("stand","scale","*Beni*","双轮相机机器人"),
    ("follow","window","In *sight*","锁定跑者"),
    ("glass","silicon","Through the *lens*","主摄光路"),
    ("depth","depth","Stereo *vision*","双目感知"),
    ("step","ears","Footsteps","脚步由远及近"),
    ("pdm","pdm","Sound *capture*","三麦拾音"),
    ("isp","x5","Image to *motion*","影像处理与跟随"),
    ("keep","keep","Record","影像存储"),
    ("yaw","yaw","Keep *in frame*","云台跟随"),
    ("pack","supply","Onboard *power*","电池与配电"),
    ("socket","switch","Motor *control*","电机驱动"),
    ("belt","gear","Inside the *leg*","轮腿传动"),
    ("spring","hub","Spring to *wheel*","连杆与轮毂"),
    ("attach","attach","Ready to *roll*","轮腿复装"),
    ("dash","dash","Sprint","硬地冲刺"),
    ("flight","flight","In the *air*","腾空"),
    ("pinch","swap","Change *wheels*","快拆换轮"),
    ("trail","trail","All *terrain*","越野轮"),
    ("recover","recover","Back *upright*","倒地复位"),
    ("screws","screws","Fasteners","紧固件"),
    ("inventory","inventory","Parts *laid out*","整机分解"),
    ("whole","whole","Reassembly","复装"),
    ("out","out","*Beni*","双轮相机机器人")]
ANCHORS={
    "follow":["Head_Yaw_Rim"],
    "window":["Head_Prime_Window"],
    "glass":["Head_Prime_Glass_4"],
    "silicon":["PCB_Sensor_U1_Pixel"],
    "depth":["Stereo_Cover_Glass_Right","Stereo_Cover_Glass_Left"],
    "ears":["Head_Mic1_Inlet","Head_Mic2_Inlet","Head_Mic3_Inlet"],
    "pdm":["PCB_Mic1_U1_Diaphragm"],
    "isp":["PCB_ISP_U1_Case"],
    "x5":["PCB_CPU_U1_Case"],
    "keep":["Head_MicroSD_Card"],
    "yaw":["Head_Yaw_Winding_01"],
    "pack":["Cell_1_Wrap"],
    "supply":["PDB_U1"],
    "socket":["PDB_Port_L_HIP_Latch","PDB_Port_L_KNEE_Latch"],
    "switch":["Hip_ESC_Q1_Right","Hip_ESC_Q2_Right"],
    "belt":["Hip_Pinion_Right","Hip_Driven_Pulley_Right"],
    "gear":["Knee_Planet1_Right"],
    "spring":["Knee_Spring_Suspension_Right"],
    "hub":["Wheel_Hub_Motor_Core_Right"],
    "attach":["Thigh_Hip_Cup_Right"],
    "pinch":["Wheel_Standard_Grip_A_Right","Wheel_Standard_Grip_B_Right"],
    "swap":["Wheel_OffRoad_Tread_Right"]}
def chapter(index):
    value,=[r for r in CHAPTERS if SHOTS[r[0]].start<=index<SHOTS[r[1]].end]
    a,b,en,cn=value
    return SHOTS[a].start,SHOTS[b].end,en,cn
def prove():
    pieces={p["id"]:p for p in get(MASTER)["parts"]}
    assert len(pieces)==get(MASTER)["part_count"]
    checks={}
    for k,v in ANCHORS.items():
        checks[k]=[pieces[p]["motion"] for p in v]
        assert k in SHOTS
    for i in range(FRAMES):
        a,b,en,cn=chapter(i)
        if b-a<40 or not (a<=i<b):raise ValueError((i,a,b))
    road=get(DATA/"road.json")
    flight=road["shots"]["flight"]["sequence"]
    dash=road["shots"]["dash"]["sequence"]
    if abs(max(r["speed"] for r in dash)-8.)>.001:raise ValueError("sprint")
    air=[r["local"] for r in flight if r["air"]]
    frozen=[n for n,r in enumerate(flight) if abs(r["clock_s"]-flight[39]["clock_s"])<1.e-6]
    assert frozen==list(range(39,87)) and min(air)<39 and max(air)>86
    assert max(abs(flight[i]["clock_s"]-flight[i-1]["clock_s"]-1./RATE) for i in air if i not in frozen)<.0001
    run=get(DATA/"field/run.json")["acoustics"]
    steps=[FIELD+int(round(t*RATE)) for t in run["emitted_s"]]
    assert min(steps)>=SHOTS["step"].start and max(steps)<SHOTS["step"].end
    assert abs(run["velocity_m_s"]-2.74)<.01
    assert [x-steps[0] for x in steps]==[c-run["clock"][0] for c in run["clock"]]
    bundle=get(AS_BUILT/"installed_fv.json")
    routes=dict(image="image.D0+",isp="isp.+",transmission="transmit.right",hip="foc_8323_right.U.control",knee="foc_knee_right.V.out1",wheel="wheel_right.W.control",microphone="Mic1.U1.data")
    for section,r in routes.items():
        if not len(bundle["paths"][r]):raise ValueError((section,r))
    print("edit",FRAMES,len(CHAPTERS),"anchors",sum(map(len,checks.values())),"footfalls",steps,"apex",frozen[0],frozen[-1])
    dump(DATA/"direction.json",dict(program=sha(DATA/"program.json"),shot=sha(Path(__file__)),engineering=sha(AS_BUILT/"installed_fv.json"),timeline=sha(ROOT/"cad/feature_timeline.py"),
        titles=CHAPTERS,tracking=checks,cues=steps,paths=routes,freeze=frozen,air=air))
if __name__=="__main__":prove()
