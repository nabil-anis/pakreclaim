"""site/ -> one self-contained html that opens by double click. usage: bundle.py OUT"""
import base64, glob, json, os, re, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site') + '/'
T = {'webp': 'image/webp', 'png': 'image/png', 'woff2': 'font/woff2'}
uri = lambda p: f"data:{T[p.rsplit('.', 1)[1]]};base64," + base64.b64encode(open(R + p, 'rb').read()).decode()
h, css, js = (open(R + f).read() for f in ('index.html', 'site.css', 'site.js'))
js = js.replace(' srcset="img/${p.id}-s.webp 900w, img/${p.id}.webp 1536w" sizes="100vw"', '').replace('src="img/${p.id}.webp"', 'src="${window.IMG[p.id]}"').replace('src="img/${p.id}-b.webp"', 'src="${window.IMG[p.id + "-b"]}"')
ids = ['tyre', 'butyl', 'natural', 'granules', 'dust']
h = re.sub(r' srcset="[^"]*" sizes="[^"]*"', '', h); h = re.sub(r'<link rel="preload"[^>]*>\n', '', h)
h = h.replace('<link rel="icon" href="favicon.ico" sizes="48x48">\n', '')
h = re.sub(r'(src|href)="(img/[^"]+)"', lambda m: f'{m[1]}="{uri(m[2])}"', h)
h = h.replace('<link rel="stylesheet" href="site.css">', '<style>' + css.replace('url(mona.woff2)', f'url({uri("mona.woff2")})') + '</style>')
fr = {int(os.path.basename(f)[:3]): uri('f/l/' + os.path.basename(f)) for f in glob.glob(R + 'f/l/*.webp')}
h = h.replace('<script src="site.js"></script>', f'<script>window.FRAMES={json.dumps(fr)};window.IMG={json.dumps({i: uri(f"img/{i}.webp") for i in ids + [i + "-b" for i in ids]})}</script>\n<script>{js}</script>')
open(sys.argv[1], 'w').write(h); print(round(len(h) / 1e6, 1), 'MB', len(fr), 'frames')
