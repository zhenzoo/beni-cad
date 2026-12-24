from functools import lru_cache
import math
import numpy as np
from trail_survey import A, ROOT, STEP, LEVEL, REV, ROAD, FPS, N, RADIUS, get, sha, dump, ease
from trail_survey import View, route, shot, road_sample, vehicle, center, pose, boundary, support, contacts
from trail_survey import inverse, wheel_center, uneven, audit, verify_mass, lawn
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator

START = 48
ORIGINAL = A.parent/"running01/timeline.json"
ORIGIN = A/"feature/tiresAll02/shots.json"


@lru_cache(None)
def original():
    return get(ORIGINAL)["rows"]


@lru_cache(None)
def point(code):
    data = get(ORIGIN)["frames"][code]["readback"]
    return View(**data["view"]),data["hub_phase"]


@lru_cache(None)
def sample(tag):
    with np.load(A/(tag+".npz")) as data:
        return {k:data[k] for k in ("q","t","v","air","wheel","psi","I","xy") if k in data}


def read_state(tag,t):
    d = sample(tag)
    times = d["t"]
    q = np.array([np.interp(t,times,k) for k in d["q"]])
    speed = float(np.interp(t,times,d["v"][0])) if "v" in d else 1.3
    if tag.endswith("_trace") and (t<0. or t>times[-1]):
        dx = speed*(t-np.clip(t,0.,times[-1]))
        q[0] += dx
        q[5] -= dx/.04
    fly = bool("air" in d and times[d["air"]][0]<=t<=times[d["air"]][-1])
    spin = [float(q[5])]*2 if "wheel" not in d else [np.interp(t,times,a) for a in d["wheel"]]
    return q,speed,fly,np.array(spin)


def clock(i):
    if i<64:
        return "contact03u",min((i-12)/24.,1.72)
    if i<91:
        return "rollin02",(i-64.)/24
    if i<120:
        return "bend02",(i-91.)/24
    if i<247:
        tag = "eco05_trace" if i<157 else "take20_trace"
        data = sample(tag)
        apex = float(data["t"][np.argmax(data["q"][1])])
        j = i-138 if i<157 else min(0,i-176)+max(0,i-227)
        return tag,apex+j/24.
    if i<358:
        return "sprint02",float(original()[i]["clock_s"])
    if i<366:
        t = (i-358.)/8.
        return "brake08",8.*(.023*t+.977*(t**3-.5*t**4))/FPS
    return "brake08",min((i-366.+4.092)/FPS,3.22)


@lru_cache(None)
def cameras():
    last = point("pinch_0000")[0]
    return [
        (47,View(**original()[47]["view"])),
        (60,shot(-38.,9.,106.,312.,73.,1186.,548.,5.)),
        (72,shot(-70.,7.,62.,218.,88.,1174.,526.)),
        (82,shot(-91.,12.,78.,243.,88.,1166.,519.,9.)),
        (96,shot(-117.,32.,98.,334.,77.,1173.,530.,14.)),
        (110,shot(-137.,47.,92.,385.,78.,1180.)),
        (121,shot(-122.,34.,97.,410.,93.,1186.)),
        (132,shot(-94.,8.,179.,492.,97.,1186.,547.,8.)),
        (143,shot(-89.,6.,182.,502.,98.,1177.)),
        (158,shot(-106.,8.,113.,327.,84.,1139.)),
        (166,shot(-102.,6.,138.,394.,98.,1150.)),
        (176,View(**original()[176]["view"])),
        (227,View(**original()[227]["view"])),
        (242,View(**original()[242]["view"])),
        (252,View(**original()[252]["view"])),
        *[(j,View(**original()[j]["view"])) for j in (267,292,315,319,352)],
        (370,shot(-43.,8.,101.,334.,76.,1172.,534.,7.)),
        (396,shot(-83.,7.,104.,334.,81.,1160.)),
        (422,shot(-66.,15.,102.,330.,88.,1170.)),
        (443,last)]


def drive():
    series = []
    last = None
    for i in range(START,444):
        tag,t = clock(i)
        q,speed,air,phase = read_state(tag,t)
        if last!=tag:
            x0 = 0. if not series else float(series[-1]["q"][0])+speed/FPS
            xshift = x0-float(q[0])
            offset = np.zeros(2) if not series else np.array(series[-1]["spin"])-speed*25./FPS-phase
            last = tag
        q[0] += xshift
        phase += offset
        q[5] = phase.mean()
        row = dict(index=i,source=tag,clock_s=t,speed=speed,air=air,q=q,spin=phase)
        series.append(row)
    match = point("pinch_0000")[1]
    diff = np.array([math.remainder(match-p,math.tau) for p in series[-1]["spin"]])
    diff[1] += round((diff[0]-diff[1])/math.tau)*math.tau
    shift = -.04*np.mean(diff)
    brake = sample("brake08")
    ledger = []
    for row in series:
        i,t = row["index"],row["clock_s"]
        q,phase = row["q"],row["spin"]
        if row["source"]=="brake08":
            f = float(np.interp(t,brake["t"],brake["q"][0]))/brake["q"][0,-1]
            g = f*f*(3.-2.*f)
            q[0] += g*shift
            phase += g*diff
            row["speed"] *= 1.+6.*f*(1.-f)*shift/brake["q"][0,-1]
        q[5] = phase.mean()
        pads = support(0.,phase,lambda x:np.zeros_like(x),tire="standard")
        z = np.max(pads[:,0])
        q[1] = (max(1000.*q[1],z) if row["air"] else z)/1000.
        result = vehicle(q,row["speed"],"drive",i,air=row["air"],offroad=False)
        result.update(source=row["source"],clock_s=float(t),spin=phase.tolist(),bottom=(1000.*q[1]-pads[:,0]).tolist())
        result["contact"][3] = min(result["bottom"])
        result["wheel"][0] = original()[min(63,i)]["wheel"][0]*(1.-ease(i,48,68)) if i<=68 else 0.
        result["base"] = pose(result)[0][:3,3].tolist()
        result["head"] = float(original()[i]["head"]) if i<120 else 0.
        if 91<=i<148:
            bend = sample("bend02")
            ang = np.interp(t,bend["t"],bend["psi"]) if i<120 else bend["psi"][-1]
            result["yaw"] = float(ang)*(1.-ease(i,120,148))
        if 176<=i<=227:
            v = View(**original()[i]["view"])
        else:
            v = route(i,cameras())
        if result["yaw"]:
            v = View(v.az+math.degrees(result["yaw"]),v.elevation,v.target,v.height_mm,v.u,v.v,v.lens)
            result["base"] = pose(result)[0][:3,3].tolist()
        result["view"] = vars(v)
        if 120<=i<247:
            record = sample(row["source"])
            result["peak"] = float(np.max(1000.*record["q"][1])-40.)
            result["current"] = float(np.max(record["I"]))
        if min(result["contact"][:3])<.1 or (not row["air"] and np.max(result["bottom"])>.20):
            raise ArithmeticError(("tread",i,result["bottom"],result["contact"]))
        ledger.append(result)
    if any(abs(math.remainder(x-match,math.tau))>1.e-6 for x in ledger[-1]["spin"]):
        raise ValueError("latch")
    return ledger


if __name__=="__main__":
    data = drive()
    for i in (48,60,119,138,176,317,443):
        k = data[i-START]
        print(i,k["spin"],k["wheel"],k["speed"],k.get("current"),k.get("peak"))
    print("start",original()[47]["wheel"],original()[47]["q"])
    print("end",data[-1]["q"])
