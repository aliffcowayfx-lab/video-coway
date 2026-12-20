#!/usr/bin/env bash
# Build the Hawas Kobra video.
#   No voiceover yet  -> output/hawas-kobra_draf-tanpa-suara.mp4 (music + SFX, estimated timings)
#   assets/hawas-kobra-voice.mp3 present -> word timings from the voice, then the final videos.
set -euo pipefail
cd "$(dirname "$0")/.."
VOICE=assets/hawas-kobra-voice.mp3
python3 hawas-kobra/cutout.py assets/hawas-kobra-botol.jpg hawas-kobra/botol_cutout.png
if [[ -f "$VOICE" ]]; then
  python3 hawas-kobra/align.py "$VOICE"        # real word timings -> hawas-kobra/captions.json
else
  python3 hawas-kobra/captions_draft.py        # estimated timings
fi
python3 hawas-kobra/sound.py
python3 hawas-kobra/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_hk_video.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_hk_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_hk_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
if [[ -f "$VOICE" ]]; then
  mux output/_hk_mix.wav   output/hawas-kobra.mp4                 # voice + music + SFX
  mux output/_hk_voice.wav output/hawas-kobra_suara-sahaja.mp4    # voice only
else
  mux output/_hk_music.wav output/hawas-kobra_draf-tanpa-suara.mp4
fi
rm -f output/_hk_video.mp4 output/_hk_enc.mp4 output/_hk_*.wav
ls -lh output/ | grep hawas
