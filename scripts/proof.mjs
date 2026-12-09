#!/usr/bin/env node
// nano-banana-3 proof assets from one split folder:
//   compare.jpg  "flat original | exploded layers | animated frame" (three 9:16 panels, side by side)
//   proof.mp4    9:16 clip: flat photo -> layers separate in depth -> the animated result (about 9-10 s),
//                with small labels "1 FLAT PHOTO", "2 LAYERS", "3 ANIMATED" inside the safe area
//   node scripts/proof.mjs <split dir> [--recipe auto|push|...] [--set k=v] [--compare-only] [--at T]
// --at T picks the animated frame time for compare.jpg (default: the moment of largest layer travel).
import fs from 'node:fs';
import path from 'node:path';
import { loadLayers, writePage, renderVideo, renderStills, resolveRecipe, autoRecipe, parseArgs } from './render/film.mjs';
import { fail, ff, FONT } from './render/lib.js';

const o = parseArgs(process.argv.slice(2), ['recipe', 'at', 'max-travel', 'dur', 'frame']);
const dir = o._[0];
if (!dir) fail('usage: node scripts/proof.mjs <split dir> [--recipe auto] [--compare-only]');
const { J, layers, flat } = loadLayers(dir);
let name = o.recipe || 'auto', why = 'chosen by you';
if (name === 'auto') ({ name, why } = autoRecipe(J));
const recipe = resolveRecipe(name, o.set);
if (o.dur) recipe.dur = +o.dur;
const base = { W: 1080, H: 1920, canvas: J.canvas, layers, flatSrc: flat, hole: J.hole, recipe,
  maxTravel: o['max-travel'] != null ? +o['max-travel'] : undefined, frame: o.frame || 'auto' };
if (J.layers.some((l) => l.role === 'text')) base.proofAnim = Math.min(recipe.dur, Math.max(4.4, recipe.reveal.at * recipe.dur + recipe.reveal.len + 0.9));
const work = path.resolve(dir, '.proof');
fs.mkdirSync(work, { recursive: true });

// 1) compare.jpg
const pProof = writePage({ ...base, mode: 'proof', labels: false }, path.join(work, 'proof_nolabel.html'));
const pAnim = writePage({ ...base, mode: 'animate' }, path.join(work, 'anim.html'));
const P = { flat: 1.8, apart: 1.6, hold: 1.7 };
const r1 = await renderStills(pProof, [0.6, P.flat + P.apart + 0.7], [path.join(work, 'c1.png'), path.join(work, 'c2.png')]);
let tAt = o.at != null ? +o.at : r1.info.maxTravelTime;
if (o.at == null && J.layers.some((l) => l.role === 'text')) tAt = Math.max(tAt, Math.min(recipe.dur - 0.8, recipe.reveal.at * recipe.dur + recipe.reveal.len + 0.3));
await renderStills(pAnim, [tAt], [path.join(work, 'c3.png')]);
const lab = (t) => FONT ? `,drawtext=fontfile='${FONT}':text='${t}':x=28:y=28:fontsize=30:fontcolor=0xfff7ec:box=1:boxcolor=0x0c0a0e@0.7:boxborderw=12` : '';
const cmp = path.resolve(dir, 'compare.jpg');
ff(['-i', path.join(work, 'c1.png'), '-i', path.join(work, 'c2.png'), '-i', path.join(work, 'c3.png'), '-filter_complex',
  `[0]scale=540:960${lab('FLAT PHOTO')}[a];[1]scale=540:960${lab('LAYERS (' + layers.length + ')')}[b];[2]scale=540:960${lab('ANIMATED  t=' + tAt.toFixed(1) + 's')}[c];` +
  `[a]pad=548:960:0:0:color=0x141216[a2];[b]pad=548:960:0:0:color=0x141216[b2];[a2][b2][c]hstack=3`, '-q:v', '3', cmp]);
console.log(`wrote ${cmp} (animated panel at t=${tAt.toFixed(2)} s, recipe ${name}: ${why})`);

// 2) proof.mp4
if (!o['compare-only']) {
  const pPV = writePage({ ...base, mode: 'proof', labels: true }, path.join(work, 'proof.html'));
  const r = await renderVideo(pPV, path.resolve(dir, 'proof.mp4'));
  console.log(`proof render ${r.seconds.toFixed(0)} s`);
}
for (const f of ['c1.png', 'c2.png', 'c3.png']) fs.rmSync(path.join(work, f), { force: true });
