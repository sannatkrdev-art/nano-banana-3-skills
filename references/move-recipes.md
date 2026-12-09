# Move recipes

The recipes live in `engine/recipes.json`. Each one is merged over `base`. Pick one with
`--recipe <name>` or let `--recipe auto` choose. Change any value with `--set key=value` (dotted keys,
JSON values), for example `--set push=0.05 --set sweep.strength=0.2 --set dust.count=0`.

The look we aim for: slow, confident moves, one clear subject, eased curves that settle, no jitter, no busy
patterns. Less movement almost always looks more expensive.

| Recipe | When `auto` picks it | What moves | Length |
|---|---|---|---|
| `push` | one big subject, or a weak fill behind it | slow push-in (7.5%), near layers grow a little faster (+4.5% x depth), the subject floats 5 px and breathes, one soft light ray crosses, a few warm motes | 6 s, eased with a 1% overshoot and settle |
| `parallax` | a scene with depth planes (scenery / foreground layers) and a trustworthy background (confidence >= 0.6) | sideways glide: far layers lag, near layers lead (52 px x depth difference), slight push, float, ray, motes, soft cut-out shadows | 7 s, loops |
| `depth` | one subject inside a scene with depth planes | push-in where the layers scale at clearly different rates (11% x depth): the scene opens up around the subject | 6.5 s |
| `float` | (by hand) a quiet loop | subject floats 9 px and breathes, almost still camera | 6 s, loops |
| `sweep` | (by hand) | one soft diagonal ray, brighter on the subject, tiny push | 5 s |

## The parts

- **push / pushEase**: camera scale gained over the clip (0.075 = 7.5%). `settle` eases in, overshoots
  about 1% and settles. `loop` goes in and back out (loopable).
- **depthPush**: extra scale for nearer layers (x depth 0..1). This is what makes a push-in feel 3D.
  Subjects grow outwards, so a push-in never uncovers the hole behind them.
- **drift [x, y]**: parallax travel in output pixels per unit of depth difference from the subject.
  The subject stays put; the background moves the other way; the foreground moves further.
- **float {amp, breath, cycles}**: subject bob in px and breathing scale, whole cycles per clip (loop safe).
- **sweep {start, end, angle, width, strength, subject}**: a soft warm band crossing once (soft-light
  plus a little screen), and an extra glow clipped to the subject. It starts and ends off-frame, so it
  never breaks a loop.
- **reveal {at, len, rise, hideAtEnd}**: text layers wipe in left to right with a feathered edge and a
  small rise, at `at` x length. Several text layers follow each other 0.35 s apart. SVG text (live text
  from svg mode) is revealed letter by letter, each letter rising and fading in on its own. In a loop the
  text fades out at the end so the loop point is clean.
- **dust {count, bokeh}**: seeded motes and a few large soft bokeh discs, moving on smooth closed paths.
- **grain, vignette**: a little film grain and a soft vignette so the layers sit together.
- **shadow**: soft cut-out shadows under moving layers (0 for photos: the photo already has its own).
- **extension {blur, dim}**: for pictures shown in a band: the picture's own top and bottom edges,
  stretched and blurred, continue into the frame (not black bars).

## Framing in 9:16

- About 9:16: fills the frame.
- Landscape (wider than square): `pan` by default. The picture fills the frame height and the camera
  travels from the left-most subject to the right-most one, with the layers in parallax. A long travel
  (over 700 px) runs once, slowly, over at least 8 s. Use `--frame extend` for the band look
  instead. Short pans keep the clip's loop.
- Square, 4:5, portrait that is not 9:16: `extend`. The picture is scaled so the subject box (with room for
  the push-in) fits the safe area x 90-930, y 250-1480, centred there, with the blurred continuation
  above and below.

## Safety clamp (hole behind the subject)

`split.py` measures how well the area behind the subject was filled (texture inside the hole vs around
it, and the hole size) as a confidence 0..1. The engine measures how far each subject edge moves against
the background in a way that would uncover the hole (inward or sideways; outward growth does not count)
and scales the drift, float and depth push down until that travel is under
`6 + 110 x confidence^2` px (no limit at confidence >= 0.95, for example hand-made layers).
`animate.json` beside the clip records the travel before and after the clamp.

## Writing your own recipe

Copy one block of `engine/recipes.json` to a new file, change it and pass the file: `--recipe my.json`.
Keep total camera travel small (push 0.03 to 0.10, drift 20 to 60 px). Big numbers look cheap fast.
