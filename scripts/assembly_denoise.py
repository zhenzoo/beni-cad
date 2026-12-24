import os,ctypes as ct
from pathlib import Path
import numpy as np
import cv2

class Denoise:
    def __init__(self,width,height,cores=4):
        root=Path(os.environ["ProgramFiles"])/"Blender Foundation/Blender 5.3/blender.shared"
        os.environ["PATH"]=str(root)+os.pathsep+os.environ["PATH"]
        self.search=os.add_dll_directory(str(root))
        core=ct.CDLL(str(root/"OpenImageDenoise.dll"))
        self.core=core
        void,ptr,size,name=ct.c_void_p,ct.c_char_p,ct.c_size_t,ct.c_int
        def fn(tag,res,*args):
            f=getattr(core,"oidn"+tag)
            f.restype=res
            f.argtypes=list(args)
            setattr(self,tag,f)
        fn("NewDevice",void,name)
        fn("CommitDevice",None,void)
        fn("SetDeviceInt",None,void,ptr,name)
        fn("GetDeviceError",name,void,ct.POINTER(ptr))
        fn("NewFilter",void,void,ptr)
        fn("SetSharedFilterImage",None,void,ptr,void,name,size,size,size,size,size)
        fn("SetFilterBool",None,void,ptr,ct.c_bool)
        fn("CommitFilter",None,void)
        fn("ExecuteFilter",None,void)
        fn("ReleaseFilter",None,void)
        fn("ReleaseDevice",None,void)
        self.device=self.NewDevice(1)
        if not self.device:self.check()
        if not self.device:raise RuntimeError("missing CPU device")
        self.SetDeviceInt(self.device,b"numThreads",cores)
        self.CommitDevice(self.device)
        self.check()
        self.kernel=self.NewFilter(self.device,b"RT")
        self.check()
        self.src=np.empty((height,width,3),"f4")
        self.out=np.empty_like(self.src)
        for key,arr in [(b"color",self.src),(b"output",self.out)]:
            self.SetSharedFilterImage(self.kernel,key,arr.ctypes.data,3,width,height,0,12,12*width)
        self.SetFilterBool(self.kernel,b"srgb",True)
        self.CommitFilter(self.kernel)
        self.check()
    def check(self):
        text=ct.c_char_p()
        e=self.GetDeviceError(self.device,ct.byref(text))
        if e:raise ValueError((e,text.value))
    def apply(self,frame,blend=.7):
        np.multiply(frame[:,:,::-1],1./255.,out=self.src)
        self.ExecuteFilter(self.kernel)
        self.check()
        if not np.all(np.isfinite(self.out)):raise ValueError("nonfinite")
        base=np.uint8(np.clip(self.out[:,:,::-1]*255.+.5,0,255))
        blur=cv2.GaussianBlur(base,(5,5),1.12)
        high=cv2.convertScaleAbs(cv2.subtract(base,blur,dtype=cv2.CV_16S))
        edge=cv2.cvtColor(high,cv2.COLOR_BGR2GRAY)
        mix=cv2.addWeighted(frame,1.-blend,base,blend,0)
        sharp=cv2.addWeighted(frame,.69,base,.31,0)
        cv2.copyTo(sharp,cv2.dilate(cv2.inRange(edge,6,255),np.ones((3,3),"u1")),mix)
        return mix
    def close(self):
        self.ReleaseFilter(self.kernel)
        self.ReleaseDevice(self.device)
        self.search.close()

def sample():
    from time import monotonic
    root=Path(__file__).resolve().parents[1]
    cv2.setNumThreads(2)
    p=root/"deliveries/video1_frames/engineering/assembly02"
    dn=Denoise(1120,630,4)
    sheets=[]
    for job,f,x,y in [("test08b",4,398,114),("test08b",9,207,206),("test08c",6,607,201),("test08c",8,512,171)]:
        im=cv2.imread(str(p/job/f"F{f:04d}.png"))
        tick=monotonic()
        result=dn.apply(im)
        print(job,f,round(monotonic()-tick,3),cv2.PSNR(im,result),flush=True)
        sheets.append(np.hstack([view[y:y+310,x:x+508] for view in (im,result)]))
    dn.close()
    cv2.imwrite(str(root/"deliveries/video1_preview/filters08.jpg"),np.vstack(sheets),[cv2.IMWRITE_JPEG_QUALITY,97])
if __name__=="__main__":sample()
