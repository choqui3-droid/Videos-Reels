"""Recorta silencios muertos de voz_raw.mp3 -> voz.mp3 y remapea tiempos de palabras -> words.json"""
import json, subprocess, numpy as np
from scipy.io import wavfile
SR = 48000
subprocess.run(["ffmpeg","-y","-v","error","-i","voz_raw.mp3","-ac","1","-ar",str(SR),"raw.wav"],check=True)
sr, a = wavfile.read("raw.wav"); a = a.astype(np.float32)/32768
words = json.load(open("words_raw.json"))
SENT_KEEP, COMMA_KEEP, MARGIN = 0.26, 0.13, 0.05
cuts = []  # (start,end) a eliminar
# silencio inicial
lead = max(0, words[0]["s"]-0.06); cuts.append((0, lead))
for p, n in zip(words, words[1:]):
    g = n["s"] - p["e"]
    keep = SENT_KEEP if g > 0.5 else COMMA_KEEP
    if g > keep + 0.02:
        mid0 = p["e"] + MARGIN; mid1 = n["s"] - (keep - MARGIN)
        if mid1 > mid0: cuts.append((mid0, mid1))
def remap(t):
    sh = 0
    for c0, c1 in cuts:
        if t >= c1: sh += c1 - c0
        elif t > c0: sh += t - c0
    return t - sh
# construir audio con micro crossfade
F = int(0.008*sr); out = []; pos = 0
for c0, c1 in cuts:
    i0, i1 = int(c0*sr), int(c1*sr)
    seg = a[pos:i0].copy()
    if len(seg) > 2*F:
        seg[:F] *= np.linspace(0,1,F) if pos>0 else 1; seg[-F:] *= np.linspace(1,0,F)
    out.append(seg); pos = i1
seg = a[pos:].copy(); seg[:F] *= np.linspace(0,1,F)
# recorta cola silenciosa dejando 0.35 s
end = int((words[-1]["e"] - (words[-1]["e"]-remap(words[-1]["e"])) ) * sr)
out.append(seg); y = np.concatenate(out)
last = int((remap(words[-1]["e"]) + 0.35)*sr); y = y[:last]
wavfile.write("voz.wav", sr, (np.clip(y,-1,1)*32767).astype(np.int16))
subprocess.run(["ffmpeg","-y","-v","error","-i","voz.wav","-c:a","libmp3lame","-b:a","192k","voz.mp3"],check=True)
nw = [{"w":w["w"],"s":round(remap(w["s"]),3),"e":round(remap(w["e"]),3)} for w in words]
json.dump(nw, open("words.json","w"), ensure_ascii=False, indent=0)
print("duracion", len(y)/sr)
