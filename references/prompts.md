# Prompts that were run for real

Every request below was sent to fal.ai in December 2026 for an Instagram carousel about Nano Banana 3.
The cost is what fal billed (its `X-Fal-Billable-Units` header, $1 per unit for Nano Banana 3) at ₹90 per $.
The time is from submit to result. Your price and time can differ: fal bills by tokens, so a busier picture,
more layers, higher thinking or a bigger size costs more.

How to read them:
- `(the picture from call X)` = the output URL of an earlier call was passed in. fal is stateless, so you chain
  calls by passing the previous file URL (or a data URI of your own picture).
- Three source pictures were made with another model (`openai/gpt-image-2.5`), not Nano Banana 3. They are kept
  because the Nano Banana 3 step after them used them.
- With this skill, run the same shapes through `scripts/nb3` (it adds the cost gate and `--dry-run`):
  `scripts/nb3 generate --prompt "..." --size 2K --aspect 1:1 -o out.png`,
  `scripts/nb3 edit in.png --prompt "..." -o out.png`, `scripts/nb3 multiref a.png b.png ... --prompt "..." -o out.png`,
  `scripts/nb3 depth in.png --size 2K -o depth.png`, `scripts/nb3 split in.png -o dir --mode decompose --names "..."`.
- What went wrong with some of them is in `references/playbooks/honesty-checklist.md`. Short version: the
  Hindi poster needed two tries; the hop sheet's reindeer drifted from the walk sheet's; in the shop window the
  candle was redrawn burning with its lid on; the SVG poster's illustration came back as an embedded raster, not
  vector shapes; the walk frames had to be lined up in code (up to 28 px).

Summary of real costs (1K unless noted):

| Job | Endpoint | Real cost | Time |
|---|---|---|---|
| Split into 4 layers | layer-decomposition | ₹17.5-22 | 50-73 s |
| Split into 4 layers, run from this skill's own code (2026-12-09) | layer-decomposition | ₹17.5 ($0.195) | 50 s |
| Split into 5 layers | layer-decomposition | ₹21.8-24.4 | 64-93 s |
| Layered SVG poster | svg-layering | ₹9.1-14.2 | 55-65 s |
| Text to picture | nano-banana-3 | ₹3.8-5.0 (2K ₹6.0, 8K ₹37.4) | 13-19 s (8K 44 s) |
| Edit one picture | edit | ₹4.4-7.7 (2K ₹5.9-19.3) | 19-106 s |
| 10 references into one shot (2K) | edit | ₹10.9 | 33 s |
| Depth map | dense-perception | ₹11.8 (2K ₹14.6) | 49-62 s |
| Normals map (2K) | dense-perception | ₹12.2 | 58 s |

## Slide 1 (v1): a made-up creator at her desk, split into 5 layers

### s1n_person
- Endpoint: `openai/gpt-image-2.5/flare/text-to-image` · size 1024x1536 · real cost ₹3.78 ($0.0420), 24 s

```json
{
 "prompt": "A realistic, warm lifestyle photo of a young Indian woman content creator (a fictional person, not anyone famous) sitting at a light wooden desk in a cosy, sunlit home studio, smiling and looking at the camera. In front of her on the desk: an open plain matte-grey laptop with no logo, seen from behind, and a white ceramic coffee mug. Behind her on the left: a brass floor lamp with a warm glow. Behind her on the right: a tall green monstera plant in a terracotta pot. Background: a soft cream wall and a wooden shelf with plain books and small pots, slightly out of focus. Natural window light, shot on a phone at eye level, sharp face. No text, no logos, no brand names anywhere.",
 "image_size": {
  "width": 1024,
  "height": 1536
 },
 "quality": "high",
 "num_images": 1,
 "output_format": "png"
}
```

### s1n_split
- Endpoint: `google/nano-banana-3/layer-decomposition` · size 1K · real cost ₹24.37 ($0.2707), 93 s

```json
{
 "image_url": "(the picture from call s1n_person)",
 "layers": [
  "Layer 0: the empty room behind her (cream wall, wooden shelf with books and small pots, the desk surface) fully inpainted where the woman, the lamp, the plant, the laptop and the mug were",
  "the brass floor lamp with its glow, at its exact original position and size",
  "the tall monstera plant in its terracotta pot, at its exact original position and size",
  "the woman, at her exact original position and size",
  "the open laptop and the white coffee mug on the desk in front of her, at their exact original position and size"
 ],
 "prompt": "Keep every element at its EXACT original pixel coordinates and scale. Do not re-center, enlarge or crop any layer. Do not change the woman's face.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high"
}
```

## Slide 2 (v1): a bakery poster as a layered SVG with live text

### s2_poster
- Endpoint: `google/nano-banana-3/svg-layering` · size 1K · real cost ₹9.09 ($0.1010), 55 s

```json
{
 "prompt": "A clean, modern offer poster for a fictional neighbourhood bakery called 'Crumb & Co.'. Flat vector illustration of a croissant and a coffee cup. Warm cream background, deep brown and orange accents, bold geometric sans-serif type, generous margins. Text, exactly: headline 'WEEKEND OFFER'; a big price '₹199'; next to it a smaller struck-through old price '₹299'; a date line 'Sat 12 – Sun 13 Dec'; footer 'Crumb & Co. · Fresh every morning'. Keep every piece of text as live, editable SVG <text> elements, never outlined paths. No real brand logos.",
 "system_prompt": "Output a self-contained layered SVG. All text must be real <text>/<tspan> elements with font-family set; group the illustration, background and text in separate <g> layers.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium"
}
```

## Slide 3 (v1): an empty-room split (the example in this repo)

### s3_room
- Endpoint: `openai/gpt-image-2.5/flare/text-to-image` · size 1024x1536 · real cost ₹3.76 ($0.0418), 23 s

```json
{
 "prompt": "A realistic eye-level phone photo of a bright, minimal living room in an Indian apartment, straight-on one-point perspective with the back wall parallel to the camera. A plain sage-green three-seater sofa stands against the back wall on the left half of the frame. A round light-wood coffee table stands on a plain jute rug in front of the sofa. White walls, light wooden floor, a window with sheer white curtains on the right wall, one potted plant in the far right corner. Soft natural daylight. No people, no text, no logos, no posters or artwork.",
 "image_size": {
  "width": 1024,
  "height": 1536
 },
 "quality": "high",
 "num_images": 1,
 "output_format": "png"
}
```

### s3_split
- Endpoint: `google/nano-banana-3/layer-decomposition` · size 1K · real cost ₹18.53 ($0.2059), 61 s

```json
{
 "image_url": "(the picture from call s3_room)",
 "layers": [
  "Layer 0: the empty room with the sofa, the coffee table and the tall potted plant removed; the white back wall, skirting, wooden floor and jute rug behind and under them fully filled in; curtains and window kept",
  "the sage-green sofa with its soft contact shadow, at its exact original position and size",
  "the round wooden coffee table together with the small plant pot on it and its soft contact shadow, at its exact original position and size",
  "the tall potted palm plant in the white pot in the right corner, with its contact shadow, at its exact original position and size"
 ],
 "prompt": "Keep every element at its EXACT original pixel coordinates and scale. Do not re-center, enlarge or crop any layer.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high"
}
```

## Slide 4 (v1): recolour a product to an exact hex

### s4_product
- Endpoint: `openai/gpt-image-2.5/flare/text-to-image` · size 1024x1536 · real cost ₹3.74 ($0.0415), 23 s

```json
{
 "prompt": "Studio product photo of a plain matte white insulated water bottle with a light bamboo screw lid, standing upright, centred, the whole bottle visible with even margins. Soft, even studio light. No logo, no text, no label, no props. Isolated on a transparent background.",
 "image_size": {
  "width": 1024,
  "height": 1536
 },
 "quality": "high",
 "background": "transparent",
 "num_images": 1,
 "output_format": "png"
}
```

### s4_recolour
- Endpoint: `google/nano-banana-3/edit` · size 1K · real cost ₹4.39 ($0.0488), 48 s

```json
{
 "image_urls": [
  "(the picture from call s4_product)",
  "(a flat colour swatch picture made in code, #FF5A1F)"
 ],
 "prompt": "Image 1 is a product photo. Image 2 is a flat swatch of the brand colour, hex #FF5A1F (RGB 255, 90, 31). Recolour only the painted body of the bottle in Image 1 to exactly #FF5A1F with a matte finish, keeping the same soft studio shading. Keep the bamboo lid, the silhouette, the size, the position and the transparent background exactly the same. Do not add any logo, text or label.",
 "background": "transparent",
 "output_format": "png",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium",
 "num_images": 1
}
```

## Slide 5 (v1): the same poster in Hindi

### s5_poster_en
- Endpoint: `openai/gpt-image-2.5/flare/text-to-image` · size 1024x1536 · real cost ₹3.76 ($0.0418), 23 s

```json
{
 "prompt": "A bright, modern festival sale poster for a fictional home-decor shop called 'Rangoli Home'. A flat illustration of glowing clay diyas and a simple rangoli pattern. Deep maroon background with marigold-orange and gold accents. Bold sans-serif type with generous margins. The poster has exactly these four pieces of text and no other text: big headline 'DIWALI SALE' at the top, below it 'UP TO 40% OFF', near the bottom 'THIS WEEKEND ONLY', and a small footer 'Rangoli Home'. No logos.",
 "image_size": {
  "width": 1024,
  "height": 1536
 },
 "quality": "high",
 "num_images": 1,
 "output_format": "png"
}
```

### s5_hindi
- Endpoint: `google/nano-banana-3/edit` · size 1K · real cost ₹7.66 ($0.0851), 28 s, ₹5.91 ($0.0657), 28 s · 2 tries

```json
{
 "image_urls": [
  "(the picture from call s5_poster_en)"
 ],
 "prompt": "Translate every piece of text on this poster into Hindi in Devanagari script, using exactly these strings and nothing else: 'DIWALI SALE' becomes 'दिवाली सेल'; 'UP TO 40% OFF' becomes '40% तक की छूट'; 'THIS WEEKEND ONLY' becomes 'सिर्फ़ इस वीकेंड'; 'Rangoli Home' becomes 'रंगोली होम'. Keep the layout, the illustration, the colours, the type weight, the sizes and the positions exactly the same. Spell each Hindi string exactly as given, letter by letter: the footer starts with र (ra), not ट (ta). Make the footer text slightly larger so it stays readable. Do not change anything else.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high",
 "num_images": 1,
 "output_format": "png"
}
```

## Video 2 · NO PHOTOSHOP NEEDED: Christmas photo split into 5 layers

### v2_tree
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹4.71 ($0.0523), 18 s

```json
{
 "prompt": "Photorealistic candid photo, eye level, in a cosy lived-in living room on Christmas evening. A young Indian woman (a fictional person) in a cream knit sweater is hanging a glass bauble on a tall decorated Christmas tree with warm white string lights. A golden retriever sits on the rug beside her, looking up at her. Wrapped gifts in kraft paper and red ribbon sit under the tree. Behind them a window with soft blue snowy dusk light and a grey sofa with a plaid throw. In the near foreground, a garland of warm fairy lights hangs slightly out of focus. Mixed warm tungsten and cool window light, natural skin, real textures, shot on a full-frame camera with a 35mm lens. No text, no logos, no brand names.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

### v2_tree_split
- Endpoint: `google/nano-banana-3/layer-decomposition` · size 1K · real cost ₹24.31 ($0.2702), 74 s

```json
{
 "image_url": "(the picture from call v2_tree)",
 "layers": [
  "Layer 0: the room behind them (walls, window with curtains, grey sofa with plaid throw, lamp, floor and rug) fully inpainted where the tree, the woman, the dog and the gifts were",
  "the decorated Christmas tree with its lights and baubles, at its exact original position and size",
  "the woman, at her exact original position and size",
  "the golden retriever, at its exact original position and size",
  "the wrapped gifts under the tree, at their exact original position and size"
 ],
 "prompt": "Keep every element at its EXACT original pixel coordinates and scale. Do not re-center, enlarge or crop any layer. Do not change the woman's face.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high"
}
```

## v2: a Christmas living room split into 5 layers

### v2_room
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹5.00 ($0.0555), 18 s

```json
{
 "prompt": "Photorealistic wide photo of a detailed, lived-in Christmas living room in the evening, eye level, straight-on view of the back wall. A stone fireplace with a glowing fire and plain red knit stockings in the middle of the back wall. A decorated Christmas tree with warm lights on the left. A deep green velvet sofa against the right wall area. A tan leather armchair near the fireplace. A round wooden coffee table with a mug and two candles in the middle of a patterned wool rug. A few wrapped gifts. Warm lamp light, real textures, natural shadows, shot on a full-frame camera. No people, no text, no logos.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

### v2_room_split
- Endpoint: `google/nano-banana-3/layer-decomposition` · size 1K · real cost ₹21.75 ($0.2417), 64 s

```json
{
 "image_url": "(the picture from call v2_room)",
 "layers": [
  "Layer 0: the empty room (walls, fireplace with stockings, floor and rug) fully inpainted where the tree, the sofa, the armchair and the coffee table were",
  "the decorated Christmas tree with the gifts under it, at its exact original position and size",
  "the green velvet sofa, at its exact original position and size",
  "the leather armchair, at its exact original position and size",
  "the round coffee table with the mug and candles, at its exact original position and size"
 ],
 "prompt": "Keep every element at its EXACT original pixel coordinates and scale. Do not re-center, enlarge or crop any layer.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high"
}
```

## v2: Christmas café poster as layered SVG

### v2_poster
- Endpoint: `google/nano-banana-3/svg-layering` · size 1K · real cost ₹14.18 ($0.1575), 65 s

```json
{
 "prompt": "A rich, festive Christmas brunch poster for a fictional café called 'Juniper & Co.'. Illustrated pine branches, red berries, gold baubles and a steaming mug of hot chocolate with a slice of cake. Deep forest-green background with cream and gold accents, elegant serif headline with a clean sans-serif for details, generous margins. Text, exactly: headline 'CHRISTMAS BRUNCH'; a big price '₹499' with a smaller struck-through old price '₹699'; a date line '24 – 25 Dec'; footer 'Juniper & Co. · Book a table'. Keep every piece of text as live, editable SVG <text> elements, never outlined paths. No real brand logos.",
 "system_prompt": "Output a self-contained layered SVG. All text must be real <text>/<tspan> elements with font-family set; group the illustration, background and text in separate <g> layers.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium"
}
```

## v2: café photo, then its Christmas edition

### v2_cafe
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹4.17 ($0.0463), 14 s

```json
{
 "prompt": "Photorealistic eye-level photo of an everyday café table by a large window on a normal weekday morning. On a light oak table: a white ceramic cup of cappuccino with heart latte art on a saucer, a butter croissant on a small white plate, and a plain matte kraft-paper coffee bag with no label and no text standing behind them. A small green plant in the corner. Soft neutral daylight, a quiet street softly blurred outside. Natural, real textures, shot on a full-frame camera. No text, no logos, no brand names.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

### v2_xmas
- Endpoint: `google/nano-banana-3/edit` · size 1K · real cost ₹5.06 ($0.0562), 23 s

```json
{
 "image_urls": [
  "(the picture from call v2_cafe)"
 ],
 "prompt": "Turn this photo into its Christmas edition. Add: warm fairy lights and a small decorated Christmas tree in the background, a sprig of holly and two cinnamon sticks on the table, a red knit napkin, light snow falling outside the window, and warm evening light. Keep the cup with its latte art, the saucer, the croissant, the plate and the kraft coffee bag exactly the same, in exactly the same place and size. Same camera angle and framing. No text, no logos.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

## v5 test: depth map of the v2 room

### v5_depth
- Endpoint: `google/nano-banana-3/dense-perception` · size 1K · real cost ₹11.83 ($0.1315), 49 s

```json
{
 "image_url": "(the picture from call v2_room)",
 "task": "metric_depth",
 "prompt": "Treat windows and glass as opaque surfaces. Keep edges sharp and aligned 1:1 with every pixel of the photo.",
 "aspect_ratio": "2:3",
 "resolution": "1K",
 "thinking_level": "high"
}
```

## Video 3 · NO 3D SOFTWARE NEEDED: room + depth map + normals map

### v5_room
- Endpoint: `google/nano-banana-3` · size 2K · real cost ₹6.04 ($0.0671), 19 s

```json
{
 "prompt": "Photorealistic cosy Christmas living room at dusk, photographed from a low eye-level camera with strong, clear depth. Near foreground, about one metre from the camera on the right: a small wooden side table with a glowing candle lantern and a folded knitted throw. Middle distance, two to three metres: a tall decorated Christmas tree with warm fairy lights on the left, a deep green sofa in the centre-right with cushions. Far back, five to six metres away: a stone fireplace with a real fire and red knit stockings, and a tall window beside it with soft blue dusk light and snow falling outside. Warm practical lights (lantern, lamps, fairy lights), deep natural shadows, real textures, 35 mm lens, sharp focus throughout. No people, no text, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "2K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_room_depth
- Endpoint: `google/nano-banana-3/dense-perception` · size 2K · real cost ₹14.55 ($0.1616), 62 s

```json
{
 "image_url": "(the picture from call v5_room)",
 "task": "metric_depth",
 "prompt": "Treat window glass as opaque. Keep edges sharp and aligned 1:1 with every pixel.",
 "aspect_ratio": "1:1",
 "resolution": "2K",
 "thinking_level": "high"
}
```

### v5_room_normals
- Endpoint: `google/nano-banana-3/dense-perception` · size 2K · real cost ₹12.24 ($0.1360), 58 s

```json
{
 "image_url": "(the picture from call v5_room)",
 "task": "surface_normals",
 "prompt": "Ignore texture and fabric creases; give clean surface orientation aligned 1:1 with every pixel.",
 "aspect_ratio": "1:1",
 "resolution": "2K",
 "thinking_level": "high"
}
```

## Video 4 · ZOOM. ENHANCE.: one native 8K picture

### v5_market8k
- Endpoint: `google/nano-banana-3` · size 8K · real cost ₹37.41 ($0.4157), 44 s

```json
{
 "prompt": "Photorealistic wide photograph of a rich, busy Christmas market at night in a snowy old town square, shot on a high-resolution medium-format camera, everything in sharp focus from front to back. Lower-left foreground, very close to the camera: a wooden stall with a rail of hand-painted glass baubles; the largest bauble, deep midnight-blue glass, is hand-painted with a tiny detailed winter village scene (a small church with a lit window, snowy pine trees, a frozen pond with tiny skaters, stars). Behind: rows of wooden huts with garlands and warm string lights, steaming mulled-wine cups, gingerbread hearts without writing, roasted chestnuts, a big lit Christmas tree in the centre, old gabled houses with lit windows, gentle snowfall, distant generic crowds with no recognisable faces. Rich texture everywhere: wood grain, snow crystals, glass reflections, knitted wool. No text, no signs with words, no logos.",
 "aspect_ratio": "4:5",
 "resolution": "8K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "jpeg"
}
```

## Video 5 · NO ANIMATOR NEEDED: 8-frame walk sheet

### v5_sheet
- Endpoint: `google/nano-banana-3/edit` · size 2K · real cost ₹19.33 ($0.2148), 106 s

```json
{
 "image_urls": [
  "(an alignment grid picture made in code: 4x2 cells with a blue ground line)"
 ],
 "prompt": "Image 1 is an exact layout guide: a grid of 8 cells (4 columns, 2 rows) with a blue ground line in each cell. Draw an 8-frame walk-cycle sprite sheet of an original character: a small knitted wool Christmas reindeer toy with a red knitted scarf and tiny felt antlers, seen in side view, walking to the right. Exactly one frame per cell, in reading order (top row left to right, then bottom row), the same size and the same position in every cell, feet touching the blue line, legs and head moving like a natural walk cycle. Keep the design identical in all 8 frames. Transparent background, no grid lines, no guide lines, no text, no shadows.",
 "aspect_ratio": "16:9",
 "resolution": "2K",
 "thinking_level": "high",
 "background": "transparent",
 "output_format": "png",
 "num_images": 1
}
```

## Alternate video 6 · SKETCH → REAL

### v5_sketch
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.90 ($0.0433), 14 s

```json
{
 "prompt": "A rough, loose pencil sketch on plain white paper of a cosy Christmas living room: an armchair on the left, a small decorated Christmas tree, a fireplace with stockings in the centre back, a window on the right, a round rug and a coffee table in front. Quick hand-drawn graphite lines, construction lines and light hatching, unfinished, no colour, no text.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_sketch_real
- Endpoint: `google/nano-banana-3/edit` · size 2K · real cost ₹5.91 ($0.0657), 19 s

```json
{
 "image_urls": [
  "(the picture from call v5_sketch)"
 ],
 "prompt": "Turn this rough pencil sketch into a photorealistic photograph of the finished room at dusk. Keep the exact layout, positions, sizes and perspective of every object in the sketch: the armchair, the Christmas tree, the fireplace with stockings, the window, the rug and the coffee table. Warm lights, real textures, natural shadows. No people, no text, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "2K",
 "thinking_level": "medium",
 "num_images": 1,
 "output_format": "png"
}
```

## Video 6 · 10 PRODUCTS. 1 SHOT.

### v5_prod0
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.79 ($0.0421), 13 s

```json
{
 "prompt": "Clean studio product photo of a red soy candle in a ribbed amber glass jar with a wooden lid, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod1
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.77 ($0.0419), 13 s

```json
{
 "prompt": "Clean studio product photo of a small knitted wool reindeer ornament with a red scarf on a loop of string, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod2
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.76 ($0.0418), 13 s

```json
{
 "prompt": "Clean studio product photo of a clear glass Christmas bauble with thin gold stripes, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod3
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.76 ($0.0418), 13 s

```json
{
 "prompt": "Clean studio product photo of a white ceramic mug with a blue snowflake pattern, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod4
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.77 ($0.0419), 13 s

```json
{
 "prompt": "Clean studio product photo of a round red tin of gingerbread cookies with an embossed snowflake lid, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod5
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.79 ($0.0422), 13 s

```json
{
 "prompt": "Clean studio product photo of a small wooden nutcracker soldier figure painted red and green, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod6
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.77 ($0.0419), 14 s

```json
{
 "prompt": "Clean studio product photo of a folded red and green plaid wool scarf, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod7
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.77 ($0.0419), 13 s

```json
{
 "prompt": "Clean studio product photo of a small wreath made of pine cones and dried orange slices, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod8
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.78 ($0.0420), 13 s

```json
{
 "prompt": "Clean studio product photo of a star-shaped paper lantern glowing warm white, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_prod9
- Endpoint: `google/nano-banana-3` · size 1K · real cost ₹3.82 ($0.0425), 14 s

```json
{
 "prompt": "Clean studio product photo of a glass jar of hot-chocolate mix with a cork lid and twine bow, centred on a plain light-grey seamless background, soft even light, sharp focus. No text, no labels, no logos.",
 "aspect_ratio": "1:1",
 "resolution": "1K",
 "thinking_level": "minimal",
 "num_images": 1,
 "output_format": "png"
}
```

### v5_shopwindow
- Endpoint: `google/nano-banana-3/edit` · size 2K · real cost ₹10.94 ($0.1216), 33 s

```json
{
 "image_urls": [
  "(the picture from call v5_prod0)",
  "(the picture from call v5_prod1)",
  "(the picture from call v5_prod2)",
  "(the picture from call v5_prod3)",
  "(the picture from call v5_prod4)",
  "(the picture from call v5_prod5)",
  "(the picture from call v5_prod6)",
  "(the picture from call v5_prod7)",
  "(the picture from call v5_prod8)",
  "(the picture from call v5_prod9)"
 ],
 "prompt": "Create one photorealistic photograph of a cosy Christmas gift-shop window at dusk, seen from the snowy street. Display ALL TEN products from images 1 to 10 together on wooden shelves and a small table, each one clearly visible and looking exactly like its reference image (same shape, colours, materials and pattern). Warm fairy lights, a little snow on the window ledge, soft reflections on the glass. No people, no text, no signs, no logos.",
 "aspect_ratio": "4:5",
 "resolution": "2K",
 "thinking_level": "high",
 "num_images": 1,
 "output_format": "png"
}
```

## Video 5, second sheet: hop

### v5_sheet_jump
- Endpoint: `google/nano-banana-3/edit` · size 2K · real cost ₹14.00 ($0.1555), 67 s

```json
{
 "image_urls": [
  "(an alignment grid picture made in code: 4x2 cells with a blue ground line)"
 ],
 "prompt": "Image 1 is an exact layout guide: a grid of 8 cells (4 columns, 2 rows) with a blue ground line in each cell. Draw an 8-frame walk-cycle sprite sheet of an original character: a small knitted wool Christmas reindeer toy with a red knitted scarf and tiny felt antlers, seen in side view, doing a happy hop: crouch, jump up, peak of the jump with legs tucked, and land, facing right. Exactly one frame per cell, in reading order (top row left to right, then bottom row), the same size and the same position in every cell, feet touching the blue line, the body rising and falling through the hop while the feet line stays the same. Keep the design identical in all 8 frames. Transparent background, no grid lines, no guide lines, no text, no shadows.",
 "aspect_ratio": "16:9",
 "resolution": "2K",
 "thinking_level": "high",
 "background": "transparent",
 "output_format": "png",
 "num_images": 1
}
```
