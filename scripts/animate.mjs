#!/usr/bin/env node
// nano-banana-3 step 2: a layers folder (from split.py) + a move recipe -> 1080x1920, 30 fps H.264 MP4.
//   node scripts/animate.mjs <split dir> [-o out.mp4] [--recipe auto|push|parallax|depth|float|sweep|file.json]
//        [--dur 6] [--set key=value ...] [--max-travel PX] [--fit 1.1] [--frame auto|pan|extend] [--stills 0,3,6] [--step N] [--keep]
// --frame: how a picture that is not 9:16 sits in the frame (landscape default pan, others extend).
// --set takes dotted keys from engine/recipes.json, e.g. --set drift=[30,0] --set sweep.strength=0.2
// --max-travel overrides the hole clamp (output px a subject may move against the background).
// --stills only grabs frames (jpg next to the mp4) and skips the video. --step N renders every Nth frame (draft).
import fs from 'node:fs';
import path from 'node:path';
import { loadLayers, writePage, renderVideo, renderStills, resolveRecipe, autoRecipe, parseArgs } from './render/film.mjs';
import { fail } from './render/lib.js';

const o = parseArgs(process.argv.slice(2), ['o', 'recipe', 'dur', 'max-travel', 'fit', 'stills', 'step', 'frame']);
const dir = o._[0];
if (!dir) fail('usage: node scripts/animate.mjs <split dir> [-o out.mp4] [--recipe auto|push|parallax|depth|float|sweep]');
const out = path.resolve(o.o || path.join(dir, 'animated.mp4'));
const { J, layers, flat } = loadLayers(dir);
let name = o.recipe || 'auto', why = 'chosen by you';
if (name === 'auto') ({ name, why } = autoRecipe(J));
const recipe = resolveRecipe(name, o.set);
if (o.dur) recipe.dur = Math.max(3, Math.min(12, +o.dur));
if (J.layers.some((l) => l.role === 'text') && recipe.loop) recipe.reveal.hideAtEnd = true;
console.log(`recipe: ${name} (${why}), ${recipe.dur} s${recipe.loop ? ', loops' : ''}`);
const cfg = { mode: 'animate', W: 1080, H: 1920, canvas: J.canvas, layers, flatSrc: flat, hole: J.hole, recipe,
  maxTravel: o['max-travel'] != null ? +o['max-travel'] : undefined, fitScale: o.fit ? +o.fit : undefined, frame: o.frame || 'auto' };
const page = writePage(cfg, path.join(path.dirname(out), '.film_' + path.basename(out, '.mp4'), 'film.html'));

if (o.stills) {
  const ts = String(o.stills).split(',').map(Number);
  const outs = ts.map((t) => out.replace(/\.mp4$/, `_t${t.toFixed(2)}.jpg`));
  const r = await renderStills(page, ts, outs);
  console.log('motion:', JSON.stringify(r.info));
  console.log('stills:', outs.join(' '));
} else {
  const r = await renderVideo(page, out, { keep: !!o.keep, step: o.step ? +o.step : 1 });
  const m = r.info;
  console.log(`motion: hole confidence ${m.conf}, max travel allowed ${m.maxTravel.toFixed(0)} px, subject travel ${m.travelBefore} px` +
    (m.clampK < 1 ? ` -> clamped to ${m.travelAfter} px (moves scaled x${m.clampK})` : ' (no clamp needed)') + `, picture ${m.ext ? 'placed in a band with a blurred extension' : 'fills the frame'}`);
  fs.writeFileSync(out.replace(/\.mp4$/, '.json'), JSON.stringify({ recipe: name, why, settings: recipe, motion: m, render_seconds: Math.round(r.seconds), frames: r.frames }, null, 1));
}
