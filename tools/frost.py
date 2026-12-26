"""Make the small blurred photos behind the product cards: python tools/frost.py"""
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter

IMG = Path(__file__).parent.parent / 'site/img'
for name in ('tyre', 'butyl', 'natural', 'granules', 'dust'):
    im = Image.open(IMG / f'{name}.webp').convert('RGB')
    im = im.resize((192, round(192 * im.height / im.width)), Image.LANCZOS)
    # matches .glass at 1440 px wide: blur(22px) saturate(1.7)
    ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(22 * 192 / 1440))).enhance(1.7).save(IMG / f'{name}-b.webp', quality=90)
