from road_test import stretch
from support_transfer import passage
from turn_drive import steer
from folding_arc import park
park()
passage("contact03u","unfold")
passage("contact03b","right")
passage("contact03c","right","offroad")
steer("bend02")
for name,sp,initial,tire,kg,d in [("sprint02",8.,1.3,"standard",None,2.91),("sprint19",8.,1.3,"standard",1.8,2.91),("rollin02",1.3,0.,"standard",None,1.05),("follow07",6.,0.,"standard",None,3.15),("sprint51",5.,0.,"offroad",None,2.55)]:
    stretch(name,sp,initial,tire,kg,d)
