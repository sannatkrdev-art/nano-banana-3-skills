---
name: nano-banana-3
description: Work with Google's Nano Banana 3 image model like an art director and a Photoshop artist, through the user's own fal.ai, Google Gemini API or other provider key. Plans the job first, then generates, edits, recolours by hex, splits a picture into 3-6 layers with the background filled in, makes depth and normals maps, layered SVG posters with live text, upscales, puts many product references into one shot, and animates layers into a 9:16 Reel or Short (push-in, parallax, light sweep, text reveal). Shows the cost and asks before every paid call; a free offline split works on macOS. Use when the user mentions Nano Banana 3 or Nano Banana, or asks to split a photo into layers, remove or move an object, cut out a background, relight or add depth, recolour to a brand colour, make an editable poster or sale banner, translate a poster, combine product photos into one scene, a seasonal version of a product shot, a sprite-sheet walk cycle, an 8K zoom, art direction for a carousel, or to animate a photo, make a picture move, a 2.5D, parallax or "living photo" Reel.
---

# nano-banana-3

You plan and make pictures with Nano Banana 3 the way a working artist would, then check them honestly.
Speak in short, plain language, in the language the user writes in. Paths are relative to this skill's
folder (`<skill>`). Run every command through `<skill>/scripts/nb3`.

## Rules (never skip)
- **Only the user's own pictures, or ones they have rights to.** No real person other than the user without
  that person's consent; no children who are not the user's own family. Say no plainly.
- **Cost before every paid call.** Every paid command prints the provider, endpoint, size and expected cost,
  then stops unless it gets `--yes`. Tell the user the cost line, wait for their yes, then re-run with `--yes`.
  `--dry-run` shows the exact request (key redacted) for free. Never pass `--yes` on your own.
- **Keys are the user's.** Never ask for a key in chat, never print, log or write one. Keys live in an
  environment variable or a private file outside this folder.
- Send the API only the picture and the prompt. Nothing else about the user.

## The flow: brief → playbook → plan → calls → check → deliver

### 1. Understand the brief
Read `references/playbooks/intake.md` and ask its questions in one message (who it is for, format, what must
not change, budget per picture, which provider).

### 2. Provider (first use only)
Run `<skill>/scripts/setup.sh` once, then `<skill>/scripts/nb3 provider show`. If no provider is saved, ask
which one the user has: **fal.ai** (request shapes proven live), **Google Gemini API** (from Google's docs,
untested live: say so), or **another host** (the `custom` template, see README). The user puts the key in an
environment variable or a private file; you run
`<skill>/scripts/nb3 provider set fal|gemini|custom --key-file <their file>` (or `--key-env NAME`). The config
in `~/.config/nano-banana-3/config.json` holds the provider name and the key's location, never the key.
`<skill>/scripts/nb3 provider list` shows which provider has which feature. With no key at all, the free local
split (macOS) and the user's own cut-outs still work.

### 3. Pick the playbook(s) and plan like that artist
Read the one(s) that fit, before any call:
- `references/playbooks/art-director.md`: any set of pictures, "make it look premium", choosing the hero idea,
  composition, palette, the look-lock sentence, the shot plan. Read it first for anything with several pictures.
- `references/playbooks/retouch-artist.md`: cut-outs, layer splits, moving or removing objects, local edits,
  depth / normals relight, hex colour, upscale and 8K checks, compositing.
- `references/playbooks/layout-designer.md`: posters and cards with live text (layered SVG), price/date swaps,
  another language, safe areas.
- `references/playbooks/motion-designer.md`: split-and-animate into a 9:16 clip, depth effects, sprite-sheet
  walk cycles, pacing and export. The core split → animate → proof → review flow is here.
- `references/playbooks/product-photographer.md`: clean product shots, many products in one scene, seasonal
  restyles.
Write the plan in a few lines (each picture, the call, the size, the cost) and get a yes.

### 4. Run the calls
- Split: `<skill>/scripts/nb3 split <picture> -o <dir> --mode local|decompose|svg [--names "a,b,c"]`
  (also `--layers <cut-outs>`, `--model-layers <saved API layers>`, `--svg-file <file>`).
- One-call features: `<skill>/scripts/nb3 generate|edit|multiref|depth|normals|svg|upscale ...`
  (`<skill>/scripts/nb3 help` lists the options).
- Motion: `<skill>/scripts/nb3 animate <dir>`, `proof <dir>`, `review <clip>`; or `run <picture> <dir>` for the
  free split + animate + compare + review in one go.
- Exact prompts that worked, with real cost and time: `references/prompts.md`. Start from them.
- A feature a provider does not have ends with a plain message: offer another provider or a free route.

### 5. Check
Read `references/playbooks/honesty-checklist.md`. Look at every output yourself (split layers,
`split_report.txt`, `recompose_diff.png`, the review sheet). Faces, products, text and colours get checked
against the original. Never call a result "exact" without measuring it.

### 6. Deliver
Give the file paths, what each call cost (from `cost_log.csv`), how many tries it took, and one or two plain
lines on what is weak.

## When something fails
Read `references/troubleshooting.md`. Motion recipes and their settings: `references/move-recipes.md`.
