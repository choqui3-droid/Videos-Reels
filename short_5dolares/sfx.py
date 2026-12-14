# Diseño sonoro sintetizado (numpy/scipy) y mezcla con la voz -> mezcla.wav
import math, subprocess
import numpy as np
from scipy.signal import butter, sosfilt
import render as R

SR = 48000
DUR = R.DUR
N = int(DUR * SR)
rng = np.random.default_rng(7)
T = lambda n: np.arange(n) / SR
EVENTS = []  # tiempos de SFX, para comprobar la regla de "un sonido cada 3 s"


def add(buf, sig, t, gain=1.0):
    EVENTS.append(t)
    i = int(t * SR)
    if i < 0:
        sig, i = sig[-i:], 0
    j = min(len(buf), i + len(sig))
    if j > i:
        buf[i:j] += sig[: j - i] * gain


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def lp(x, f):
    return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)


def hp(x, f):
    return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def coin():
    n = int(0.7 * SR); t = T(n)
    s = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in
            ((2093, 1, 7), (2637, 0.7, 9), (4186, 0.4, 12), (5274, 0.25, 15)))
    s[int(0.06 * SR):] += 0.8 * s[: n - int(0.06 * SR)]  # segundo "ting"
    return norm(s) * np.minimum(1, t / 0.002)


def whoosh(length=0.7):
    n = int(length * SR); out = np.zeros(n); noise = rng.standard_normal(n); blk = 512
    for k in range(0, n, blk):
        p = k / n
        fc = 250 * (5000 / 250) ** (math.sin(p * math.pi) ** 1.4)
        out[k:k + blk] = bp(noise[k:k + blk], max(60, fc * 0.6), min(20000, fc * 1.5))
    return norm(out) * np.sin(np.linspace(0, math.pi, n)) ** 2


def fire(length):
    n = int(length * SR); t = T(n)
    roar = lp(rng.standard_normal(n), 500) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t) ** 2)
    crack = np.zeros(n)
    for i in rng.integers(0, n - 2000, int(length * 18)):
        m = 600
        crack[i:i + m] += hp(rng.standard_normal(m), 2500) * np.exp(-np.arange(m) / 90) * rng.uniform(0.3, 1)
    return norm(roar) * 0.6 + norm(crack) * 0.5


def grind(length):
    n = int(length * SR); t = T(n)
    s = lp(rng.standard_normal(n), 1200) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * t)))
    return norm(s + 0.3 * np.sin(2 * np.pi * 70 * t))


def alert(length=0.5):
    n = int(length * SR); t = T(n)
    f = np.where((t * 8).astype(int) % 2 == 0, 880, 660)
    s = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5 + np.sin(2 * np.pi * np.cumsum(f) / SR)
    return lp(s, 3500) * np.minimum(1, (length - t) / 0.05) / 1.5


def buzzer():
    n = int(0.55 * SR); t = T(n)
    s = np.sign(np.sin(2 * np.pi * 110 * t)) + 0.5 * np.sign(np.sin(2 * np.pi * 116 * t))
    return lp(s, 1800) * np.exp(-t * 2) / 1.5


def crack():
    n = int(0.4 * SR); t = T(n)
    return norm(hp(rng.standard_normal(n), 1200) * np.exp(-t * 14) + lp(rng.standard_normal(n), 300) * np.exp(-t * 20))


def tick(f=1400):
    n = int(0.08 * SR); t = T(n)
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 60)


def riser(length):
    n = int(length * SR); t = T(n)
    f = 120 * (8 ** (t / length))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * bp(rng.standard_normal(n), 800, 6000)
    return s * (t / length) ** 2


def shatter():
    n = int(1.0 * SR); t = T(n)
    s = hp(rng.standard_normal(n), 3000) * np.exp(-t * 6)
    for _ in range(25):
        i = rng.integers(0, int(0.6 * SR)); f = rng.uniform(3000, 8000); m = int(0.12 * SR)
        s[i:i + m] += 0.5 * np.sin(2 * np.pi * f * T(m)) * np.exp(-T(m) * 40)
    return norm(s)


def impact():
    n = int(3.0 * SR); t = T(n)
    f = 38 + 90 * np.exp(-t * 6)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6)
    hit = lp(rng.standard_normal(n), 2500) * np.exp(-t * 9)
    tail = lp(rng.standard_normal(n), 600) * np.exp(-t * 1.8) * 0.3
    return norm(boom * 1.2 + hit * 0.6 + tail)


def kaching():
    s = coin()
    n = int(0.25 * SR)
    bell = np.sin(2 * np.pi * 3135 * T(n)) * np.exp(-T(n) * 10)
    out = np.zeros(len(s) + int(0.12 * SR))
    out[: n] += bell * 0.7
    out[int(0.12 * SR):] += s
    return norm(out)


def thump():
    n = int(0.3 * SR); t = T(n)
    return np.sin(2 * np.pi * np.cumsum(50 + 30 * np.exp(-t * 30)) / SR) * np.exp(-t * 12)


def pop_():
    n = int(0.12 * SR); t = T(n)
    return np.sin(2 * np.pi * np.cumsum(300 + 900 * np.exp(-t * 40)) / SR) * np.exp(-t * 30)


sfx = np.zeros(N)
A = R.ACT
wt = R.word_t

# whoosh en cada cambio de acto (pico en el corte)
for a in range(2, 7):
    add(sfx, whoosh(), A[a] - 0.35, 0.45)

# ACTO 1: moneda en cada -$5 (cada segundo) + pops en cada icono
for k in range(0, int(A[2])):
    add(sfx, coin(), k + 0.02, 0.10)
for s in R.A1_SPOT[1:]:
    add(sfx, pop_(), s[0], 0.25)
add(sfx, alert(0.6), wt(1, "trampa"), 0.16)

# ACTO 2: fuego + trituradora, alertas de pérdida
L2 = A[3] - A[2]
f = fire(L2) * np.clip(np.linspace(0.3, 1.0, int(L2 * SR)) * 1.4, 0, 1)
add(sfx, f, A[2], 0.22)
add(sfx, grind(L2) * np.minimum(1, T(int(L2 * SR)) / 0.3), A[2], 0.07)
for t0 in (wt(2, "150"), wt(3, "1,800"), wt(3, "nunca")):
    add(sfx, alert(), t0, 0.15)
add(sfx, coin(), wt(2, "multipl"), 0.2)
add(sfx, whoosh(0.5), wt(3, "año") - 0.2, 0.25)
add(sfx, crack(), wt(3, "quemar"), 0.3)

# ACTO 3: monedas cayendo en la alcancía, buzzer de ERROR + grieta, ticks de inflación
for k in range(3):
    add(sfx, coin(), A[3] + 0.6 + k * 1.0, 0.13)
add(sfx, buzzer(), R.S(5), 0.30)
add(sfx, crack(), R.S(5) + 0.05, 0.35)
t4, te = wt(6, "4"), R.E(6)
for k in range(10):
    add(sfx, tick(1200 - k * 60), t4 + (te - t4) * k / 10, 0.18)
add(sfx, crack(), wt(6, "inflación"), 0.25)

# ACTO 4: subida de energía, moneda por barra, ka-ching en $31,000
add(sfx, riser(1.0), A[4] - 1.0, 0.15)
tb0, t31 = wt(8, "10") - 0.3, wt(8, "31")
for y in range(10):
    add(sfx, coin(), tb0 + (t31 - tb0) * y / 10, 0.09)
add(sfx, kaching(), t31 - 0.1, 0.35)
add(sfx, pop_(), wt(8, "18"), 0.3)
add(sfx, coin(), wt(7, "10"), 0.15)

# ACTO 5: cristal en $114k, riser + impacto cinematográfico grave en $215,000
a0, t114, t25, t215, t75 = R.act5_times()
add(sfx, shatter(), t114, 0.30)
add(sfx, tick(900), wt(9, "bola"), 0.2)
add(sfx, coin(), t25, 0.15)
rl = t215 - t25
add(sfx, riser(rl), t25, 0.20)
add(sfx, shatter(), t215, 0.30)
add(sfx, impact(), t215, 0.85)
for k in range(8):
    add(sfx, coin(), t215 + 0.3 + k * 0.17, 0.08)
add(sfx, kaching(), t75, 0.25)
add(sfx, pop_(), wt(10, "gratis"), 0.2)
add(sfx, coin(), wt(10, "miserables"), 0.14)
add(sfx, tick(1000), wt(10, "transforman"), 0.18)
add(sfx, pop_(), wt(7, "interés"), 0.22)

# ACTO 6: latido al ritmo del pulso visual + pop del "COMENTA"
t = A[6]
while t < DUR - 0.3:
    bt = math.ceil(t * 1.25) / 1.25
    add(sfx, thump(), bt, 0.40)
    add(sfx, thump(), bt + 0.22, 0.25)
    t = bt + 0.8
add(sfx, alert(0.4), wt(11, "fugas"), 0.10)
add(sfx, pop_(), R.S(12) + 1.6, 0.35)

# ---- voz y mezcla con ducking ----
raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", "voz.mp3", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
voice = np.frombuffer(raw, np.float32).astype(np.float64)
voice = np.pad(voice, (0, max(0, N - len(voice))))[:N]
env = np.convolve(np.abs(voice), np.ones(int(0.08 * SR)) / int(0.08 * SR), "same")
env /= env.max() + 1e-9
duck = 1 - 0.4 * np.clip(env * 4, 0, 1)
mix = voice * 0.95 + sfx * duck
mix *= np.minimum(1, (DUR - T(N)) / 0.35)
mix = mix / (np.abs(mix).max() + 1e-9) * 0.95
open("mezcla.f32", "wb").write(np.stack([mix, mix], 1).astype(np.float32).tobytes())
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "mezcla.f32",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "mezcla.wav"], check=True)
ev = sorted(e for e in EVENTS if e >= 0)
gaps = np.diff([0] + ev + [DUR])
print("eventos SFX:", len(ev), "hueco máximo: %.2f s" % gaps.max())
