// Render helpers: write the film page for a layers folder, render it to an MP4 (headless Chrome, one
// frame at a time via window.seek), or grab single frames. Adapted from the toonshorts render tool:
// restart-safe frames (a crash never leaves half a frame; a rerun reuses frames made by the same code),
// the browser is restarted every 150 frames, a brightness scan warns about dark or glitch frames.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { launch, openFilm, ff, fail, mkdirp, FFPROBE, FPS } from './lib.js';

const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
export const ENGINE = path.join(SKILL, 'engine', 'engine.js');
const RESTART_EVERY = 150, FRAME_TIMEOUT = 90000, MAX_TRIES = 5;

function withTimeout(p, ms, what) {
  let timer;
  const t = new Promise((_, rej) => { timer = setTimeout(() => rej(new Error(`timeout after ${ms} ms: ${what}`)), ms); });
  return Promise.race([p, t]).finally(() => clearTimeout(timer));
}

// Load a layers.json folder into the engine config (absolute file URLs).
export function loadLayers(dir) {
  const f = path.join(dir, 'layers.json');
  if (!fs.existsSync(f)) fail('no layers.json in ' + dir + ' (run scripts/split.py first)');
  const J = JSON.parse(fs.readFileSync(f, 'utf8'));
  const layers = J.layers.map((l) => ({ ...l, src: pathToFileURL(path.resolve(dir, l.file)).href }));
  const flat = J.flat && fs.existsSync(path.resolve(dir, J.flat)) ? pathToFileURL(path.resolve(dir, J.flat)).href : null;
  return { J, layers, flat };
}

export function writePage(cfg, pageFile) {
  mkdirp(path.dirname(pageFile));
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000;overflow:hidden}canvas{display:block}</style></head>
<body><canvas id="c"></canvas>
<script>window.CFG = ${JSON.stringify(cfg)};</script>
<script src="${pathToFileURL(ENGINE).href}"></script></body></html>`;
  fs.writeFileSync(pageFile, html);
  return pageFile;
}

function stampOf(pageFile) {
  const h = crypto.createHash('sha256');
  h.update(fs.readFileSync(pageFile)); h.update(fs.readFileSync(ENGINE));
  return h.digest('hex').slice(0, 16);
}

class Session {
  constructor(page) { this.pageFile = page; this.browser = null; this.film = null; this.count = 0; }
  async open() {
    this.browser = await launch();
    this.died = new Promise((_, rej) => this.browser.on('disconnected', () => { this.film = null; rej(new Error('browser disconnected')); }));
    this.died.catch(() => {});
    this.film = await openFilm(this.browser, this.pageFile, { quiet: true });
    if (this.film.errors.length) fail('the film page has errors: ' + this.film.errors.join(' | '));
    this.count = 0;
  }
  async close() {
    const b = this.browser; this.browser = null; this.film = null;
    if (!b) return;
    try { await withTimeout(b.close(), 10000, 'browser.close'); } catch { try { b.process() && b.process().kill('SIGKILL'); } catch {} }
  }
  async ensure() {
    if (this.film && this.browser && this.browser.connected && this.count < RESTART_EVERY) return;
    if (this.browser) await this.close();
    await this.open();
  }
}

const frameName = (i) => String(i).padStart(5, '0') + '.jpg';

// Render the page to an mp4. Returns { seconds, frames, info }.
export async function renderVideo(pageFile, out, { keep = false, step = 1 } = {}) {
  const t0 = Date.now();
  const dir = path.join(path.dirname(path.resolve(out)), '.frames_' + path.basename(out).replace(/\.[^.]+$/, ''));
  mkdirp(dir);
  const stamp = stampOf(pageFile), sf = path.join(dir, 'stamp.txt');
  const old = fs.existsSync(sf) ? fs.readFileSync(sf, 'utf8').trim() : null;
  for (const f of fs.readdirSync(dir)) if (f.endsWith('.tmp.jpg') || (old !== stamp && /^\d{5}\.jpg$/.test(f))) fs.rmSync(path.join(dir, f));
  fs.writeFileSync(sf, stamp + '\n');
  const s = new Session(pageFile);
  await s.open();
  const dur = await s.film.page.evaluate(() => window.DUR);
  const info = await s.film.page.evaluate(() => window.MOTION_INFO);
  const total = Math.round(dur * FPS);
  let done = 0;
  for (let i = 0; i < total; i += step) {
    const file = path.join(dir, frameName(i));
    if (fs.existsSync(file) && fs.statSync(file).size > 0) continue;
    for (let tries = 1; ; tries++) {
      try {
        await s.ensure();
        const tmp = file.replace(/\.jpg$/, '.tmp.jpg');
        await withTimeout(Promise.race([s.film.page.evaluate((t) => window.seek(t), i / FPS), s.died]), FRAME_TIMEOUT, `seek(${i / FPS})`);
        await withTimeout(Promise.race([s.film.page.screenshot({ path: tmp, type: 'jpeg', quality: 96 }), s.died]), FRAME_TIMEOUT, 'screenshot');
        fs.renameSync(tmp, file);
        s.count++; done++;
        break;
      } catch (e) {
        console.error(`frame ${i}: try ${tries} failed: ${String(e.message || e).split('\n')[0]}`);
        if (tries >= MAX_TRIES) { await s.close(); throw new Error(`frame ${i} failed ${MAX_TRIES} times`); }
        await s.close();
      }
    }
    if (done && done % 60 === 0) console.log(`  frame ${i + 1}/${total} (${((Date.now() - t0) / 1000 / done).toFixed(2)} s per frame)`);
  }
  await s.close();
  // encode (held frames repeat for --step)
  const seq = path.join(dir, 'seq');
  fs.rmSync(seq, { recursive: true, force: true }); mkdirp(seq);
  let n = 0;
  for (let i = 0; i < total; i += step) for (let j = 0; j < step && n < total; j++) fs.symlinkSync(path.join(dir, frameName(i)), path.join(seq, frameName(n++)));
  ff(['-framerate', String(FPS), '-i', path.join(seq, '%05d.jpg'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
    '-pix_fmt', 'yuv420p', '-r', String(FPS), '-movflags', '+faststart', '-frames:v', String(n), out]);
  fs.rmSync(seq, { recursive: true, force: true });
  brightness(out);
  if (!keep) fs.rmSync(dir, { recursive: true, force: true });
  const secs = (Date.now() - t0) / 1000;
  const p = probe(out);
  console.log(`wrote ${out}: ${(fs.statSync(out).size / 1e6).toFixed(1)} MB, ${(+p.format.duration).toFixed(2)} s, ${p.streams[0].width}x${p.streams[0].height}, ${p.streams[0].nb_frames} frames, render ${secs.toFixed(0)} s (${(secs / Math.max(1, done)).toFixed(2)} s per new frame)`);
  return { seconds: secs, frames: total, info };
}

// Grab frames at the given times to image files. times[i] -> outs[i]
export async function renderStills(pageFile, times, outs) {
  const b = await launch();
  try {
    const film = await openFilm(b, pageFile, { quiet: true });
    if (film.errors.length) fail('the film page has errors: ' + film.errors.join(' | '));
    for (let k = 0; k < times.length; k++) {
      await film.page.evaluate((t) => window.seek(t), times[k]);
      await film.page.screenshot({ path: outs[k], type: outs[k].endsWith('.png') ? 'png' : 'jpeg', ...(outs[k].endsWith('.png') ? {} : { quality: 93 }) });
    }
    return await film.page.evaluate(() => ({ dur: window.DUR, info: window.MOTION_INFO }));
  } finally { await b.close(); }
}

function probe(out) {
  const r = spawnSync(FFPROBE, ['-v', 'error', '-show_entries', 'stream=codec_name,width,height,nb_frames:format=duration', '-of', 'json', out], { encoding: 'utf8' });
  return JSON.parse(r.stdout);
}

function brightness(out) {
  const r = ff(['-nostats', '-i', out, '-vf', 'signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-an', '-f', 'null', '-']);
  const y = [...r.stdout.matchAll(/YAVG=([\d.]+)/g)].map((m) => +m[1]);
  const glitch = [];
  y.forEach((v, i) => { if (i > 0 && i < y.length - 1 && Math.abs(v - y[i - 1]) > 20 && Math.abs(v - y[i + 1]) > 20) glitch.push(i); });
  const dark = y.filter((v) => v < 20).length;
  console.log(`brightness: mean Y ${(y.reduce((a, b) => a + b, 0) / Math.max(1, y.length)).toFixed(1)}, min ${Math.min(...y).toFixed(1)}, max ${Math.max(...y).toFixed(1)}` +
    (glitch.length ? `; WARNING possible glitch frames ${glitch.join(',')}` : '; no glitch frames') + (dark ? `; WARNING ${dark} very dark frames` : ''));
}

// Recipe: base <- named recipe (or a JSON file) <- --set overrides (dotted keys)
export function resolveRecipe(name, sets = []) {
  const all = JSON.parse(fs.readFileSync(path.join(SKILL, 'engine', 'recipes.json'), 'utf8'));
  let r;
  if (fs.existsSync(name)) r = JSON.parse(fs.readFileSync(name, 'utf8'));
  else if (all[name]) r = all[name];
  else fail(`unknown recipe "${name}". Known: ${Object.keys(all).filter((k) => !k.startsWith('_') && k !== 'base').join(', ')}, auto, or a .json file`);
  const out = deepMerge(structuredClone(all.base), r);
  for (const s of sets) {
    const [k, v] = s.split('=');
    let val; try { val = JSON.parse(v); } catch { val = v; }
    const ks = k.split('.'); let o = out;
    for (let i = 0; i < ks.length - 1; i++) { if (o[ks[i]] == null || typeof o[ks[i]] !== 'object') o[ks[i]] = {}; o = o[ks[i]]; }
    o[ks[ks.length - 1]] = val;
  }
  return out;
}
function deepMerge(a, b) {
  for (const [k, v] of Object.entries(b)) {
    if (k.startsWith('_')) continue;
    if (v && typeof v === 'object' && !Array.isArray(v) && a[k] && typeof a[k] === 'object') a[k] = deepMerge(a[k], v);
    else a[k] = v;
  }
  return a;
}

// Pick a recipe from layers.json. Returns { name, why }.
export function autoRecipe(J) {
  const L = J.layers;
  const subj = L.filter((l) => l.role === 'subject');
  const depthLayers = L.filter((l) => ['scenery', 'foreground', 'near'].includes(l.role)).length;
  const text = L.some((l) => l.role === 'text');
  const conf = J.hole ? J.hole.confidence : 1;
  let name, why;
  if ((depthLayers >= 1 || L.length >= 5) && conf >= 0.6 && subj.length !== 1) {
    name = 'parallax'; why = `scene with depth (${depthLayers} depth plane(s), ${L.length} layers) and a trustworthy background (confidence ${conf})`;
  } else if (depthLayers >= 1 && conf >= 0.6) {
    name = 'depth'; why = `one subject in a scene with depth planes; layers scale at different rates (confidence ${conf})`;
  } else {
    name = 'push'; why = subj.length === 1 ? `one big subject${conf < 0.6 ? ` and a weak fill behind it (confidence ${conf}): push-in keeps the hole covered` : ''}` : `few layers (confidence ${conf}): safest move is a push-in`;
  }
  if (text) why += '; text present: it is revealed last';
  return { name, why };
}

export function parseArgs(argv, flags) {
  const o = { _: [], set: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--set') o.set.push(argv[++i]);
    else if (a === '-o') o.o = argv[++i];
    else if (a.startsWith('--') && flags.includes(a.slice(2))) o[a.slice(2)] = argv[++i];
    else if (a.startsWith('--')) o[a.slice(2)] = true;
    else o._.push(a);
  }
  return o;
}
