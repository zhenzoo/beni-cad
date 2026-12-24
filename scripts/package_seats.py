from head_basket import *
from head_card import *
class LocalDeck(Deck):
    def add(self,tag,*a,**kw):
        self.proof.setdefault(tag,0)
        if tag in self.pick:
            self.proof[tag]+=1
            return super().add(tag,*a,**kw)
    def instance(self,*args,**kw):
        return None
def touch(job):
    start=time.monotonic()
    d=App.newDocument("Beni_Connector_Seats")
    root=group(d,"Beni_Assembly")
    head=group(d,GROUP,root)
    reg=PartRegistry(d)
    for name,devices,keep in [
        ("CPU",["U11"],["U11_Case"]),("ISP",["JS"],["JS_Cover"]),
        ("UWB",["AN"+str(i) for i in range(4)],["Set_F_AN"+str(i)+"_Fillet" for i in range(4)])]:
        b=json.loads((BOARD/(name+".json")).read_text("utf8"))
        deck=LocalDeck(d,reg,group(d,"Head_Electronics_"+name,head),b,None)
        deck.proto={}
        deck.repeated=defaultdict(list)
        deck.pick=keep
        deck.proof={}
        for ref in devices:shapes_for(deck,next(p for p in b["parts"] if p["ref"]==ref))
        deck.flush()
        if any(deck.proof[k]!=1 for k in keep):raise ValueError((name,deck.proof))
        for tag in keep:
            key="PCB_"+name+"_"+tag
            o=reg.objs[key]
            if displacement(key):
                o.Placement=App.Placement(V(0.,0.,displacement(key)),App.Rotation()).multiply(o.Placement)
            print(key,round(o.Shape.Volume,5),round(o.Shape.BoundBox.ZMin,6),round(o.Shape.BoundBox.ZMax,6),flush=True)
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),start)
if __name__=="__main__":touch(sys.argv[1])
