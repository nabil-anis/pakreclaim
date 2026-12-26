# pakreclaim

Website for Pak Reclaim Industries. Plain HTML, CSS and JavaScript, no build step.

- `site/` is what gets served. The scroll animation is 144 pre-rendered frames in `site/f/`.
- `tools/render.py` renders the frames with Blender (`bpy`), `tools/prep.py` converts them to WebP.
- `tools/frost.py` makes the small blurred photos (`site/img/*-b.webp`) behind the product cards. Run it again when a product photo changes.
- `tools/solar.py` renders the solar roof, `tools/brand.py` makes the favicons, `tools/og.html` is the link preview layout.
- `tools/bundle.py OUT.html` packs the site into one file that opens by double click.
