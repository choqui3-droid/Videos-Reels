"""Diseño sonoro sintetizado con numpy/scipy -> sfx.wav (mismo timeline que el video)."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
from timeline import BEATS, JUMPS, DUR, T45, T2H, T12, bpm_at, wt

SR = 48000
N = int(DUR * SR) + SR
out = np.zeros(N)
rng = np.random.default_rng(11)


def add(sig, t, gain=1.0):
    i = int(t * SR)
    if i < 0:
        sig, i = sig[-i:], 0
    n = min(len(sig), N - i)
    out[i:i + n] += sig[:n] * gain


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def thump(f0=55, f1=38, dur=0.22, decay=0.06):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.25 * np.sin(2 * ph)
    click = sosfilt(butter(2, 900, "lp", fs=SR, output="sos"), rng.standard_normal(n)) * np.exp(-t / 0.004)
    return (s + 0.6 * click) * env(n, 0.003, decay)


# --- latidos sincronizados con el ECG (lub-dub)
for b in BEATS:
    bpm = bpm_at(b)
    g = 0.30
    if T45 <= b < T2H:
        g = 0.42
    if T2H <= b < T12:
        g = 0.24
    add(thump(60, 40, 0.25, 0.07), b, g)
    add(thump(70, 48, 0.2, 0.05), b + 0.12 * min(1, 80 / bpm), g * 0.65)


# --- whoosh en cada salto de tiempo
def whoosh(dur=0.75):
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    sig = np.zeros(n)
    blocks = 30
    for k in range(blocks):
        a, bnd = k * n // blocks, (k + 1) * n // blocks
        fc = 300 + 5200 * np.sin(np.pi * k / blocks) ** 2
        sos = butter(2, [fc * 0.6, min(fc * 1.6, 20000)], "bp", fs=SR, output="sos")
        sig[a:bnd] = sosfilt(sos, noise[max(0, a - 2000):bnd])[-(bnd - a):]
    shape = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2.2
    return sig * shape / (np.abs(sig).max() + 1e-9)


for j in JUMPS:
    add(whoosh(), j - 0.38, 0.55)
    # impacto sub al aterrizar el número
    add(thump(90, 35, 0.5, 0.14), j, 0.7)

# --- apagón / caída en el bajón de 2 h
tg = wt("golpe")
n = int(1.6 * SR)
t = np.arange(n) / SR
f = 420 * np.exp(-t * 2.4) + 30
ph = 2 * np.pi * np.cumsum(f) / SR
saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
down = sosfilt(butter(2, 1800, "lp", fs=SR, output="sos"), saw * 0.6 + np.sin(ph))
down *= env(n, 0.01, 0.6)
add(down, tg - 0.05, 0.55)
add(thump(80, 28, 1.2, 0.35), tg - 0.02, 1.0)
crack = rng.standard_normal(int(0.5 * SR)) * (rng.random(int(0.5 * SR)) > 0.985)
add(sosfilt(butter(2, 3000, "hp", fs=SR, output="sos"), crack) * 0.8, tg, 0.5)

# --- pops suaves en los pop-ups informativos
for frag in ["sangre", "presión", "receptores", "engañándote", "dopamina", "estimulante",
             "desploma", "agotado", "eliminar", "corazón"]:
    n = int(0.08 * SR)
    t = np.arange(n) / SR
    pop = np.sin(2 * np.pi * (900 + 600 * np.exp(-t / 0.01)) * t) * np.exp(-t / 0.018)
    add(pop, wt(frag) - 0.1, 0.18)

# --- cama tensa muy baja (dron) que sube en el pico y cae en el bajón
t = np.arange(N) / SR
lvl = np.interp(t, [0, T45, T2H - 0.2, T2H + 0.3, T12, DUR], [0.03, 0.05, 0.09, 0.0, 0.03, 0.035])
drone = (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.5 * t + np.sin(t * 0.7))) * lvl
out += drone

out = out[: int(DUR * SR)]
out = out / max(1e-9, np.abs(out).max()) * 0.9
wavfile.write("sfx.wav", SR, (out * 32767).astype(np.int16))
print("sfx ok", len(out) / SR)
