# Intake: ask first

Read this before any job. Ask these in one short message, then wait. Skip a question only when the user
already answered it.

## When to use it
At the start of every job, and again when the user changes the goal halfway.

## The steps
1. **Who is it for, and where will it be seen?** (Reel or Short 9:16, carousel 4:5, poster, product page,
   print.) This sets the size, the aspect and the safe area.
2. **What is the one thing it must say or show?** One idea per picture. If they give three, ask which is the hero.
3. **What must NOT change?** A face, a logo, a product's exact shape, a price, a brand colour (ask for the
   hex), a layout. Write this down: it becomes the "look lock" and the check list.
4. **Whose pictures are these?** Only the user's own pictures, or ones they have the rights to. No real person
   other than the user without that person's consent. No children who are not the user's own family.
5. **Budget per picture and in all.** Say the real numbers (from `references/prompts.md`): a 1K picture about
   ₹4-5, an edit ₹4-8, a 4-5 layer split ₹17.5-24, a depth map ₹12-15, an 8K picture about ₹37 (fal, Dec 2026).
   Say that a good result can take two tries, so plan for double.
6. **Which provider and key?** If `scripts/nb3 provider show` says nothing is set up, ask: Google Gemini API,
   fal.ai, or another host. Never ask for the key in chat. The user puts it in an environment variable or a
   private file and you run `scripts/nb3 provider set <name> --key-file <path>`.
7. **Deadline and format of the hand-off** (PNG layers, MP4, SVG, a folder).

## Prompt patterns that worked
None here: this step makes no calls.

## What to check
- You can say the job back in one sentence: "A 9:16 clip of <subject> for <where>, with <thing> unchanged,
  about ₹<n>." If you cannot, ask again.
- The "must not change" list is written down before any call.

## The usual failure
Starting to generate before the brief is clear, then paying for pictures nobody wanted. The second most
common: not asking what must stay unchanged, so a redrawn logo or face is found only at the end.
