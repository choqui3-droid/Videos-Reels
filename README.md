# Videos-Reels

## short_sugar_01.mp4 — "Qué pasa en tu cuerpo si dejas el azúcar 30 días"
Short vertical 1080x1920, 30 fps, 28 s exactos, H.264 + AAC (−14 LUFS).

### Pipeline (src/)
1. `tts.py` — voz edge-tts `es-MX-JorgeNeural`, `rate=+14%`, con tiempos por palabra (WordBoundary).
2. `trim_silence.py` — recorta silencios muertos entre frases (28.8 s → 25.15 s de voz) y reajusta tiempos.
3. `build_timeline.py` — subtítulos palabra por palabra, cambios de DÍA 0→1→7→15→30, elementos cada ≤2 s, eventos SFX.
4. `sfx_mix.py` — whoosh / pop / impacto sintetizados con numpy+scipy, mezclados bajo la voz con ducking.
5. `render.html` + `render.js` — motion graphics en HTML5 Canvas, renderizado por Chromium headless (Playwright) → FFmpeg.

```bash
pip install edge-tts scipy numpy
python3 src/tts.py build/voz_raw.mp3 build/words_raw.json
python3 src/trim_silence.py build/voz_raw.mp3 build/words_raw.json build/voz.wav voz.mp3 build/words.json
python3 src/build_timeline.py build/words.json build/timeline.json
python3 src/sfx_mix.py build/timeline.json build/voz.wav build/mix.wav
(cd src && node render.js ../build/timeline.json ../build/video_noaudio.mp4)
ffmpeg -i build/video_noaudio.mp4 -i build/mix.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-14:TP=-1.0 -c:a aac -b:a 192k -t 28 -movflags +faststart short_sugar_01.mp4
```
