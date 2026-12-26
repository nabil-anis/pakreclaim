'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
/* piecewise smooth track: [[p, value], ...] */
const track = (k, p) => { let i = 0; while (i < k.length - 2 && p > k[i + 1][0]) i++; return k[i][1] + (k[i + 1][1] - k[i][1]) * ease(k[i][0], k[i + 1][0], p); };
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;

/* ---- products: every fact here comes from pakreclaim.com product pages ---- */
const PRODUCTS = [
  { id: 'tyre', tab: 'Tyre', name: 'Tyre reclaim', pos: '50% 78%', alt: 'Folded tyre reclaim sheet in front of a white truck',
    text: 'A cost-effective alternative to virgin rubber that keeps its elasticity, durability and workability.',
    codes: ['PRI TRR 40S', 'PRI TRR 40F', 'PRI TRR 40M', 'PRI TRR 60F', 'PRI TRR 80F', 'PRI TRR 100F'],
    good: ['Faster mixing cycle', 'Improved die swell', 'Lower power consumption', 'Practically no loss in hot air ageing'],
    phr: { 'Cycle tyres': 50, 'Solid tyre': 20, 'Moulded goods': 15, 'Auto tyre': 10, 'Tread rubber': 10 } },
  { id: 'butyl', tab: 'Butyl', name: 'Butyl reclaim', pos: '50% 50%', alt: 'Stack of glossy black butyl reclaim sheets',
    text: 'Made from butyl inner tubes. Holds air, resists chemicals and lasts.',
    codes: ['PRI BRR 801', 'PRI BRR 802'],
    good: ['Faster mixing cycle', 'Better scorch safety', 'Improved die swell', 'Lower power consumption'],
    phr: { 'Cable compound': 60, 'Sound dampener': 50, 'Adhesives': 30, 'Waterproof sheets': 30, 'Tyre inner liner': 20 } },
  { id: 'natural', tab: 'Natural', name: 'Natural reclaim', pos: '50% 60%', alt: 'Stacked natural reclaim rubber sheets',
    text: 'Made from natural rubber inner tubes. Replaces virgin natural rubber and lowers compound cost.',
    codes: ['PRI NR 40S', 'PRI NR 60S'],
    good: ['Less mastication, easy incorporation', 'Faster mixing and extrusion', 'Lower energy consumption'],
    phr: { 'Mattings': 60, 'Cycle tyre': 50, 'Moulded goods': 40, 'Footwear': 30, 'Conveyor belts': 30, 'Solid tyres': 20 } },
  { id: 'granules', tab: 'Granules', name: 'Rubber granules', pos: '50% 80%', alt: 'Heap of rubber granules on a factory floor',
    text: 'Uniform particles that absorb shock, resist weather and prevent slips.',
    codes: ['1–4 mm', '5–8 mm'],
    uses: 'Running tracks, playgrounds, rubber tiles, sports fields, safety flooring, artificial turf infill, moulded products.' },
  { id: 'dust', tab: 'Dust', name: 'Rubber dust', pos: '50% 75%', alt: 'Heap of fine rubber dust with wind turbines behind',
    text: 'Finely ground recycled rubber for roads, floors and compounds.',
    codes: ['20 mesh', '30 mesh', '40 mesh', '50 mesh', '60 mesh', '80 mesh'],
    uses: 'Rubberised asphalt, playground surfaces, sports tracks, gym mats, rubber products, brake pads.' }
];
$('#rail').innerHTML = PRODUCTS.map(p => `<article class="panel" id="p-${p.id}" style="--pos:${p.pos}">
  <img src="img/${p.id}.webp" srcset="img/${p.id}-s.webp 900w, img/${p.id}.webp 1536w" sizes="100vw" alt="${p.alt}">
  <h2>${p.name}</h2><div class="spec glass"><i class="frost" aria-hidden="true"><b><img src="img/${p.id}-b.webp" alt=""></b></i><p>${p.text}</p><ul class="codes" aria-label="Grades">${p.codes.map(c => `<li>${c}</li>`).join('')}</ul>
  ${p.good ? `<ul class="good">${p.good.map(c => `<li>${c}</li>`).join('')}</ul>` : ''}${p.uses ? `<h3>Used in</h3><p class="uses">${p.uses}</p>` : ''}
  ${p.phr ? `<h3>Recommended PHR</h3><dl class="phr">${Object.entries(p.phr).map(([k, v]) => `<div><dt>${k}</dt><i style="--v:${v / 60}"></i><dd>${v}</dd></div>`).join('')}</dl>` : ''}</div></article>`).join('');
$('#tabs').innerHTML = PRODUCTS.map((p, i) => `<button type="button" aria-pressed="${!i}">${p.tab}</button>`).join('');
$('#pick').innerHTML = PRODUCTS.map(p => `<option>${p.name}</option>`).join('') + '<option>Supplying scrap</option>';
const products = $('#products'), panels = $$('.panel'), photos = panels.map(p => p.querySelector('img')), specs = $$('.spec'), frosts = $$('.frost img'), tabs = $$('#tabs button');

/* ---- the reel: 144 path-traced frames, loaded coarse to fine ---- */
const TOTAL = 144, FW = 1088, FH = 918, reel = $('#reel'), ctx = reel.getContext('2d');
let small = innerWidth < 900;
const url = i => (window.FRAMES || {})[i] || `f/${small ? 's' : 'l'}/${String(i).padStart(3, '0')}.webp`;
const queue = []; for (const s of [16, 8, 4, 2, 1]) for (let i = 0; i < TOTAL; i += s) if (!queue.includes(i)) queue.push(i);
if (still) queue.length = 9;
/* files stay compressed; only frames near the scroll position are kept decoded, off the main thread, so drawing never waits */
const files = [], frames = [], busy = new Set(), NEAR = 12, coarse = i => i % 16 === 0;
let drawn = '', at = 0;
async function pull() {
  while (queue.length) { const i = queue.shift(); try { files[i] = await (await fetch(url(i))).blob(); decode(); } catch { /* a missing frame falls back to its neighbour */ } }
}
function decode() {
  for (let i = 0; i < TOTAL; i++) if (frames[i] && !coarse(i) && Math.abs(i - at) > NEAR + 4) { frames[i].close(); frames[i] = null; }
  while (busy.size < 4) {
    let best = -1, far = 1e9;
    for (let i = 0; i < TOTAL; i++) { const d = Math.abs(i - at) + (coarse(i) ? 0 : .5); if (files[i] && !frames[i] && !busy.has(i) && (d <= NEAR || coarse(i)) && d < far) { far = d; best = i; } }
    if (best < 0) return;
    busy.add(best);
    createImageBitmap(files[best]).then(b => { frames[best] = b; drawn = ''; }, () => { files[best] = null; }).then(() => { busy.delete(best); decode(); });
  }
}
for (let k = 0; k < 6; k++) pull();
function nearest(f) { for (let d = 0; d < TOTAL; d++) { if (frames[f - d]) return f - d; if (frames[f + d]) return f + d; } return -1; }

const FRAME = [[0, 0], [.30, 36], [.60, 92], [.72, 104], [.92, 143], [1, 143]];
const SHIFT = [[0, .20], [.15, .20], [.24, .15], [.34, .13], [.42, -.13], [.56, -.13], [.64, .14], [.76, .14], [.88, -.13], [1, -.13]];
const SIZE = [[0, 1.10], [.24, 1.05], [.4, 1], [.6, 1.02], [.72, 1.08], [1, 1.12]];
const RISE = [[0, .575], [.17, .44], [1, .44]];                          // phones: centre height
const story = $('#top'), caps = $$('.story [data-at]').map(e => ({ e, at: e.dataset.at.split(' ').map(Number), ghost: e.classList.contains('ghost') }));
const h1 = $('#h1'), lead = $('#lead'), s2 = $('.s2'), s3 = $('.s3'), pill = $('.steps i'), stepEls = $$('.steps li');
let W, H, D, VH, pin, tilt = 0, tiltTo = 0, rest = 0;

function measure() {
  W = document.documentElement.clientWidth; H = $('.stage').clientHeight; VH = innerHeight; D = Math.min(devicePixelRatio || 1, small ? 1.5 : Math.max(1, 1200 / H));   // no more pixels than the frames hold
  reel.width = W * D; reel.height = H * D; drawn = '';
  pin = W >= 900 && innerHeight >= 640 && !still; products.classList.toggle('pin', pin);
  if (!pin) { panels.forEach(p => { p.style.transform = ''; p.style.visibility = ''; }); photos.forEach(p => p.style.transform = ''); }
  else specs.forEach(e => { e.style.setProperty('--x', `${-e.offsetLeft - e.clientLeft}px`); e.style.setProperty('--y', `${-e.offsetTop - e.clientTop}px`); });
  for (const e of tracked) { const r = e.getBoundingClientRect(); boxes.set(e, { y: r.top + scrollY, height: r.height }); }
  dirty = true;
}
/* positions are measured once per layout, never while scrolling */
const boxes = new Map(); let dirty = true, Y = scrollY;
const inView = el => { const b = boxes.get(el), top = b.y - Y; return top + b.height > -VH && top < VH * 2 && { top, height: b.height }; };

function playStory(p) {
  const exact = track(FRAME, p), whole = Math.round(exact), f = exact + (whole - exact) * rest, shift = small ? 0 : track(SHIFT, p) + tilt * .008;
  if (Math.abs(f - at) >= .5) { at = whole; decode(); }
  let a = Math.floor(f), b = a + 1, mix = f - a;                          // between two frames, blend them
  if (mix < .01 || !frames[a] || !frames[b]) { a = nearest(whole); mix = 0; }
  const key = a + '|' + mix.toFixed(3) + '|' + shift.toFixed(5) + '|' + p.toFixed(5);
  if (a >= 0 && key !== drawn) {
    drawn = key;
    const s = (small ? Math.min(W * 1.28 / FW, H * .62 / FH) : Math.min(H * 1.04 / FH, W * .72 / FW)) * (small ? track([[0, .84], [.17, 1], [1, 1]], p) : track(SIZE, p)) * D;
    const w = FW * s, h = FH * s, x = reel.width * (.5 + shift) - w / 2, y = reel.height * (small ? track(RISE, p) : .52) - h / 2;
    ctx.clearRect(0, 0, reel.width, reel.height);
    ctx.globalAlpha = 1 - mix; ctx.drawImage(frames[a], x, y, w, h);
    if (mix) { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = mix; ctx.drawImage(frames[b], x, y, w, h); ctx.globalCompositeOperation = 'source-over'; }
    ctx.globalAlpha = 1;
  }
  const out = ease(.05, .16, p);
  h1.style.transform = `translate3d(${-out * 40}vw,0,0)`; h1.style.opacity = 1 - out;
  lead.style.transform = `translate3d(0,${out * 60}px,0)`; lead.style.opacity = 1 - out; lead.style.visibility = out > .98 ? 'hidden' : '';
  s2.style.opacity = ease(.26, .42, p) * (1 - ease(.62, .76, p)); s3.style.opacity = ease(.62, .78, p);
  for (const { e, at: [a, b], ghost } of caps) {
    if (ghost) { const t = (p - a) / (Math.min(b, 1.05) - a); e.style.opacity = ease(0, .2, t) * (1 - ease(.8, 1, t)) * .85; e.style.transform = `translate3d(${20 - t * 62}vw,0,0)`; continue; }
    const i = ease(a, a + .045, p), o = ease(b - .04, b, p), v = i * (1 - o);
    e.style.opacity = v; e.style.visibility = v < .02 ? 'hidden' : 'visible';
    e.style.transform = small ? `translate3d(0,${(1 - i) * 60 - o * 40}px,0)` : `translate3d(0,calc(-50% + ${(1 - i) * 90 - o * 90}px),0)`;
  }
  const stage = track([[0, 0], [.34, 0], [.46, 1], [.74, 1], [.86, 2], [1, 2]], p); pill.style.transform = `translateX(${stage * 100}%)`;
  stepEls.forEach((l, i) => l.classList.toggle('on', Math.round(stage) === i));
}

function playProducts(r) {
  if (!pin) return;
  const n = panels.length, raw = clamp(-r.top / (r.height - VH)) * n * .999, base = Math.min(Math.floor(raw), n - 1);
  const x = Math.min(base + ease(.62, 1, raw - base), n - 1);        // each product holds, then hands over
  panels.forEach((p, i) => {
    const d = i - x, on = d > -1 && d < 1; p.style.visibility = on ? 'visible' : 'hidden'; if (!on) { p.classList.remove('on'); return; }
    p.style.zIndex = i; p.style.transform = `translate3d(${d > 0 ? d * 100 : d * 28}%,0,0)`;
    photos[i].style.transform = frosts[i].style.transform = `translate3d(${d > 0 ? -d * 55 : 0}%,0,0) scale(${1.06 + Math.abs(d) * .1})`; p.classList.toggle('on', Math.abs(d) < .35);
  });
  const now = Math.round(x); tabs.forEach((t, i) => t.setAttribute('aria-pressed', i === now));
}
tabs.forEach((t, i) => t.onclick = () => { const r = products.getBoundingClientRect(); scrollTo({ top: scrollY + r.top + (r.height - innerHeight) * (i + .3) / panels.length }); });

/* words light up as they are read */
const say = $('.say'); if (!still) say.innerHTML = say.textContent.split(' ').map(w => `<span>${w}</span>`).join(' ');
const words = [...say.querySelectorAll('span')];
const drift = $$('figure img, .bg'), solar = $('#solar'), sunImg = $('.stick img'), sunHead = $('.stick h2'), endTyre = $('.tyre');

const tracked = [story, products, say, solar, endTyre.parentElement, ...drift.map(e => e.parentElement)];
let last = 0;
function tick(now) {
  requestAnimationFrame(tick);
  /* easing follows the clock, not the refresh rate: same feel at 60, 120 and 240 Hz */
  const dt = Math.min(now - last, 50) || 0; last = now;
  const to = scrollY, gap = to - Y, moving = Math.abs(gap) > .1; Y = still || !moving ? to : Y + gap * (1 - Math.exp(-dt / 95));
  const lean = tiltTo - tilt; tilt += lean * (1 - Math.exp(-dt / 260));
  const calm = Math.abs(gap) < 2 ? 1 : 0; rest += (calm - rest) * (1 - Math.exp(-dt / 140)); if (Math.abs(calm - rest) < .002) rest = calm;
  if (!dirty && !moving && drawn && rest === 1 && Math.abs(lean) < .002) return;
  dirty = false;
  let r;
  if (r = inView(story)) playStory(clamp(-r.top / (r.height - VH)));
  if (r = inView(products)) playProducts(r);
  if (!still) {
    if (r = inView(say)) { const t = clamp((VH * .88 - r.top) / (VH * .55 + r.height * .4)) * (words.length + 4); words.forEach((w, i) => w.style.setProperty('--o', clamp((t - i) / 4, .16))); }
    for (const e of drift) { const q = inView(e.parentElement); if (q) e.style.transform = `translate3d(0,${((q.top + q.height / 2) / VH - .5) * -6}%,0)`; }
    if (r = inView(solar)) { const t = clamp((VH - r.top) / (r.height + VH)); sunImg.style.transform = `scale(${1.28 - t * .26})`; sunHead.style.transform = `translate3d(0,${(t - .4) * 16}vh,0)`; }
    if (r = inView(endTyre.parentElement)) endTyre.style.transform = `translate3d(${(r.top / VH) * 14}vw,0,0)`;
  }
}
if (matchMedia('(hover:hover) and (pointer:fine)').matches && !still) addEventListener('pointermove', e => tiltTo = e.clientX / innerWidth * 2 - 1, { passive: true });
let lastW = 0; addEventListener('resize', () => { if (innerWidth !== lastW || !small) { lastW = innerWidth; measure(); } });
measure(); requestAnimationFrame(tick); const sized = new ResizeObserver(measure); [document.body, ...specs].forEach(e => sized.observe(e));

$('#ask').onsubmit = e => {
  e.preventDefault(); const d = new FormData(e.target);
  location.href = `mailto:info@pakreclaim.com?subject=${encodeURIComponent('Inquiry: ' + d.get('product'))}&body=${encodeURIComponent(`${d.get('msg')}\n\n${d.get('name')}${d.get('company') ? ', ' + d.get('company') : ''}`)}`;
};
