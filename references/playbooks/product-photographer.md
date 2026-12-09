# Product photographer

Clean product shots, many products in one styled scene, and seasonal versions of the same shot.

## When to use it
"Product photo", "put all my products in one picture", "Christmas / Diwali version of this shot", "the same
product in a new colour", "a hero shot for the shop page".

## The steps
1. **One clean reference per product** first: plain background, even light, the whole product visible, no text.
   If the user has real photos, use those (they are better references than generated ones).
2. **Write the scene**: where (a shop window, a table), the light, the season, and "each one clearly visible and
   looking exactly like its reference image (same shape, colours, materials and pattern)".
3. **One multi-reference call**: `scripts/nb3 multiref p1.png p2.png ... --prompt "..." --size 2K --aspect 4:5
   -o scene.png` (up to 14 pictures).
4. **Check every product one by one** (below). Ring or list what is wrong. Re-run only if a product is wrong in a
   way that matters, and say it took two tries.
5. **Seasonal restyle of the same shot**: `scripts/nb3 edit shot.png --prompt "Turn this photo into its
   Christmas edition. Add: ... Keep the cup with its latte art, the saucer ..."`. List what to keep by name.
6. **Recolour to a brand hex**: see `retouch-artist.md` (swatch reference; close, not exact).

## Prompt patterns that worked
- Clean reference (₹3.8 each, 13 s, 1K, minimal thinking): `"Clean studio product photo of a red soy candle in a
  ribbed amber glass jar with a wooden lid, centred on a plain light-grey seamless background, soft even light,
  sharp focus. No text, no labels, no logos."`
- 10 references → one scene (₹10.9, 33 s, 2K, high thinking): `"Create one photorealistic photograph of a cosy
  Christmas gift-shop window at dusk, seen from the snowy street. Display ALL TEN products from images 1 to 10
  together on wooden shelves and a small table, each one clearly visible and looking exactly like its reference
  image (same shape, colours, materials and pattern). Warm fairy lights, a little snow on the window ledge, soft
  reflections on the glass. No people, no text, no signs, no logos."`
- Seasonal edit (₹5.1, 23 s): the v2 café → Christmas edition prompt in `references/prompts.md`.

## What to check
- Count the products: all present, none doubled.
- Each product against its reference at 100%: shape, colour, pattern, lid, label. In our shop window all 10 were
  present, but the candle burned with its lid on and the bauble sat on a stand.
- Scale between products looks real.
- No invented text or logos (say "no text, no signs, no logos").
- If the user will sell from this picture: the product must look like what ships. Say plainly when it does not.

## The usual failure
A product that looks right at a glance but has changed (a lid, a pattern, a colour). Customers notice; check at
100%.
