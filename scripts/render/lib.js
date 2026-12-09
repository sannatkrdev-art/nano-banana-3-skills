// Shared helpers for the film tools (headless Chrome + ffmpeg). ES module, run with node 18+.
// Chrome: the CHROME env var, then the usual install paths on macOS and Linux, then PATH.
// ffmpeg / ffprobe: the FFMPEG / FFPROBE env vars, else PATH.
// Label font for contact sheets: the FONT env var, else a common bold system font (labels are skipped if none).
import path from 'node:path';
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function which(name) {
  const r = spawnSync('/bin/sh', ['-c', `command -v "${name}"`], { encoding: 'utf8' });
  return r.status === 0 && r.stdout.trim() ? r.stdout.trim() : null;
}

export function findChrome() {
  if (process.env.CHROME) {
    if (fs.existsSync(process.env.CHROME)) return process.env.CHROME;
    console.error('WARNING: CHROME is set but not found: ' + process.env.CHROME);
  }
  const known = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary',
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
    '/snap/bin/chromium',
  ];
  for (const p of known) if (fs.existsSync(p)) return p;
  for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome']) {
    const p = which(n);
    if (p) return p;
  }
  return null;
}

export const FFMPEG = process.env.FFMPEG || which('ffmpeg') || 'ffmpeg';
export const FFPROBE = process.env.FFPROBE || which('ffprobe') || 'ffprobe';
// The project folder (the folder that holds tools/). Renders put their frames in <ROOT>/out/frames/.
export const ROOT = path.resolve(__dirname, '..');
export const W = +(process.env.FILM_W || 1080), H = +(process.env.FILM_H || 1920), FPS = 30;   // FILM_W=1920 FILM_H=1080 for landscape

export const FONT = [
  process.env.FONT,
  '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
  '/System/Library/Fonts/Helvetica.ttc',
  '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
  '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
  '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf',
].find((p) => p && fs.existsSync(p)) || null;

// ffmpeg drawtext filter (with a leading comma) for a small label, or '' when there is no font.
export function label(text, size = 26) {
  if (!FONT) return '';
  const t = String(text).replace(/\\/g, '\\\\').replace(/:/g, '\\:').replace(/'/g, '');
  return `,drawtext=fontfile='${FONT}':text='${t}':x=10:y=10:fontsize=${size}:fontcolor=0xfffaf0:box=1:boxcolor=0x1d2440@0.75:boxborderw=6`;
}

// ffmpeg filter (with a trailing comma) that draws the Shorts/Reels safe area on a full-size 1080x1920 frame:
// green box = action and captions go inside (x 90-990, y 450-1450); red bands = hidden by app UI.
export function guidesFilter() {
  return 'drawbox=x=0:y=0:w=iw:h=250:color=red@0.22:t=fill,drawbox=x=930:y=250:w=150:h=1230:color=red@0.15:t=fill,drawbox=x=0:y=1480:w=iw:h=ih-1480:color=red@0.22:t=fill,' +
    'drawbox=x=90:y=250:w=840:h=1230:color=0x00ff66@0.7:t=5,';
}

export async function launch() {
  const exe = findChrome();
  if (!exe) fail('Chrome or Chromium not found. Install Google Chrome or Chromium, or set CHROME=/path/to/chrome');
  return puppeteer.launch({
    executablePath: exe,
    headless: true,
    args: [
      '--allow-file-access-from-files',
      '--hide-scrollbars',
      '--autoplay-policy=no-user-gesture-required',
      '--enable-unsafe-swiftshader',
      '--ignore-gpu-blocklist',
      ...(process.env.CHROME_ARGS ? process.env.CHROME_ARGS.split(' ').filter(Boolean) : []),
    ],
    defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
    protocolTimeout: 180000,
  });
}

// Opens a film page, prints page errors, waits for window.seek. Returns { page, errors }.
export async function openFilm(browser, file, { quiet = false } = {}) {
  const page = await browser.newPage();
  const errors = [];
  const optional = (s) => /favicon/.test(s);
  page.on('pageerror', (e) => { errors.push(String(e && e.message || e)); console.error('[page error]', e && e.message || e); });
  page.on('console', (m) => {
    if (m.type() === 'error' && optional(m.text())) return;
    if (m.type() === 'error') { errors.push(m.text()); console.error('[console error]', m.text()); }
    else if (!quiet && (m.type() === 'warn' || m.type() === 'warning')) console.warn('[console warn]', m.text());
  });
  page.on('requestfailed', (r) => {
    if (optional(r.url())) return;
    errors.push('request failed: ' + r.url());
    console.error('[request failed]', r.url(), r.failure() && r.failure().errorText);
  });
  // FILM_QUERY="ss=1" adds ?ss=1 to the page URL (for pages that read draft settings from the URL)
  const q = (process.env.FILM_QUERY || '').replace(/^\?/, '');
  const url = pathToFileURL(path.resolve(file)).href + (q ? '?' + q : '');
  await page.goto(url, { waitUntil: 'load', timeout: 120000 });
  try {
    await page.waitForFunction('typeof window.seek === "function"', { timeout: 120000 });
  } catch (e) {
    fail(`window.seek never appeared in ${file}. ` + (errors.length ? 'Page errors: ' + errors.join(' | ') :
      'Check the console (is node_modules linked? run scripts/setup.sh)'));
  }
  return { page, errors };
}

export async function seekShot(page, t, file) {
  await page.evaluate((t) => window.seek(t), t);
  await page.screenshot({ path: file, type: 'png' });
}

export function ff(args, { quiet = true } = {}) {
  const r = spawnSync(FFMPEG, ['-hide_banner', '-y', ...args], { encoding: 'utf8', maxBuffer: 1 << 28 });
  if (r.error) fail(`could not run ffmpeg (${FFMPEG}): ${r.error.message}. Install ffmpeg or set FFMPEG=/path/to/ffmpeg`);
  if (r.status !== 0) {
    if (!quiet) console.error(r.stderr);
    const err = new Error('ffmpeg failed: ' + (r.stderr || '').split('\n').slice(-8).join('\n'));
    err.stderr = r.stderr;
    throw err;
  }
  return r;
}

export function fail(msg) { console.error('ERROR: ' + msg); process.exit(1); }

export function mkdirp(d) { fs.mkdirSync(d, { recursive: true }); }
