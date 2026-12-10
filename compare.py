from pathlib import Path
import sys
import json
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
import librosa

def describe(path):
    stereo,sr=sf.read(path,dtype="float32")
    mono=resample_poly(stereo.mean(axis=1),1,2)
    spectrum=abs(librosa.stft(mono,n_fft=2048,hop_length=441))
    mel=librosa.feature.melspectrogram(S=spectrum**2,sr=22050,n_fft=2048,n_mels=64)
    chroma=librosa.feature.chroma_stft(S=spectrum**2,n_fft=2048,hop_length=441,sr=22050,tuning=0)
    onset=np.mean(np.maximum(0,np.diff(np.log1p(mel),axis=1)),axis=0)
    rms=np.sqrt(np.mean(stereo[:len(stereo)//4410*4410].reshape(-1,4410,2)**2,axis=(1,2)))
    return stereo,chroma,mel,onset,rms

def compare(src,dest):
    a,ca,ma,oa,ra=describe(src)
    b,cb,mb,ob,rb=describe(dest)
    active=ma.sum(axis=0)>ma.sum(axis=0).max()*.0001
    cosine=np.sum(ca*cb,axis=0)/np.maximum(1e-9,np.linalg.norm(ca,axis=0)*np.linalg.norm(cb,axis=0))
    db=lambda x: 10*np.log10(np.maximum(x,1e-10))
    select=ma[:,active]>ma.max()*1e-6
    return dict(frames=len(b),channel_count=b.shape[1],rate_hz=44100,
        sample_domain_snr_db=float(db(np.mean(a*a)/np.mean((a-b)**2))),
        waveform_correlation=float(np.corrcoef(a.reshape(-1)[::8],b.reshape(-1)[::8])[0,1]),
        rms_100ms_correlation=float(np.corrcoef(ra,rb)[0,1]),
        onset_strength_20ms_correlation=float(np.corrcoef(oa,ob)[0,1]),
        median_frame_chroma_cosine=float(np.median(cosine[active])),
        mean_abs_mel_power_error_db=float(np.mean(np.abs(db(ma[:,active])-db(mb[:,active]))[select])),
        peak=float(np.abs(b).max()))
if __name__=="__main__":
    print(json.dumps(compare(sys.argv[1],sys.argv[2]),indent=2))
