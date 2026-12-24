from bench_review import *
from datum_board import *
def scene():
    for p,v,i in groups("body08",lambda r:not r.get("optional")):
        yield p["id"],v,i
    for p,v,i in groups("pack09",lambda r:r["id"] in ("PDB_Blade_Housing","Battery_9Pin_Blade_Contacts","Battery_Pack_Housing","Battery_Pack_Nose")):
        yield p["id"],v+shift(),i
    matrices=motion_frames(STAND_HIP,STAND_KNEE)
    for p,v,i in groups("flex02",lambda r:"_Drop_" not in r["id"] and not r["id"].endswith("Right")):
        v=cast(matrices[p["motion"]],v)
        yield p["id"],v,i
        if p["id"].endswith("Left"):yield p["id"].replace("Left","Right"),v*(1.,-1.,1.),i


def field():
    ctx=gl.create_standalone_context()
    pr=ctx.program(vertex_shader="""#version 330
uniform float start;
uniform float sign;
in vec3 v;
out float id;
in float code;
void main(){
gl_Position=vec4(-v.y/35.,v.z/35.,(v.x-start)*sign/7.-1.,1.);
id=code;
}""",fragment_shader="""#version 330
in float id;
out vec2 c;
void main(){c=vec2(gl_FragCoord.z*14,id);}
""")
    names=["void"]
    objs=[]
    for n,v,i in scene():
        if v[:,0].min()>PDB_X+14. or v[:,0].max()<PDB_BACK-14.:continue
        names.append(n)
        verts=np.column_stack((v,np.full(len(v),len(names)-1))).astype("f")
        objs.append(ctx.vertex_array(pr,[(ctx.buffer(verts.tobytes()),"3f f","v","code")],index_buffer=ctx.buffer(i.astype("i").tobytes())))
    w=1120
    fb=ctx.simple_framebuffer((w,w),2,dtype="f4")
    fb.use()
    ctx.enable(gl.DEPTH_TEST)
    data=[]
    for direction,start in [(-1.,PDB_BACK+.01),(1.,PDB_X-.01)]:
        fb.clear(14.,0.,depth=1.)
        pr["sign"].value=direction
        pr["start"].value=start
        for obj in objs:obj.render(gl.TRIANGLES)
        pixels=np.frombuffer(fb.read(components=2,dtype='f4'),dtype=np.float32).reshape(w,w,2)
        data.append(pixels[::-1].copy())
    np.savez(WORK/"body08"/"board_space.npz",Z=np.array(data),ids=np.array(names))
    out=[]
    for j,t in enumerate(data):
        q=cv2.applyColorMap(np.uint8(np.clip(t[:,:,0]*23.,0,255)),cv2.COLORMAP_TURBO)
        line=lambda y,z:(round(w/2-16*y),round(w/2-16*z))
        pts=np.array([line(*p) for p in PDB_CONTOUR],np.int32)
        cv2.polylines(q,[pts],True,(255,255,255),2)
        for y,z in PDB_MOUNTS:cv2.circle(q,line(y,z),50,(255,255,255),2)
        for k in range(-30,31,5):
            cv2.line(q,line(k,32),line(k,-32),(30,40,15),1)
            cv2.line(q,line(32,k),line(-32,k),(30,40,15),1)
            cv2.putText(q,str(k),line(34,k),cv2.FONT_HERSHEY_SIMPLEX,.78,(255,255,255),2)
            cv2.putText(q,str(k),line(-k,33),cv2.FONT_HERSHEY_SIMPLEX,.78,(255,255,255),2)
        out.append(cv2.resize(q,(580,580)))
    cv2.imwrite(str(ROOT/"deliveries/video1_preview/pcbspace10.jpg"),np.hstack(out))
    for t in data:
        for i in range(1,len(names)):
            d=t[:,:,0][t[:,:,1]==i]
            if len(d)>1800:print(names[i],round(float(d.min()),2),round(float(d.max()),2),round(len(d)/256))
if __name__=="__main__":field()
