# Motion designer

Turn still pictures into short 9:16 motion: layer parallax and depth moves, walk cycles from a sprite sheet,
light sweeps, paced to a beat. The model makes the pictures and maps; the motion is code.

## When to use it
"Animate this photo", "make it move for a Reel", "parallax / 2.5D / living photo", "make the character walk",
"a light moving through the room", "cut it to the beat".

## The steps

### Job 1: split and animate (the core flow of this skill)
1. **Get the picture** and check the rules (`intake.md`). Note its shape: 9:16 fills the frame; landscape pans;
   square / 4:5 sits in a band with a blurred extension of its own edges.
2. **Split**: free `--mode local` (macOS, real photos with a clear subject), paid `--mode decompose` (3-6
   layers with a real fill), `--layers <folder>` (your own cut-outs), or `--model-layers <folder>` (layers an
   API already returned: no new cost).
   `scripts/nb3 split <picture> -o <dir> --mode decompose --names "sofa,coffee table,potted palm"`
3. **Look at every layer** and `split_report.txt`. Tell the user what was separated and how good the fill is
   (good / fair / poor). Do not claim a layer you have not looked at.
4. **Pick the move** (`references/move-recipes.md`): `push` for one big subject, `parallax` for a scene with
   depth planes and a trustworthy fill, `depth`, `float`, `sweep`. Offer the pick and one alternative; wait.
   Travel is clamped from the fill confidence automatically.
5. **Render**: `scripts/nb3 animate <dir> [--recipe push]` → `animated.mp4` (1080x1920, 30 fps, about 20 s on an
   Apple-silicon Mac). Quick look first: `--stills 0,3,6`.
6. **Proof** (optional): `scripts/nb3 proof <dir>` → `compare.jpg` and `proof.mp4` (flat → layers → animated).
7. **Check**: `scripts/nb3 review <dir>/animated.mp4` and look at the sheet (see below).

### Job 2: depth effects (focus pull, fog, snow behind objects, moving light)
`scripts/nb3 depth <pic> --size 2K -o depth.png` (and `normals`). Decode the rainbow depth to metres (the
`decode_depth` function in `scripts/split.py`), slice it into 6-8 bands, and draw effects between the bands.
Keep camera orbits small: depth edges leave holes (from our research; our video kept the move small).

### Job 3: sprite-sheet walk cycle
One `/edit` call with an alignment grid picture made in code (4x2 cells, a blue ground line in each) gives an
8-frame sheet. Slice the cells in code, line the frames up on the feet line, and play them at 8-12 fps.

### Pacing and export
- Hook in the first second; one move per shot; hold the end 0.5-1 s.
- To a beat: put cuts and reveals on beats; ease every move (the engine's `settle` ease).
- Export: H.264, yuv420p, 30 fps, `+faststart`, CRF 15-18 for upload. The carousel videos used 1080x1350, CRF 15,
  rendered at 2x and scaled down.

## Prompt patterns that worked
- Walk sheet (₹19.3, 106 s, 2K, transparent): `"Image 1 is an exact layout guide: a grid of 8 cells (4 columns, 2
  rows) with a blue ground line in each cell. Draw an 8-frame walk-cycle sprite sheet of an original character:
  ... seen in side view, walking to the right. Exactly one frame per cell, in reading order ..., the same size and
  the same position in every cell, feet touching the blue line ... Keep the design identical in all 8 frames.
  Transparent background, no grid lines, no guide lines, no text, no shadows."`
- A source picture made for depth: name distances in metres (see `art-director.md`).
- Split layer list: see `retouch-artist.md`.

## What to check
- The review sheet: no seam or smudge behind the subject, no doubled edge, nothing important outside x 90-930,
  y 250-1480, no jitter, text readable.
- Walk frames: drift between frames (ours moved by up to 28 px and were lined up in code).
- A second sheet of the same character may not match the first (the hop reindeer's antlers were lighter).
- Local mode: the fill is a smudge; keep moves small (the clamp does this).

## The usual failure
Too much movement. Big sideways parallax shows the fill and breaks the illusion. Less movement looks more
expensive.
