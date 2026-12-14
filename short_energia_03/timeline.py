"""Timeline compartido entre el render de video y el diseño sonoro."""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
WORDS = json.load(open(os.path.join(HERE, "words.json"), encoding="utf-8"))
FPS = 30
AUDIO_DUR = 41.618
DUR = round(AUDIO_DUR + 0.25, 2)


def wt(fragment, nth=0, field="s"):
    """Tiempo de la n-ésima palabra que contiene `fragment`."""
    hits = [w for w in WORDS if fragment.lower() in w["w"].lower()]
    return hits[nth][field]


# Inicio de cada fase (sincronizado al "A los ..." de la narración)
T10 = wt("10 minutos") - 0.35
T20 = wt("20 minutos") - 0.35
T45 = wt("45 minutos") - 0.35
T2H = wt("Pero") - 0.05
T12 = wt("12 horas") - 0.4
TQ = wt("Sigues") - 0.1

PHASES = [  # (inicio, clave, etiqueta grande, unidad)
    (0.0, "intro", "0", "MIN"),
    (T10, "p10", "10", "MIN"),
    (T20, "p20", "20", "MIN"),
    (T45, "p45", "45", "MIN"),
    (T2H, "p2h", "2", "HORAS"),
    (T12, "p12", "12", "HORAS"),
    (TQ, "outro", "24/7", "?"),
]
JUMPS = [p[0] for p in PHASES[1:]]


def phase_at(t):
    cur = 0
    for i, p in enumerate(PHASES):
        if t >= p[0]:
            cur = i
    return cur


def lerp(a, b, x):
    return a + (b - a) * x


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def bpm_at(t):
    """Frecuencia cardíaca narrativa (también define latidos de audio)."""
    keys = [(0, 72), (T10, 74), (T20 - 0.5, 104), (T20 + 2, 112), (T45, 118),
            (T45 + 2.5, 142), (T2H - 0.3, 146), (T2H + 1.2, 70), (T2H + 4, 56),
            (T12, 60), (T12 + 2, 72), (TQ, 78), (DUR, 82)]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            return lerp(v0, v1, smooth((t - t0) / max(1e-6, t1 - t0)))
    return keys[-1][1]


def beat_times():
    out, t = [], 0.25
    while t < DUR:
        out.append(t)
        t += 60.0 / bpm_at(t)
    return out


BEATS = beat_times()
