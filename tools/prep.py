"""png frames -> alpha webp, with soft canvas edges so shadows never end in a hard line"""
import sys, glob, os
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
SRC, DST = sys.argv[1], sys.argv[2]
def edge(n, m): x = np.arange(n); t = np.clip(np.minimum(x, n - 1 - x) / m, 0, 1); return t * t * (3 - 2 * t)
def one(f):
    a = np.asarray(Image.open(f).convert('RGBA')).astype(np.float32); h, w = a.shape[:2]
    lum = a[..., :3].max(-1); shadow = np.clip(1 - lum / 6, 0, 1)           # shadow pixels are pure black
    fade = edge(w, 170)[None] * np.minimum(edge(h, 110)[:, None], 1); hard = edge(w, 90)[None] * edge(h, 40)[:, None]
    sh = shadow * (a[..., 3] < 250); soft = np.clip(gaussian_filter(a[..., 3] * sh, 5) / np.maximum(gaussian_filter(sh, 5), .02) - 5, 0, None)
    a[..., 3] = a[..., 3] * (1 - sh) + soft * sh                            # denoiser speckle out of the shadow
    a[..., 3] *= fade * shadow * (a[..., 3] < 250) + hard * (1 - shadow * (a[..., 3] < 250)); a[a[..., 3] < 1] = 0
    im = Image.fromarray(a.round().astype(np.uint8)); n = os.path.basename(f)[:3]
    im.save(f'{DST}/l/{n}.webp', quality=80, alpha_quality=85, method=4)
    if int(n) % 2 == 0 or n == '143': im.resize((640, 540), Image.LANCZOS).save(f'{DST}/s/{n}.webp', quality=74, alpha_quality=80, method=4)
if __name__ == '__main__':
    for d in 'ls': os.makedirs(f'{DST}/{d}', exist_ok=True)
    fs = [f for f in sorted(glob.glob(SRC + '/???.png')) if not os.path.exists(f'{DST}/l/{os.path.basename(f)[:3]}.webp')]
    with ProcessPoolExecutor(4) as ex: list(ex.map(one, fs))
    print(len(fs), 'frames;', *(f"{d}: {sum(os.path.getsize(x) for x in glob.glob(f'{DST}/{d}/*'))/1e6:.1f} MB" for d in 'ls'))
