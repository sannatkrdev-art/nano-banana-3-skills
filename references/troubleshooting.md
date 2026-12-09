# Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `no provider set up and no API key found` | nothing saved, no key found | Use `--mode local` (free, macOS), or let the user add a key and run `scripts/nb3 provider set fal|gemini|custom --key-file <file>`. Never ask for the key in chat. |
| `no key for fal: set the environment variable FAL_KEY ...` | the saved provider's key is not where the config says | `scripts/nb3 provider show` says where it looks. The user fixes the file or exports the variable. |
| `add --yes to make this paid call` | paid calls are opt-in | Tell the user the printed cost line, get a yes, then re-run with `--yes`. |
| `... is not available` / `the custom provider is not set up` | that provider has no such feature, or `custom.json` is missing | `scripts/nb3 provider list`; pick another provider, or fill in `~/.config/nano-banana-3/custom.json` from `references/custom-provider.example.json`. |
| `upscale goes to 2K, 4K or 8K` | upscale needs a bigger target | Pass `--size 2K` (8K needs a 2K-or-bigger input). |
| `fal answered HTTP 4xx` | a wrong field, a refused picture, or no credit | Read the message; run the same command with `--dry-run` to see the request. 5xx errors are not billed by fal. |
| A Gemini call fails | that path was written from Google's docs and never run live | Read the error; compare the `--dry-run` body with Google's current docs; or use fal. |
| `Vision found no person or clear subject` | Apple Vision found nothing to lift (it also fails on many AI-made or illustrated pictures) | Try `--subject object`, your own cut-outs (`--layers`), or a paid `--mode decompose`. |
| `local mode needs macOS Apple Vision` | not a Mac, or pyobjc missing | Run `scripts/setup.sh` on macOS; elsewhere use `--layers` or a paid provider. |
| Local mode: a soft smudge shows behind the subject | the free fill is a smudge, not a real background | Keep the move small (the clamp already does), use `push`, or a paid split. |
| `WARNING: no layer is fully opaque` | the API returned no clear background layer | Look at `api_raw/`; try again with `--names`, or use the warning's pick if it looks right. |
| `keep-original-pixels SKIPPED` | the model layers do not line up with your photo | The model moved things. Try again with clearer `--names`, or `--pixels model` and check faces. |
| Recompose WARNING / a face looks different | the model redraws layers | Keep `--pixels original` (default); check the face; for faces prefer local mode. |
| The model returned fewer layers than asked | the model decides | Ask with `--names` for exact layers, or animate what came back. |
| Hair has a faint halo | soft mattes on fine strands | Expected; plain backgrounds hide it; avoid big sideways moves. |
| Text moves with the background (local mode) | local mode lifts only the subject | Use svg or decompose mode, or a hand-made text layer. |
| Layers have different sizes (`--layers`) | cut-outs must share one canvas | Export every cut-out at the full picture size. |
| `window.seek never appeared` / page errors | Chrome or puppeteer-core missing | Run `scripts/setup.sh`. |
| The clip looks busy | too many moving parts | `--set dust.count=0 --set dust.bokeh=0`, lower `push` and `drift`. |
| Landscape picture: subjects sit too low | the picture fills the frame height | `--frame extend` puts the whole picture in a band near the middle. |
| Render is slow | big layers or a slow machine | `--step 3` for a draft, `--stills 0,3,6` for a look without a video. |
