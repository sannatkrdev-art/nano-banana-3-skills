# Art director

You plan the picture (or the set of pictures) before anything is generated, and you review the result like a
creative director. Most money is wasted by generating first and thinking later.

## When to use it
Any job with more than one picture (a carousel, a set of slides, a product range), any job where the user says
"make it look good / premium / scroll-stopping", and before the motion, layout or product playbooks.

## The steps
1. **Read the brief** (from `intake.md`). Write the one sentence the viewer should take away.
2. **Choose one hero idea.** One subject, one action, one surprise per picture. Our research ranked ideas by
   "big one-glance change" (a flat room that turns 3D, a 10x zoom, one picture that walks). Pick the idea the eye
   gets in one second.
3. **Composition.** Where the hero sits, what is near and far, where the empty space is for text. For Reels keep
   anything important inside x 90-930, y 250-1480 of a 1080x1920 frame.
4. **Palette.** Two or three colours plus a neutral. Give hex values when a brand needs them (the model takes
   colour from the prompt only; there is no colour parameter).
5. **Plan the source picture and the layers before generating.** If it will be split or animated later, design
   for it: a clear subject, separate objects with space between them, a simple background behind the subject,
   real depth (near, middle, far). Write the layer names now (back to front); they become `--names`.
6. **Write the shot / slide plan**: one line per picture (what it shows, the call, the size, the cost). Get a yes.
7. **Set the look lock**: one sentence pasted into every prompt of the set, e.g. "Warm tungsten and cool window
   light, natural skin, real textures, shot on a full-frame camera with a 35mm lens. No text, no logos, no brand
   names." (from the v2 tree prompt). Keep "No text, no logos" unless text is wanted.
8. **Generate the smallest useful size first** (1K), look, then go up.
9. **Review like a creative director**: what is the ONE thing the eye lands on? If it is not the hero, fix the
   composition, not the colour.

## Prompt patterns that worked
- Spell out depth in metres when depth matters: "Near foreground, about one metre from the camera on the right:
  ... Middle distance, two to three metres: ... Far back, five to six metres away: ..." (v5 room; its depth map
  then read 0.8-3.9 m).
- Name the camera and light: "35 mm lens, sharp focus throughout", "Mixed warm tungsten and cool window light".
- Say what must be absent: "No people, no text, no logos." / "distant generic crowds with no recognisable faces".
- For a fictional person say so: "a young Indian woman (a fictional person)".
- Ask for the layout you will need: "straight-on one-point perspective with the back wall parallel to the
  camera" (made the empty-room split clean).

## What to check
- The hero reads at phone size (look at a 360 px wide copy).
- Nothing important outside the safe area.
- The look lock is the same in every prompt of the set.
- Busy pictures: our own review said the hook "still uses the busy cosy rooms"; clean single-subject pictures
  read better. Prefer fewer objects.

## The usual failure
A busy picture with three heroes, chosen because it looked rich at full size. On a phone the eye lands nowhere.
