from dataclasses import dataclass
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad")]
from assembly_sources import AS_BUILT,get,dump,sha

DATA=AS_BUILT/"feature"
MASTER=ROOT/"web/assets/models/parts_manifest.json"
RATE=24
@dataclass(frozen=True)
class Scene:
    name:str
    frames:int
    unit:str
    subject:str
    start:int
    @property
    def end(self):return self.start+self.frames
    def time(self,k=0):
        if k<0 or k>self.frames:raise IndexError((self.name,k))
        return (self.start+k)/RATE

CUES=[
    ("stand",73,"road","展开"),
    ("scale",42,"scale","地面跑者与尺度"),
    ("follow",48,"sight","取景跟随"),
    ("window",34,"sight","主摄反射"),
    ("glass",52,"sight","七片镜组"),
    ("silicon",40,"sight","CMOS"),
    ("depth",48,"depth","前胸双目"),
    ("step",42,"foley","跑者脚步"),
    ("ears",54,"foley","三处声孔"),
    ("pdm",48,"foley","录音"),
    ("isp",48,"logic","ISP"),
    ("x5",54,"logic","X5"),
    ("keep",42,"logic","存储"),
    ("yaw",42,"logic","偏航轴"),
    ("pack",58,"supply","电池包"),
    ("supply",53,"supply","配电板"),
    ("socket",45,"supply","轮腿分线"),
    ("switch",50,"drive","功率级"),
    ("belt",63,"drive","同步带"),
    ("gear",51,"drive","行星轮系"),
    ("spring",62,"drive","连杆弹簧"),
    ("hub",55,"drive","轮毂"),
    ("attach",52,"drive","接合"),
    ("dash",220,"road","冲刺"),
    ("flight",133,"road","自由腾空"),
    ("pinch",43,"tires","捏合"),
    ("swap",68,"tires","换轮"),
    ("trail",129,"road","越野轮"),
    ("recover",75,"road","倒地复位"),
    ("screws",73,"layout","紧固件"),
    ("inventory",97,"layout","总览"),
    ("whole",70,"return","装配"),
    ("out",56,"return","收尾"),
]
def index():
    plan={}
    p=0
    for id,n,unit,subject in CUES:
        if id in plan or n<=0:raise ValueError(id)
        plan[id]=Scene(id,n,unit,subject,p)
        p+=n
    return plan
SHOTS=index()
FRAMES=SHOTS["out"].end
SECONDS=FRAMES/RATE
FIELD=SHOTS["step"].start-80
def locate(i):
    if not 0<=i<FRAMES:raise IndexError(i)
    rec=next(v for v in SHOTS.values() if i<v.end)
    return rec,i-rec.start
def key(n,f):return n+"_"+str(f).zfill(4)
def chart():
    road=get(DATA/"road.json")
    assert road["fps"]==RATE and road["manifest"]==sha(MASTER)
    assert set(road["shots"])=={k for k,v in SHOTS.items() if v.unit=="road"}
    for k,v in road["shots"].items():
        assert len(v["sequence"])==SHOTS[k].frames and all(x["group"]==k and x["local"]==j for j,x in enumerate(v["sequence"]))
    test=[locate(i)[0].name for i in range(FRAMES)]
    assert all(test.count(k)==v.frames for k,v in SHOTS.items())
    transitions=[(s.name,s.start,s.end,s.time(),s.time(s.frames)) for s in SHOTS.values()]
    print("duration",FRAMES,SECONDS,"field",FIELD,"worst joint speed",max(abs(x["vel"][4]) for x in road["shots"]["flight"]["sequence"]),flush=True)
    dump(DATA/"program.json",dict(plan=sha(Path(__file__)),model=sha(MASTER),road=sha(DATA/"road.json"),length=FRAMES,rate=RATE,cues=transitions,field=FIELD))
if __name__=="__main__":chart()
