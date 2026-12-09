# nano-banana-3

<p align="center"><img src="examples/room/compare.jpg" alt="A room photo, its 4 layers from Nano Banana 3, and a frame of the animated clip" width="520"></p>

A Claude Code skill for Google's **Nano Banana 3** image model. It makes Claude work like an art director and a
Photoshop artist: plan the picture first, then generate, edit, recolour, split a picture into layers with the
background filled in, make depth and normals maps, build posters with live editable text, put many product
photos into one scene, and animate the layers into a 9:16 clip for Reels and Shorts.

It runs on **your own key**: fal.ai, the Google Gemini API, or another host that serves Nano Banana 3. A free
offline mode (macOS) splits real photos without any key.

## Honest notes first

- **Layers are a fresh render, not your pixels.** The model redraws everything it returns, so small details
  can change. By default this skill keeps your photo's own pixels and uses the model only for the masks and for
  the area hidden behind removed objects. It stacks the layers back and reports how far they are from your photo.
- **Faces need a check.** Any face that goes through the model can drift. Compare it with the original before
  you post. Use only your own photos, or ones you have the rights to, and never other real people without
  their consent.
- **Real cost per picture** (fal, measured in December 2026, ₹90 per $): split into 4-5 layers ₹17.5-24
  (50-93 s); a 1K picture ₹4-5; an edit ₹4-8; a depth map ₹12-15; a layered SVG poster ₹9-14; one 8K picture
  ₹37. Every paid call shows the cost first and waits for your yes.
- **A good result can take a couple of tries.** Budget about double.
- **The free local mode is for real photos only.** It uses Apple Vision (macOS only) to lift the person or the
  main subject, and fills the hole behind it with a soft smudge, not a real background. It often finds nothing
  in illustrations or AI-made pictures.
- **The Gemini path is untested live.** It was written from Google's docs and has never been run. The fal path
  uses request shapes that were run live, and its split was run live from this code once (see below). The `custom` provider is a template.
- **Colour by hex is close, not exact** (ΔE 2.3 in our test). Measure it before you promise it.
- It is 2.5D, not real 3D. Big moves break the illusion, so the moves are small on purpose.

## Install

```bash
git clone https://github.com/sannatkrdev-art/nano-banana-3-skills.git ~/.claude/skills/nano-banana-3
```
```bash
~/.claude/skills/nano-banana-3/scripts/setup.sh
```

Needs ffmpeg, Node 18 or newer, Google Chrome or Chromium, and Python 3.10-3.13. `setup.sh` checks each one,
prints the install line for anything missing, installs `puppeteer-core` (no browser download) and makes a
private Python environment in `.venv` (numpy, OpenCV, Pillow, and on macOS the Apple Vision bindings).
Built and tested on macOS (Apple silicon). Linux should work for everything except the free local mode, but is
not tested.

## Your key

No key is needed for the free local mode, your own cut-outs, or the offline tests. For the paid features, pick
one provider. Put the key in an **environment variable** or a **private file outside this folder**, never in
the repo:

```bash
mkdir -p ~/.config/nano-banana-3 && chmod 700 ~/.config/nano-banana-3
printf 'FAL_KEY=your-key-here\n' > ~/.config/nano-banana-3/.env && chmod 600 ~/.config/nano-banana-3/.env
~/.claude/skills/nano-banana-3/scripts/nb3 provider set fal --key-file ~/.config/nano-banana-3/.env
```

For Google: `GEMINI_API_KEY=...` and `provider set gemini`. For another host: copy
`references/custom-provider.example.json` to `~/.config/nano-banana-3/custom.json`, fill in its base URL, auth
header and endpoints, and `provider set custom --key-env <ITS_KEY_NAME>`. The skill saves only the provider
name and where the key is (`~/.config/nano-banana-3/config.json`), never the key. It never prints the key.
In Claude Code you can also just say "set up Nano Banana 3": Claude asks which provider you have.

## Providers and features

| Feature | fal | gemini | custom |
|---|---|---|---|
| generate (words → picture) | proven | from docs, untested live | template |
| edit (one picture + words) | proven | from docs, untested live | template |
| multiref (up to 14 references → one picture) | proven (10 references) | from docs, untested live | template |
| split (3-6 layers, background filled) | proven | from docs, untested live | template |
| depth (metric depth map) | proven | from docs, untested live | template |
| normals (surface normals map) | proven | from docs, untested live | template |
| svg (layered SVG with live text) | proven from words; a picture as input is unproven | from docs, untested live | template |
| upscale (2K / 4K / 8K) | from docs (not run) | from docs, untested live | template |

"proven" = this exact request shape was run on fal and returned good output (see `references/prompts.md`).
"from docs" = built from the provider's documentation, never run. "template" = works once you map the
endpoints in `custom.json`; a feature you do not map says "not available" in plain words. Adding a provider is
one new file in `scripts/providers/` (copy `fal.py`). `scripts/nb3 provider list` prints this table.

## Use

In Claude Code, just ask: "animate this photo for a Reel", "split this into layers", "make a sale poster I can
edit", "put my 6 products in one Christmas shop window", "make the same poster in Hindi", "art-direct a
5-slide carousel". Claude reads the brief, picks a role playbook, shows a plan and the cost, then works.

By hand:

```bash
N=~/.claude/skills/nano-banana-3/scripts/nb3
$N run examples/candle/photo.jpg out/candle                 # free: local split + animate + compare + review
$N split photo.jpg -o out/photo --mode local                # free (macOS, real photos)
$N split photo.jpg -o out/photo --mode decompose --names "sofa,coffee table,potted palm" --dry-run
$N split photo.jpg -o out/photo --mode decompose --names "sofa,coffee table,potted palm" --yes   # paid
$N split examples/room/photo.jpg -o out/room --model-layers examples/room/fal_layers --names "sofa,coffee table,potted palm"
$N animate out/room                                         # recipe picked from the layers (push, parallax, depth, float, sweep)
$N proof out/room                                           # compare.jpg + proof.mp4
$N review out/room/animated.mp4                             # contact sheet to check by eye
$N generate --prompt "..." --size 1K --aspect 2:3 -o pic.png --dry-run
$N edit pic.png --prompt "..." -o pic2.png --yes
$N multiref a.png b.png c.png --prompt "..." --size 2K -o scene.png --yes
$N depth room.png --size 2K -o depth.png --yes ; $N normals room.png --size 2K -o normals.png --yes
$N svg --prompt "..." --aspect 2:3 -o poster.svg --yes
$N upscale pic.png --size 4K -o big.png --yes
scripts/test.sh                                             # offline tests: no network, no key, no cost
```

Every paid command prints the provider, endpoint, size and expected cost and stops unless you add `--yes`
(or type y in a terminal). `--dry-run` prints the exact request with the key redacted and sends nothing.
Each paid call is logged (no key, no request id) in `cost_log.csv` next to the output.

## The prompts

`references/prompts.md` has every prompt from a real Nano Banana 3 carousel (layer splits, a layered SVG
poster, a hex recolour, a Hindi translation, a depth and normals pair, an 8K picture, an 8-frame walk sheet,
10 products in one shop window, sketch to photo), each with its endpoint, size, real cost and time, and what
went wrong.

## The role playbooks

`references/playbooks/`: `intake.md` (ask first), `art-director.md`, `retouch-artist.md`,
`layout-designer.md`, `motion-designer.md` (the split-and-animate flow), `product-photographer.md`,
`honesty-checklist.md`. Each has the same parts: when to use it, the steps, prompt patterns that worked, what
to check, the usual failure. Anything not tested is marked "unproven".

## Examples

`examples/README.md` says where each file came from. No real person appears in any of them.
- `examples/room/`: a room picture, the 4 layers fal really returned for it (the background came back last),
  the split report, the compare still and a small clip.
- `examples/candle/`: a product picture split with the free local mode, the compare still and a small clip.

## What is not tested

- One live paid call has been made from this code: a fal `split` on 2026-12-09 (1K, 4 layers: background,
  sofa, coffee table, potted palm). It took 50 s and cost $0.195 (about ₹17.5, from fal's billing header).
  The background came back as the last layer and was found as the fully opaque one; the layers stacked back
  onto the original with a mean difference of 0.6 / 255. The other fal features use request shapes copied
  from calls run in December 2026, and their client code is tested only against mocked answers.
- The Gemini provider has never been run.
- fal `upscale`, and fal `svg` with your picture as input, have never been run.
- The `custom` provider has never been run against a real host.
- Linux and Windows are not tested.

## Folder

- `SKILL.md`: the flow Claude follows. `references/`: playbooks, prompts, move recipes, troubleshooting.
- `scripts/nb3`: the one command. `scripts/split.py`: splitting. `scripts/nb3.py`: provider set-up and the
  one-call features. `scripts/providers/`: one file per provider. `scripts/animate.mjs`, `scripts/proof.mjs`,
  `scripts/render/`, `engine/`: the animation (headless Chrome draws the frames, ffmpeg encodes).
- `tests/`: offline tests. `examples/`: small proof files.

## License

MIT. Pictures in `examples/` were made with AI models for this project (see `examples/README.md`).
