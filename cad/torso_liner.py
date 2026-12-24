from torso_trim import *


def cheek():
    spine=cuboid(-76.05,31.33,-32.82,-40.31,33.27,29.81,.62,Y)
    land=cuboid(-75.68,26.71,-33.86,-73.58,35.88,32.88,1.63,X)
    top=cuboid(-74.04,25.78,28.978,-42.372,36.67,33.42,.77,Y)
    stiff=cuboid(-64.36,32.71,-29.2,-62.84,40.,26.12,.69,X)
    ribs=[cuboid(x,32.57,-30.56,x+1.31,40.31,27.08,.375,X) for x in [-53.12,-44.665]]
    bottom=cuboid(-72.82,24.54,-34.53,-42.42,34.98,-32.82,.56,Y)
    channel=fused([spine,land,top,bottom,stiff,*ribs])
    door=cuboid(-92.,24.31,BAT_Z-16.77,-61.75,45.,BAT_Z+16.77,1.86,Y)
    channel=channel.cut(door).common(envelope(WALL))
    nib=cuboid(-88.,-26.81,-44.,-72.82,26.81,36.47,3.82,X)
    tool=Part.makeCompound([drill(-79.,-73.5,27.,BAT_Z+z,2.165) for z in (-24.87,24.87)])
    return valid(channel.cut(nib).cut(tool).removeSplitter(),"channel")


def usb_cage():
    blank=cuboid(-49.14,-23.91,35.65,-39.39,23.91,41.12,1.52,X)
    inside=cuboid(-52.,-5.29,38.39-1.86,-37.,5.29,38.39+1.86,1.175,X)
    return valid(blank.cut(inside),"port lip")


def gusset():
    ledge=cuboid(-49.31,-24.075,35.54,-39.39,24.075,41.26,1.52,X)
    return ledge


def mount_face(face):
    return valid(face.cut(gusset()),"doorway")


def flap():
    a=cap_core()
    inside=cuboid(-74.74,-27.89,15.,-33.85,27.89,39.65,3.41,X)
    channel=cuboid(-73.75,-35.,12.,-40.,35.,28.76,.91,Y)
    a=a.cut(inside).cut(gusset()).cut(channel)
    return valid(a,"charging port cap")
