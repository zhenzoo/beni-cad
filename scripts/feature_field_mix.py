import numpy as np
from scipy import ndimage,signal

def scene_audio(pcm,fs=48000):
    if len(pcm)!=6*fs or pcm.shape!=(6*fs,2):raise ValueError(pcm.shape)
    f,t,fft=signal.stft(pcm.T,fs,nperseg=1536,noverlap=1344)
    m=np.sqrt((abs(fft)**2).mean(0))
    floor=ndimage.median_filter(m,size=(29,1))
    lateral=ndimage.gaussian_filter1d(floor,sigma=2.0,axis=1)
    def curve(x,a,b):return .5-.5*np.cos(np.pi*np.clip((x-a)/(b-a),0.,1.))
    band=(curve(f,940.,1380.)*(1.-curve(f,3460.,5100.)))[:,None]
    later=curve(t,3.61,4.93)[None,:]
    emphasis=curve(m/(lateral+2.e-6),1.8,5.)*curve(m,2.e-4,.00185)
    tonal=ndimage.gaussian_filter(ndimage.maximum_filter(emphasis,(4,5)),(1.,1.15))
    gain=10.**(-band*(tonal*(13.+4.*later)+6.5*later)/20.)
    _,sound=signal.istft(fft*gain,fs,nperseg=1536,noverlap=1344)
    return sound.T[:len(pcm)].copy()
