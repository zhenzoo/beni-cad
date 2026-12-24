from collections import defaultdict
from datetime import datetime
from archive_clock import SAVE,stamps
from stage_mesh import ROOT,HERE,ensure,read,digest


def measures(rows):
    seen=defaultdict(set)
    names=set()
    unique=[]
    copies=[]
    starts=[]
    for r in rows:
        key=r["run"]
        name=r["family"]
        ensure(key not in names and r["breps"]+r["meshes"]>0 and len(r["shape"])==64,key)
        names.add(key)
        if r["shape"] in seen[name]:
            copies.append(key)
        elif seen[name]:
            unique.append(key)
        else:
            starts.append(key)
        seen[name].add(r["shape"])
    ensure(len(rows)==len(copies)+len(unique)+len(starts),"archive partition")
    return dict(files=len(rows),families=len(seen),updates=len(unique),copies=copies,
                per_family={k:len(v) for k,v in seen.items()},baseline=starts,edits=unique)


class Clock:
    def __init__(self):
        base=read(SAVE)
        self.events=base["events"]
        ensure(self.events==stamps(),"citation changed")
        self.times={k:datetime.fromisoformat(v[0]) for k,v in self.events.items()}
        self.t0=self.times["begin"]
        self.end=self.times["finish"]
        self.minutes=int((self.end-self.t0).total_seconds()/60.)
        self.hours=self.minutes/60.
        self.span=f"{self.minutes//60} 小时 {self.minutes%60} 分"
        self.units=measures(base["versions"])
        self.grid=[]
        for r in base["versions"]:
            delta=(datetime.fromisoformat(r["saved"])-self.t0).total_seconds()/3600.
            ensure(0.<delta<self.hours,"saved outside rebuild")
            self.grid.append([delta,r["family"],r["run"] in self.units["edits"]])
        ensure(self.grid==sorted(self.grid,key=lambda q:q[0]),"storage order")
        u=self.units
        ensure(u["per_family"]["leg"]==5 and u["copies"]==["flex02","voice03"],"archive controls")
        last=base["versions"][-1]
        changed=measures([*base["versions"],dict(last,run="different_filename")])
        ensure(changed["updates"]==u["updates"] and changed["copies"][-1]=="different_filename","counted a duplicate")
        changed=measures([*base["versions"],dict(last,run="different_revision",shape="a"*64)])
        ensure(changed["updates"]==u["updates"]+1,"lost a change")
        files={n:ROOT/f"docs/assets/engineering/A{n:02}.json" for n in (1,2,3,8,9)}
        self.sources=[HERE/(k+".py") for k in ("archive_clock","design_time","a02")]+[SAVE,*files.values()]
        self.episodes={n:read(s)["content"] for n,s in files.items()}
        self.loops=len(self.episodes[1]["loops"])
        self.runs=[self.episodes[9]["dynamics"][k]["search"]["iterations"] for k in ("take20","eco05")]
        self.amps=[self.episodes[9]["dc"][k]["peak"] for k in ("take20","eco05")]
        self.rays=[r["admit"] for r in self.episodes[8]["upper"]["cases"]]
        self.sound=self.episodes[8]["acoustics"]["ports"]
        self.pivot=self.episodes[3]["collar_over_eye"]*100.
        ensure(self.amps[1]<15<self.amps[0] and self.rays[-1]>self.rays[-2],"cases")
        self.receipt=dict(catalog=digest(SAVE),events={k:v[0] for k,v in self.events.items()},elapsed_minutes=self.minutes,
            geometry=self.units,episodes={p.name:digest(p) for p in files.values()},loops=self.loops,ipopt=self.runs,
            scope="Assembly snapshots in numbered component folders. Each first saved shape set is a baseline. Count later unique multiset digests of linked BREP and mesh bytes within each family. Exclude presentation, unrecorded attempts and top-level merges. Elapsed wall time includes interruptions.")

    def fraction(self,key):
        return (self.times[key]-self.t0).total_seconds()/(self.minutes*60)

    def stamp(self,key):
        return self.times[key].strftime("%m.%d    %H:%M")
