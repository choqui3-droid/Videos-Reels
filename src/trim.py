"""Recorta silencios largos usando los tiempos de palabra + energía, y remapea los tiempos."""
import json, subprocess, numpy as np
from scipy.io import wavfile
SR = 48000
B = "../build/"
subprocess.run(["ffmpeg","-y","-v","error","-i",B+"voz_raw.mp3","-ac","1","-ar",str(SR),B+"voz_raw.wav"],check=True)
sr, a = wavfile.read(B+"voz_raw.wav"); a = a.astype(np.float32)/32768
words = json.load(open(B+"words_raw.json"))
# energía para detectar fin real de voz dentro de cada hueco
win = int(0.01*SR); env = np.sqrt(np.convolve(a**2, np.ones(win)/win, "same"))
thr = 0.012
MAXGAP, KEEP = 0.38, 0.26
cuts = []  # (start, end) a eliminar
bounds = [(0.0, words[0]["s"])] + [(words[i]["e"], words[i+1]["s"]) for i in range(len(words)-1)]
for gs, ge in bounds:
    # silencio real: zona dentro del hueco con energía baja
    i0, i1 = int(gs*SR), int(ge*SR)
    if i1 - i0 < MAXGAP*SR: continue
    seg = env[i0:i1]; quiet = np.where(seg < thr)[0]
    if len(quiet) == 0: continue
    qs, qe = i0+quiet[0], i0+quiet[-1]
    L = (qe-qs)/SR
    if L > MAXGAP:
        pad = KEEP/2
        cuts.append((qs/SR+pad, qe/SR-pad))
# silencio inicial
lead = words[0]["s"]
if lead > 0.08: cuts.insert(0, (0.0, lead-0.06)) if cuts and cuts[0][0] > lead else None
# cola: conservar 0.25 s tras la última palabra
end = words[-1]["e"] + 0.3
keep = []; t = 0.0
for cs, ce in sorted(cuts):
    if cs > t: keep.append((t, cs))
    t = max(t, ce)
keep.append((t, min(end, len(a)/SR)))
def remap(x):
    out = 0.0
    for ks, ke in keep:
        if x >= ke: out += ke-ks
        elif x >= ks: out += x-ks; break
        else: break
    return out
fade = int(0.008*SR); parts = []
for ks, ke in keep:
    p = a[int(ks*SR):int(ke*SR)].copy()
    if len(p) > 2*fade:
        p[:fade] *= np.linspace(0,1,fade); p[-fade:] *= np.linspace(1,0,fade)
    parts.append(p)
out = np.concatenate(parts)
wavfile.write(B+"voz.wav", SR, (np.clip(out,-1,1)*32767).astype(np.int16))
subprocess.run(["ffmpeg","-y","-v","error","-i",B+"voz.wav","-b:a","192k",B+"voz.mp3"],check=True)
# remapear palabras y separar tokens multi-palabra
res = []
for w in words:
    s, e = remap(w["s"]), remap(w["e"]); toks = w["w"].split()
    lens = np.array([len(x) for x in toks], float); acc = s
    for tk, l in zip(toks, lens):
        d = (e-s)*l/lens.sum(); res.append({"w": tk, "s": round(acc,3), "e": round(acc+d,3)}); acc += d
json.dump(res, open(B+"words.json","w"), ensure_ascii=False, indent=0)
print("cuts", len(cuts), "dur raw", len(a)/SR, "-> trimmed", len(out)/SR, "words", len(res))
