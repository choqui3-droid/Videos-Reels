"""Recorta silencios muertos entre frases y reajusta los tiempos de las palabras."""
import json, subprocess, sys
import numpy as np
from scipy.io import wavfile

SR = 48000
MAX_GAP = 0.16      # hueco máximo permitido entre palabras (s)
PAD = 0.06          # margen conservado tras/antes de cada palabra
LEAD = 0.05         # silencio inicial

raw_mp3, words_in, wav_out, mp3_out, words_out = sys.argv[1:6]
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw_mp3, "-ac", "1", "-ar", str(SR), "/tmp/_raw.wav"], check=True)
sr, x = wavfile.read("/tmp/_raw.wav")
x = x.astype(np.float32) / 32768.0
words = json.load(open(words_in))

# Segmentos a conservar: desde inicio de palabra (−PAD) hasta fin (+PAD), uniendo los huecos cortos
segs = []
for w in words:
    s, e = max(0, w["start"] - PAD), w["end"] + PAD
    if segs and s - segs[-1][1] < MAX_GAP:
        segs[-1][1] = e
    else:
        segs.append([s, e])
# Extiende el último segmento un poco para la cola natural
segs[-1][1] = min(len(x) / sr, segs[-1][1] + 0.25)

fade = int(0.012 * sr)
out, cursor, mapping = [np.zeros(int(LEAD * sr), np.float32)], LEAD, []
for i, (s, e) in enumerate(segs):
    a, b = int(s * sr), int(e * sr)
    chunk = x[a:b].copy()
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    chunk[:fade] *= ramp; chunk[-fade:] *= ramp[::-1]
    mapping.append((s, e, cursor))
    out.append(chunk)
    cursor += len(chunk) / sr
    if i < len(segs) - 1:
        gap = 0.10   # micro-pausa entre frases para ritmo frenético
        out.append(np.zeros(int(gap * sr), np.float32)); cursor += gap
y = np.concatenate(out)
y = y / max(1e-6, np.abs(y).max()) * 0.89
wavfile.write(wav_out, sr, (y * 32767).astype(np.int16))
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav_out, "-c:a", "libmp3lame", "-b:a", "192k", mp3_out], check=True)

def remap(t):
    for s, e, c in mapping:
        if s - 1e-6 <= t <= e + 1e-6:
            return c + (t - s)
    raise ValueError(t)
nw = [{"text": w["text"], "start": round(remap(w["start"]), 3), "end": round(remap(w["end"]), 3)} for w in words]
json.dump(nw, open(words_out, "w"), ensure_ascii=False, indent=1)
print(f"original {len(x)/sr:.2f}s -> recortado {len(y)/sr:.2f}s, {len(segs)} frases")
