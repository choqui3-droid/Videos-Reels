"""Síntesis de SFX con numpy/scipy y mezcla detrás de la voz."""
import json, subprocess, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
SR = 48000; B = "../build/"
tl = json.load(open(B + "timeline.json")); ev = tl["events"]; T = tl["total"]
N = int(T * SR); mix = np.zeros(N, np.float32)
rng = np.random.default_rng(3)

def add(sig, t, gain):
    i = int(t * SR)
    if i < 0: sig = sig[-i:]; i = 0
    n = min(len(sig), N - i)
    if n > 0: mix[i:i + n] += sig[:n] * gain

def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)

def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], "band", fs=SR, output="sos"), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)

def tick(freq):
    n = int(0.025 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * freq * t) * 0.7 + bp(rng.standard_normal(n), 3000, 9000) * 0.3) * env(n, 0.0005, 0.006)

def whoosh(dur=0.55, up=True):
    n = int(dur * SR); x = rng.standard_normal(n); out = np.zeros(n)
    blk = 1024
    for k in range(0, n, blk):
        u = k / n; fc = 300 + (4500 if up else 2500) * (u if up else 1 - u) ** 1.3
        out[k:k + blk] = bp(x[k:k + blk], max(80, fc * 0.6), fc * 1.4, 1)
    w = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    return out * w / (np.abs(out).max() + 1e-9)

def alert(dur=0.95):
    n = int(dur * SR); t = np.arange(n) / SR
    f = np.where((t * 5).astype(int) % 2 == 0, 196.0, 147.0)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.tanh(2.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)))
    sub = np.sin(2 * np.pi * 55 * t) * 0.6
    e = np.minimum(1, t / 0.01) * np.clip((dur - t) / 0.15, 0, 1)
    return lp(s * 0.7 + sub, 1400) * e

def impact(dur=3.0, big=True):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 38 + 110 * np.exp(-t * 9)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.9 if big else 0.35))
    crack = lp(rng.standard_normal(n), 5000) * np.exp(-t / 0.05)
    tail_n = rng.standard_normal(n) * np.exp(-t / 0.8)
    rev = lp(tail_n, 2500) * 0.25
    # acorde brillante (épico) que florece
    chord = sum(np.sin(2 * np.pi * fr * t) for fr in (220, 277.2, 329.6, 440)) * 0.12 * np.exp(-t / 1.2) * np.minimum(1, t / 0.05)
    s = np.tanh(1.6 * (boom * 1.0 + crack * 0.6 + rev + (chord if big else 0)))
    return s

def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); out = np.zeros(n)
    for k in range(0, n, 2048):
        u = k / n; out[k:k + 2048] = bp(x[k:k + 2048], 400 + 3000 * u, 900 + 6000 * u, 1)
    return out / (np.abs(out).max() + 1e-9) * (t / dur) ** 2

# --- ticks durante subidas (se aceleran) ---
for a, b in tl["rises"]:
    t = a; k = 0
    while t < b:
        u = (t - a) / (b - a)
        add(tick(1800 + 1800 * u), t, 0.16)
        t += 0.085 - 0.05 * u; k += 1
    add(riser(b - a), a, 0.10)
# ticks más lentos y graves en caídas
for a, b in tl["crashes"]:
    t = a
    while t < b:
        add(tick(700), t, 0.10); t += 0.07
# --- alertas graves en caídas ---
for t in (ev["t2014"], ev["tdespl"]): add(alert(), t, 0.30)
for t in (ev["tcayo"], ev["t2018"]): add(impact(0.8, False), t, 0.30)
add(alert(0.6), ev["tcaida"], 0.18)
# --- whooshes en cambios de año ---
for t in tl["years"]: add(whoosh(), t - 0.32, 0.22)
# --- impacto épico a los 9 millones ---
add(riser(1.2), ev["t9m"] - 1.2, 0.16)
add(impact(3.5, True), ev["t9m"], 1.1)
# --- golpes suaves en récords + tarjeta final ---
for t in (ev["t100k"], ev["t2m"]): add(impact(1.2, False), t, 0.28)
end_card = tl["total"] - 1.7 + 0.05
add(whoosh(0.4), end_card - 0.25, 0.2); add(impact(1.5, False), end_card, 0.35)
# --- cama: drone grave + latido en la recta final ---
t = np.arange(N) / SR
drone = (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.4 * t + 0.3) + 0.3 * np.sin(2 * np.pi * 110 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.11 * t))
mix += lp(drone, 300).astype(np.float32) * 0.035
hb = ev["tpregunta"]
while hb < end_card:
    add(impact(0.35, False), hb, 0.16); add(impact(0.3, False), hb + 0.22, 0.10); hb += 0.85

sr, v = wavfile.read(B + "voz.wav"); v = v.astype(np.float32) / 32768
voice = np.zeros(N, np.float32); voice[:min(N, len(v))] = v[:N]
# ducking ligero de SFX bajo la voz
venv = np.convolve(np.abs(voice), np.ones(2400) / 2400, "same")
duck = 1 - 0.45 * np.clip(venv / (venv.max() * 0.3), 0, 1)
out = voice * 1.0 + mix * duck * 0.45
out = np.clip(out / np.abs(out).max() * 0.95, -1, 1)
wavfile.write(B + "mix.wav", SR, (out * 32767).astype(np.int16))
wavfile.write(B + "sfx_only.wav", SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
print("mix ok", T)
