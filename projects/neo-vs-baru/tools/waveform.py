#!/usr/bin/env python3
"""Debug image: loudness of public/voiceover_edit.wav with caption word starts -> work/waveform_edit.png"""
import json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
a = np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', os.path.join(ROOT, 'public/voiceover_edit.wav'), '-f', 's16le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout, np.int16).astype(float) / 32768
h = 160; n = len(a) // h; db = np.clip(20 * np.log10(np.sqrt((a[:n*h].reshape(n, h)**2).mean(1)) + 1e-9) + 60, 0, 60)
words = json.load(open(os.path.join(ROOT, 'transcript.json')))
rows, per, W, H = 4, 10.0, 2400, 260
img = Image.new('RGB', (W, H*rows), 'white'); d = ImageDraw.Draw(img)
f = ImageFont.truetype(os.path.join(ROOT, 'fonts/Poppins-Bold.ttf'), 16)
for k in range(rows):
    y0, t0 = k*H, k*per
    for s in range(int(t0), int(t0+per)+1):
        x = (s-t0)/per*W; d.line([(x, y0), (x, y0+20)], fill='#999'); d.text((x+2, y0), str(s), fill='black', font=f)
    for i in range(int(t0*100), min(n, int((t0+per)*100))):
        x = (i*0.01-t0)/per*W; v = db[i]/60*150; d.line([(x, y0+200-v), (x, y0+200)], fill='#3a7bd5')
    for j, w in enumerate(words):
        if t0 <= w['start'] < t0+per:
            x = (w['start']-t0)/per*W; d.line([(x, y0+40), (x, y0+210)], fill='red')
            d.text((x+2, y0+215 + (j % 2)*18), w['text'], fill='red', font=f)
img.save(os.path.join(ROOT, 'work/waveform_edit.png'))
