# Where the example files come from

No real person appears in any file here. Every picture was made with an AI model for this project, or made from
those pictures by this skill's own code.

| File | Made by |
|---|---|
| `room/photo.jpg` | OpenAI GPT Image 2.5 (through fal), from the prompt `s3_room` in `references/prompts.md`; resized to 832x1248. |
| `room/fal_layers/returned_00.png ... returned_03.png` | Nano Banana 3 `layer-decomposition` on fal (prompt `s3_split`), in the order fal returned them: three objects, then the background LAST. Pixels under fully transparent areas were set to black to make the files smaller; nothing visible changed. |
| `room/split_report.txt`, `room/compare.jpg`, `room/animated_540.mp4`, `room/proof_540.mp4` | This skill: `nb3 split --model-layers`, `animate`, `proof`; clips scaled to 540x960. |
| `candle/photo.jpg` | Nano Banana 3 text-to-image on fal (prompt `v5_prod0`); resized to 768x768. |
| `candle/compare.jpg`, `candle/animated_540.mp4` | This skill: free local mode (Apple Vision) + `animate` + `proof --compare-only`. |
| `../tests/fixtures/poster.svg` | Written by hand for the tests. |

Rebuild the room clip yourself (free, no key):

```bash
scripts/nb3 split examples/room/photo.jpg -o out/room --model-layers examples/room/fal_layers --names "sofa,coffee table,potted palm"
scripts/nb3 animate out/room && scripts/nb3 proof out/room
```
