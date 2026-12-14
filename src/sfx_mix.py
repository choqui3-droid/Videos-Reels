"""Sintetiza SFX (whoosh, pop, impacto) con numpy/scipy y los mezcla bajo la voz. Salida: 28.0 s exactos."""
import json, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
tl = json.load(open(sys.argv[1]))
sr, voice = wavfile.read(sys.argv[2]); assert sr == SR
voice = voice.astype(np.float32) / 32768.0
N = int(tl["duration"] * SR)
rng = np.random.default_rng(7)

def env(n, a, r):
    e = np.ones(n, np.float32); ai = int(a * SR)
    e[:ai] = np.linspace(0, 1, ai); e *= np.exp(-np.linspace(0, r, n)); return e

def whoosh(d=0.55):
    n = int(d * SR); t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # filtro pasa-banda que barre de grave a agudo (whoosh)
    out = np.zeros(n, np.float32); blk = 512; zi = None
    for k in range(0, n, blk):
        f = 300 + 5200 * (k / n) ** 1.6
        b, a = signal.butter(2, [f * 0.6 / (SR / 2), min(0.99, f * 1.4 / (SR / 2))], "band")
        if zi is None: zi = signal.lfilter_zi(b, a) * 0
        out[k:k + blk], zi = signal.lfilter(b, a, noise[k:k + blk], zi=zi)
    shape = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return out * shape / (np.abs(out).max() + 1e-9)

def pop(f0=1400, d=0.09):
    n = int(d * SR); t = np.arange(n) / SR
    f = f0 * (1 + 1.2 * np.exp(-t * 60))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 55)
    s += 0.3 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR) * np.exp(-t * 90)
    return (s / np.abs(s).max()).astype(np.float32)

def impact(d=0.45):
    n = int(d * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 9) + 45) / SR) * np.exp(-t * 9)
    click = rng.standard_normal(n) * np.exp(-t * 120) * 0.25
    return ((s + click) / 1.25).astype(np.float32)

bank = {"whoosh": (whoosh(), 0.20), "pop": (pop(1500), 0.17), "pop_soft": (pop(950, 0.07), 0.10), "impact": (impact(), 0.24)}
fx = np.zeros(N, np.float32)
for e in tl["sfx"]:
    s, g = bank[e["type"]]; a = int(e["t"] * SR); b = min(N, a + len(s))
    fx[a:b] += s[:b - a] * g

# ducking: baja los SFX un poco más mientras suena la voz
v = np.zeros(N, np.float32); v[:min(N, len(voice))] = voice[:N]
envv = np.convolve(np.abs(v), np.ones(2400) / 2400, "same")
duck = 1 - 0.45 * np.clip(envv / 0.05, 0, 1)
mix = v + fx * duck
mix = mix / max(1.0, np.abs(mix).max() / 0.95)
wavfile.write(sys.argv[3], SR, (mix * 32767).astype(np.int16))
print("mezcla %.3fs, %d sfx" % (len(mix) / SR, len(tl["sfx"])))
