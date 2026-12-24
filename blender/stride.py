import os,json,struct
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.interpolate import PchipInterpolator
root=Path(__file__).resolve().parents[1]
work=root/'deliveries/video1_frames/presentation'
asset=Path(os.environ['VIBECODING_ROOT'])/'OBSBOT/OBSBOT-baseball/tc101s-physical-model/assets/football/athlete-rig.glb'
with asset.open('rb') as f:
    f.seek(12)
    size=struct.unpack('<II',f.read(8))[0]
    gltf=json.loads(f.read(size))
    f.read(8)
    raw=f.read()
def data(idx):
    a=gltf['accessors'][idx]
    v=gltf['bufferViews'][a['bufferView']]
    n=a['count']
    start=v.get('byteOffset',0)+a.get('byteOffset',0)
    return np.frombuffer(raw,dtype='<f4',count=n*{'VEC3':3,'VEC4':4}[a['type']],offset=start).reshape(n,-1)
anim=next(a for a in gltf['animations'] if a['name']=='Run')
samples={(c['target']['node'],c['target']['path']):data(anim['samplers'][c['sampler']]['output']) for c in anim['channels']}
def rig(i):
    pos={}
    def visit(idx,base):
        ob=gltf['nodes'][idx]
        def channel(k):
            return samples[idx,k][i] if (idx,k) in samples else ob[k]
        transform=np.eye(4)
        transform[:3,:3]=Rotation.from_quat(channel('rotation')).as_matrix()@np.diag(channel('scale'))
        transform[:3,3]=channel('translation')
        m=base@transform
        pos[ob['name'].split(':')[-1]]=m[:3,3][[2,0,1]]*1000
        for c in ob.get('children',[]):visit(c,m)
    visit(0,np.eye(4))
    return {k:p-[pos['Hips'][0],0,0] for k,p in pos.items()}
def loft(p,q,profile,depth):
    u=q-p
    u=u/np.linalg.norm(u)
    r=np.cross(u,[0,1,0])
    r=r/np.linalg.norm(r)
    y=np.cross(u,r)
    t=np.linspace(-.08,1.08,19)
    radius=PchipInterpolator(np.linspace(-.08,1.08,len(profile)),profile)(t)
    a=np.arange(21)*np.pi*.1
    pts=p+(q-p)*t[:,None,None]+radius[:,None,None]*(np.cos(a)[:,None]*r+depth*np.sin(a)[:,None]*y)
    normal=np.cross(np.gradient(pts,axis=1),np.gradient(pts,axis=0))
    normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-8)
    verts=np.concatenate([pts,normal,np.zeros((*pts.shape[:2],2))],axis=2)
    v=np.stack([verts[:-1,:-1],verts[1:,:-1],verts[1:,1:],verts[:-1,1:]],axis=2)
    return v[:,:,[0,1,2,2,3,0]].reshape(-1,8).astype('f')
buf={}
for i in range(21):
    p=rig(i)
    if i==0:print({k:p[k] for k in ('Hips','LeftLeg','HeadTop_End','LeftFoot')})
    pieces=[]
    def add(a,b,r,y=1):
        pieces.append(loft(p[a],p[b],r,y))
    add('Hips','Neck',[1,119,123,110,115,119,99,1],1.52)
    add('Neck','Head',[1,57,52,58,1])
    add('Head','HeadTop_End',[1,83,104,101,83,1],.8)
    for side in ('Left','Right'):
        for a,b,r,y in [('Shoulder','Arm',[1,77,87,77,1],1),('Arm','ForeArm',[1,72,69,63,46,40,1],1),('ForeArm','Hand',[1,45,49,40,30,24,1],1),('Hand','HandMiddle2',[1,33,47,40,1],1),('UpLeg','Leg',[1,97,104,99,81,62,53,1],.96),('Leg','Foot',[1,57,64,56,39,33,36,1],.88),('Foot','Toe_End',[1,57,65,53,34,29,1],1.18)]:
            add(side+a,side+b,r,y)
    buf['athlete'+str(i)]=np.concatenate(pieces)
bottom=min(v[:,2].min() for v in buf.values())
for v in buf.values():
    v[:,2]-=bottom
    v[:,:3]*=.90
np.savez(work/'stride.npz',**buf)
