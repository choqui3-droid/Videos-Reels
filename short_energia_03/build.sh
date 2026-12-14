#!/usr/bin/env bash
# Pipeline completo: voz -> recorte de silencios -> SFX -> render -> mezcla final
set -e
cd "$(dirname "$0")"
python3 tts.py
python3 compress_audio.py
python3 sfx.py
python3 render.py video
ffmpeg -v error -y -i video_mudo.mp4 -i voz.mp3 -i sfx.wav -filter_complex \
 "[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,asplit=2[vo][vk];\
[2:a]volume=0.32[s];[s][vk]sidechaincompress=threshold=0.05:ratio=4:attack=10:release=250[sd];\
[vo][sd]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]" \
 -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest ../short_energia_03.mp4
