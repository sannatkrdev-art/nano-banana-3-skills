// Rasterise each top-level element (group, image, text ...) of a layered SVG into its own full-canvas
// transparent PNG, in document order (bottom first). Used by split.py for the svg mode.
//   node scripts/render/svg_layers.mjs <file.svg> <out dir> <W> <H>
// Writes <out>/layer_NN.png and <out>/groups.json: [{file, name, id, text}] (text = the live words of a
// group that holds only lettering, so the animation can treat it as text).
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';
import { findChrome } from './lib.js';

const [svgFile, outDir, W, H] = process.argv.slice(2);
if (!svgFile || !outDir) { console.error('usage: svg_layers.mjs <file.svg> <out dir> <W> <H>'); process.exit(1); }
const w = +W || 1024, h = +H || 1024;
fs.mkdirSync(outDir, { recursive: true });
const svg = fs.readFileSync(svgFile, 'utf8');
const page0 = path.join(outDir, 'page.html');
fs.writeFileSync(page0, `<!doctype html><html><head><style>html,body{margin:0;background:transparent}svg{display:block;width:${w}px;height:${h}px}</style></head><body>${svg}</body></html>`);
const b = await puppeteer.launch({ executablePath: findChrome(), headless: true, args: ['--allow-file-access-from-files'], defaultViewport: { width: w, height: h } });
try {
  const p = await b.newPage();
  await p.goto(pathToFileURL(page0).href, { waitUntil: 'load' });
  await p.evaluate(async () => { await document.fonts.ready; });
  const items = await p.evaluate(() => {
    const root = document.querySelector('svg');
    const kids = [...root.children].filter((e) => !['defs', 'style', 'title', 'desc', 'metadata', 'script'].includes(e.tagName.toLowerCase()));
    kids.forEach((e, i) => e.setAttribute('data-nb3', String(i)));
    return kids.map((e, i) => {
      const tag = e.tagName.toLowerCase();
      const onlyText = (tag === 'text') || (e.querySelector('text') && !e.querySelector('image,path,rect,circle,ellipse,polygon,use'));
      const name = e.getAttribute('inkscape:label') || e.getAttribute('data-name') || e.id || `${tag}${i}`;
      // letter boxes of live text (screen px), so the animation can move each letter on its own
      let glyphs = null;
      if (onlyText) {
        glyphs = [];
        const texts = tag === 'text' ? [e] : [...e.querySelectorAll('text')];
        for (const t of texts) {
          const m = t.getScreenCTM();
          for (let c = 0; c < t.getNumberOfChars(); c++) {
            const r = t.getExtentOfChar(c);
            if (r.width < 0.5) continue;
            const p1 = new DOMPoint(r.x, r.y).matrixTransform(m), p2 = new DOMPoint(r.x + r.width, r.y + r.height).matrixTransform(m);
            glyphs.push([Math.round(p1.x), Math.round(p1.y), Math.round(p2.x - p1.x), Math.round(p2.y - p1.y)]);
          }
        }
      }
      return { i, name, id: e.id || null, text: onlyText ? e.textContent.replace(/\s+/g, ' ').trim() : null, glyphs };
    });
  });
  const groups = [];
  for (const it of items) {
    await p.evaluate((k) => { document.querySelectorAll('[data-nb3]').forEach((e) => { e.style.visibility = e.getAttribute('data-nb3') === String(k) ? 'visible' : 'hidden'; }); }, it.i);
    const file = `layer_${String(it.i).padStart(2, '0')}.png`;
    await p.screenshot({ path: path.join(outDir, file), omitBackground: true, clip: { x: 0, y: 0, width: w, height: h } });
    groups.push({ file, name: it.name, id: it.id, text: it.text, glyphs: it.glyphs });
  }
  fs.writeFileSync(path.join(outDir, 'groups.json'), JSON.stringify({ groups }, null, 1));
  console.log(`rasterised ${groups.length} group(s)`);
} finally { await b.close(); }
