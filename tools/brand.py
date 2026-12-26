"""assets/logo.png -> transparent favicons: leaf and drop only, the ring of text is unreadable at 16px"""
import os
import numpy as np
from PIL import Image
from scipy.ndimage import label
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/'
a = np.asarray(Image.open(R + 'assets/logo.png').convert('RGBA')).copy()[:, :180]
n, k = label(a[..., 3] > 20, np.ones((3, 3)))
for i in range(1, k + 1):
    p = a[n == i][:, :3].astype(int); core = np.median(p, 0)
    if core.max() - core.min() < 60: a[n == i] = 0            # grey or black part = lettering
a[n == 0] = 0
im = Image.fromarray(a); im = im.crop(im.getbbox()); s = max(im.size)
sq = Image.new('RGBA', (s, s)); sq.alpha_composite(im, ((s - im.width) // 2, (s - im.height) // 2))
big = sq.resize((512, 512), Image.LANCZOS)
big.resize((192, 192), Image.LANCZOS).save(R + 'site/img/favicon.png')
big.save(R + 'site/favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
t = Image.new('RGB', (180, 180), 'white'); m = big.resize((144, 144), Image.LANCZOS); t.paste(m, (18, 18), m); t.save(R + 'site/img/apple-touch-icon.png')  # iOS turns transparency black
