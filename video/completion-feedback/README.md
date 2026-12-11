# Completion feedback · 16 UI moments (X video)

`render.py` draws 16 "done" moments frame by frame with Pillow (pure black, monochrome ink, soft bloom, Geist type) and encodes a 1080×1350, 60 fps, seamless 16 s loop with ffmpeg.

```sh
python3 video/completion-feedback/render.py out.mp4          # full video
python3 video/completion-feedback/render.py f.png --png 0     # one frame at t seconds (0 = cover)
```

Needs Python 3 + Pillow, ffmpeg, and Geist / Geist Mono as static TTFs. Instance them from `assets/fonts` once:

```sh
pip install fonttools brotli
python3 -c "from fontTools.ttLib import TTFont; from fontTools.varLib.instancer import instantiateVariableFont as I
for n in ['Geist','GeistMono']:
  for w in [400,500,600]:
    f=TTFont(f'assets/fonts/{n}-latin-wght.woff2'); f.flavor=None; I(f,{'wght':w},inplace=True); f.save(f'/tmp/fonts/{n}-{w}.ttf')"
UIM_FONTS=/tmp/fonts python3 video/completion-feedback/render.py out.mp4
```
