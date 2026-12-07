#!/usr/bin/env python3
"""Design DNA series: build one page per brand from src/cards.html.

Usage: python3 build.py            -> out/<brand>.html for every brand
       python3 build.py suno oura  -> only those brands

Each brand's palette, type and texture follow that brand's public
teardown in VoltAgent/awesome-design-md (MIT). See README.md.
"""
import os,re,sys
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,'out');os.makedirs(OUT,exist_ok=True)
src=open(os.path.join(HERE,'src','cards.html')).read()

FONTS="""@font-face{font-family:ISerif;src:url(../fonts/instrument-serif-latin-400-normal.woff2)}
@font-face{font-family:GMono;src:url(../fonts/geist-mono-latin-400-normal.woff2);font-weight:400}
@font-face{font-family:GMono;src:url(../fonts/geist-mono-latin-500-normal.woff2);font-weight:500}
"""
T={
 'suno':dict(name='Suno · 关灯的试听间',src='awesome-design-md / suno：近黑底、象牙白而非纯白、Editorial New 细衬线标题、颗粒感金红品红光晕',
  bg='#101012',card='#19191b',text='#f7f4ef',accent='#f7f4ef',on='#101012',border='rgba(247,244,239,.07)',radius=28,
  css="""
.h{font-family:ISerif,serif!important;font-weight:400!important;font-size:34px!important;letter-spacing:-.01em;line-height:1.02!important}
.c [style*="font-family:Inter"]{font-family:ISerif,serif!important;font-weight:400!important;letter-spacing:-.02em!important}
.lab{font-weight:400;color:#8f8c86}
body::before{content:'';position:absolute;inset:-10%;background:radial-gradient(38% 30% at 18% 22%,rgba(230,97,33,.55),transparent 70%),radial-gradient(34% 28% at 82% 40%,rgba(230,68,104,.50),transparent 70%),radial-gradient(40% 30% at 40% 88%,rgba(214,160,60,.42),transparent 70%);filter:blur(30px)}
.c{background:rgba(25,25,27,.80)!important;backdrop-filter:blur(26px) saturate(1.2)}
body::after{content:'';position:absolute;inset:0;pointer-events:none;opacity:.22;mix-blend-mode:overlay;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3'/></filter><rect width='160' height='160' filter='url(%23n)'/></svg>")}
"""),
 'oura':dict(name='Oura · 会呼吸的田野手记',src='awesome-design-md / oura：暖纸色 #f7f1e8 底、Editorial New 细衬线 + 瑞士无衬线、芥末金/陶土/橄榄大地色只用于数据',
  bg='#f7f1e8',card='#fffdf9',text='#1c1b1a',accent='#af751b',on='#ffffff',border='rgba(74,71,65,.10)',radius=26,light=True,
  css="""
.h{font-family:ISerif,serif!important;font-weight:400!important;font-size:34px!important;letter-spacing:-.01em;line-height:1.02!important}
.c [style*="font-family:Inter"]{font-family:ISerif,serif!important;font-weight:400!important;letter-spacing:-.02em!important}
.lab{color:#838280;font-weight:400}
.c{box-shadow:0 1px 2px rgba(57,34,30,.06),0 12px 30px -12px rgba(57,34,30,.18)}
.grid>.c:nth-child(4){background:#39221e!important}
"""),
 'bugatti':dict(name='Bugatti · 极简奢华',src='awesome-design-md / bugatti：纯黑、无强调色、标题全大写宽字距 2–4px、只用 400 字重、按钮等宽大写',
  bg='#000000',card='#0d0d0d',text='#ffffff',accent='#ffffff',on='#000000',border='rgba(255,255,255,.10)',radius=18,
  css="""
.h{text-transform:uppercase;letter-spacing:.14em!important;font-weight:400!important;font-size:21px!important;line-height:1.35!important}
.lab{font-family:GMono,monospace;text-transform:uppercase;letter-spacing:.16em;font-size:11px;color:#999}
.c [style*="font-family:Inter"]{font-weight:300!important;letter-spacing:.02em!important}
.c::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;background:radial-gradient(90% 60% at 50% -10%,rgba(195,217,243,.07),transparent 70%)}
"""),
 'xai':dict(name='x.ai · 黄昏',src='awesome-design-md / x.ai：#0a0a0a 底、白色描边胶囊、400 字重负字距、Geist Mono 大写标签、日落橙渐变点缀',
  bg='#0a0a0a',card='#141414',text='#ffffff',accent='#ffc285',on='#1a0e05',border='rgba(255,255,255,.10)',radius=14,
  css="""
.h{font-weight:400!important;letter-spacing:-.035em!important;font-size:29px!important}
.lab{font-family:GMono,monospace;text-transform:uppercase;letter-spacing:.12em;font-size:11px;color:#7d8187}
.c [style*="font-family:Inter"]{font-weight:400!important;letter-spacing:-.05em!important}
.c::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;background:radial-gradient(120% 70% at 50% 120%,rgba(255,122,23,.22),rgba(124,58,237,.08) 45%,transparent 70%)}
"""),
}

def h2r(h):h=h.lstrip('#');return [int(h[i:i+2],16) for i in (0,2,4)]
def r2h(r):return '#'+''.join(f'{max(0,min(255,round(x))):02x}' for x in r)
def mix(a,b,t):A,B=h2r(a),h2r(b);return r2h([A[i]+(B[i]-A[i])*t for i in range(3)])

# shared content fixes: shorter labels (uppercase themes truncated them),
# rain kept to the right edge so it never crosses the headline
src=src.replace('Delivery · Oat latte, less ice','Delivery · Oat latte').replace('Driver on the way · White sedan','Driver · White sedan')
src=src.replace('<svg class="abs" style="right:14px;top:14px" width="90" height="100" id="rain"></svg>',
 '<div class="abs" style="right:8px;top:30px;width:58px;height:110px;overflow:hidden;-webkit-mask-image:linear-gradient(180deg,transparent,#000 25%,#000 70%,transparent)"><svg width="90" height="110" id="rain"></svg></div>')

# per-brand extras; --ax/--ay/--as drift the background aura, --g breathes the card glow
EXTRA={
 'suno':"""body::before{transform:translate(var(--ax),var(--ay)) scale(var(--as))}""",
 'oura':"""body::before{content:'';position:absolute;inset:-10%;background:radial-gradient(40% 30% at 80% 15%,rgba(175,117,27,.10),transparent 70%),radial-gradient(40% 30% at 15% 85%,rgba(92,111,93,.10),transparent 70%);transform:translate(var(--ax),var(--ay)) scale(var(--as))}""",
 'bugatti':""".h{font-size:18px!important;letter-spacing:.11em!important}
.lab{letter-spacing:.13em!important;font-size:10.5px!important;white-space:nowrap}
.h span[style*="font-size:18px"]{font-family:GMono,monospace;font-size:11px!important;letter-spacing:.16em!important;color:#999!important}
.c::after{opacity:var(--g)}""",
 'xai':""".lab{white-space:nowrap}
.c::after{opacity:var(--g)}""",
}
HOOK="""<script>(function(){const R=window.render,P=Math.PI*2;window.render=function(t){R(t);const p=t/L,s=document.body.style;
s.setProperty('--ax',(40*Math.sin(P*p))+'px');s.setProperty('--ay',(28*Math.sin(P*2*p+1))+'px');s.setProperty('--as',1+.06*Math.sin(P*p+2));s.setProperty('--g',.7+.3*Math.sin(P*2*p))};render(0)})();</script></body>"""

KEYS=[k for k in (sys.argv[1:] or T)]
for key in KEYS:
  t=T[key];s=src;a=t['accent'];ar=','.join(map(str,h2r(a)))
  s=s.replace("const L=12, A='#C8FF3E';",f"const L=12, A='{a}';").replace('--a:#C8FF3E;',f'--a:{a};').replace('rgba(200,255,62,',f'rgba({ar},')
  if t.get('light'):s=s.replace('<span style="color:#ccc">+3</span>','<span style="color:#eeeeee">+3</span>')
  lo,hi=0x11,0xf3
  def neutral(m):
    h=m.group(0);r=h2r(h)
    if h.lower() in ('#c8ff3e','#cfe8ff','#ff6b6b','#0b0b0b') or max(r)-min(r)>12:return h
    tt=(sum(r)/3-lo)/(hi-lo)
    return mix(t['card'],t['text'],max(0,min(1,tt)))
  s=re.sub(r'#[0-9a-fA-F]{6}\b',neutral,s)
  # elements that were hard-coded white
  s=s.replace('<circle id="rd" r="7" fill="#fff"/>',f'<circle id="rd" r="7" fill="{t["text"]}"/>')
  s=s.replace('stroke="#fff" stroke-width="2"/><circle cx="196" cy="8" r="6" fill="#fff"/>',f'stroke="{t["text"]}" stroke-width="2"/><circle cx="196" cy="8" r="6" fill="{t["text"]}"/>')
  s=s.replace('<div id="b" style="height:6px;border-radius:3px;background:#fff">',f'<div id="b" style="height:6px;border-radius:3px;background:{t["text"]}">')
  s=s.replace("'#fff'",f"'{t['text']}'").replace(':#fff;',f":{t['text']};").replace('#0b0b0b',t['on'])
  if t.get('light'):s=s.replace('rgba(255,255,255,.75)','rgba(175,117,27,.35)').replace('rgba(255,255,255,.8)','rgba(175,117,27,.35)').replace('rgba(255,255,255,.9)','rgba(175,117,27,.35)').replace('#cfe8ff','#5c6f5d')
  s=s.replace('html,body{width:1080px;height:1350px;background:#000;',f"html,body{{width:1080px;height:1350px;background:{t['bg']};overflow:hidden;")
  base=f""".grid{{z-index:1}} .c{{background:{t['card']}!important;border-radius:{t['radius']}px!important}} .c::before{{border-radius:{t['radius']}px!important;box-shadow:inset 0 0 0 1px {t['border']}!important}} .sheen{{z-index:2}}
body{{--ax:0px;--ay:0px;--as:1;--g:1}}
"""
  s=s.replace('<style>','<style>'+FONTS).replace('</style>',base+t['css']+EXTRA[key]+'</style>')
  s=s.replace('</body>',HOOK,1) if s.count('</body>')==1 else s
  open(os.path.join(OUT,f'{key}.html'),'w').write(s)
print('built',', '.join(KEYS))

