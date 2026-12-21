#!/usr/bin/env bash
# Exercise the real prompt builder without running AGY, TTS or an upload.
set -euo pipefail
cd "$(dirname "$0")/../vm2-video-editor"
scratch=$(mktemp -d)
trap 'rm -f "$scratch/brief" "$scratch/select.sh"; rmdir "$scratch"' EXIT
export PROMPT_FILE="$scratch/brief"
sed -n '/^PRESCHOOL_AUDIO=0/,/^CMD=(/p' scripts/run_agy_video.sh |
  sed '$d;s@/data/home/.hermes/skills@skills@g' > "$scratch/select.sh"
echo 'echo "PROFILE=$PRESCHOOL_AUDIO"; echo "$PROMPT_TEXT"' >> "$scratch/select.sh"
for n in {1..16}; do
  printf 'STYLE: %s\nSkill: Style #%s - test\n' "$n" "$n" > "$PROMPT_FILE"
  result=$(bash -eu "$scratch/select.sh")
  grep -qx "STYLE_SELECTED=$n" <<< "$result"
  grep -q "Original style $n:" <<< "$result"
  grep -q 'SHORTS SCRIPT AND MOTION PASS' <<< "$result"
done
for invalid in 'STYLE: 17' 'DM-013' $'STYLE: 1\nSTYLE: 13'; do
  echo "$invalid" > "$PROMPT_FILE"
  if bash -eu "$scratch/select.sh" >/dev/null; then exit 1; fi
done
echo 'Make a 20 second video about a lost umbrella' > "$PROMPT_FILE"
result=$(bash -eu "$scratch/select.sh")
grep -qx 'STYLE_SELECTED=1' <<< "$result"
grep -q 'night_shift_reference.html' <<< "$result"
grep -q 'const storyCamera =' <<< "$result"
grep -q 'function detail(t,' <<< "$result"
grep -q 'function limb(' <<< "$result"
grep -q 'function poseAt(' <<< "$result"
grep -q 'STYLE 1 performance pass' <<< "$result"
grep -q 'layered Canvas2D' <<< "$result"
grep -q 'Male offscreen narrator' <<< "$result"
echo 'PROFILE: preschool 16:9 DM-015' > "$PROMPT_FILE"
result=$(bash -eu "$scratch/select.sh")
grep -qx 'PROFILE=1' <<< "$result"
if grep -q STYLE_SELECTED <<< "$result"; then exit 1; fi
echo '16 styles, three invalid briefs and preschool routing passed'
