from rig_pair import *
folder=WORK/"running01"/"bearing"
folder.mkdir(exist_ok=True)
d,m=read_module("trunk02")
for k in ("Wheel_Hub_Shaft_Left","Shin_Metal_Link_Left","Knee_Drive_Link_Left","Knee_Crank_Pin_Left","Knee_Control_Pin_Left","Knee_Link_Input_Bush_Left","Wheel_Drive_Screws_Left","Battery_QuickRelease_Latch","Dock_Block_Left"):
    p=d.getObject(k).Shape
    print(k,p.BoundBox,p.Volume,p.isValid(),p.Placement)
    p.exportBrep(str(folder/(k+".brep")))
    if not p.isValid() or p.Volume<=0:raise ValueError(k)
App.closeDocument(d.Name)
