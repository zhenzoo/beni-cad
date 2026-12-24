from trail_drive import *
from trail_contact import groups, pieces
from feature_load_path import identify

AT = 19
HANG = 33
ROLL = 24
CARRY = 14
RESET = 90
FIRST = N+AT
LAST = FIRST+HANG
REST = LAST+ROLL
HIT = REST+CARRY
HOME = HIT+RESET


def curb_data(trial):
    folder = REV/trial
    info = get(folder/"route.json")
    trace = folder/"curb_trace.npz"
    measurement = folder/"curb_trace.json"
    report = get(measurement)
    if sha(trace)!=info["trace"] or sha(measurement)!=info["report"]:
        raise ArithmeticError("trace")
    failures = identify(report,info["apex_m"]-.0002)
    if failures or info["failures"] or info["step_m"]!=STEP/1000.:
        raise ArithmeticError(("flight",failures,info["failures"]))
    if info["tire"]!="offroad" or abs(info["mass"]-groups("offroad")[1]*.001)>1.e-8:
        raise ArithmeticError("payload")
    with np.load(trace) as z:
        time = z["t"]
        interp = CubicHermiteSpline(time,z["q"].T,z["v"].T)
    timing = report["time_s"]
    ramp = PchipInterpolator([N,FIRST,LAST,REST],[0.,timing["lift"],timing["land"],time[-1]])
    return interp,ramp,info


def follow_camera(j):
    return route(j,[
        (N-1,shot(-92.7,6.,94.,358.,84.,1037.)),
        (N,shot(-93.,6.,94.,361.,84.,1032.)),
        (FIRST-3,shot(-99.,6.,142.,435.,90.,976.,539.)),
        (FIRST+13,shot(-98.,6.,188.,508.,99.,1033.,540.)),
        (LAST-2,shot(-94.,5.,190.,497.,104.,1104.)),
        (LAST+14,shot(-89.,7.,154.,398.,96.,1135.)),
        (REST-2,shot(-94.,7.,169.,345.,85.,1077.)),
        (HIT+2,shot(-98.,9.,180.,336.,84.,1088.)),
        (HIT+24,shot(-104.,12.,172.,381.,79.,1237.,521.,-22.)),
        (HIT+40,shot(-100.,13.,174.,354.,80.,1233.,521.,-27.)),
        (HIT+65,shot(-92.,8.,188.,349.,88.,1132.)),
        (HOME,shot(-90.,6.,189.,330.,97.,1154.)),
        (HOME+37,shot(-89.,7.,189.,316.,97.,1152.))])


def seating(q,floor=STEP):
    a = np.array(q,copy=True)
    ground = contacts(a,"offroad")[0]
    a[1] += .001*(floor-float(min(ground)))
    return a


@lru_cache(None)
def rubber():
    from assembly_sources import WORK
    lookup = {r["id"]:r for r in get(ROOT/"web/assets/models/parts_manifest.json")["parts"]}
    result = {}
    for side,label in ((1,"Left"),(-1,"Right")):
        part = lookup["Wheel_OffRoad_Tread_"+label]
        path = WORK/part["document"]/"assembly.npz"
        with np.load(path) as src:
            points = src[part["prefix"]+"v"].astype("f8")
        result[side] = points,path
    return result


def edge_clearance(row,lip):
    base,transforms = pose(row)
    gap = []
    for side,(points,path) in rubber().items():
        world = base@transforms[side]["wheel"]
        x = points@world[0,:3]+world[0,3]+row["xy"][0]
        z = points@world[2,:3]+world[2,3]
        gap.append(float(np.min(z-np.where(x>lip,STEP,0.))))
    return gap


def movie(trial):
    trajectory,clock,info = curb_data(trial)
    signal = info["entry_speed_mps"]
    rows = uneven(signal)
    framing = [(0,View(**rows[0]["view"])),
               (22,shot(-62.,8.,114.,337.,74.,1156.)),
               (51,shot(-75.,6.,111.,309.,86.,1134.)),
               (76,shot(-101.,9.,115.,329.,80.,1146.)),
               (100,shot(-113.,19.,107.,352.,78.,1150.)),
               (120,shot(-83.,12.,111.,327.,88.,1186.)),
               (143,View(**rows[143]["view"]))]
    for i in range(144):
        rows[i]["view"] = vars(route(i,framing))
    end = trajectory(0.)
    for i,row in enumerate(rows[-16:]):
        q = row["q"]
        u = ease(i,0,15)
        q[3:5] = (np.array(q[3:5])*(1.-u)+end[3:5]*u).tolist()
        row["base"] = pose(row)[0][:3,3].tolist()
        row["cog"] = center(row).tolist()
        pads,front,rear = contacts(q,row["tire"])
        row["outer"] = [rear,front]
        row["contact"] = [float(p-row["ground"]) for p in pads[:3]]+[min(row["bottom"])]
    phase = rows[-1]["q"][-1]-end[-1]
    lip = LEVEL+info["contact_x_m"]*1000.
    for j in range(N+1,REST+1):
        seconds = float(clock(j))
        q = trajectory(seconds)
        v = trajectory(seconds,1)
        q[0] += LEVEL*.001
        q[5] += phase
        floor = 0. if 1000.*q[0]<lip else STEP
        if j<=FIRST or j>=LAST:
            q = seating(q,floor)
        row = vehicle(q,v[0],"clear",j,floor,FIRST<j<LAST)
        if abs(row["xy"][0]-lip)<RADIUS+1.:
            row["plane_gap"] = row["bottom"]
            row["bottom"] = edge_clearance(row,lip)
        row.update(view=vars(follow_camera(j)),source=trial,clock_s=seconds)
        rows.append(row)
    finish = np.array(rows[-1]["q"])
    speed = float(rows[-1]["speed"])
    duration = .192
    slow = .633
    for j in range(1,CARRY+1):
        x = j/CARRY
        q = finish.copy()
        run = duration*(x*speed+(slow-speed)*(x*x*x-.5*x**4))
        q[0] += run
        q[5] -= run/.05
        u = ease(j,0,CARRY)
        q[3:5] += u*(np.array(road_sample()["recover"]["sequence"][0]["q"][3:5])-finish[3:5])
        row = vehicle(seating(q),speed+(slow-speed)*u,"approach",j+REST,STEP)
        row.update(view=vars(follow_camera(REST+j)),clock_s=duration*x,source="coast")
        rows.append(row)
    anchor = rows[-1]["q"]
    wall = rows[-1]["outer"][1]
    original_track = sample("contact03c")
    t = original_track["t"]
    curve = CubicHermiteSpline(t,original_track["q"].T,original_track["v"].T)
    start = curve(.091)
    timeline = PchipInterpolator([0.,8.,23.,32.,42.,52.,72.,RESET],[.091,.25,.636,.829,1.075,1.285,1.758,2.18])
    for j in range(1,RESET+38):
        ts = float(timeline(min(j,RESET)))
        q = curve(ts)
        q[0] += anchor[0]-start[0]
        q[5] += anchor[5]-start[5]
        q = seating(q)
        observed = contacts(q,"offroad")[1]
        stop = max(0.,observed-wall)
        if stop>15.:
            raise ArithmeticError(("obstacle constraint",j,stop))
        q[0] -= (stop+.023*ease(j,0,4))*.001
        speed = float(curve(ts,1)[0]) if j<RESET else 0.
        row = vehicle(q,speed,"restore",HIT+j,STEP)
        row.update(view=vars(follow_camera(HIT+j)),clock_s=ts,source="contact03c",correction=stop)
        row["head"] = float(math.radians(-28.*ease(j,RESET-2,RESET+17)+10.*ease(j,RESET+16,RESET+34)))
        if row["head"]!=0.:
            row.pop("cog")
        rows.append(row)
    for i,r in enumerate(rows):
        if r["local"]!=i:
            raise ArithmeticError("ordering")
        r.update(wall=wall,lip=lip,clearance=wall-r["outer"][1])
    return rows


def obstacle(rows):
    if not (rows[HIT]["clearance"]<.001 and min(r["clearance"] for r in rows)>=-.002):
        raise ArithmeticError("wall overlap or no contact")
    if not (all(r["clearance"]>0. for r in rows[:HIT]) and rows[HIT]["speed"]>.2):
        raise ArithmeticError("approach")
    if not (rows[HIT+28]["q"][2]>2. and max(abs(v["q"][2]) for v in rows[HOME:])<.005):
        raise ArithmeticError("recovery")
    if not all(min(r["contact"])>-.09 for r in rows[N:]):
        raise ArithmeticError("under floor")
    if any(abs(min(r["contact"]))>.065 for r in rows[N:] if not r["air"]):
        raise ArithmeticError("unsupported")
    if any(r["xy"][0]<a["xy"][0]-.0001 for a,r in zip(rows,rows[1:HIT+1])):
        raise ArithmeticError("direction")
    for r in rows[N:HIT]:
        if r["outer"][1]>r["lip"]+.01 and r["outer"][0]<r["lip"]:
            if not r["air"] or min(r["contact"])+r["ground"]<STEP+5.:
                raise ArithmeticError(("curb plane",r["local"],r["contact"]))
    t = rows[LAST]["xy"][0]
    if t>=rows[HIT]["xy"][0]-100.:
        raise ArithmeticError("missing distance")
    crossings = [r for r in rows if "plane_gap" in r]
    if not crossings or min(min(r["bottom"]) for r in crossings)<=5.:
        raise ArithmeticError("tread at lip")
    meshes = {path.relative_to(ROOT).as_posix():sha(path) for pts,path in rubber().values()}
    return dict(wall_mm=rows[HIT]["wall"],lip_mm=rows[HIT]["lip"],height_mm=STEP,
                tread_meshes=meshes,minimum_tread_mm=min(min(r["bottom"]) for r in crossings),
                clearance_mm=max(r["wheel"][2]-50. for r in rows[FIRST:LAST]),
                after_jump_mm=rows[HIT]["xy"][0]-t,
                strike_frame=HIT,down_rad=max(r["q"][2] for r in rows[HIT:]),restored_frame=HOME,
                adjustment_mm=max(r.get("correction",0.) for r in rows))


def reject(rows):
    defects = [("wall",HIT+2,"clearance",-1.,"wall overlap or no contact"),
               ("floor",LAST,"contact",[70.,80.,15.,3.],"unsupported"),
               ("recovery",HIT+28,"q",[0.]*6,"recovery")]
    result = []
    for tag,i,key,value,reason in defects:
        alt = rows.copy()
        alt[i] = dict(rows[i],**{key:value})
        if alt[i]==rows[i]:
            raise ValueError("no injection")
        try:
            obstacle(alt)
        except ArithmeticError as e:
            if e.args[0]!=reason:
                raise
            result.append(tag)
        else:
            raise ArithmeticError("unseen "+tag)
    return result
