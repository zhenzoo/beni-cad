from build_module import WORK,App,Part,PartRegistry
from torso_frame import *
from pack_shell import cleat,ORIGIN
from hip_input import bracket
from datum_board import rear_laminate
from dataclasses import replace
from hashlib import sha256
import argparse,json,time


def fixtures(p):
    doc=App.newDocument("Access")
    reg=PartRegistry(doc)
    bracket(reg,doc.addObject("App::Part","Fixture"))
    bay=cleat()
    bay.translate(V(*shift())+ORIGIN)
    def read(k):return Part.read(str(p/(k+".brep")))
    if (p/"guide.brep").is_file():bay=read("guide")
    parts={BACKBONE:read("Plate_Profile"),REAR_SHELL:read("tray"),BRACKET:reg.shapes[BRACKET],
           BAY:bay,PDB:rear_laminate(),RECEIVER:read("Rail")}
    for ss,ins in zip(board_mounts(),bracket_posts()[1]):parts[ss.receiver]=ins
    App.closeDocument(doc.Name)
    return parts


def void(a,b):
    if not a.BoundBox.intersect(b.BoundBox):return 0.
    r=a.common(b)
    if not r.isNull() and not r.isValid():raise ArithmeticError("invalid BRep common")
    return 0. if r.isNull() else abs(r.Volume)


def query(b,part,n,proof=True):
    c=V(*b.seat)
    w=V(*b.direction)
    u=Z if abs(w.dot(Z))<.91 else X
    v=w.cross(u)
    data=b.report()
    rx=part[b.receiver]
    sec=part[b.piece]
    br=b.diameter*.5
    by=br+.165
    head=b.segment(b.radius-.075,.01,b.height)
    throat=b.segment(br+.064,-b.grip+.15,.065)
    axle=b.segment(br-.018,-b.length+.005,-b.grip+.016)
    grip=void(sec,throat)
    cross=void(rx,axle)
    clamp=void(sec,head)
    flags=[]
    if grip>1.e-4:flags.append("obstructed_clearance")
    if cross>1.e-4:flags.append("missed_own_tap")
    if clamp>1.e-4:flags.append("blocked_head")
    start=b.grip+.12
    stop=b.length-.15
    ring=b.segment(by,-stop,-start).cut(b.segment(br+.025,-stop-.015,-start+.015))
    thread=void(rx,ring)/ring.Volume
    if thread<.989:flags.append("incomplete_thread_support")
    ann=b.segment(b.radius-.09,-.041,-.003).cut(b.segment(b.diameter*.5+.165,-.112,.058))
    surface=part[b.piece]
    if b.piece==PDB:surface=ring_x_board(b)
    seat=void(surface,ann)/ann.Volume
    if seat<.625:flags.append("incomplete_seat")
    driver_clear=void(sec,b.driver())
    if driver_clear>1.e-4:flags.append("blocked_driver")
    travel=b.segment(b.radius+.04,.138,28.)
    fit=void(sec,travel)
    if fit>1.e-4:flags.append("trapped_screw")
    border=(b.diameter*.5+.132 if b.receiver!=BACKBONE else b.diameter*.5+.504)
    edge=b.segment(border,-start-.20,-start).cut(b.segment(br+.04,-start-.22,-start+.035))
    surround=void(rx,edge)/edge.Volume
    if surround<.98:flags.append("short_edge")
    if b.length-b.grip<.90*b.diameter:flags.append("short_thread")
    data.update(issues=flags,driver_mm3=driver_clear,insert_mm3=fit,head_mm3=clamp,
        shaft_mm3=grip,tap_mm3=cross,seat_fraction=seat,thread_fraction=thread,edge_fraction=surround)
    return data


def ring_x_board(s):
    return s.segment(s.radius+.22,-.24,0.).cut(s.segment(1.14,-.29,.15))


def main():
    args=argparse.ArgumentParser()
    args.add_argument("job")
    args.add_argument("--only",nargs="+")
    v=args.parse_args()
    folder=WORK/v.job
    start=time.monotonic()
    parts=fixtures(folder)
    result={}
    fail={}
    for n,screw in enumerate(frame_mounts()+board_mounts()):
        if v.only and not screw.label.startswith(tuple(v.only)):continue
        d=query(screw,parts,n)
        result[screw.label]=d
        print(screw.label,d["issues"],*[round(d[k],3) for k in ("seat_fraction","thread_fraction","edge_fraction","driver_mm3","insert_mm3")],flush=True)
        if d["issues"]:fail[screw.label]=d["issues"]
    original=next(s for s in frame_mounts() if s.label=="Base_1_Left")
    bad=replace(original,seat=vtuple(V(*original.seat)+V(.83,.64,0.)))
    misfit=query(bad,parts,-1)
    assert "missed_own_tap" in misfit["issues"] and "obstructed_clearance" in misfit["issues"] and misfit["tap_mm3"]>1.
    out=dict(source_hash={f.name:sha256(f.read_bytes()).hexdigest() for f in folder.glob("*.brep") if f.stem in ("tray","Plate_Profile","Rail","screw","guide")},result=result,fail=fail,misaligned=misfit)
    (folder/("bolts_some.json" if v.only else "bolts.json")).write_text(json.dumps(out,indent=1),"utf-8")
    print("invalid",fail,round(time.monotonic()-start,1))
    if fail:raise SystemExit(1)


if __name__=="__main__":main()
