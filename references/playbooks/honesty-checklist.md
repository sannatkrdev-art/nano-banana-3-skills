# Honesty checklist

Read before you show any result. Every line here was seen on real calls (December 2026) unless it says
"unproven".

## When to use it
Before every hand-off, and before you write any claim like "exact", "same", "untouched" or "free".

## The steps
1. Look at every output yourself, at full size where details matter.
2. Compare with the original where there is one (the split's `recompose_diff.png`, a side-by-side crop).
3. Say what is weak in one or two plain lines, even when the user did not ask.
4. Give the real cost from `cost_log.csv`, not the estimate.

## Prompt patterns that worked
Prompts cannot fix these; they only lower the odds. "Keep every element at its EXACT original pixel coordinates
and scale. Do not re-center, enlarge or crop any layer." was in every split we ran, and "Do not change the
woman's face." in the two with a (made-up) person. On the room example in this repo the model's own layers,
stacked back, differ from the source by 5.0 / 255 on average: close, but not the same pixels.

## What to check
- **Details get redrawn.** A layer split is a fresh render, not your pixels. fal's own note: "generated
  background pixels can differ from the source image". This skill keeps your photo's pixels by default and uses
  the model only for masks and the hidden fill (`--pixels original`).
- **Faces drift.** Any face that went through the model must be checked against the original. The split
  reports a face-area difference when Apple Vision finds a face.
- **Objects can change meaning.** In the 10-product shop window, the candle came back burning with its lid on,
  and a bauble was put on a stand. Check each product one by one.
- **"Exact" must be measured.** A hex recolour came out close, not exact (ΔE 2.3 on the bottle). Measure the
  colour before you say "exact".
- **Consistency across calls is not guaranteed.** The hop sheet's reindeer had lighter antlers than the walk
  sheet's. One call is more consistent than two.
- **Alignment is not guaranteed.** Walk-cycle frames had to be moved by up to 28 px in code to line up.
- **Layered SVG is not always vector.** In our poster the illustration came back as an embedded raster image;
  only the text and groups were live.
- **Relight from normals has no cast shadows.** It shades surfaces; it does not throw shadows.
- **A good result can take a couple of tries.** The Hindi poster needed a second call. Budget double.
- **Real cost per picture** (fal, 1K unless noted): picture ₹3.8-5, edit ₹4.4-7.7, 4-layer split ₹17.5-22,
  5-layer split ₹22-24, depth map ₹11.8 (2K ₹14.6), layered SVG ₹9-14, 8K picture ₹37.4.
- **The free local mode is a smudge behind the subject**, not a real background, and works on real photos with
  a clear subject only (Apple Vision found nothing in the AI-made room picture in `examples/room`).
- **The Gemini provider is untested live.** Say so if the user picks it.
- **Small text at 10x zoom** may turn to nonsense (unproven for us; reported by testers). Pick a non-text zoom
  target.
- **Every Nano Banana 3 output carries SynthID and C2PA** marks (Google). Do not promise they can be removed.

## The usual failure
Calling something "exact" or "your photo" when the model redrew it, and showing the best of several tries as if
it were the first.
