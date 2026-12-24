from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import Stage,View,batch,options,ease,translate
from feature_sight import Film,EVIDENCE,design,prime_studio

def motion(name,f,n):
    row=design(name,f,n)
    if name=="glass" and f<17:
        a=View(**design("window",33,34)["view"])
        b=View(**design("glass",17,52)["view"])
        row.update(view=vars(a.blend(b,ease(f,0,17))))
    if name=="silicon" and 2<f<29:
        a=View(**design(name,2,n)["view"])
        b=View(**design(name,29,n)["view"])
        az=a.az+(b.az-a.az)*ease(f,2.,29.)
        tilt=7.*ease(f,4.,19.)-4.*ease(f,20.,29.)
        view=a.blend(b,ease(f,2.,21.))
        h=a.height_mm+1.6*ease(f,2.,11.)-(a.height_mm+1.6-b.height_mm)*ease(f,11.,29.)
        xy=a.u+(b.u-a.u)*ease(f,7.,29.)
        row.update(view=vars(View(az,tilt,view.target,h,xy,view.v,view.lens)))
    return row

def render(a,other=False):
    shots=batch(a,motion)
    if other and any(t["group"]!="silicon" or not 5<=t["local"]<=15 for t in shots):raise ValueError("alternate")
    stage=Stage(a)
    film=Film(stage,shots)
    body=stage.visible_body()
    covered=stage.include("Head_Prime_","PCB_Sensor_")-stage.include("Head_Prime_M14_")
    sensor=stage.include("PCB_Sensor_")
    glass={k for k in covered if k in sensor or prime_studio.lens_offset(k,stage.parts[k])>0.}
    section=covered&stage.clip("mid") if "silicon" in film.groups else set()
    stereo={k for k in stage.include("Stereo_","PCB_EyeCam","PCB_Pair_") if "Bridge_Screw" not in k}
    stage.free(body|glass|stereo|section)
    stage.floor.hide_render=True
    def draw(row,dt):
        f=row["local"]
        name=row["group"]
        stage.lighting()
        shot=dict(row)
        if name=="depth" and 15<=f<=22:
            stage.box("Fill",(98.,-132.,151.),(60.,0.,87.),34.,126.,54.)
            if f<19:
                stage.box("Rim",(116.,64.,117.),(63.,0.,88.),18.,64.,11.)
                stage.box("Key",(157.,-39.,73.),(64.,0.,86.),31.,93.,35.)
                stage.box("Top",(40.,5.,12.),(60.,0.,83.),13.,86.,49.)
                for bar in stage.bars.values():bar.data.specular_factor=.213
                stage.sc.view_settings.exposure=-.433
            stage.set(stereo if f<19 else body)
        elif name in ("glass","window","silicon"):
            stage.box("Fill",(-6.,-102.,235.),(60.,0.,176.65),29.,98.,38.)
            stage.box("Rim",(163.,102.,229.),(63.,0.,176.65),57.,152.,38.)
            stage.sc.view_settings.exposure=-.542
            if name=="window" and 26<=f<=33:
                if shot["head"]!=0.:raise ValueError("yaw")
                stage.set(glass)
            elif name=="glass" and (0<=f<=16 or 36<=f<=41):
                stage.set(glass)
                shot["section"]=False
            elif name=="silicon" and 3<=f<=28:
                shot["section"]=row["section"]!=other
                if shot["section"]:stage.set(section,"mid")
                else:stage.set(sensor)
            else:raise ValueError((name,f))
        else:raise ValueError((name,f))
        for k in stage.visible:
            t=prime_studio.lens_offset(k,stage.parts[k]) if k in glass else 0.
            stage.assets[k].matrix_world=translate(shot["spread"]*t*.8,0.,0.)@stage.ref[k]
        film.show(shot)
        if name=="window":film.reflect.inputs["Strength"].default_value*=1.-ease(f,25.,33.)
        extra=dict(angle=shot["head"],ray=shot["beam"],section=shot["section"],spread=shot["spread"])
        if name in film.control:extra["plate"]=film.get(row).name
        stage.stamp(row,View(**row["view"]),extra)
    stage.start(shots,[Path(__file__),EVIDENCE,ROOT/"blender/feature_sight.py",Path(prime_studio.__file__)],draw)
if __name__=="__main__":
    other="--complement" in sys.argv
    if other:sys.argv.remove("--complement")
    render(options(),other)
