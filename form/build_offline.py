"""Build the two offline calculators, one file each, from index.html:

  ../Level Sketch for Closed Tank v.1.0.html                     no GitHub link
  ../Level Sketch for Closed Tank v.1.0 (lvsketch-script).html   with the GitHub link

Adds the embedded font, the Print button and the A4 print layout.
Run: python form/build_offline.py
"""
import re,sys,base64
from pathlib import Path
HERE=Path(__file__).resolve().parent
FN={'ibm-plex-sans':'IBM Plex Sans','source-sans-3':'Source Sans 3','inter':'Inter'}
font=sys.argv[1] if len(sys.argv)>1 else 'ibm-plex-sans';out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE.parent
NAME='Level Sketch for Closed Tank v.1.0'
def face(sub,w,rng):
    b=base64.b64encode(open(HERE/f'fonts/{font}/package/files/{font}-{sub}-{w}-normal.woff2','rb').read()).decode()
    return f'@font-face{{font-family:"{FN[font]}";font-weight:{w};src:url(data:font/woff2;base64,{b}) format("woff2");unicode-range:{rng}}}\n'
s=open(HERE/'index.html',encoding='utf-8').read()
def r(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
s,n=re.subn(r'<link rel="stylesheet"[^>]*>\n','',s);assert n==1
s=s.replace('"IBM Plex Sans",Arial',f'"{FN[font]}",Arial')
EXT='U+0100-02FF,U+1E00-1EFF,U+2080-208E'
faces=f'/* {FN[font]}, embedded so the file works offline. SIL Open Font License 1.1 */\n'+''.join(face('latin',w,'U+0000-00FF,U+2000-206F,U+2212')for w in(400,500,700))+''.join(face('latin-ext',w,EXT)for w in(400,700))
r('<style>','<style>\n'+faces)
r('</style>','''@page{size:A4 portrait;margin:0}
@media print{:root{color-scheme:light!important}html,body{height:auto}body{font-size:12px;line-height:1.4}
header,main,#sheet{padding:0;margin:0;max-width:none}form,#msg{display:none!important}
body{width:210mm;height:296mm;padding:10mm 12mm 9mm;display:flex;flex-direction:column;overflow:hidden}
main{display:flex;flex-direction:column;flex:1;padding-top:3.5mm}main>div{display:flex;flex-direction:column;flex:1}
#sheet{flex:1;display:flex;flex-direction:column}#sheet>*{margin:0 0 3.5mm}#sheet #bottom section{margin:0}#warn:empty,#top,#where,.o{display:none}
#groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2.5mm 8mm}#groups h2{margin:0 0 2px}
#groups div div{display:grid;grid-template-columns:34mm minmax(0,1fr);gap:2mm;border-bottom:1px solid var(--rule);padding:1.5px 0;font-size:11.5px}#groups span:first-child{color:var(--soft)}#groups span{overflow-wrap:anywhere}
#draw{text-align:center}
#bottom{display:grid;grid-template-columns:minmax(0,1fr) 50mm;gap:7mm}.b{display:grid;grid-template-columns:minmax(0,1fr) 32mm;gap:0 4mm}.res span{display:block;color:var(--soft)}.res strong{display:block;font-weight:500;line-height:1.15}#cal .on{font-weight:400}#cal th.on{font-weight:700}
h1{font-size:20px;margin-bottom:4px}#sub{font-size:11px}h2{font-size:14px;margin-bottom:5px}p{margin-bottom:3px}small{font-size:10.5px}.res strong{font-size:20px}
#svg{overflow:visible}#svg svg{min-width:0;max-width:none;margin:0 auto;width:auto;height:100mm}.note{margin:0;padding:6px 10px}th,td{padding:5px 4px}table{font-size:12px}
#steps{display:block}#steps .b{padding:3px 0 4px}#steps p{margin:0 0 1px}#steps b{font-size:14px}
header::after{margin-top:2.5mm}#gh{top:1px;right:0;font-size:10px;gap:4px;line-height:14px}#gh svg{width:12px;height:12px}#gh img{width:14px;height:14px}
#sheet>#sign{margin:0;display:grid;grid-template-columns:minmax(0,1fr) 84mm;gap:6mm}#notes{display:flex;flex-direction:column}#notes div{flex:1;border-bottom:1px solid var(--rule);font-size:12px}#sign table{max-width:none}#sign th{padding:0 2px;font-size:8.5px;line-height:1.4}#sign td{height:16mm;font-size:8.5px;line-height:1.25;padding:2px 3px}
/* Result group: rounded box. The sketch has a fixed size, centred in the space between the groups */
#warn:not(:empty)~#draw #svg svg{height:80mm}#warn .note{padding:4px 10px;font-size:10.5px;line-height:1.3}#warn .note ul{margin-top:1px}
#sheet>#bottom{gap:5mm;border:1px solid var(--rule);border-radius:8px;padding:3mm 3.5mm 2mm}#sheet .b{grid-template-columns:minmax(0,1fr) 28mm;gap:0 3mm}#sheet>#draw{margin:auto 0;padding-bottom:1mm}
#sub,#svg *{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style>''')
r('Load example</button>','Load example</button><button type="button" id="print">Print</button>')
r("const usable=","$('print').onclick=()=>print();\nconst usable=")
assert not re.search(r'(src|url\()=?["\']?http|<link',s) and 'Hanken' not in s
def save(name,t):
    # The page title is also the file name the browser suggests for the PDF
    t,n=re.subn(r'<title>.*?</title>',f'<title>{name}</title>',t);assert n==1
    (out/f'{name}.html').write_text(t,encoding='utf-8')
save(f'{NAME} (lvsketch-script)',s)
t,n=re.subn(r'\n<a id="gh".*?</a>','',s,flags=re.S);assert n==1
t=re.sub(r'#gh[^{}]*\{[^}]*\}','',t).replace('@media screen and (max-width:640px){}','');assert 'gh' not in re.findall(r'id="(\w+)"',t) and 'arcandra' not in t and 'github' not in t.lower()
save(NAME,t)
