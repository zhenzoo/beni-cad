from pathlib import Path
import sys
import cv2
import numpy as np
import continuity_media as media
import entry_sequence as entry
import feature_master as master
import feature_titles as titles
import trail_titles as legend
import trail_sound as music
import trail_tape as tape
import trail_rise as lift
from beni_audio import SOURCES
from relay_media import entrance, REV
from film_brand import brand, lockup
from chapter_reel import dependencies, sequence, BASE

NAME = "07-motion"
ROOT = media.ROOT
FT = media.TAKES
CHANGE = 444


def sources(digest):
    paths = []
    for key,sig in digest.items():
        f = ROOT/key
        if media.checksum(f)!=sig:
            raise ValueError(("altered input",key))
        paths.append(f)
    return paths


def journey(drive,field):
    route = []
    for key,job in (("drive",drive),("field",field)):
        data = media.get(REV/job/"track.json")
        if data["kind"]!=key:
            raise ValueError(key)
        route.append(data)
    film = [dict(group="entry",local=i) for i in range(tape.START)]
    film.extend(route[0]["frames"])
    if len(film)!=CHANGE or any(r["local"]!=i for i,r in enumerate(film)):
        raise ArithmeticError("roll")
    moments = {}
    for name,hold,dwell in (("pinch",28,12),("swap",53,11)):
        part = master.SHOTS[name]
        for k in range(part.frames):
            moments[name,k] = len(film)
            film.extend([dict(group=name,local=k,source=part.start+k)]*(1+(dwell if hold==k else 0)))
    first = len(film)
    rows = route[1]["frames"]
    film.extend(rows)
    if len(rows)!=tape.HOME+38 or any(r["local"]!=j for j,r in enumerate(rows)):
        raise ArithmeticError("return")
    centers = [moments["pinch",27],moments["pinch",34],moments["swap",53],moments["swap",62]]
    labels = {"stand":0,"drive":tape.START,"hop":120,"apex":176,"sprint":314,"brake":365,"release":CHANGE,
              "swap":moments["swap",0],"lock":moments["swap",53],"grass":first,"turf":first+legend.crossing(rows,220.),"sand":first+legend.crossing(rows,1580.),
              "uneven":first+route[1]["results"]["lawn"]["first"],"level":first+route[1]["results"]["lawn"]["last"],
              "launch":first+tape.FIRST,"land":first+tape.LAST,"hit":first+tape.HIT,"rest":first+tape.HIT+28,
              "recovery":first+tape.HOME,"last":len(film)-1}
    return film,route,labels,centers


def road(job,name,track,paths,quality=True):
    path = FT/job/"shots.json"
    ledger = media.get(path)
    cue = REV/name/"track.json"
    if ledger["sources"][str(cue.relative_to(ROOT))]!=media.sha(cue):
        raise ArithmeticError("road revision")
    if ledger["drawing"]!=media.checksum(ROOT/"cad/beni_assembly.FCStd") or ledger["size"]!=[1920,1080]:
        raise ArithmeticError("native or image dimensions")
    paths.extend([path,cue,*sources(ledger["sources"]),*sources(track["inputs"])])
    if track["kind"]=="field":
        proof = media.get(REV/track["trial"]/"route.json")
        paths.extend(sources(proof["sources"]))
        paths.extend(sources(track["results"]["curb"]["tread_meshes"]))
    images = {}
    for group in sorted(set(r["group"] for r in track["frames"])):
        if not quality and not any(k.startswith(group+"_") for k in ledger["frames"]):
            continue
        keys = media.read(job,group,quality)
        for j,(file,record) in keys.items():
            if j in images:
                raise ValueError("road clock")
            if record["camera"]>.067 or record["gap"]>.155:
                raise ValueError(("readback",j))
            images[j] = file,record
    wanted = {row["local"]:row for row in track["frames"]}
    if quality and wanted.keys()!=images.keys():
        raise ArithmeticError("range")
    for j,(_,record) in images.items():
        row = wanted[j]
        if (row["tire"]!=record["tire"] or not np.allclose(row["wheel"],record["axis"]) or
                not np.allclose(row["base"],record["base"],atol=.003,rtol=0.) or abs(row["xy"][0]-record["road"])>.0001):
            raise ArithmeticError(("image registration",job,j))
    return images


def prepare(drive,field,run,offroad,partial=False,rise="riseSolve02",lighting="riseRun01"):
    film,tracks,landmarks,centers = journey(drive,field)
    entry.run.Text = entry.Text = titles.Text = legend.Type
    intro,paths = entrance(7)
    startup = media.get(REV/rise/"track.json")
    if startup["frames"]!=lift.take() or lift.END!=tape.START:
        raise ValueError("intro pose")
    matched = road(lighting,rise,startup,paths,not partial)
    front = road(run,drive,tracks[0],paths,not partial)
    back = road(offroad,field,tracks[1],paths,not partial)
    tires = master.Shot()
    for name in ("pinch","swap"):
        tires.load(name)
        paths.extend([master.EDITION/(name+".json"),*titles.inputs(name)])
        for job in tires.info[name]:
            src = FT/job/"shots.json"
            paths.extend([src,*sources(media.get(src)["sources"])])
    paths.extend([Path(__file__),Path(music.__file__),Path(legend.__file__),Path(master.__file__),Path(titles.__file__),
                  SOURCES/"spec.wav",BASE/(NAME+".mp4"),ROOT/"cad/feature_timeline.py",ROOT/"cad/feature_direction.py",
                  *[ROOT/"scripts"/(k+".py") for k in ("running_edit","running_sound","drive_sound","beni_audio","slate_finish",
                                                         "feature_letters","feature_inside","relay_media","field_sound")]])
    lockup(NAME)
    rows = tracks[1]["frames"]
    def draw(i):
        row = film[i]
        u = row["local"]
        if i<tape.START:
            pic = entry.lettering(7,u,intro(u)[0])
            if lift.BEGIN<=u<lift.END:
                state = startup["frames"][u-lift.BEGIN]
                new = legend.standard(media.raw(matched[u]),state,matched[u][1])
                pic = media.reveal(pic,new,legend.ease(u,lift.BEGIN-1,lift.END-1))
        elif i<CHANGE:
            pic = legend.standard(media.raw(front[u]),row,front[u][1])
        elif i<landmarks["grass"]:
            pic = tires.frame(row["source"])[0]
        else:
            pic = legend.expedition(media.raw(back[u]),u,rows,tracks[1]["results"])
        return brand(pic,NAME)
    return draw,film,tracks,landmarks,centers,dependencies(paths)


def compose(job,drive,field,run,offroad,rise="riseSolve02",lighting="riseRun01"):
    cv2.setNumThreads(2)
    draw,film,tracks,cuts,centers,paths = prepare(drive,field,run,offroad,rise=rise,lighting=lighting)
    wave,fx = music.mix(film,cuts["grass"],CHANGE,centers)
    n = len(film)
    data = media.author(job,NAME,sequence(draw,n),wave,n,paths,bt=False)
    joins = {k:round(data["delta"][f],4) for k,f in cuts.items()}
    media.dump(media.OUT/job/"route.json",dict(sha=data["sha"],frames=n,marks=cuts,sound=fx,centers=centers,
               drive=drive,field=field,run=run,offroad=offroad,rise=rise,lighting=lighting,delta=joins,results=tracks[1]["results"]))
    print("story",cuts,joins,flush=True)


if __name__=="__main__":
    compose(*sys.argv[1:])
