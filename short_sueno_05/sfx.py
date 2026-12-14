# Diseño sonoro sintetizado (numpy/scipy): whooshes, alarma médica, impactos y pulso grave.
# Mezcla los SFX detrás de la voz con ducking y genera mezcla.wav
import json, subprocess, math
import numpy as np
from scipy.signal import butter, sosfilt
import render as R

SR = 48000
DUR = R.DUR
N = int(DUR * SR)
rng = np.random.default_rng(5)


def env_ad(n, a, d):
    e = np.ones(n)
    na = int(a * SR)
    e[:na] = np.linspace(0, 1, na)
    e[na:] = np.exp(-np.linspace(0, 1, n - na) * d)
    return e


def add(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i < 0:
        sig = sig[-i:]
        i = 0
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def whoosh(length=0.9, f0=300, f1=4000):
    n = int(length * SR)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    # barrido de un filtro paso banda por bloques
    blk = 512
    for k in range(0, n, blk):
        p = k / n
        fc = f0 * (f1 / f0) ** (math.sin(p * math.pi) ** 1.5)
        sos = butter(2, [max(40, fc * 0.6), min(SR / 2 - 100, fc * 1.4)], "bandpass", fs=SR, output="sos")
        out[k:k + blk] = sosfilt(sos, noise[k:k + blk])
    e = np.sin(np.linspace(0, math.pi, n)) ** 2
    return out * e / (np.abs(out).max() + 1e-9)


def beep(freq=880, length=0.16):
    n = int(length * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * math.pi * freq * t) + 0.25 * np.sin(2 * math.pi * freq * 2 * t)
    e = np.minimum(1, np.minimum(t / 0.01, (length - t) / 0.03))
    return s * np.clip(e, 0, 1)


def monitor_alarm():
    # pitido de monitor médico: dos tonos suaves
    out = np.zeros(int(0.75 * SR))
    for k, f in enumerate((988, 988, 784)):
        b = beep(f, 0.14)
        i = int(k * 0.22 * SR)
        out[i:i + len(b)] += b
    return out


def impact(length=1.6):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = 55 + 70 * np.exp(-t * 9)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t * 3.2)
    nz = sosfilt(butter(2, 900, "low", fs=SR, output="sos"), rng.standard_normal(n)) * np.exp(-t * 18) * 0.6
    return (s + nz) / 1.3


def thump(length=0.35):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = 48 + 20 * np.exp(-t * 25)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
    return s * np.minimum(1, t / 0.004)


def tick():
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 90)


sfx = np.zeros(N)

# Whoosh en cada cambio de día (pico justo en el cambio)
for (t0, label, _, _) in R.DAYS[1:]:
    add(sfx, whoosh(0.9), t0 - 0.55, 0.30)
# whoosh de entrada
add(sfx, whoosh(0.8), 0.0, 0.22)

# Impactos graves en el segundo gancho y alertas rojas
for t0 in R.ALERTS:
    add(sfx, impact(), t0, 0.42)

# Pitido de alarma médica cuando la batería llega al rojo (<= 25 %) y en el crítico 12 %
t_red = next(i / 100 for i in range(int(R.T_DAY5 * 100), int(DUR * 100)) if R.interp(R.BATT, i / 100) <= 25.5)
t_crit = R.word_t(5, "alcohol") + 0.9
t_back = R.word_t(7, "recupera") + 0.4
for t0 in (t_red, t_crit, t_crit + 2.0, t_back):
    add(sfx, monitor_alarm(), t0, 0.14)

# Ticks sutiles en los callouts
for c in R.CALLOUTS:
    add(sfx, tick(), c[0], 0.08)

# Pulso grave continuo de tensión (latido) que acelera con el estrés
t = 0.0
while t < DUR - 0.4:
    stress = (100 - R.interp(R.BATT, t)) / 88
    bpm = 62 + 38 * stress
    g = 0.08 + 0.06 * stress
    add(sfx, thump(), t, g)
    add(sfx, thump(), t + 0.24, g * 0.6)
    t += 60 / bpm

# Dron grave muy bajo
tt = np.arange(N) / SR
drone = (np.sin(2 * np.pi * 41.2 * tt) + 0.5 * np.sin(2 * np.pi * 61.7 * tt + 1)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * tt))
drone *= 0.035
fade = np.minimum(1, np.minimum(tt / 1.5, (DUR - tt) / 1.0))
sfx += drone * fade

# ---- voz ----
raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", "voz.mp3", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
voice = np.frombuffer(raw, np.float32).astype(np.float64)
voice = np.pad(voice, (0, max(0, N - len(voice))))[:N]

# Ducking: SFX bajan cuando habla la voz
env = np.abs(voice)
win = int(0.08 * SR)
env = np.convolve(env, np.ones(win) / win, "same")
env = env / (env.max() + 1e-9)
duck = 1 - 0.45 * np.clip(env * 4, 0, 1)
sfx_l = sfx * duck

mix = voice * 0.95 + sfx_l
mix *= np.minimum(1, (DUR - tt) / 0.5)  # fundido final
mix = mix / (np.abs(mix).max() + 1e-9) * 0.95
stereo = np.stack([mix, mix], 1).astype(np.float32)
open("mezcla.f32", "wb").write(stereo.tobytes())
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "mezcla.f32",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "mezcla.wav"], check=True)
print("ok", DUR, "red beep", t_red)
