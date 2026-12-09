// nano-banana-3 engine: draws one frame of the animated layer stack on a 1080x1920 canvas.
// The page that loads this file sets window.CFG first (written by scripts/animate.mjs). Exposes
// window.DUR, window.seek(t) (draw the frame at t seconds) and window.READY (a promise).
// Modes: CFG.mode = 'animate' (the move recipe) or 'proof' (flat photo -> layers exploded -> animated).
(function () {
  'use strict';
  const C = window.CFG;
  const FW = C.W || 1080, FH = C.H || 1920;
  const R = C.recipe;
  const cv = document.getElementById('c');
  cv.width = FW; cv.height = FH;
  const g = cv.getContext('2d');

  // ------------------------------------------------------------------ small maths
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (u) => { u = clamp(u, 0, 1); return u * u * u * (u * (u * 6 - 15) + 10); };   // smootherstep
  const bump = (u) => (u <= 0 || u >= 1) ? 0 : Math.pow(Math.sin(Math.PI * u), 2);
  function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  // push progress 0..1: 'settle' = eased in, slight (1.2%) overshoot, settles; 'loop' = out and back (loopable)
  function pushCurve(t) {
    const u = t / R.dur;
    if (R.pushEase === 'loop') return (1 - Math.cos(2 * Math.PI * u)) / 2;
    return smooth(Math.min(1, u / 0.86)) + 0.012 * bump((u - 0.58) / 0.42);
  }
  // affine matrices [a, b, c, d, e, f]: x' = a x + c y + e, y' = b x + d y + f
  const mul = (m, n) => [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
  const app = (m, x, y) => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
  const lerpM = (m, n, u) => m.map((v, i) => lerp(v, n[i], u));
  const ID = [1, 0, 0, 1, 0, 0];
  function mk(w, h) { const c = document.createElement('canvas'); c.width = Math.ceil(w); c.height = Math.ceil(h); return c; }

  // ------------------------------------------------------------------ placement of the picture in 9:16
  const [CW, CH] = C.canvas;
  const L = C.layers;
  const N = L.length;
  const isHoleOwner = (l) => ['subject', 'prop', 'text'].includes(l.role);
  const focusRoles = L.filter((l) => ['subject', 'prop', 'text'].includes(l.role));
  function unionBox(list) {
    if (!list.length) return [0, 0, CW, CH];
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const l of list) { const [x, y, w, h] = l.bbox; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); }
    return [x0, y0, x1 - x0, y1 - y0];
  }
  const focus = unionBox(focusRoles);
  const subj = L.filter((l) => l.role === 'subject');
  const sbox = unionBox(subj.length ? subj : focusRoles);
  const aspect = CW / CH;
  const cover = Math.max(FW / CW, FH / CH);
  const SAFE = { x0: 90, x1: 930, y0: 250, y1: 1480 };
  // framing: 'cover' (picture is about 9:16), 'pan' (landscape default: fill the height, travel across),
  // 'extend' (whole picture in a band, blurred extension of its own edges above and below)
  const FRAME = Math.abs(aspect - FW / FH) < 0.06 ? 'cover' : (C.frame && C.frame !== 'auto' ? C.frame : (aspect > 1.05 ? 'pan' : 'extend'));
  let S, ext = false;
  if (FRAME === 'cover' || FRAME === 'pan') S = cover;
  else {
    const grow = 1 + Math.max(0, R.push) + Math.max(0, R.depthPush);   // leave room for the push-in
    S = Math.min(cover, (SAFE.x1 - SAFE.x0) / Math.max(1, focus[2] * grow), (SAFE.y1 - SAFE.y0) / Math.max(1, focus[3] * grow));
    S = Math.max(S, FW / CW);                // always fill the frame width
    ext = CH * S < FH - 2;
  }
  if (C.fitScale) S *= C.fitScale;
  const SCX = (SAFE.x0 + SAFE.x1) / 2, SCY = (SAFE.y0 + SAFE.y1) / 2;
  const fcx = focus[0] + focus[2] / 2, fcy = focus[1] + focus[3] / 2;
  let OX = clamp(SCX - fcx * S, FW - CW * S, 0);
  let OY;
  if (ext) OY = clamp(SCY - fcy * S, Math.min(0, FH - CH * S), Math.max(0, FH - CH * S));   // focus centred in the safe area
  else OY = clamp(SCY - fcy * S, FH - CH * S, 0);
  // pan path (frame px offsets of the picture): from the left-most subject to the right-most one
  let PAN0 = OX, PAN1 = OX;
  if (FRAME === 'pan') {
    // pan anchors: each subject's centre, or for a subject wider than the safe width, its two ends
    const visW = (SAFE.x1 - SAFE.x0) / S;
    const pl = subj.length ? subj : focusRoles;
    const lefts = pl.map((l) => l.bbox[0] + Math.min(l.bbox[2], visW) / 2), rights = pl.map((l) => l.bbox[0] + l.bbox[2] - Math.min(l.bbox[2], visW) / 2);
    const xs = pl.length ? Math.min(...lefts) : CW / 2, xe = pl.length ? Math.max(...rights) : CW / 2;
    PAN0 = clamp(SCX - xs * S, FW - CW * S, 0); PAN1 = clamp(SCX - xe * S, FW - CW * S, 0);
    const minPan = C.panMin != null ? C.panMin : 140;
    if (Math.abs(PAN1 - PAN0) < minPan) {
      const mid = clamp(SCX - ((xs + xe) / 2) * S, FW - CW * S, 0);
      PAN0 = clamp(mid + minPan / 2, FW - CW * S, 0); PAN1 = clamp(mid - minPan / 2, FW - CW * S, 0);
    }
    if (C.panDir === 'left') [PAN0, PAN1] = [PAN1, PAN0];
    OX = PAN0;
    // a long travel is done once, slowly (not out-and-back): at least 8 s, eased in and out
    if (Math.abs(PAN1 - PAN0) > 700 && !C.panLoop) { R.loop = false; R.pushEase = 'settle'; R.dur = Math.max(R.dur, 8); }
  }
  const PANMID = (PAN0 + PAN1) / 2;
  function panOff(t) {        // offset of the picture from OX at time t
    if (PAN0 === PAN1) return 0;
    const u = t / R.dur;
    const c = R.loop ? (1 - Math.cos(2 * Math.PI * u)) / 2 : smooth(Math.min(1, u / 0.92));
    return (PAN1 - PAN0) * c;
  }
  const PIC = FRAME === 'pan' ? [0, 0, FW, FH] : [Math.max(0, OX), Math.max(0, OY), Math.min(FW, OX + CW * S) - Math.max(0, OX), Math.min(FH, OY + CH * S) - Math.max(0, OY)];
  const FOC = [OX + (sbox[0] + sbox[2] / 2) * S, OY + (sbox[1] + sbox[3] * 0.45) * S];   // camera focal point (frame px)
  const dref = subj.length ? subj.reduce((a, l) => a + l.depth, 0) / subj.length : 0.6;
  // contained pose (whole picture visible) for the proof clip's flat photo and exploded view
  const SCn = Math.min(FW / CW, FH / CH);
  const CONT = [SCn, 0, 0, SCn, (FW - CW * SCn) / 2, clamp(SCY - (CH * SCn) / 2, 0, FH - CH * SCn)];
  const CRECT = [CONT[4], CONT[5], CW * SCn, CH * SCn];
  const EXTR = ext ? [OX, OY, CW * S, CH * S] : CRECT;     // the rect the blurred extension continues

  // ------------------------------------------------------------------ motion per layer
  // amps = { drift, float, depthPush } multipliers, so the hole clamp can shrink them
  const AMP = { drift: 1, float: 1, depthPush: 1 };
  function layerMatrix(i, t) {
    const l = L[i];
    const p = pushCurve(t);
    const isText = l.role === 'text';
    const dd = isText ? dref : l.depth;      // text keeps its place next to the subject: same scale, no parallax
    const s = 1 + R.push * p + R.depthPush * AMP.depthPush * p * dd + (l.overscan || 0);
    let dx = 0, dy = 0, sb = 0;
    const u = t / R.dur;
    const ph = R.loop ? Math.sin(2 * Math.PI * u) : (smooth(u) * 2 - 1);      // -1..1 glide
    const rel = isText ? 0 : (dd - dref);
    dx += R.drift[0] * AMP.drift * ph * rel;
    const po = panOff(t);
    dx += (po - (PANMID - PAN0)) * (C.panParallax != null ? C.panParallax : 0.14) * AMP.drift * rel;
    dy += R.drift[1] * AMP.drift * (R.loop ? Math.sin(2 * Math.PI * u + 0.9) : ph) * rel;
    if (l.role === 'subject' && R.float && R.float.amp) {
      const k = Math.max(1, Math.round(R.float.cycles || 1));
      const phase = (l.z || i) * 0.7;
      const w = Math.sin(2 * Math.PI * k * u + phase);
      dy += -R.float.amp * AMP.float * w;
      sb = R.float.breath * AMP.float * (0.5 + 0.5 * Math.sin(2 * Math.PI * k * u + phase + 1.1));
    }
    const sc = s + sb;
    // picture -> frame: frame = FOC + sc * (O + S p - FOC) + d
    const base = [S, 0, 0, S, OX + po, OY];
    const cam = [sc, 0, 0, sc, (FOC[0] + po) * (1 - sc) + dx, FOC[1] * (1 - sc) + dy];
    return mul(cam, base);
  }
  // largest distance any hole-owning layer moves against the background, over the clip (frame px)
  function holeTravel() {
    let worst = 0;
    for (let k = 0; k <= 60; k++) {
      const t = (k / 60) * R.dur;
      const mb = layerMatrix(0, t);
      for (let i = 1; i < N; i++) {
        if (!isHoleOwner(L[i])) continue;
        const mi = layerMatrix(i, t);
        const [x, y, w, h] = L[i].bbox;
        for (const [px, py] of [[x, y], [x + w, y], [x, y + h], [x + w, y + h], [x + w / 2, y + h / 2]]) {
          const a = app(mi, px, py), b = app(mb, px, py);
          // only motion that uncovers the hole counts: inward or sideways, not outward growth
          const d = [a[0] - b[0], a[1] - b[1]];
          const c = app(mi, x + w / 2, y + h / 2);
          let n = [b[0] - c[0], b[1] - c[1]]; const nl = Math.hypot(n[0], n[1]);
          let rv;
          if (nl < 1) rv = Math.hypot(d[0], d[1]);
          else { n = [n[0] / nl, n[1] / nl]; const dn = d[0] * n[0] + d[1] * n[1]; const tx = d[0] - n[0] * dn, ty = d[1] - n[1] * dn; rv = dn < 0 ? Math.hypot(d[0], d[1]) : Math.hypot(tx, ty); }
          worst = Math.max(worst, rv);
        }
      }
    }
    return worst;
  }
  // a layer that touches a canvas edge must keep covering the picture area while it moves: overscan it
  function overscanFor(i) {
    const l = L[i];
    const [x, y, w, h] = l.bbox;
    const touches = i === 0 || x <= 2 || y <= 2 || x + w >= CW - 2 || y + h >= CH - 2;
    if (!touches || l.role === 'foreground') return 0;
    let need = 0;
    for (let k = 0; k <= 40; k++) {
      const t = (k / 40) * R.dur;
      const m = layerMatrix(i, t);
      const tl = app(m, 0, 0), br = app(m, CW, CH);
      // how far the layer edge has moved inside the visible picture rect
      const gapL = Math.max(0, tl[0] - PIC[0]) * (x <= 2 || i === 0 ? 1 : 0);
      const gapR = Math.max(0, PIC[0] + PIC[2] - br[0]) * (x + w >= CW - 2 || i === 0 ? 1 : 0);
      const gapT = Math.max(0, tl[1] - PIC[1]) * (y <= 2 || i === 0 ? 1 : 0);
      const gapB = Math.max(0, PIC[1] + PIC[3] - br[1]) * (y + h >= CH - 2 || i === 0 ? 1 : 0);
      need = Math.max(need, gapL / Math.max(1, FOC[0] - PIC[0]), gapR / Math.max(1, PIC[0] + PIC[2] - FOC[0]),
        gapT / Math.max(1, FOC[1] - PIC[1]), gapB / Math.max(1, PIC[1] + PIC[3] - FOC[1]));
    }
    return need > 0 ? need + 0.004 : 0;
  }
  // clamp travel from the hole-fill confidence: never move far enough to show a badly filled area
  const conf = (C.hole && C.hole.confidence != null) ? C.hole.confidence : 1;
  const MAXREL = C.maxTravel != null ? C.maxTravel : (conf >= 0.95 ? 400 : 6 + 110 * conf * conf);
  for (let i = 0; i < N; i++) L[i].overscan = 0;
  const travel0 = holeTravel();
  let clampK = 1;
  // shrink the moves until the travel fits (overscan changes the background scale, so repeat a few times)
  for (let round = 0; round < 6; round++) {
    for (let i = 0; i < N; i++) L[i].overscan = 0;
    for (let i = 0; i < N; i++) L[i].overscan = overscanFor(i);
    const tr = holeTravel();
    if (tr <= MAXREL * 1.02) break;
    clampK *= Math.max(0.3, MAXREL / tr);
    AMP.drift = clampK; AMP.float = clampK; AMP.depthPush = clampK;
  }
  // time of the largest layer travel against the background (for review frames)
  function travelAt(t) {
    // how far each layer has moved against the background, compared with the first frame
    const rel = (tt, i) => { const [x, y, bw, bh] = L[i].bbox; const a = app(layerMatrix(i, tt), x + bw / 2, y + bh / 2), b = app(layerMatrix(0, tt), x + bw / 2, y + bh / 2); return [a[0] - b[0], a[1] - b[1]]; };
    let w = 0;
    for (let i = 1; i < N; i++) { const r = rel(t, i), r0 = rel(0, i); w = Math.max(w, Math.hypot(r[0] - r0[0], r[1] - r0[1])); }
    return w;
  }
  let MAX_T = 0; { let best = -1; for (let k = 0; k <= 60; k++) { const t = k / 60 * R.dur, v = travelAt(t); if (v > best + 1e-6) { best = v; MAX_T = t; } } }
  window.MOTION_INFO = { maxTravelTime: +MAX_T.toFixed(2), frame: FRAME, pan: [+PAN0.toFixed(0), +PAN1.toFixed(0)], S, ext, PIC, FOC, conf, maxTravel: MAXREL, travelBefore: +travel0.toFixed(1), travelAfter: +holeTravel().toFixed(1), clampK: +clampK.toFixed(3), overscan: L.map((l) => +(l.overscan || 0).toFixed(4)) };

  // ------------------------------------------------------------------ assets
  const imgs = [];
  let flatImg = null, extCanvas = null, featherMask = null, containMask = null;
  function makeFeather(rect) {
    const c = mk(FW, FH), m = c.getContext('2d');
    const [x, y, w, h] = rect;
    const F = Math.min(120, h * 0.16), G = Math.min(90, w * 0.1);
    m.fillStyle = '#000'; m.fillRect(x, y, w, h);
    m.globalCompositeOperation = 'destination-in';
    if (h < FH - 2) { const gr = m.createLinearGradient(0, y, 0, y + h); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(F / h, 'rgba(0,0,0,1)'); gr.addColorStop(1 - F / h, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); m.fillStyle = gr; m.fillRect(0, 0, FW, FH); }
    if (w < FW - 2) { const gr = m.createLinearGradient(x, 0, x + w, 0); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(G / w, 'rgba(0,0,0,1)'); gr.addColorStop(1 - G / w, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); m.fillStyle = gr; m.fillRect(0, 0, FW, FH); }
    return c;
  }
  const shadows = [];
  const grains = [];
  let dot = null, bok = null;
  const pic = mk(FW, FH), pg = pic.getContext('2d');
  const sub = mk(FW, FH), sg = sub.getContext('2d');
  const tmp = mk(FW, FH), tg = tmp.getContext('2d');

  function load(src) { return new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error('could not load ' + src)); im.src = src; }); }

  async function prepare() {
    for (const l of L) imgs.push(await load(l.src));
    if (C.flatSrc) flatImg = await load(C.flatSrc);
    // blurred, darkened extension of the background layer for non-9:16 pictures (and the proof backdrop)
    extCanvas = mk(FW, FH);
    {
      // the picture's own top and bottom edges, stretched outwards and blurred, so the frame continues the
      // picture (sky above, floor below) instead of showing bars; then darkened a little
      // the empty plate: background + full-width scenery, without subjects, props, text or frames
      const src = mk(CW / 2, CH / 2), px2 = src.getContext('2d');
      for (let i = 0; i < N; i++) if (i === 0 || L[i].role === 'scenery') px2.drawImage(imgs[i], 0, 0, CW / 2, CH / 2);
      const q = 4, sm = mk(FW / q, FH / q), sx = sm.getContext('2d');
      const pw = EXTR[2] / q, ph = EXTR[3] / q, px = EXTR[0] / q, py = EXTR[1] / q;
      const cs = Math.max(FW / CW, FH / CH) / q * 1.05;
      sx.drawImage(src, (FW / q - CW * cs) / 2, (FH / q - CH * cs) / 2, CW * cs, CH * cs);
      if (EXTR[3] < FH - 2) {
        const strip = 0.06;
        sx.drawImage(src, 0, 0, CW / 2, CH / 2 * strip, px, 0, pw, py + ph * strip);
        sx.drawImage(src, 0, CH / 2 * (1 - strip), CW / 2, CH / 2 * strip, px, py + ph * (1 - strip), pw, FH / q - (py + ph * (1 - strip)));
        sx.drawImage(src, px, py, pw, ph);
      }
      const e = extCanvas.getContext('2d');
      e.filter = `blur(${R.extension.blur || 46}px)`;
      e.drawImage(sm, -60, -60, FW + 120, FH + 120);
      e.filter = 'none';
      e.fillStyle = `rgba(8,6,10,${R.extension.dim})`;
      e.fillRect(0, 0, FW, FH);
    }
    if (ext) featherMask = makeFeather(PIC);
    if (CRECT[3] < FH - 2 || CRECT[2] < FW - 2) containMask = makeFeather(CRECT);
    // soft shadows of the cut-outs (silhouette, blurred), drawn under each moving layer
    for (let i = 0; i < N; i++) {
      if (i === 0 || !(R.shadow > 0 || C.mode === 'proof')) { shadows.push(null); continue; }
      const sc = 0.25;
      const c = mk(CW * sc + 80, CH * sc + 80), x = c.getContext('2d');
      x.filter = 'blur(6px)';
      x.drawImage(imgs[i], 40, 40, CW * sc, CH * sc);
      x.filter = 'none';
      x.globalCompositeOperation = 'source-in';
      x.fillStyle = '#000'; x.fillRect(0, 0, c.width, c.height);
      shadows.push({ c, sc });
    }
    const r = rng(11);
    for (let k = 0; k < 6; k++) {
      const c = mk(360, 640), x = c.getContext('2d'), d = x.createImageData(360, 640);
      for (let p = 0; p < d.data.length; p += 4) { const v = 128 + (r() + r() + r() - 1.5) * 120; d.data[p] = d.data[p + 1] = d.data[p + 2] = v; d.data[p + 3] = 255; }
      x.putImageData(d, 0, 0); grains.push(c);
    }
    const w = R.dust.warm || [255, 226, 180];
    dot = mk(64, 64); { const x = dot.getContext('2d'); const gr = x.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, `rgba(${w},1)`); gr.addColorStop(0.35, `rgba(${w},0.55)`); gr.addColorStop(1, `rgba(${w},0)`); x.fillStyle = gr; x.fillRect(0, 0, 64, 64); }
    bok = mk(256, 256); { const x = bok.getContext('2d'); const gr = x.createRadialGradient(128, 128, 0, 128, 128, 128); gr.addColorStop(0, `rgba(${w},0.30)`); gr.addColorStop(0.82, `rgba(${w},0.38)`); gr.addColorStop(0.92, `rgba(${w},0.16)`); gr.addColorStop(1, `rgba(${w},0)`); x.fillStyle = gr; x.fillRect(0, 0, 256, 256); }
  }

  // ------------------------------------------------------------------ particles (seeded, smooth, loop-safe)
  const motes = [];
  {
    const r = rng(5);
    const n = R.dust.count || 0, nb = R.dust.bokeh || 0;
    for (let k = 0; k < n + nb; k++) {
      const big = k >= n;
      motes.push({ big, x: 60 + r() * (FW - 120), y: 200 + r() * (FH - 520), d: big ? 0.9 + r() * 0.3 : 0.2 + r() * 0.8,
        size: big ? 70 + r() * 90 : 3 + r() * 7, a: big ? 0.07 + r() * 0.08 : 0.25 + r() * 0.45,
        ax: 12 + r() * 30, ay: 18 + r() * 40, ph: r() * 6.283, ph2: r() * 6.283, tw: 1 + Math.floor(r() * 2) });
    }
  }
  function drawMotes(ctx, t, alphaMul) {
    if (!motes.length || alphaMul <= 0) return;
    const u = t / R.dur;
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    for (const m of motes) {
      const k = 2 * Math.PI * u;
      const x = m.x + m.ax * Math.sin(k + m.ph) + (R.drift[0] * AMP.drift * 0.6 * m.d) * (R.loop ? Math.sin(k) : smooth(u) * 2 - 1);
      const y = m.y + m.ay * Math.sin(k + m.ph2) - (R.loop ? 0 : 26 * m.d * u);
      const tw = 0.65 + 0.35 * Math.sin(k * m.tw + m.ph);
      ctx.globalAlpha = m.a * tw * alphaMul;
      const s = m.size * (m.big ? 1 : (0.7 + 0.6 * m.d));
      ctx.drawImage(m.big ? bok : dot, x - s / 2, y - s / 2, s, s);
    }
    ctx.restore();
  }

  // ------------------------------------------------------------------ light sweep
  function sweepState(t) {
    const sw = R.sweep;
    if (!sw) return null;
    const u = (t - sw.start) / (sw.end - sw.start);
    if (u <= -0.05 || u >= 1.05) return null;
    const th = (-sw.angle) * Math.PI / 180;
    const nx = Math.cos(th), ny = Math.sin(th);
    const proj = [0, FW * nx, FH * ny, FW * nx + FH * ny];
    const lo = Math.min(...proj), hi = Math.max(...proj);
    const w = sw.width * Math.hypot(FW, FH) / 2;
    const c = lerp(lo - w, hi + w, smooth(u));
    const gr = (ctx) => {
      const G = ctx.createLinearGradient(nx * (c - w), ny * (c - w), nx * (c + w), ny * (c + w));
      G.addColorStop(0, 'rgba(255,236,205,0)'); G.addColorStop(0.5, 'rgba(255,236,205,1)'); G.addColorStop(1, 'rgba(255,236,205,0)');
      return G;
    };
    return { gr, fade: Math.sin(Math.PI * clamp(u, 0, 1)) };
  }

  // ------------------------------------------------------------------ text reveal (feathered wipe + rise)
  function textState(i, t) {
    if (t === Infinity) return { wipe: 1, rise: 0, alpha: 1 };
    const rv = R.reveal;
    const texts = L.filter((l) => l.role === 'text');
    const order = texts.indexOf(L[i]);
    const t0 = rv.at * R.dur + order * 0.35;
    const u = clamp((t - t0) / rv.len, 0, 1);
    let a = 1;
    if (R.loop && rv.hideAtEnd !== false) a = 1 - smooth((t - (R.dur - 0.7)) / 0.6);
    return { wipe: smooth(u), rise: (1 - smooth(u)) * rv.rise, alpha: a * smooth(u * 1.4) };
  }

  // ------------------------------------------------------------------ draw
  function drawLayer(ctx, i, m, extraAlpha = 1) {
    const l = L[i];
    if (shadows[i] && R.shadow > 0 && l.role !== 'text' && l.role !== 'scenery') {
      const sh = shadows[i];
      const off = 6 + 18 * Math.max(0, l.depth - 0.3);
      ctx.save();
      ctx.setTransform(...mul([1, 0, 0, 1, off * 0.3, off], mul(m, [1 / sh.sc, 0, 0, 1 / sh.sc, -40 / sh.sc, -40 / sh.sc])));
      ctx.globalAlpha = R.shadow * extraAlpha;
      ctx.drawImage(sh.c, 0, 0);
      ctx.restore();
    }
    ctx.save();
    ctx.setTransform(...m);
    ctx.globalAlpha = extraAlpha;
    ctx.drawImage(imgs[i], 0, 0);
    ctx.restore();
  }

  // live SVG text: each letter rises and fades in on its own, a few hundredths of a second apart
  function drawGlyphs(ctx, i, m, t) {
    const l = L[i], rv = R.reveal;
    const texts = L.filter((x) => x.role === 'text');
    const t0 = rv.at * R.dur + texts.indexOf(l) * 0.35;
    let a = 1;
    if (t !== Infinity && R.loop && rv.hideAtEnd !== false) a = 1 - smooth((t - (R.dur - 0.7)) / 0.6);
    const gap = Math.min(0.06, rv.len * 0.6 / Math.max(1, l.glyphs.length));
    for (let j = 0; j < l.glyphs.length; j++) {
      const u = t === Infinity ? 1 : clamp((t - t0 - j * gap) / (rv.len * 0.5), 0, 1);
      if (u <= 0) continue;
      const [x, y, w, h] = l.glyphs[j];
      const pad = Math.ceil(h * 0.25);
      ctx.save();
      ctx.setTransform(...mul(m, [1, 0, 0, 1, 0, (1 - smooth(u)) * rv.rise * 1.4]));
      ctx.globalAlpha = a * smooth(Math.min(1, u * 1.3));
      ctx.drawImage(imgs[i], x - 2, y - pad, w + 4, h + 2 * pad, x - 2, y - pad, w + 4, h + 2 * pad);
      ctx.restore();
    }
  }
  function drawText(ctx, i, m, t) {
    if (L[i].glyphs && L[i].glyphs.length) return drawGlyphs(ctx, i, m, t);
    const st = textState(i, t);
    if (st.alpha <= 0.001) return;
    const [x, y, w, h] = L[i].bbox;
    tg.setTransform(1, 0, 0, 1, 0, 0); tg.clearRect(0, 0, FW, FH);
    tg.setTransform(...mul([1, 0, 0, 1, 0, st.rise], m));
    tg.drawImage(imgs[i], 0, 0);
    // wipe mask in picture coords, left to right with a soft edge
    const fe = 0.18 * w;
    const xe = x - fe + st.wipe * (w + 2 * fe);
    const G = tg.createLinearGradient(xe - fe, 0, xe + fe * 0.2, 0);
    G.addColorStop(0, 'rgba(0,0,0,1)'); G.addColorStop(1, 'rgba(0,0,0,0)');
    tg.globalCompositeOperation = 'destination-in';
    tg.fillStyle = G; tg.fillRect(x - 2 * fe, y - 50, w + 4 * fe, h + 100);
    tg.globalCompositeOperation = 'source-over';
    tg.setTransform(1, 0, 0, 1, 0, 0);
    ctx.save(); ctx.globalAlpha = st.alpha; ctx.drawImage(tmp, 0, 0); ctx.restore();
  }

  // the animated stack, into the 'pic' canvas. X (proof only) = { e, mats, textT }: explicit layer matrices
  function drawStack(t, X) {
    pg.setTransform(1, 0, 0, 1, 0, 0);
    pg.clearRect(0, 0, FW, FH);
    const mats = X ? X.mats : L.map((_, i) => layerMatrix(i, t));
    for (let i = 0; i < N; i++) {
      if (X && X.e > 0.001) drawCard(pg, i, mats[i], X.e);
      if (L[i].role === 'text') drawText(pg, i, mats[i], X ? X.textT : t);
      else drawLayer(pg, i, mats[i]);
    }
    // light sweep: a soft ray over everything, stronger on the subjects
    const sw = X ? null : sweepState(t);
    if (sw && sw.fade > 0) {
      pg.save();
      pg.globalCompositeOperation = 'soft-light';
      pg.globalAlpha = R.sweep.strength * sw.fade * 1.6;
      pg.fillStyle = sw.gr(pg); pg.fillRect(0, 0, FW, FH);
      pg.globalCompositeOperation = 'screen';
      pg.globalAlpha = R.sweep.strength * sw.fade * 0.5;
      pg.fillRect(0, 0, FW, FH);
      pg.restore();
      if (R.sweep.subject > 0 && subj.length) {
        sg.setTransform(1, 0, 0, 1, 0, 0); sg.clearRect(0, 0, FW, FH);
        for (let i = 0; i < N; i++) if (L[i].role === 'subject') { sg.setTransform(...mats[i]); sg.drawImage(imgs[i], 0, 0); }
        sg.setTransform(1, 0, 0, 1, 0, 0);
        sg.globalCompositeOperation = 'source-in';
        sg.fillStyle = sw.gr(sg); sg.fillRect(0, 0, FW, FH);
        sg.globalCompositeOperation = 'source-over';
        pg.save(); pg.globalCompositeOperation = 'screen'; pg.globalAlpha = R.sweep.subject * sw.fade; pg.drawImage(sub, 0, 0); pg.restore();
      }
    }
  }

  // proof: a faint glass card behind each layer so transparent layers read as planes
  function drawCard(ctx, i, m, e) {
    ctx.save();
    ctx.setTransform(...m);
    const k = 1 / Math.hypot(m[0], m[1]);
    ctx.fillStyle = `rgba(255,255,255,${0.05 * e})`;
    if (i > 0) ctx.fillRect(0, 0, CW, CH);
    ctx.lineWidth = 2.5 * k;
    ctx.strokeStyle = `rgba(255,255,255,${0.55 * e})`;
    ctx.strokeRect(0, 0, CW, CH);
    ctx.restore();
    if (i > 0 && shadows[i]) {
      const sh = shadows[i];
      ctx.save();
      ctx.setTransform(...mul([1, 0, 0, 1, -10 * e, 26 * e], mul(m, [1 / sh.sc, 0, 0, 1 / sh.sc, -40 / sh.sc, -40 / sh.sc])));
      ctx.globalAlpha = 0.45 * e;
      ctx.drawImage(sh.c, 0, 0);
      ctx.restore();
    }
  }

  function finish(t, dustA) {
    drawMotes(g, t, dustA);
    if (R.vignette > 0) {
      const gr = g.createRadialGradient(FW / 2, FH * 0.46, FH * 0.28, FW / 2, FH * 0.5, FH * 0.72);
      gr.addColorStop(0, 'rgba(10,6,14,0)'); gr.addColorStop(1, `rgba(10,6,14,${R.vignette})`);
      g.fillStyle = gr; g.fillRect(0, 0, FW, FH);
    }
    if (R.grain > 0) {
      g.save(); g.globalCompositeOperation = 'overlay'; g.globalAlpha = R.grain;
      g.imageSmoothingEnabled = true;
      g.drawImage(grains[Math.floor(t * 30) % grains.length], 0, 0, FW, FH);
      g.restore();
    }
  }

  // mask the picture canvas with 'mask' blended towards no mask by e (0 = full mask, 1 = none)
  function applyMask(mask, e) {
    if (!mask || e >= 0.999) return;
    tg.setTransform(1, 0, 0, 1, 0, 0); tg.clearRect(0, 0, FW, FH);
    tg.globalAlpha = 1 - e; tg.drawImage(mask, 0, 0); tg.globalAlpha = 1;
    if (e > 0) { tg.fillStyle = `rgba(0,0,0,${e})`; tg.fillRect(0, 0, FW, FH); }
    pg.setTransform(1, 0, 0, 1, 0, 0);
    pg.globalCompositeOperation = 'destination-in'; pg.drawImage(tmp, 0, 0); pg.globalCompositeOperation = 'source-over';
  }
  function backdrop(t, X) {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
    g.fillStyle = '#0b0a0d'; g.fillRect(0, 0, FW, FH);
    if (ext || X) {
      const s = X ? 1 : 1 + R.push * pushCurve(t) * 0.5;
      g.save(); g.translate(FW / 2, FH / 2); g.scale(s, s); g.translate(-FW / 2, -FH / 2);
      g.drawImage(extCanvas, 0, 0);
      if (X && X.e > 0) { g.fillStyle = `rgba(6,5,8,${0.45 * X.e})`; g.fillRect(0, 0, FW, FH); }
      g.restore();
    }
  }
  function composeFrame(t, X) {
    backdrop(t, X);
    drawStack(t, X);
    if (X) applyMask(X.mask, X.e); else if (ext) applyMask(featherMask, 0);
    g.drawImage(pic, 0, 0);
  }

  // ------------------------------------------------------------------ proof timeline
  const P = { flat: 1.8, apart: 1.6, hold: 1.7, back: 1.3 };
  const P_ANIM0 = P.flat + P.apart + P.hold + P.back;      // animated part starts here
  // stack fanned out in a 3D-ish offset: the whole picture shrunk, tilted (skew), each layer shifted up-right
  function explodedMat(i, tt) {
    const gaps = Math.max(1, N - 1);
    const k = Math.min(0.6, (FW * 0.6) / CRECT[2], (FH * (0.78 - 0.06 * N)) / CRECT[3]);
    const step = clamp((FW * 0.9 - k * CRECT[2]) / gaps, 14, 220 / Math.sqrt(gaps));
    const stepY = -clamp((FH * 0.62 - k * CRECT[3] * 1.2) / gaps, 90 / Math.sqrt(gaps), 150);
    const sway = 0.025 * Math.sin(tt * 1.3);
    const mid = (N - 1) / 2;
    const ccx = CRECT[0] + CRECT[2] / 2, ccy = CRECT[1] + CRECT[3] / 2;
    const cx = FW / 2, cy = FH * 0.5;
    const A = [k, k * (-0.2 + sway), 0, k * 0.96, 0, 0];
    const T1 = [1, 0, 0, 1, -ccx, -ccy], T2 = [1, 0, 0, 1, cx + (i - mid) * step, cy + (i - mid) * stepY];
    return mul(mul(T2, mul(A, T1)), CONT);
  }
  function label(text, a) {
    if (a <= 0.01 || C.labels === false) return;
    g.save();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = a;
    g.font = '700 38px "Helvetica Neue", Helvetica, Arial, sans-serif';
    const w = g.measureText(text).width;
    const ph = 66, x = 112, y = C.labelY != null ? C.labelY : 1480 - ph - 24;   // bottom of the safe area: clear of titles and faces
    g.fillStyle = 'rgba(12,10,14,0.62)';
    g.beginPath(); g.roundRect(x, y, w + 48, ph, 33); g.fill();
    g.fillStyle = '#fff7ec';
    g.textBaseline = 'middle';
    g.fillText(text, x + 24, y + ph / 2 + 1);
    g.restore();
  }
  function seekProof(t) {
    const a0 = P.flat, a1 = a0 + P.apart, a2 = a1 + P.hold, a3 = a2 + P.back;
    if (t < a0) {
      // the flat photo, exactly as given, whole, with a calm hold
      backdrop(0, { e: 0 });
      pg.setTransform(1, 0, 0, 1, 0, 0); pg.clearRect(0, 0, FW, FH);
      pg.setTransform(...CONT); pg.drawImage(flatImg || imgs[0], 0, 0);
      applyMask(containMask, 0);
      g.drawImage(pic, 0, 0);
      finish(0, 0);
      label('1  FLAT PHOTO', smooth(t / 0.3) * (1 - smooth((t - a0 + 0.25) / 0.25)));
      return;
    }
    if (t < a3) {
      let e, from, mask, textT;
      if (t < a2) { e = t < a1 ? smooth((t - a0) / P.apart) : 1; from = L.map(() => CONT); mask = containMask; textT = Infinity; }
      else { e = 1 - smooth((t - a2) / P.back); from = L.map((_, i) => layerMatrix(i, 0)); mask = ext ? featherMask : null; textT = (R.reveal.at * R.dur + R.reveal.len) * e; }
      const mats = L.map((_, i) => lerpM(from[i], explodedMat(i, t - a0), e));
      composeFrame(0, { e, mats, mask, textT });
      finish(0, 0);
      label('2  LAYERS', smooth((t - a0 - 0.1) / 0.3) * (1 - smooth((t - a3 + 0.35) / 0.3)));
      return;
    }
    const ta = t - a3;
    composeFrame(ta, null);
    finish(ta, smooth(ta / 0.8));
    label('3  ANIMATED', smooth((ta - 0.05) / 0.3));
  }

  // ------------------------------------------------------------------ public API
  window.DUR = C.mode === 'proof' ? +(P_ANIM0 + (C.proofAnim || Math.min(R.dur, 4.4))).toFixed(3) : R.dur;
  window.READY = prepare().then(() => { window.seek = (t) => { if (C.mode === 'proof') seekProof(t); else { composeFrame(t, null); finish(t, 1); } }; window.seek(0); });
  window.READY.catch((e) => console.error(String(e && e.stack || e)));
})();
