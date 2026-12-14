# Concatena los segmentos de voz con pausas dramáticas y genera voz.mp3 + timeline.json
import json, subprocess, numpy as np
SR=24000
segs=json.load(open("segs.json"))
LEAD=0.8
GAPS=[1.3,1.3,1.3,1.1,1.4,1.4,0.8,1.4,1.1]
TARGET=65.0
def load(i):
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",f"seg{i}.mp3","-f","f32le","-ac","1","-ar",str(SR),"-"])
    return np.frombuffer(raw,np.float32)
out=[np.zeros(int(LEAD*SR),np.float32)]; t=LEAD; words=[]; seginfo=[]
for i,s in enumerate(segs):
    a=load(i); w=s["words"]
    st=max(0,w[0]["t"]-0.06); en=min(len(a)/SR, w[-1]["t"]+w[-1]["d"]+(0.45 if i==len(segs)-1 else 0.18))
    a=a[int(st*SR):int(en*SR)]
    # fade corto para evitar clicks
    f=int(0.01*SR); a=a.copy(); a[:f]*=np.linspace(0,1,f); a[-f:]*=np.linspace(1,0,f)
    seginfo.append({"i":i,"start":t,"end":t+len(a)/SR,"text":s["text"]})
    for x in w: words.append({"w":x["w"],"t":t+x["t"]-st,"e":t+x["t"]-st+x["d"],"seg":i})
    out.append(a); t+=len(a)/SR
    if i<len(GAPS):
        out.append(np.zeros(int(GAPS[i]*SR),np.float32)); t+=GAPS[i]
voice_end=t
out.append(np.zeros(int(max(0,TARGET-t)*SR),np.float32))
v=np.concatenate(out)
open("voz.f32","wb").write(v.tobytes())
subprocess.run(["ffmpeg","-y","-v","error","-f","f32le","-ar",str(SR),"-ac","1","-i","voz.f32","-c:a","libmp3lame","-b:a","192k","voz.mp3"],check=True)
json.dump({"duration":len(v)/SR,"voice_end":voice_end,"segments":seginfo,"words":words},open("timeline.json","w"),ensure_ascii=False,indent=1)
print("voice_end",voice_end,"total",len(v)/SR)
