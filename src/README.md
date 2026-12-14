# Pipeline short_bitcoin_02
1. `python3 tts.py`   – voz edge-tts es-MX-JorgeNeural (+12%) + tiempos por palabra
2. `python3 trim.py`  – recorta silencios largos y remapea tiempos -> build/voz.wav, words.json
3. `python3 render.py` – motion graphics 1080x1920@30 (PIL) -> FFmpeg
4. `python3 sfx.py`   – SFX sintetizados (ticks, alertas, whooshes, impacto) + mezcla
5. `ffmpeg -i build/video_noaudio.mp4 -i build/mix.wav -map 0:v -map 1:a -c:v copy -af loudnorm=I=-14:TP=-1 -c:a aac -b:a 192k -shortest -movflags +faststart short_bitcoin_02.mp4`
Requiere: `pip install edge-tts scipy numpy pillow`, ffmpeg, fuentes Inter y JetBrains Mono.
