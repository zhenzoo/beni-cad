from feature_letters import *
from feature_titles import parts

def graph(name):
    return [DATA/"road.json",ROOT/"cad/rig_motion.py",ROOT/"cad/belt_motion.py",ROOT/"cad/wheel_motion.py"]

def draw(h,r,name,j,a,tip,group):
    pieces=parts()
    def d(k):return pieces[k]["detail"]
    anchor=ANCHORS[name][0]
    if name=="switch":
        if len({d(p)["label"] for p in ANCHORS[name]})!=1:raise ValueError("bridge channel")
        group("Power stage","髋驱功率级",d(anchor)["label"],693,20,43,duo=True,opacity=ease(j,17,22))
    elif name=="belt":
        small,big=[d(k)["count"] for k in ANCHORS[name]]
        group("Timing belt","髋关节同步带",f"{small} 齿  /  {big} 齿",710,4,35,second=r.get("rim"))
    elif name=="gear":
        planets=[d(k)["teeth"] for k in pieces if k.startswith("Knee_Planet") and k.endswith("_Right") and "teeth" in d(k)]
        if len(set(planets))!=1:raise ValueError("planets")
        group("Planet gears","膝部行星轮",f"{len(planets)} 颗  ·  单轮 {planets[0]} 齿",715,2)
    elif name=="spring":
        group("Pushrod","推杆与弹簧",f'压缩量  {r["compression"]:4.1f} mm',695,3,38,extra=r.get("spring_tip"),opacity=1.-ease(j,35.,45.))
    elif name=="hub":
        poles=d("Wheel_Hub_Rotor_Magnets_Right")["count"]
        coils=d(anchor)["coils"]
        group("Wheel drive","轮毂驱动板",d("Wheel_ESC_U1_Right")["label"],467,2,19,opacity=1.-ease(j,18.,25.),extra=r["chip"])
        if j>=24:
            group("Hub motor","轮毂电机",f"{coils} 槽  /  {poles} 极",702,30,48,opacity=ease(j,24.,31.),extra=r["motor"])
    elif name=="attach":
        group("Hip joint","髋轴复装","轴承  /  法兰",711,6,42)
    elif name=="pinch":
        grips=[d(k)["signed_unlock_deg"] for k in ANCHORS[name]]
        if grips[0]!=-grips[1]:raise ValueError("lever ratio")
        group("Quick release","对捏解锁",f'{len(grips)} 枚拨片',712,2,36,duo=True)
    elif name=="swap":
        standard=d("Wheel_Standard_Tread_Right")["nominal_diameter_mm"]
        rough=d(anchor)["nominal_diameter_mm"]
        group("Off-road tyre","标准轮换越野轮",f"Ø{standard}  →  Ø{rough} mm",707,29)
    else:raise KeyError(name)
