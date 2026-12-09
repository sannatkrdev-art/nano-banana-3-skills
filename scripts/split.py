#!/usr/bin/env python3
"""nano-banana-3 step 1: one flat picture -> a folder of full-canvas RGBA layers + layers.json.

  scripts/nb3 split <picture> -o <out dir> [--mode local|decompose|svg] [options]
  scripts/nb3 split <picture> -o <out dir> --layers <folder of hand-made PNG cut-outs>
  scripts/nb3 split <picture> -o <out dir> --model-layers <folder of PNGs an API already returned>

Writes <out>/flat.png, <out>/layers/layer_00_background.png ... layer_NN_<name>.png, <out>/layers.json
and <out>/split_report.txt (what was separated, hole-fill quality, recompose check), all honest text.

Modes
  local      (free, macOS only) Apple Vision person matte (or general subject matte), OpenCV fill of the
             hole behind the subject, optional --depth-split of the background (by a simple guess, or by
             a paid Nano Banana 3 depth map with --depth-source api). Meant for real photos.
  decompose  Nano Banana 3 layer decomposition (paid, 3 to 6 layers in one call).
  svg        Nano Banana 3 layered SVG (paid): live text + groups, for posters and lettering.
  --layers   hand-made cut-outs: every PNG in the folder, sorted by name, bottom first. The first one is
             the background. All must be the same size.
  --model-layers  PNGs that an API call already returned (any order): no call, no cost. The background is
             found as the fully opaque layer; the others keep their returned order, back to front.

Providers for the paid modes: --provider auto|fal|gemini|custom (auto = the one saved with
`scripts/nb3 provider set`, else fal if FAL_KEY is found, else gemini if GEMINI_API_KEY is found).
  fal      request shapes run live (Dec 2026).
  gemini   from Google's docs, NEVER RUN LIVE.
  custom   a template for another host (references/custom-provider.example.json).

Every paid call first prints the endpoint, the size and the expected cost and needs --yes (or a typed y
in a terminal). --dry-run prints the exact request (key redacted, picture data shortened) and stops.
Keys: from the environment or a private key file outside this folder. Never printed or saved.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vision_mac  # noqa: E402

import providers  # noqa: E402  (the provider adapters: scripts/providers/)

ALPHA_EMPTY = 16                                    # alpha below this counts as empty everywhere


def say(*a):
    print(*a, flush=True)


def die(msg, code=1):
    print('ERROR: ' + msg, file=sys.stderr, flush=True)
    sys.exit(code)


# ---------------------------------------------------------------- image helpers
def load_rgb(path, max_side=None):
    im = Image.open(path)
    try:
        from PIL import ImageOps
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    im = im.convert('RGB')
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
    return np.array(im)


def save_rgba(path, rgb, alpha):
    a = (np.clip(alpha, 0, 1) * 255).astype(np.uint8) if alpha.dtype != np.uint8 else alpha
    Image.fromarray(np.dstack([rgb[..., :3], a]), 'RGBA').save(path, optimize=False, compress_level=6)


def load_rgba(path):
    return np.array(Image.open(path).convert('RGBA'))


def feather(alpha, px=1.5, erode=1):
    """Slightly shrink and soften a 0..1 matte so cut edges do not show a hard halo."""
    a = alpha.astype(np.float32)
    if erode > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode + 1, 2 * erode + 1))
        a = cv2.erode(a, k)
    if px > 0:
        a = cv2.GaussianBlur(a, (0, 0), px)
    return np.clip(a, 0, 1)


def composite(layers):
    """Alpha-composite a list of RGBA uint8 arrays, bottom first -> RGB float 0..255."""
    out = np.zeros(layers[0].shape[:2] + (3,), np.float32)
    for L in layers:
        a = L[..., 3:4].astype(np.float32) / 255.0
        out = out * (1 - a) + L[..., :3].astype(np.float32) * a
    return out


def grad_energy(gray, mask):
    if mask.sum() < 50:
        return 0.0
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    g = np.sqrt(gx * gx + gy * gy)
    return float(g[mask > 0].mean())


# ---------------------------------------------------------------- analysis
def bbox_of(alpha_u8):
    ys, xs = np.where(alpha_u8 >= ALPHA_EMPTY)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]


def looks_like_text(alpha_u8):
    """Lettering: many separate thin pieces in a wide-ish band. A guess, reported as a guess."""
    m = (alpha_u8 >= 128).astype(np.uint8)
    if m.sum() < 200:
        return False
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    pieces = [s for s in stats[1:] if s[4] > 30]
    if len(pieces) < 3:
        return False
    dist = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    stroke = float(np.median(dist[m > 0])) * 2
    H, W = m.shape
    bb = bbox_of(alpha_u8)
    fill = m.sum() / max(1, bb[2] * bb[3])
    return stroke < 0.025 * min(H, W) and fill < 0.45 and len(pieces) >= 3


def hole_quality(bg_rgb, hole_mask, generated=True):
    """How well the filled area behind the subjects matches its surroundings.
    Compares edge/texture energy in a band just inside the hole with a ring just outside it.
    Returns (confidence 0..1, ratio, hole_fraction)."""
    H, W = hole_mask.shape
    frac = float((hole_mask > 0).mean())
    if frac < 0.0005:
        return 1.0, 1.0, frac
    gray = cv2.cvtColor(bg_rgb[..., :3].astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    band = max(6, int(0.02 * min(H, W)))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * band + 1, 2 * band + 1))
    hm = (hole_mask > 0).astype(np.uint8)
    inner = hm - cv2.erode(hm, k)
    outer = cv2.dilate(hm, k) - hm
    e_in, e_out = grad_energy(gray, inner), grad_energy(gray, outer)
    ratio = e_in / max(1e-3, e_out) if e_out > 0.5 else 1.0
    tex = float(np.clip(ratio, 0, 1.0))
    size_pen = (1 - 0.5 * min(1.0, frac / 0.3)) if generated else 1.0
    return round(float(np.clip(tex * size_pen, 0.05, 1.0)), 2), round(ratio, 2), round(frac, 4)


def guess_roles(layers, W, H, names=None, person_idx=None):
    """layers: list of dicts with 'alpha' (uint8). Fills role/depth/bbox/coverage."""
    n = len(layers)
    covs = []
    for i, L in enumerate(layers):
        a = L['alpha']
        L['bbox'] = bbox_of(a) or [0, 0, 0, 0]
        L['coverage'] = round(float((a >= ALPHA_EMPTY).mean()), 4)
        covs.append(L['coverage'] if i > 0 else -1)
    spans = []
    for i, L in enumerate(layers):
        x, y, w, h = L['bbox']
        spans.append(i > 0 and w >= 0.9 * W and L['coverage'] >= 0.2)
    cand = [i for i in range(1, n) if not spans[i] and covs[i] < 0.6]
    big = max(cand, key=lambda i: covs[i]) if cand else None
    for i, L in enumerate(layers):
        nm = (names[i] if names and i < len(names) else L.get('name') or '').lower()
        x, y, w, h = L['bbox']
        edges = sum([x <= 2, y <= 2, x + w >= W - 2, y + h >= H - 2])
        if i == 0:
            role = 'background'
        elif i == person_idx:
            role = 'subject'
        elif re.search(r'text|title|letter|word|caption|logo', nm) or ((not nm or re.fullmatch(r'layer\d*|background', nm)) and looks_like_text(L['alpha'])):
            role = 'text'
        elif i == n - 1 and edges >= 2 and n > 2 and i != big and (spans[i] or covs[i] < 0.5):
            role = 'foreground'      # frame / overhang in front of everything
        elif spans[i]:
            role = 'scenery'         # a full-width middle plane (terrace, hills, floor)
        elif i == person_idx or (big is not None and (i == big or covs[i] >= 0.6 * covs[big])):
            role = 'subject'
        else:
            role = 'prop'
        if role == 'subject' and (i == person_idx or re.search(r'person|man|woman|girl|boy|people|face|him|her', nm)):
            L['kind'] = 'person'
        L['role'] = role
    # depth 0 (far) .. 1 (near): z order, nudged by how low the layer sits in the frame
    for i, L in enumerate(layers):
        if i == 0:
            L['depth'] = 0.0
            continue
        z = i / max(1, n - 1)
        x, y, w, h = L['bbox']
        low = (y + h) / H
        d = 0.35 + 0.45 * z + 0.2 * low
        if L['role'] == 'foreground':
            d = 1.0
        if L['role'] == 'text':
            d = 0.9
        L['depth'] = round(min(1.0, d), 2)
    return layers


def write_outputs(out, flat_rgb, layers, meta, report_lines):
    os.makedirs(os.path.join(out, 'layers'), exist_ok=True)
    for f in glob.glob(os.path.join(out, 'layers', 'layer_*.png')):
        os.remove(f)
    H, W = flat_rgb.shape[:2]
    Image.fromarray(flat_rgb).save(os.path.join(out, 'flat.png'))
    entries = []
    for i, L in enumerate(layers):
        nm = re.sub(r'[^a-z0-9]+', '_', (L.get('name') or L['role']).lower()).strip('_') or 'layer'
        fn = 'layer_%02d_%s.png' % (i, 'background' if i == 0 else nm)
        save_rgba(os.path.join(out, 'layers', fn), L['rgb'], L['alpha'])
        e = {k: L[k] for k in ('role', 'bbox', 'coverage', 'depth') if k in L}
        e.update({'file': 'layers/' + fn, 'name': L.get('name') or L['role'], 'z': i})
        for k in ('kind', 'text', 'svg_id', 'glyphs'):
            if L.get(k):
                e[k] = L[k]
        entries.append(e)
    meta.update({'canvas': [W, H], 'flat': 'flat.png', 'layers': entries})
    with open(os.path.join(out, 'layers.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    with open(os.path.join(out, 'split_report.txt'), 'w') as f:
        f.write('\n'.join(report_lines) + '\n')
    say('\n'.join(report_lines))
    say('wrote %s/layers.json (%d layers)' % (out, len(layers)))


def checks(flat_rgb, layers, hole_mask, mode, flat_path):
    """Validation + honest notes. Returns (meta dict, report lines).
    hole_mask None = the area hidden behind subjects, props and text (from the roles)."""
    H, W = flat_rgb.shape[:2]
    if hole_mask is None:
        hole_mask = np.zeros((H, W), np.uint8)
        for L in layers[1:]:
            if L['role'] in ('subject', 'prop', 'text'):
                hole_mask |= (L['alpha'] >= 128).astype(np.uint8)
    lines = []
    warn = []
    for i, L in enumerate(layers):
        if L['alpha'].shape != (H, W):
            die('layer %d is %dx%d but the picture is %dx%d: all layers must share one canvas'
                % (i, L['alpha'].shape[1], L['alpha'].shape[0], W, H))
        if i > 0 and L['coverage'] < 0.002:
            warn.append('layer %d (%s) is tiny or empty (%.2f%% of the canvas)' % (i, L.get('name'), 100 * L['coverage']))
    conf, ratio, frac = hole_quality(layers[0]['rgb'], hole_mask, generated=mode in ('local', 'decompose'))
    stack = composite([np.dstack([L['rgb'], L['alpha']]) for L in layers])
    diff = np.abs(stack - flat_rgb.astype(np.float32)).mean(axis=2)
    mean_diff = round(float(diff.mean()), 2)
    faces = vision_mac.face_boxes(flat_path) if vision_mac.HAVE_VISION else []
    face_diff = None
    if faces:
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        face_diff = round(float(diff[max(0, y):y + h, max(0, x):x + w].mean()), 2)
    lines.append('mode: %s, canvas %dx%d, %d layers' % (mode, W, H, len(layers)))
    for i, L in enumerate(layers):
        x, y, w, h = L['bbox']
        lines.append('  %2d %-12s %-10s depth %.2f  box x%d y%d %dx%d  covers %.1f%%' %
                     (i, (L.get('name') or '')[:12], L['role'] + ('/' + L['kind'] if L.get('kind') else ''),
                      L['depth'], x, y, w, h, 100 * L['coverage']))
    q = 'good' if conf >= 0.7 else ('fair' if conf >= 0.4 else 'poor')
    lines.append('hole behind the subjects: %.1f%% of the canvas; fill texture %.2f of the surroundings -> '
                 'confidence %.2f (%s). Motion travel is clamped from this.' % (100 * frac, ratio, conf, q))
    if mode == 'local' and frac > 0.01:
        lines.append('  note: the local fill is a soft smudge (OpenCV), never a real background. Moves are kept '
                     'small so it stays covered; do not ask for big sideways parallax on this picture.')
    lines.append('recompose check: layers stacked back vs the original: mean difference %.1f / 255%s.' %
                 (mean_diff, '' if face_diff is None else ', face area %.1f / 255' % face_diff))
    if mean_diff > 12 or (face_diff or 0) > 15:
        lines.append('  WARNING: the stack does not match the original well (redrawn details, drift or a face change).')
    for w_ in warn:
        lines.append('WARNING: ' + w_)
    cv2.imwrite(os.path.join(OUT_DIR, 'recompose_diff.png'), np.clip(diff * 4, 0, 255).astype(np.uint8))
    meta = {'mode': mode, 'hole': {'fraction': frac, 'texture_ratio': ratio, 'confidence': conf, 'mask': 'hole_mask.png'},
            'recompose': {'mean_diff': mean_diff, 'face_diff': face_diff, 'faces': faces}, 'warnings': warn}
    cv2.imwrite(os.path.join(OUT_DIR, 'hole_mask.png'), (hole_mask > 0).astype(np.uint8) * 255)
    return meta, lines


# ---------------------------------------------------------------- local mode (free, no API)
def fill_hole(rgb, hole):
    """Soft multi-scale fill of the area behind the subject: inpaint small, upscale, blend, add grain.
    Honest: this is a smudge that matches colour and light, not invented detail."""
    H, W = hole.shape
    s = 512 / max(H, W)
    small = cv2.resize(rgb, (max(8, int(W * s)), max(8, int(H * s))), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hole, small.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    hs = cv2.dilate(hs, np.ones((3, 3), np.uint8))
    filled = cv2.inpaint(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), hs, 9, cv2.INPAINT_TELEA)
    filled = cv2.cvtColor(filled, cv2.COLOR_BGR2RGB)
    filled = cv2.GaussianBlur(filled, (0, 0), 2.0)
    up = cv2.resize(filled, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    # fine inpaint near the edge so the seam keeps local colour
    near = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), hole, 5, cv2.INPAINT_TELEA)
    near = cv2.cvtColor(near, cv2.COLOR_BGR2RGB).astype(np.float32)
    d = cv2.distanceTransform(hole, cv2.DIST_L2, 3)
    w = np.clip(d / max(8.0, 0.02 * min(H, W)), 0, 1)[..., None]
    fill = near * (1 - w) + up * w
    rng = np.random.default_rng(7)
    fill += rng.normal(0, 3.0, fill.shape).astype(np.float32) * w
    m = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 2)[..., None]
    return np.clip(rgb.astype(np.float32) * (1 - m) + fill * m, 0, 255).astype(np.uint8)


def depth_guess(rgb):
    """Very simple near/far guess for the background: lower and sharper = nearer. 0..1 (1 = near)."""
    H, W = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(gray, (0, 0), 1.5), cv2.CV_32F))
    sharp = cv2.GaussianBlur(lap, (0, 0), 0.06 * min(H, W))
    sharp = sharp / (sharp.max() + 1e-6)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None].repeat(W, 1)
    return np.clip(0.7 * yy + 0.3 * sharp, 0, 1)


def mode_local(img_path, args):
    rgb = load_rgb(img_path, args.max_side)
    H, W = rgb.shape[:2]
    api_depth = None
    if args.depth_split and args.depth_source == 'api':
        api_depth = paid_depth(img_path, args, W, H)           # asks about the cost before any work
    tmp = os.path.join(OUT_DIR, '.work_input.png')
    Image.fromarray(rgb).save(tmp)
    if not vision_mac.HAVE_VISION:
        die('local mode needs macOS Apple Vision (pyobjc-framework-Vision). Use --layers with your own '
            'cut-outs, or the API modes.')
    matte, kind = vision_mac.person_matte(tmp), 'person'
    if matte is None or args.subject == 'object':
        m2 = vision_mac.subject_matte(tmp)
        if m2 is not None:
            matte, kind = m2, 'object'
    os.remove(tmp)
    if matte is None:
        die('Vision found no person or clear subject in this picture. Try --layers with hand-made cut-outs '
            'or the decompose mode.')
    alpha = feather(matte, px=1.2, erode=1)
    hole = (cv2.dilate((matte > 0.08).astype(np.uint8), cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (2 * max(4, W // 150) + 1,) * 2)) > 0).astype(np.uint8)
    t0 = time.time()
    bg = fill_hole(rgb, hole)
    say('hole filled in %.1f s' % (time.time() - t0))
    layers = [{'rgb': bg, 'alpha': np.full((H, W), 255, np.uint8), 'name': 'background'}]
    if args.depth_split:
        d = api_depth[0] if api_depth else depth_guess(bg)
        near_a = np.clip((d - 0.55) / 0.2, 0, 1)          # wide soft transition, no hard seam
        near_a = cv2.GaussianBlur(near_a, (0, 0), 0.02 * min(H, W))
        layers.append({'rgb': bg, 'alpha': (near_a * 255).astype(np.uint8), 'name': 'near_ground'})
    layers.append({'rgb': rgb, 'alpha': (alpha * 255).astype(np.uint8), 'name': kind if kind == 'person' else 'subject'})
    person_idx = len(layers) - 1 if kind == 'person' else None
    guess_roles(layers, W, H, person_idx=person_idx)
    if args.depth_split:
        layers[1]['role'] = 'near'
        layers[1]['depth'] = 0.25
    meta, lines = checks(rgb, layers, hole, 'local', img_path)
    if args.depth_split:
        lines.insert(1, 'background near/far split from: %s' % (api_depth[1] if api_depth else
                        'a free guess (lower and sharper = nearer)'))
    if kind == 'object':
        lines.insert(1, 'separated: the main subject (Vision subject lift); no person found.')
    else:
        lines.insert(1, 'separated: the person (Vision person matte). Hair and fine edges are soft; '
                        'loose strands blend into the background copy.')
    return rgb, layers, meta, lines


# ---------------------------------------------------------------- hand-made layers
def mode_layers(img_path, folder, args):
    files = sorted(f for f in glob.glob(os.path.join(folder, '*.png')))
    if len(files) < 2:
        die('--layers needs at least two PNG files (background first) in ' + folder)
    arrs = [load_rgba(f) for f in files]
    H, W = arrs[0].shape[:2]
    for f, a in zip(files, arrs):
        if a.shape[:2] != (H, W):
            die('%s is %dx%d, the first layer is %dx%d: all cut-outs must be the same canvas size'
                % (os.path.basename(f), a.shape[1], a.shape[0], W, H))
    layers = []
    for i, (f, a) in enumerate(zip(files, arrs)):
        al = a[..., 3].copy()
        al[al < ALPHA_EMPTY] = 0
        nm = re.sub(r'^\d+[_-]*', '', os.path.splitext(os.path.basename(f))[0])
        layers.append({'rgb': a[..., :3], 'alpha': al if i else np.full((H, W), 255, np.uint8), 'name': nm})
    names = [L['name'] for L in layers]
    guess_roles(layers, W, H, names=names)
    if img_path:
        flat = load_rgb(img_path)
        if flat.shape[:2] != (H, W):
            flat = cv2.resize(flat, (W, H), interpolation=cv2.INTER_AREA)
    else:
        flat = composite([np.dstack([L['rgb'], L['alpha']]) for L in layers]).astype(np.uint8)
    hole = np.zeros((H, W), np.uint8)
    for L in layers[1:]:
        hole |= (L['alpha'] >= 128).astype(np.uint8)
    tmpflat = os.path.join(OUT_DIR, '.flat_check.png')
    Image.fromarray(flat).save(tmpflat)
    meta, lines = checks(flat, layers, None, 'layers', tmpflat)
    os.remove(tmpflat)
    lines.insert(1, 'hand-made layers from %s: the background is whatever the artist drew behind the cut-outs.' % folder)
    return flat, layers, meta, lines



# ---------------------------------------------------------------- paid modes, through the provider adapters
def provider_or_die(args):
    try:
        a, why = providers.choose(args.provider, dry_run=args.dry_run)
    except providers.Unsupported as e:
        die(str(e), 4)
    if a is None:
        die('no provider set up and no API key found. Use --mode local (free), or set one up: '
            'scripts/nb3 provider set fal|gemini|custom (see README).', 3)
    say('provider: %s (%s)' % (a.name, why))
    return a


def paid(args, adapter, feature, p, what=None):
    """One gated, logged paid call. Unsupported features and failures end with a plain message."""
    try:
        return providers.run(adapter, feature, p, args, args.ledger or os.path.join(OUT_DIR, 'cost_log.csv'),
                             what=what, say=say)
    except providers.Unsupported as e:
        die(str(e), 4)


def picture_params(img_path, args, fmt='JPEG'):
    mime, b64, (W, H) = providers.to_input(img_path, 1536, fmt)
    rgb = load_rgb(img_path, 1536)
    return rgb, {'images': [(mime, b64)], 'size': args.size, 'aspect': providers.nearest_aspect(W, H)}


def checks_on(rgb, layers, mode):
    """checks() with the face search run on the picture at the size the layers have."""
    p = os.path.join(OUT_DIR, '.flat_check.png')
    Image.fromarray(rgb).save(p)
    try:
        return checks(rgb, layers, None, mode, p)
    finally:
        os.remove(p)


# ---------------------------------------------------------------- model layers -> split (every provider)
def order_model_layers(arrs):
    """Find the background among layers an API returned: the fully opaque one, wherever it is in the list.
    (fal's docs say index 0; in every live fal call it came back LAST.) Returns (bg index, fg indices, notes).
    The foreground layers keep their returned order, which is back to front."""
    opaque = [float((a[..., 3] >= 250).mean()) if a.shape[-1] == 4 else 1.0 for a in arrs]
    bg = int(np.argmax(opaque))
    notes = []
    if opaque[bg] < 0.98:
        notes.append('WARNING: no layer is fully opaque (best %.0f%%); the most opaque one is used as the background.'
                     % (100 * opaque[bg]))
    n_full = sum(o >= 0.98 for o in opaque)
    if n_full > 1:
        notes.append('WARNING: %d layers are fully opaque; the first of them (returned #%d) is used as the background.'
                     % (n_full, bg))
    fg = [i for i in range(len(arrs)) if i != bg]
    notes.append('background = returned layer #%d of %d (%s); foreground order kept as returned.'
                 % (bg, len(arrs), 'first' if bg == 0 else ('last' if bg == len(arrs) - 1 else 'middle')))
    return bg, fg, notes


def split_from_model_layers(arrs, rgb, fg_names, args, mode_label):
    """Model layers (RGBA arrays, any order) + the photo -> (layers, report lines, registration difference)."""
    H, W = rgb.shape[:2]
    arrs = [a if a.shape[:2] == (H, W) else np.array(Image.fromarray(a).resize((W, H), Image.LANCZOS)) for a in arrs]
    bg_i, fg_is, notes = order_model_layers(arrs)
    layers = [{'rgb': arrs[bg_i][..., :3].copy(), 'alpha': np.full((H, W), 255, np.uint8), 'name': 'background'}]
    for k, i in enumerate(fg_is):
        al = arrs[i][..., 3].copy()
        al[al < ALPHA_EMPTY] = 0
        nm = fg_names[k] if k < len(fg_names) and fg_names[k] else 'layer%d' % (k + 1)
        layers.append({'rgb': arrs[i][..., :3].copy(), 'alpha': al, 'name': nm})
    hole = np.zeros((H, W), np.uint8)
    for L in layers[1:]:
        hole |= (L['alpha'] >= 128).astype(np.uint8)
    model_stack = composite([np.dstack([L['rgb'], L['alpha']]) for L in layers])
    reg = float(np.abs(model_stack - rgb.astype(np.float32)).mean())
    pre = list(notes)
    if args.pixels == 'original':
        if reg > 14:
            pre.append('keep-original-pixels SKIPPED: the model layers do not line up with the photo (mean difference '
                       '%.1f), so masks would cut the wrong pixels; the model pixels are kept.' % reg)
        else:
            cover_above = np.zeros((H, W), np.float32)
            for i in range(len(layers) - 1, 0, -1):
                L = layers[i]
                vis = (L['alpha'].astype(np.float32) / 255) * (1 - cover_above)
                L['rgb'] = np.where((vis > 0.5)[..., None], rgb, L['rgb'])
                cover_above = np.maximum(cover_above, L['alpha'].astype(np.float32) / 255)
            # model fill only behind the subjects; match its tone to the photo in a ring around the hole, then
            # blend with a soft edge, so the fill does not show as a lighter or darker silhouette when layers move
            bgm = layers[0]['rgb'].astype(np.float32)
            k = max(5, int(0.006 * max(H, W)) | 1)
            near = cv2.dilate(hole, np.ones((k, k), np.uint8))
            ring = (cv2.dilate(hole, np.ones((5 * k, 5 * k), np.uint8)) > 0) & (near == 0)
            if ring.sum() > 200:
                gain = np.clip((rgb[ring].astype(np.float32).mean(0) + 1) / (bgm[ring].mean(0) + 1), 0.8, 1.25)
                bgm = np.clip(bgm * gain, 0, 255)
            soft = cv2.GaussianBlur(near.astype(np.float32), (0, 0), k / 2.0)[..., None]
            soft = np.maximum(soft, hole[..., None].astype(np.float32))
            layers[0]['rgb'] = np.clip(rgb * (1 - soft) + bgm * soft, 0, 255).astype(np.uint8)
            pre.append('keep-original-pixels: colour comes from your photo; the model is used for the masks and for '
                       'the filled area behind the subjects only (tone-matched to the photo around it).')
    pre.append('%s: layers are a fresh render by the model: small details can be redrawn and faces can drift '
               '(see the recompose check).' % mode_label)
    return layers, pre, round(reg, 2)


def mode_model_layers(img_path, folder, args):
    """Split PNGs an API already returned again (no call, no cost)."""
    files = sorted(glob.glob(os.path.join(folder, '*.png')),
                   key=lambda f: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', os.path.basename(f))])
    if len(files) < 2:
        die('--model-layers needs at least two PNG files in ' + folder)
    if not img_path:
        die('--model-layers needs the original picture too (the layers are compared with it)')
    arrs = [load_rgba(f) for f in files]
    rgb = load_rgb(img_path)
    names = [s.strip() for s in args.names.split(',')] if args.names else []
    layers, pre, reg = split_from_model_layers(arrs, rgb, names, args, 'saved model layers')
    H, W = rgb.shape[:2]
    guess_roles(layers, W, H, names=[L['name'] for L in layers])
    meta, lines = checks_on(rgb, layers, 'decompose')
    meta['model_layers'] = {'files': [os.path.basename(f) for f in files], 'model_stack_diff': reg, 'pixels': args.pixels}
    lines[1:1] = pre
    return rgb, layers, meta, lines


def mode_decompose(img_path, args):
    names = [s.strip() for s in args.names.split(',')] if args.names else []
    if names and not 2 <= len(names) <= 5:
        die('--names needs 2 to 5 names (the background is added as layer 0; 3 to 6 layers in all)')
    n = len(names) + 1 if names else max(3, min(6, args.n_layers or 4))
    adapter = provider_or_die(args)
    rgb, p = picture_params(img_path, args)
    p.update(names=names, n_layers=n)
    H, W = rgb.shape[:2]
    res = paid(args, adapter, 'split', p, 'split into %d layers (background + %s)' % (
        n, ', '.join(names) if names else '%d the model picks' % (n - 1)))
    if len(res['images']) < 2:
        die('the API returned %d layer(s); a split needs a background and at least one layer. Text: %s'
            % (len(res['images']), res['text'][:300]))
    raw_dir = os.path.join(OUT_DIR, 'api_raw')
    os.makedirs(raw_dir, exist_ok=True)
    arrs = []
    for i, d in enumerate(res['images']):
        f = os.path.join(raw_dir, 'returned_%02d.png' % i)
        open(f, 'wb').write(d)
        arrs.append(load_rgba(f))
    layers, pre, reg = split_from_model_layers(arrs, rgb, names, args, '%s layer split' % adapter.name)
    guess_roles(layers, W, H, names=[L['name'] for L in layers])
    meta, lines = checks_on(rgb, layers, 'decompose')
    c = res['cost_usd']
    meta['api'] = {'provider': adapter.name, 'size': args.size, 'seconds': round(res['seconds']),
                   'files': res['files'], 'cost_usd': c, 'cost_source': res['cost_source'],
                   'model_stack_diff': reg, 'pixels': args.pixels}
    lines[1:1] = pre + ['%s: %d layers in %.0f s, cost %s.' % (adapter.name, len(arrs), res['seconds'],
                        'not reported' if c is None else '$%.3f (₹%.1f, %s)' % (c, c * providers.FX_INR, res['cost_source']))]
    return rgb, layers, meta, lines


SVG_PROMPT = ('Rebuild this picture as a layered SVG: background, each subject and each block of lettering as its own '
              'named group, lettering as live <text>. Keep every element exactly where it is; do not re-center, '
              'enlarge or crop.')


def mode_svg(img_path, args):
    adapter = provider_or_die(args)
    rgb, p = picture_params(img_path, args)
    p['prompt'] = SVG_PROMPT
    H, W = rgb.shape[:2]
    res = paid(args, adapter, 'svg', p, 'rebuild the picture as a layered SVG with live text')
    if not res['svg']:
        die('no SVG came back. Text: %s' % res['text'][:300])
    svg_path = os.path.join(OUT_DIR, 'layered.svg')
    open(svg_path, 'wb').write(res['svg'])
    if res['preview']:
        open(os.path.join(OUT_DIR, 'svg_preview.png'), 'wb').write(res['preview'])
    flat, layers, meta, lines = svg_to_layers(svg_path, W, H, rgb)
    lines.insert(1, '%s svg in %.0f s, cost %s.' % (adapter.name, res['seconds'],
                                                     'not reported' if res['cost_usd'] is None else '$%.3f' % res['cost_usd']))
    return flat, layers, meta, lines


# ---------------------------------------------------------------- depth map (paid, for --depth-split)
DEPTH_HUE = [0, 39, 60, 80, 120, 160, 180, 200, 240]                 # Google's rainbow scale for metric depth ...
DEPTH_M = [0.80, 1.28, 1.83, 2.47, 3.23, 4.14, 5.28, 6.73, 8.71]     # ... in metres (red = 0.8 m, blue = 8.71 m)


def decode_depth(rgb_u8):
    """A Nano Banana 3 metric-depth PNG (rainbow, red = near) -> nearness 0..1 (1 = near) and the metre range."""
    d = rgb_u8[..., :3].astype(np.float32) / 255
    r, g, b = d[..., 0], d[..., 1], d[..., 2]
    mx, mn = d.max(-1), d.min(-1)
    c = mx - mn + 1e-6
    h = np.where(mx == r, ((g - b) / c) % 6, np.where(mx == g, (b - r) / c + 2, (r - g) / c + 4)) * 60
    h = np.where(h > 300, 0, h)
    m = np.interp(h, DEPTH_HUE, DEPTH_M)
    m = np.where((h < 10) & (mx < 0.75), 0.38 + 0.42 * mx / 0.75, m)          # dark red = closer than 0.8 m
    lo, hi = float(np.percentile(m, 0.3)), float(np.percentile(m, 99.7))
    near = 1 - np.clip((m - lo) / max(1e-3, hi - lo), 0, 1)
    return cv2.medianBlur((near * 255).astype(np.uint8), 3).astype(np.float32) / 255, (lo, hi)


def paid_depth(img_path, args, W, H):
    """Gate first (before any local work), then the depth call. Returns (nearness 0..1, report line)."""
    adapter = provider_or_die(args)
    _, p = picture_params(img_path, args)
    res = paid(args, adapter, 'depth', p, 'metric depth map, to split the background into near and far')
    if not res['images']:
        die('no depth map came back')
    f = os.path.join(OUT_DIR, 'depth_raw.png')
    open(f, 'wb').write(res['images'][0])
    raw = np.array(Image.open(f).convert('RGB').resize((W, H), Image.BILINEAR))
    near, (lo, hi) = decode_depth(raw)
    cv2.imwrite(os.path.join(OUT_DIR, 'depth.png'), (near * 255).astype(np.uint8))
    return near, '%s depth map (%.1f to %.1f m), %.0f s' % (adapter.name, lo, hi, res['seconds'])


def svg_to_layers(svg_path, W, H, flat_rgb=None):
    """Rasterise each top-level group of a layered SVG to its own full-canvas PNG (headless Chrome)."""
    tool = os.path.join(HERE, 'render', 'svg_layers.mjs')
    tmp = os.path.join(OUT_DIR, '.svg_layers')
    shutil.rmtree(tmp, ignore_errors=True)
    r = subprocess.run(['node', tool, svg_path, tmp, str(W), str(H)], capture_output=True, text=True)
    if r.returncode != 0:
        die('could not rasterise the SVG: ' + (r.stderr or r.stdout)[-400:])
    info = json.load(open(os.path.join(tmp, 'groups.json')))
    layers = []
    for g in info['groups']:
        a = load_rgba(os.path.join(tmp, g['file']))
        al = a[..., 3].copy()
        al[al < ALPHA_EMPTY] = 0
        L = {'rgb': a[..., :3].copy(), 'alpha': al, 'name': g['name'], 'svg_id': g.get('id')}
        if g.get('text'):
            L['text'] = g['text']
            L['glyphs'] = g.get('glyphs')
        layers.append(L)
    if len(layers) < 2:
        die('the SVG has fewer than two top-level groups; nothing to animate separately')
    layers[0]['alpha'][:] = 255
    guess_roles(layers, W, H, names=[L['name'] for L in layers])
    for L in layers:
        if L.get('text'):
            L['role'] = 'text'
    flat = flat_rgb if flat_rgb is not None else composite([np.dstack([L['rgb'], L['alpha']]) for L in layers]).astype(np.uint8)
    hole = np.zeros((H, W), np.uint8)
    for L in layers[1:]:
        hole |= (L['alpha'] >= 128).astype(np.uint8)
    p = os.path.join(OUT_DIR, '.flat_check.png')
    Image.fromarray(flat).save(p)
    meta, lines = checks(flat, layers, None, 'svg', p)
    os.remove(p)
    meta['svg'] = os.path.basename(svg_path)
    shutil.rmtree(tmp, ignore_errors=True)
    return flat, layers, meta, lines




# ---------------------------------------------------------------- main
OUT_DIR = '.'


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('picture', nargs='?', help='the flat picture (optional with --layers or --svg-file)')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--mode', choices=['local', 'decompose', 'svg'], default=None,
                    help='default: decompose if a key is present, else local')
    ap.add_argument('--provider', choices=['auto', 'fal', 'gemini', 'custom'], default='auto',
                    help='paid modes: auto = the saved provider, else fal if FAL_KEY is found, else gemini')
    ap.add_argument('--layers', help='folder of hand-made full-canvas PNG cut-outs, background first by name')
    ap.add_argument('--model-layers', help='folder of PNGs an API already returned: split them again, no call')
    ap.add_argument('--svg-file', help='an existing layered SVG to split (no API call)')
    ap.add_argument('--size', default='1K', choices=['1K', '2K'], help='API output size (4K/8K are never used)')
    ap.add_argument('--names', help='decompose: the layers you want, back to front, comma separated (2 to 5)')
    ap.add_argument('--n-layers', type=int, help='decompose without --names: how many layers in all (3-6, default 4)')
    ap.add_argument('--pixels', choices=['original', 'model'], default='original',
                    help="decompose: keep your photo's pixels and use the model layers as masks (default), or keep the model's redraw")
    ap.add_argument('--yes', '--confirm-cost', dest='yes', action='store_true',
                    help='allow the paid call after the cost line is printed')
    ap.add_argument('--dry-run', action='store_true', help='print the exact paid request (key redacted) and stop')
    ap.add_argument('--ledger', help='CSV that logs every paid call (default <out>/cost_log.csv)')
    ap.add_argument('--timeout', type=int, default=900, help='seconds to wait for one API call')
    ap.add_argument('--max-side', type=int, default=2048, help='local mode works at this size at most')
    ap.add_argument('--depth-split', action='store_true', help='local: also split the background into near/far')
    ap.add_argument('--depth-source', choices=['guess', 'api'], default='guess',
                    help='local --depth-split: a free guess (default) or a paid Nano Banana 3 depth map')
    ap.add_argument('--subject', choices=['auto', 'object'], default='auto', help='local: force the general subject matte')
    return ap


def main(argv=None):
    global OUT_DIR
    args = build_parser().parse_args(argv)
    OUT_DIR = os.path.abspath(args.out)
    if not args.dry_run:
        os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()
    if args.layers:
        os.makedirs(OUT_DIR, exist_ok=True)
        flat, layers, meta, lines = mode_layers(args.picture, args.layers, args)
    elif args.model_layers:
        os.makedirs(OUT_DIR, exist_ok=True)
        flat, layers, meta, lines = mode_model_layers(args.picture, args.model_layers, args)
    elif args.svg_file:
        os.makedirs(OUT_DIR, exist_ok=True)
        W, H = svg_size(args.svg_file)
        flat, layers, meta, lines = svg_to_layers(os.path.abspath(args.svg_file), W, H,
                                                  load_rgb(args.picture) if args.picture else None)
    else:
        if not args.picture or not os.path.exists(args.picture):
            die('picture not found: %s' % args.picture)
        mode = args.mode or ('decompose' if pick_provider(args.provider) else 'local')
        if args.mode is None:
            say('mode: %s (%s)' % (mode, 'an API key was found: this is a PAID mode, it asks before any call'
                                   if mode == 'decompose' else 'no API key: free local mode'))
            if mode == 'decompose':
                say('(pass --mode local to stay free)')
        fn = {'local': mode_local, 'decompose': mode_decompose, 'svg': mode_svg}[mode]
        flat, layers, meta, lines = fn(args.picture, args)
    meta['seconds'] = round(time.time() - t0, 1)
    meta['source'] = os.path.basename(args.picture) if args.picture else None
    write_outputs(OUT_DIR, flat, layers, meta, lines)


def svg_size(path):
    s = open(path, encoding='utf8', errors='replace').read(4000)
    vb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', s)
    if vb:
        return int(float(vb.group(1))), int(float(vb.group(2)))
    w = re.search(r'width="([\d.]+)', s)
    h = re.search(r'height="([\d.]+)', s)
    if w and h:
        return int(float(w.group(1))), int(float(h.group(1)))
    die('could not read the SVG size')


if __name__ == '__main__':
    main()
