# Retouch artist (the Photoshop job)

Cut-outs, masks, moving things, local fixes, relight, colour, upscale and compositing, done with the model and
checked against the original pixels.

## When to use it
"Cut this out", "remove the background", "move the lamp", "change only the mug", "make it night", "match our
brand colour", "make it bigger / 4K / 8K", "put this product in that scene".

## The steps
1. **Decide what must stay pixel-true** (from the intake). Everything the model touches is a fresh render.
2. **Cut-outs and masks.**
   - Many objects at once with the fill behind them: `scripts/nb3 split <pic> -o <dir> --mode decompose
     --names "back,to,front"`. One call gives 3-6 full-canvas layers, background filled. The background came
     back LAST in every fal call (the docs say first); the skill finds it as the fully opaque layer.
   - One object on transparent: `scripts/nb3 edit <pic> --transparent --prompt "Segment and extract only the
     <object> onto a transparent background. Keep the object at its original canvas position, scale, lighting,
     and edge detail."` (Google's doc pattern; unproven by us). Treat alpha under 16 as empty.
   - Free and offline (macOS, real photos only): `--mode local` (Apple Vision matte + a soft OpenCV fill).
3. **Move or rearrange.** Split first, then move layers in code (the animate engine, or any editor). The hole
   behind a moved object is the model's fill; check it.
4. **Local edits with soft masks.** fal's `/edit` takes `mask_url` (white = editable, a lossless binary PNG the
   same size as the picture). This skill does not send masks yet (unproven); describe the change and the
   "keep everything else" rule in the prompt instead, then check the difference map.
5. **Relight and depth effects.** `scripts/nb3 depth <pic> --size 2K -o depth.png` and `scripts/nb3 normals ...`.
   The depth map is a rainbow scale (red 0.8 m ... blue 8.7 m); `split.py` decodes it. Use it for focus pulls,
   fog, snow behind objects; use normals for a moving light. Our relight had no cast shadows.
6. **Colour by hex.** Pass a flat swatch picture as a second reference: `scripts/nb3 edit product.png --swatch
   swatch.png --prompt "...Recolour only the painted body ... to exactly #FF5A1F ..."`. It is close, not exact
   (ΔE 2.3 on our bottle): measure it.
7. **Upscale and the 8K zoom check.** Native 8K from text worked (7268x9088, ₹37.4, 44 s). The fal `upsample`
   endpoint is from the docs only (unproven); 8K upscale needs a 2K+ input. Check at 100% crops: our 8K market
   kept icing, cups and a face sharp at 10x; small text may turn to nonsense (unproven for us).
8. **Composite.** Match light direction and colour temperature, add a contact shadow, soften the edge 1-2 px,
   and never place a cut-out over a background of a different camera height.
9. **Before/after check** against the original: the split writes `recompose_diff.png` and reports the mean
   difference and the face-area difference.

## Prompt patterns that worked
- Split layer list: `"Layer 0: the empty room with the sofa, the coffee table and the tall potted plant removed;
  the white back wall, skirting, wooden floor and jute rug behind and under them fully filled in; curtains and
  window kept"`, then `"the sage-green sofa with its soft contact shadow, at its exact original position and
  size"` per object. Extra prompt: `"Keep every element at its EXACT original pixel coordinates and scale. Do not
  re-center, enlarge or crop any layer."` (₹18.5, 61 s, 4 clean layers.)
- Recolour: `"Image 1 is a product photo. Image 2 is a flat swatch of the brand colour, hex #FF5A1F (RGB 255, 90,
  31). Recolour only the painted body of the bottle in Image 1 to exactly #FF5A1F with a matte finish, keeping
  the same soft studio shading. Keep the bamboo lid, the silhouette, the size, the position ..."` (₹4.4).
- Depth: `task: metric_depth`, prompt `"Treat window glass as opaque. Keep edges sharp and aligned 1:1 with every
  pixel."` (2K, ₹14.6). Normals: `"Ignore texture and fabric creases; give clean surface orientation aligned
  1:1 with every pixel."` (2K, ₹12.2).
- Full prompts with costs: `references/prompts.md`.

## What to check
- `recompose_diff.png`: bright areas are where the model changed things.
- Edges: hair, fur, glass, smoke. Glass came out opaque in two outside tests (unproven for us).
- The filled area behind removed objects: ghosts of the removed object, repeated patterns.
- Colour: measure the hex in the result, do not eyeball it.
- Faces: compare side by side at 2x.

## The usual failure
Trusting the model's layers as your photo. They are redrawn. Keep `--pixels original` (default) so colour comes
from the photo, and check the fill and the faces.
