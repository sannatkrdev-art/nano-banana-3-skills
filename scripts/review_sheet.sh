#!/bin/bash
# Contact sheet of a rendered clip for checking by eye: frames at the given times (default first, middle,
# last and the moment of largest layer travel from the clip's .json), each 360 px wide, time-labelled.
#   scripts/review_sheet.sh <clip.mp4> [times ...]
set -e
CLIP="$1"; shift
[ -f "$CLIP" ] || { echo "no clip: $CLIP"; exit 1; }
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$CLIP")
if [ $# -gt 0 ]; then TIMES="$*"; else
  MAXT=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['motion']['maxTravelTime'])" "${CLIP%.mp4}.json" 2>/dev/null || echo "")
  TIMES=$(python3 -c "d=$DUR;print(' '.join('%.2f'%t for t in [0,d/2,d-0.1]+([min(float('$MAXT'),d-0.1)] if '$MAXT' else [])))")
fi
FONT="/System/Library/Fonts/Supplemental/Arial Bold.ttf"; [ -f "$FONT" ] || FONT=""
TMP="$(dirname "$CLIP")/.review_tmp_$$"; mkdir -p "$TMP"; IN=(); n=0
for t in $TIMES; do
  LBL=""; [ -n "$FONT" ] && LBL=",drawtext=fontfile='$FONT':text='t=$t':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6"
  ffmpeg -v error -y -ss "$t" -i "$CLIP" -frames:v 1 -vf "scale=360:-1$LBL" "$TMP/$n.png"; IN+=(-i "$TMP/$n.png"); n=$((n+1))
done
OUT="${CLIP%.mp4}_review.jpg"
ffmpeg -v error -y "${IN[@]}" -filter_complex "hstack=inputs=$n" -q:v 3 "$OUT"
rm -rf "$TMP"; echo "$OUT"
