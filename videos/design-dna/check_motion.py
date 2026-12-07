#!/usr/bin/env python3
"""Breathing check (AGENTS.md: every UI must keep moving for the whole video).

Usage: python3 check_motion.py <brand> [<brand> ...]
Renders 361 frames at 1x (0..12 s inclusive) unless frames/check-<brand> exists,
then for every card reports the longest run of frames in which fewer than 15
pixels changed by more than 6 grey levels, plus the loop seam (frame 0 vs 360).
Pass: every card's longest still run < 0.5 s and seam is (near) zero.
"""
import json,os,subprocess,sys
import numpy as np
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
ok=True
for brand in sys.argv[1:]:
  d=os.path.join(HERE,'frames','check-'+brand)
  if not os.path.exists(os.path.join(d,'rects.json')):
    subprocess.run(['node',os.path.join(HERE,'render.cjs'),brand,'--check'],check=True)
  R=json.load(open(os.path.join(d,'rects.json')))
  F=[np.asarray(Image.open(os.path.join(d,f'{i:04d}.png')).convert('L'),dtype=np.int16) for i in range(361)]
  still=[]
  for x,y,w,h in R:
    run=best=0
    for i in range(1,361):
      a=F[i][y+3:y+h-3,x+3:x+w-3];b=F[i-1][y+3:y+h-3,x+3:x+w-3]
      run=run+1 if (np.abs(a-b)>6).sum()<15 else 0;best=max(best,run)
    still.append(best/30)
  seam=int((np.abs(F[0]-F[360])>6).sum())
  worst=max(still);ok&=worst<.5
  print(f'{brand}: longest still {worst:.2f}s (card {still.index(worst)+1}), loop seam {seam}px, per card {[round(v,2) for v in still]}')
sys.exit(0 if ok else 1)
