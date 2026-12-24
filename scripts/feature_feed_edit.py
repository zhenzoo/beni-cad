from feature_stack_edit import collect,ANCHORS,np,math,Path,sys,cv2
import feature_feed as t

def validate(i,row,side):
    s=t.profile(i)
    if row["layer"]!=s[side]:raise ValueError(("layer",i))
    for k in ("scene","index","alpha","primary","overlay","time","cable","connector","shell","stroke"):
        if row[k]!=s[k]:raise ValueError((k,i))
    if vars(s["camera"])!=dict(row["view"],target=tuple(row["view"]["target"])):raise ValueError(("view",i))
    count={"ready":719,"pack":205,"loaded":514,"loom":175,"board":125,"machine":1235}[row["layer"]]
    if row["active"]!=count:raise ValueError(("visible",i,count,row["active"]))
    if not 0<=row["wire_error"]<.0002:raise ValueError(("release",i))
    name=s["scene"]
    base=t.reference()[t.SHOTS["socket"].start-t.FIRST if name=="socket" else i]
    for k,v in row["anchors"].items():
        expected=np.array(base["anchors"][k]["world"])
        if name=="socket":expected[0]+=base["connector"]-row["connector"]
        if np.linalg.norm(np.subtract(expected,v["world"]))>.0004:raise ValueError(("mount",i,k))
        if math.dist(s["camera"].project(v["world"]),v["pixel"])>.025:raise ValueError(("pointer",i))
    if set(row["anchors"])!=set(ANCHORS[name]):raise ValueError(("part",i))
    if name=="pack":
        ref=t.recorded(i)
        if i<=44 and math.dist(row["cell"],base["cell"])>.05:raise ValueError(("cell",i,ref))

def reactions(i,actual):
    reject=[]
    for what,q in [("view",dict(view=dict(actual["view"],az=actual["view"]["az"]+2.))),
                   ("connector",dict(connector=actual["connector"]+1.)),
                   ("layer",dict(layer="pack" if actual["layer"]!="pack" else "ready")),
                   ("release",dict(wire_error=2.)),("visible",dict(active=actual["active"]-1))]:
        if dict(actual,**q)==actual:raise ValueError(what)
        try:validate(i,dict(actual,**q),"primary")
        except ValueError as exc:
            if exc.args[0][0]!=what:raise
            reject.append(what)
        else:raise ValueError(("test",what))
    return reject

if __name__=="__main__":
    cv2.setNumThreads(2)
    action,source,dest=sys.argv[1:]
    if action not in ("test","render"):raise ValueError(action)
    collect(source,dest,action=="test",t,"feed",validate,reactions,[Path(__file__)])
