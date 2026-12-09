# Layout designer

Posters, offer cards and carousel slides with text that stays editable, and the same design in another
language.

## When to use it
"Make a poster / offer card / sale banner", "change the price / date", "make it in Hindi", "give me an editable
file", "a carousel slide with a headline".

## The steps
1. **Write the exact text first**: headline, price, date, small print. Short lines. Put every string in the
   prompt in quotes, exactly as it must appear.
2. **Pick the type**: one bold sans-serif or one serif headline plus one clean sans-serif for the rest. Name the
   style, not a paid font ("bold geometric sans-serif", "elegant serif headline with a clean sans-serif").
3. **Make it as a layered SVG**: `scripts/nb3 svg --prompt "..." --aspect 2:3 -o poster.svg`. Use the system
   prompt the skill sends by default ("All text must be real <text>/<tspan> elements with font-family set; group
   the illustration, background and text in separate <g> layers."). You get `poster.svg` and a PNG preview.
4. **Swap price or date by hand**: open the SVG in any text editor and change the `<text>` content. No new
   call, no cost. Check the new text still fits its box.
5. **Animate it** (optional): `scripts/nb3 split --svg-file poster.svg -o <dir>` makes one layer per group, with
   text letter boxes for a letter-by-letter reveal; then `scripts/nb3 animate <dir>`.
6. **Another language**: an `/edit` call on the finished picture with every string given exactly (see below).
   Then check spelling letter by letter with someone who reads the language.
7. **Safe areas**: Reels 1080x1920, keep text inside x 90-930, y 250-1480. Carousel 4:5 at 1K is about 895x1120 (per fal's notes)
   (there is no exact 1080x1350 option); leave a margin of about 6% on each side.

## Prompt patterns that worked
- Layered SVG (₹9.1, 55 s): `"A clean, modern offer poster for a fictional neighbourhood bakery called 'Crumb &
  Co.'. Flat vector illustration of a croissant and a coffee cup. Warm cream background, deep brown and orange
  accents, bold geometric sans-serif type, generous margins. Text, exactly: headline 'WEEKEND OFFER'; ..."`
- Translation by edit (₹5.9-7.7, 28 s, needed 2 tries): `"Translate every piece of text on this poster into Hindi
  in Devanagari script, using exactly these strings and nothing else: 'DIWALI SALE' becomes 'दिवाली सेल'; ...
  Keep the layout ..."`. Give the target strings yourself; do not let the model translate freely.
- Full prompts: `references/prompts.md` (slides 2 and 5, v2 poster).

## What to check
- Every string, letter by letter, against your list (prices and dates above all).
- In the SVG: the text is real `<text>` (search the file for `<text`). Our poster's illustration came back as an
  embedded raster, so only text and groups were editable, not the drawing.
- Contrast: text readable at phone size over the picture.
- Text inside the safe area after any crop.
- Outside tests found Nano Banana 3 SVG text did not clip (0 of 6) (unproven by us at scale).

## The usual failure
Letting the model invent or translate the words. Always give the exact strings, and always proof-read.
