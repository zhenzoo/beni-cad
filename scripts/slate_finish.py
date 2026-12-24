from pathlib import Path
import cv2,numpy as np

def luma(v):return cv2.cvtColor(v,cv2.COLOR_BGR2GRAY)

def smooth_y(frame,filter_size=7):
    y=luma(frame)
    med=cv2.medianBlur(y,3)
    d=cv2.absdiff(y,med)
    sig=cv2.boxFilter(d,cv2.CV_32F,(9,9))
    grad=cv2.GaussianBlur(med,(5,5),1.13)
    x=cv2.Sobel(grad,cv2.CV_32F,1,0,scale=.125)
    z=cv2.Sobel(grad,cv2.CV_32F,0,1,scale=.125)
    strength=cv2.magnitude(x,z)
    mask=np.clip((sig-2.4)/10.,0.,1.)
    edge=np.clip((strength-1.3)/(4.3+sig*.38),0.,1.)
    edge=cv2.GaussianBlur(edge,(5,5),.97)
    amount=(.25+.71*mask)*(1.-.77*edge)
    reduced=cv2.bilateralFilter(med,filter_size,31.,2.53)
    mid=cv2.addWeighted(y,.54,med,.46,0.)
    low=cv2.bilateralFilter(mid,5,46.,1.85)
    soft=np.clip((sig-7.)*.18,0.,1.)
    alt=low+soft*(reduced.astype("f4")-low)
    b,g,r=cv2.split(frame)
    chroma=cv2.max(cv2.absdiff(b,r),cv2.absdiff(g,r))
    amount*=(1.-.88*np.clip((chroma.astype("f4")-21.)/43.,0.,1.))*np.clip((grad.astype("f4")-26.)/45.,.14,1.)
    change=(alt-y)*amount
    delta=np.abs(change)
    rnd=1.08*np.clip(mask*1.44,0.,1.)*(1.-.61*edge)
    change=np.where((delta>10.)&(sig>9.),change*np.minimum(1.1,rnd+.32),change)
    return np.clip(np.rint(change),-124.,127.).astype("i2")

def finish(rgb,focus=1.):
    if focus==0:return rgb.copy()
    delta=smooth_y(rgb)
    x=np.clip(rgb.astype("i2")+np.rint(delta*focus).astype("i2")[:,:,None],0,255).astype("u1")
    low=cv2.GaussianBlur(x,(3,3),.7)
    return cv2.addWeighted(x,1.08,low,-.08,0)

def review():
    from time import monotonic
    root=Path(__file__).resolve().parents[1]
    cv2.setNumThreads(2)
    p=root/"deliveries/video1_frames/engineering/assembly02"
    sheets=[]
    for job,f,x,y in [("test08b",4,398,114),("test08b",9,207,206),("test08c",6,607,201),("test08c",8,512,171),("loom08a",4,1184,271)]:
        im=cv2.imread(str(p/job/f"F{f:04d}.png"))
        tick=monotonic()
        result=finish(im)
        print(job,f,round(monotonic()-tick,3),cv2.PSNR(im,result),flush=True)
        sheets.append(np.hstack([view[y:y+310,x:x+508] for view in (im,result)]))
    cv2.imwrite(str(root/"deliveries/video1_preview/filters08b.jpg"),np.vstack(sheets),[cv2.IMWRITE_JPEG_QUALITY,97])
if __name__=="__main__":review()
