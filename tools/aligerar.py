#!/usr/bin/env python3
"""Aligera index.html para que cargue rápido (sobre todo en el móvil).

Qué hace (se puede ejecutar tantas veces como se quiera):
  1. Saca cada imagen incrustada en base64 (<script type="text/plain" id="...">)
     a un archivo en assets/ y deja el bloque vacío con data-src="assets/...".
  2. Cambia los cargadores 'data:...;base64,'+X.textContent.trim() por SRC(X,'mime'),
     que usa el texto en base64 si lo hay y, si no, el archivo de data-src.
     (Así, si alguien vuelve a pegar una imagen en base64, sigue funcionando;
     basta con volver a ejecutar este script para sacarla a assets/.)
  3. Fondos (img_*), sprites (spr_*) y capas de parallax (par_*) se cargan
     solo cuando una escena los pide, y el resto se descarga poco a poco
     en segundo plano cuando el menú ya está a la vista.
  4. La música: solo la del menú se precarga; las demás pistas se bajan
     cuando empiezan a sonar.

Uso:  python3 tools/aligerar.py [index.html]
"""
import base64, hashlib, os, re, sys

HTML = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
ROOT = os.path.dirname(os.path.abspath(HTML))
ASSETS = os.path.join(ROOT, 'assets')
os.makedirs(ASSETS, exist_ok=True)

s = open(HTML, encoding='utf-8').read()
n0 = len(s.encode('utf-8'))

EXT = {b'\xff\xd8': 'jpg', b'RIFF': 'webp', b'\x89P': 'png', b'GI': 'gif'}

def ext_of(raw):
    for k, v in EXT.items():
        if raw.startswith(k):
            return v
    return 'bin'

# 1. Sacar los bloques en base64 a archivos
BLK = re.compile(r'<script type="text/plain" id="([^"]+)"([^>]*)>([A-Za-z0-9+/=\s]{200,})</script>')
count = 0
def out(m):
    global count
    bid, attrs, data = m.group(1), m.group(2), m.group(3)
    raw = base64.b64decode(re.sub(r'\s', '', data))
    ext = ext_of(raw)
    name = f'{bid}.{ext}'
    with open(os.path.join(ASSETS, name), 'wb') as f:
        f.write(raw)
    v = hashlib.md5(raw).hexdigest()[:8]
    attrs = re.sub(r'\s*data-src="[^"]*"', '', attrs)
    count += 1
    return f'<script type="text/plain" id="{bid}"{attrs} data-src="assets/{name}?v={v}"></script>'
s = BLK.sub(out, s)

# 2. Ayudantes en <head>
HELP = r'''<script id="aligerar">
// Imágenes en archivos aparte (tools/aligerar.py). SRC: base64 si el bloque lo trae, si no el archivo.
function SRC(e,m){const t=e.textContent.trim();return t?'data:'+m+';base64,'+t:e.dataset.src;}
// Carga perezosa: la imagen se pide la primera vez que el juego la usa; el resto se baja despacio en segundo plano.
const LZQ=[];
function LAZY(o,k,u){const im=new Image();let on=false;const go=()=>{if(!on){on=true;im.src=u;}return im;};LZQ.push({go,im});
  if(!o.__lz)Object.defineProperty(o,'__lz',{value:{}});o.__lz[k]=im;
  Object.defineProperty(o,k,{get:go,set(v){Object.defineProperty(o,k,{value:v,writable:true,enumerable:true,configurable:true});},enumerable:true,configurable:true});}
addEventListener('load',()=>{const c=navigator.connection;if(c&&c.saveData)return;let i=0;
  const next=()=>{while(i<LZQ.length){const q=LZQ[i++];const im=q.go();if(!im.complete){const d=()=>setTimeout(next,60);im.addEventListener('load',d,{once:true});im.addEventListener('error',d,{once:true});return;}}};
  setTimeout(()=>{next();next();},1500);});
// Coge la imagen sin pedirla todavía (para marcarla, p. ej. con las llamas).
function LZPEEK(o,k){return o.__lz&&o.__lz[k]||o[k];}
// Antes de cada escena: pide las imágenes que nombra su código (y el de las funciones que llama) y espera a que lleguen.
function needImgs(f,bg,maps,look){if(typeof f!=='function')return Promise.resolve();const seen=new Set(),keys=new Set();
  (function scan(fn,d){if(seen.has(fn))return;seen.add(fn);let t;try{t=Function.prototype.toString.call(fn);}catch(e){return;}
    for(const m of t.matchAll(/['"`]([A-Za-z0-9_]+)['"`]|\b(?:IMG|SPR|PAR)\.(\w+)/g))keys.add(m[1]||m[2]);
    if(d<3)for(const m of t.matchAll(/\b([A-Za-z_$][\w$]*)\s*\(/g)){let g;try{g=look(m[1]);}catch(e){continue;}if(typeof g==='function'&&!/\[native code\]/.test(Function.prototype.toString.call(g)))scan(g,d+1);}})(f,0);
  const ims=[];for(const k of keys)for(const o of maps){if(o&&Object.prototype.hasOwnProperty.call(o,k)){const im=o[k];if(im&&im.src&&!im.complete)ims.push(im);}}
  if(bg||!ims.length)return Promise.resolve();
  return Promise.race([Promise.all(ims.map(im=>new Promise(r=>{im.addEventListener('load',r,{once:true});im.addEventListener('error',r,{once:true});}))),new Promise(r=>setTimeout(r,12000))]);}
</script>
'''
s = re.sub(r'<script id="aligerar">.*?</script>\n', '', s, flags=re.S)
s = s.replace('</head>', HELP + '</head>', 1)

# 3. Carga perezosa de fondos, sprites y parallax
s = s.replace(
    "document.querySelectorAll('script[id^=\"img_\"]').forEach(s=>{const im=new Image();im.src='data:image/jpeg;base64,'+s.textContent.trim();IMG[s.id.slice(4)]=im;});",
    "document.querySelectorAll('script[id^=\"img_\"]').forEach(s=>LAZY(IMG,s.id.slice(4),SRC(s,'image/jpeg')));")
s = s.replace(
    "document.querySelectorAll('script[id^=\"spr_\"]').forEach(s=>{const im=new Image();im.src='data:image/webp;base64,'+s.textContent.trim();SPR[s.id.slice(4)]=im;});",
    "document.querySelectorAll('script[id^=\"spr_\"]').forEach(s=>LAZY(SPR,s.id.slice(4),SRC(s,'image/webp')));")
s = s.replace(
    "document.querySelectorAll('script[id^=\"par_\"]').forEach(e=>{const im=new Image();im.src='data:'+e.dataset.mime+';base64,'+e.textContent.trim();PAR[e.id.slice(4)]=im;});",
    "document.querySelectorAll('script[id^=\"par_\"]').forEach(e=>LAZY(PAR,e.id.slice(4),SRC(e,e.dataset.mime)));")

# 4. Resto de cargadores: 'data:image/xxx;base64,'+EXPR.textContent.trim()  ->  SRC(EXPR,'image/xxx')
s = re.sub(r"'data:(image/[a-z]+);base64,'\+((?:document\.getElementById\('[^']+'\)|\$\('[^']+'\)|[A-Za-z_]\w*))\.textContent\.trim\(\)",
           r"SRC(\2,'\1')", s)
s = re.sub(r"'data:'\+(\w+)\.dataset\.mime\+';base64,'\+\1\.textContent\.trim\(\)", r"SRC(\1,\1.dataset.mime)", s)

# 4b. El bucle de escenas espera a las imágenes de la escena y adelanta las de la siguiente
s = s.replace("S.overlay=null;S.fx=null;await SCENES[i]();}",
              "S.overlay=null;S.fx=null;{const _m=[];try{_m.push(IMG,SPR,PAR);}catch(e){}const _l=n=>eval(n);await needImgs(SCENES[i],0,_m,_l);needImgs(SCENES[i+1],1,_m,_l);}await SCENES[i]();}")

s = s.replace("for(const k in FLAMES)if(IMG[k])IMG[k]._fl=FLAMES[k];",
              "for(const k in FLAMES){const im=LZPEEK(IMG,k);if(im)im._fl=FLAMES[k];}")

# 5. Menú: su fondo, lo primero
m = re.search(r'id="img_menu"[^>]*data-src="([^"]+)"', s)
s = re.sub(r'<link rel="preload" as="image" id="preMenu"[^>]*>\n', '', s)
if m:
    s = s.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<link rel="preload" as="image" id="preMenu" href="{m.group(1)}" fetchpriority="high">', 1)
s = s.replace('<img id="menuBg" alt=', '<img id="menuBg" fetchpriority="high" alt=', 1)

# 6. Música: solo el menú se precarga entero; el resto, solo los datos básicos
s = re.sub(r'(<audio id="(?!mMenu")[^"]+"[^>]*?)preload="auto"', r'\1preload="metadata"', s)
s = s.replace("a.preload='auto';", "a.preload='metadata';")

open(HTML, 'w', encoding='utf-8').write(s)
left = len(re.findall(r"base64,'\+[^;]{0,60}textContent", s))
print(f'{HTML}: {n0/1e6:.1f} MB -> {len(s.encode("utf-8"))/1e6:.2f} MB; {count} imágenes sacadas a assets/; cargadores sin convertir: {left}')
