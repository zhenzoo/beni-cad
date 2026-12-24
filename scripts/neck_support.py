from rig_pair import *
from build_module import group
from torso_barrier import *
from body_port import edge_fit
from dataclasses import replace
from frame_bolts import void,query

TRACE="KpopRC Ds3sKpndzTA frame 32386 at 540.3 s, frame 33171 at 553.4 s"
SCOPE="Three underside heads visible. Angles, M2 size, grip and preload are design choices."

def support(job):
    out=WORK/job
    if (out/"assembly.FCStd").is_file():raise FileExistsError(job)
    out.mkdir(exist_ok=True)
    t=time.monotonic()
    d=App.newDocument("Beni_Yaw_Foundation")
    main=group(d,"Beni_Assembly")
    reg=PartRegistry(d)
    b=Torso(reg,{k:group(d,k,main) for k in (SKIN_GROUP,FRAME_GROUP)},None)
    face,tray=fit_skin(panels())
    upper=mount_face(badge(front_roof(face))[0]).cut(frame_slot()).cut(throat())
    objects={"bridge":Part.read(str(WORK/"body08"/"bridge.brep")),"optics":upper}
    edge_fit(objects)
    upper=objects["optics"]
    objects["neck"],objects["flange"],objects["shoulder_seat"],bolts=collar()
    objects["neck_bolts"]=compound(bolts)
    objects["feed"]=grommet()
    for k,s in objects.items():s.exportBrep(str(out/(k+".brep")))
    b.put(FRONT_SHELL,upper,"前躯与肩部连续面","PC_ABS_WHITE","后抽机身，偏航座三点锁紧，外表面细砂纹",
        [REAR_SHELL,BACKBONE,PIVOT],group=SKIN_GROUP,kind="housing",motion="body_upper",expose=True,
        load=True,detail=dict(nominal_wall_mm=WALL,split_mm=PANEL_GAP,profiles=profiles(0.),inner=profiles(WALL),lens_axis=FRONT_LENS,
         neck_pattern=NECK_HOLES,shape="C2 Bezier shoulder patches"))
    dress(b,objects,neck_only=True)
    check={YAW:objects["shoulder_seat"],PIVOT:objects["neck"]}
    records={}
    for bolt in neck_screws():
        a=query(bolt,check,bolt.label)
        a["case_penetration"]=void(bolt.part(),upper)
        a["shim_penetration"]=void(bolt.part(),objects["flange"])
        a["target_error_mm"]=(bolt.part().Solids[0].CenterOfMass-reg.objs["Fastener_"+bolt.label].Shape.Solids[0].CenterOfMass).Length
        if max(a["case_penetration"],a["shim_penetration"],a["target_error_mm"])>1.e-5 or a["issues"]:raise AssertionError(a)
        records[bolt.label]=a
    ctl=query(replace(neck_screws()[0],length=7.),check,"undersized")
    if "short_thread" not in ctl["issues"]:raise AssertionError(ctl)
    print("seats",[r["seat_fraction"] for r in records.values()],ctl["issues"],flush=True)
    for item in reg.items:
        item.update(evidence=TRACE,confidence=SCOPE)
        ob=reg.objs[item["id"]]
        ob.EvidenceSource=TRACE
        ob.EvidenceScope=SCOPE
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),t)
    (out/"clamp.json").write_text(json.dumps(dict(source=TRACE,scope=SCOPE,screws=records,shorter=ctl,
        supersedes=["Fastener_Yaw_4"]),indent=1),"utf8")
if __name__=="__main__":support(sys.argv[1])
