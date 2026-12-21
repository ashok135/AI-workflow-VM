#!/usr/bin/env bash
set -euo pipefail
export PATH="/data/home/.local/bin:$PATH"

JOB_DIR="${1:-/data/workspace/video-editor}"
PROMPT_FILE="${2:-}"
shift 2 || true

MODEL_ARG="gemini-4-hydrogen-high"
while [ $# -gt 0 ]; do
  case "$1" in
    --swarm) echo 'AGY single-agent mode: ignoring deprecated --swarm' >&2; shift ;;
    --model)
      [ "${2:-}" = "gemini-4-hydrogen-high" ] || { echo 'Video generation requires gemini-4-hydrogen-high' >&2; exit 2; }
      shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$PROMPT_FILE" ] || [ ! -f "$PROMPT_FILE" ]; then
  echo "Usage: $0 <job_or_work_dir> <prompt_file.md> [--swarm] [--model <slug>]" >&2
  exit 2
fi

# Fast upfront AGY quota & liveness preflight
QUOTA_OUT="$(timeout 30 /data/home/.local/bin/agy usage 2>&1)" || { echo 'AGY_UNAVAILABLE'; exit 11; }
if echo "$QUOTA_OUT" | grep -qiE "(^|[^0-9])0%([^0-9]|$)|not signed in|please sign in|expired"; then
  echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH ($QUOTA_OUT)" >&2
  exit 10
fi
# The bounded real generation call is the liveness check; a second inference
# request can time out during model warm-up despite valid credentials/quota.

cd "$JOB_DIR"
if [ -f agy_receipt.json ]; then
  echo 'GENERATION_FROZEN: use a new generation directory for revisions' >&2
  exit 12
fi
if find . -maxdepth 1 -type f \( -name '*.html' -o -name '*.py' -o -name '*.js' -o -name 'script.md' -o -name 'storyboard.json' \) | grep -q .; then
  echo 'Use a fresh generation directory: creative input files already exist' >&2
  exit 12
fi
PRESCHOOL_AUDIO=0
PROMPT_TEXT="$(cat "$PROMPT_FILE")"
if [[ "$PROMPT_TEXT" == /swarm* ]]; then
  echo 'AGY single-agent mode: removing embedded /swarm directive' >&2
  PROMPT_TEXT="${PROMPT_TEXT#*$'\n'}"
fi
PROMPT_TEXT+=$'\nMANDATORY HANDOFF: Generate script.md (final narration), storyboard.json (valid JSON), and all scene source in this directory. Do not render video, run ffmpeg, or change shared tools. Finish code generation and exit. The deterministic runner handles TTS/render/QC separately.'
PROMPT_TEXT+=$'\nUse one AGY agent only. Do not invoke /swarm or spawn workers. Complete the three creative files in one bounded pass.'
PROMPT_TEXT+=$'\n'
if grep -Eiq 'PROFILE:[[:space:]]*preschool|16:9|long[- ]form|horizontal|1920x1080' <<< "$PROMPT_TEXT" && grep -Eiq 'preschool|kids|children|toddler' <<< "$PROMPT_TEXT"; then
  PROMPT_TEXT+="$(cat <<'END_PRESCHOOL_BRIEF'
PRESCHOOL STORY (16:9 long form only; replaces all Shorts, CTA and vertical layout defaults).
Make an original musical story for ages 3-5, not a replica of any show. One everyday discovery, one emotion, one observable lesson. Default recurring friends: Pip, a round turquoise otter with a mustard scarf, and Dot, a small coral beetle. Preserve silhouettes, colors, scale and eye lines. No borrowed characters, melodies or lyrics.
Open in action: a toy boat tips; Pip wants to carry Dot across a puddle. Show a prediction, a gentle failed attempt, a changed strategy and a visible success. Adapt the situation to the requested topic. Repeat a short original spoken rhythm three times with changing actions. Give two real choices with 2-3 seconds to answer. End by applying the lesson and returning to the opening image. No sales pitch. Use concrete short sentences and kind, unhurried narration.
For 3-4 min aim for 24-32 beats, about 360-415 spoken words total. Write storyboard.json as a JSON array of objects with id, narration (plain English), pause (seconds after speech, 0.3-3), cue (bell, pop or none), action and camera. Keep script.md identical in spoken content.
Build scene_full.html using local Three.js, reusable low-poly articulated rigs, soft contact shadows and rounded geometry. Prefer actual mesh movement over still-image pans. Establish the room, cut to hands and objects, then show reaction. Animate anticipation, weight transfer, contact and settling. Anchor feet and grasped props; gaze precedes reach. Blink asynchronously, use small cheek and ear motions, no wide frozen grins. Narrator offscreen; no random mouth flapping. Gentle camera arcs, no flashes or frantic cuts. Reuse geometry and materials; avoid expensive postprocessing.
Implement window.setTimings(data) and window.renderAtTime(t) in seconds. data.beats contains each storyboard object plus start, speech_end and end. Derive poses deterministically from beat and local time, not wall clock. Hold reactions during pauses. Use data.words (estimated global start/end/text) for stable phrase captions, not lip sync. Sentence case, 30px at 1280x720, short centered phrases, two lines maximum, dark backing, 8% margins, clear during silence. Keep faces and action above captions. Do not generate audio or render; the external audio runner handles voice, original instrumental motifs and cues.
END_PRESCHOOL_BRIEF
)"
  PRESCHOOL_AUDIO=1
elif ! grep -Eiq '16:9|long[- ]form|horizontal|1920x1080' <<< "$PROMPT_TEXT"; then
PROMPT_TEXT+="$(cat <<'DEEP_MINUTE'
DeepMinute creative direction for original explainers:
- Shorts: show a concrete visual puzzle in the first second. Let viewers predict what happens, demonstrate the mechanism, then replay the opening with the answer visible. Build a recurring series around one audience promise. If inviting a subscription, tie it to a specific related question after the reveal, not a generic request.
- Default Shorts caption size overrides older oversized presets: 38px at 720x1280 (57px at 1080x1920), scaled by actual canvas width. Sentence case, bold 700, 1.2 line height, 2px outline at 720 width, no heavy shadow or bounce. Prefer a single line with about 10px word spacing. Use one yellow keyword on a dark translucent backing. Measure after fonts load; split long phrases at a natural pause before wrapping to two lines. Keep the subject visible.
- Borrow pacing and visual techniques, not another channel's characters, compositions or wording. For Shorts, open on a visible surprise in the first second, not a title card or stacked questions. Example: "That yellow was there all summer." Show one green leaf wiping to yellow. Explain the hidden pigment, then contrast red pigments that some leaves make in autumn. Never imply every color was hidden.
- Write natural spoken sentences, one causal idea per beat. Name a technical term only after showing what it does. For a 40s Short aim for 80-95 words including pauses. Read for rhythm, remove filler and verify the explanation. Pay off the opening before one short, specific invitation, e.g. "Subscribe to find out why pine needles stay green." No generic outro or repeated prompts.
- Give each beat a start AND end time. Clear old labels, titles and props on transition. Keep one dominant subject filling roughly half the picture, and change framing when the idea changes. Keep character proportions, eyes, palette and lighting consistent. Use intentional poses; avoid frozen smiles, distorted mouths and floating disconnected parts.
- On 720x1280 Shorts, reserve x=50..620 for text, y=110..855 for visuals and y=870..1050 for captions. Scale proportionally. Use one short, high-contrast label at a time, never yellow on white. Measure actual rendered text bounds including outline and emphasis before placing it. Reflow or shorten labels rather than clipping.
- Group captions by spoken meaning (usually 2-4 words), never strand articles or split a name. Use actual word timestamps, clear on silence, and highlight one word by color without changing its size. Reserve explicit spaces between words. Fit at most two lines, centered within the caption region, with a dark backing. Never drop narration words to fit. Check the longest phrase and every beat transition in the scene code.
DEEP_MINUTE
)"
fi

# Select from the original brief, never from example text in appended instructions.
STYLE_ID=""
if [ "$PRESCHOOL_AUDIO" = 0 ]; then
  STYLE_ID="$(sed -nE 's/^[[:space:]]*(style|skill)[[:space:]:=#-]+(viral-16-styles[[:space:]#]+|style[[:space:]#]+)?0*([0-9]+)([^0-9].*)?$/\3/ip' "$PROMPT_FILE" | sort -u)"
  if [ -z "$STYLE_ID" ] && grep -Eiq 'zack[ ._-]+d[ ._-]*films' "$PROMPT_FILE"; then
    STYLE_ID=6
  fi
  if [ -z "$STYLE_ID" ] && ! grep -Eiq 'DM-[0-9]+|16:9|horizontal|long[- ]form|^[[:space:]]*(style|skill)[[:space:]]*:' "$PROMPT_FILE"; then
    STYLE_ID=1
  fi
  if [ -n "$STYLE_ID" ]; then
    [[ "$STYLE_ID" =~ ^([1-9]|1[0-6])$ ]] || { echo 'Invalid or conflicting style numbers' >&2; exit 2; }
    CATALOG=/data/home/.hermes/skills/viral-16-styles/SKILL.md
    DIRECTION="$(awk -F'|' -v n="$STYLE_ID" '$2==" **" n "** " && NF==7 && length($6)>30 {print $4 " " $6; count++} END {if(count!=1)exit 1}' "$CATALOG")" || { echo 'Style row missing or ambiguous' >&2; exit 2; }
    echo "STYLE_SELECTED=$STYLE_ID"
    PROMPT_TEXT+=$'\n'"Original style $STYLE_ID: $DIRECTION"
  elif grep -Eiq 'DM-[0-9]+|^[[:space:]]*(style|skill)[[:space:]]*:[[:space:]]*#' "$PROMPT_FILE"; then
    echo 'Missing scheduled style number: use STYLE: N' >&2
    exit 2
  fi
  PROMPT_TEXT+=$'\nUse a topic-specific demonstration rather than interchangeable stock scenes. If the opening still works after swapping the topic noun, rewrite it. Use concrete spoken language, not generic hype. Show the cause before naming it. Give each cut a reason. Do not invent quotes, sources, statistics or evidence. Anchor motion to absolute speech time. For Three.js clips use AnimationMixer.setTime(t) with fixed initial state. Keep the same subject and spatial landmarks through cuts. No copied assets or branded characters. Finish on a visible consequence, not a generic CTA.'
fi
if [ "$STYLE_ID" = 1 ]; then
  PROMPT_TEXT+="$(cat <<'RICK_DIRECTION'

STYLE 1 — Cinematic character story. Use the Night Shift Shadow approach: detailed layered scenery, expressive poses and a visual payoff. Match the requested duration and topic, never reuse the snail plot. Male offscreen narrator. Write storyboard.json as a JSON array of objects with id, narration (plain spoken text), action and camera. Use data.words with word, start and end. Audio and timings are generated automatically after handoff. Default visual direction for Style 1 overrides legacy agent boilerplate about Three.js billboards, stickmen, mandatory camera movement or narrator lip sync. Respect a genuine explicit user request for a different medium. Read templates/night_shift_reference.html from the attached skill directory: study drawLibrarian, drawArm, drawLeg, drawLibraryRoom and drawCaptions. Adapt the drawing and pose techniques into the standalone scene_full.html, not the demo setting, plot or cast. Use layered Canvas2D with foreground parallax and overlapping painted forms. No runtime reference dependency.
Plan a palette before drawing. Warm cream or peach face with soft cheek shading and catchlights, saturated teal or vermilion hero clothing with contrasting collar, cuffs, shoes and a signature accessory. Give each supporting character their own hair silhouette, expression and colored wardrobe. Never use white discs on stick bodies or gray mannequins. Use tinted ink outlines, soft gradients, warm amber practical lights against blue-violet shadows, bounce light on skin, and grounded shadows. At night retain local colors: freeze motion, not saturation. Design lived-in depth with detailed near props, playable middle ground and distant lit windows; vary surface textures and reflections. Avoid large flat dark areas.
Animate a readable sequence of distinct poses: anticipation, startled recoil, investigation, then a changed expression at the payoff. Coordinate eyebrows, lids, irises, mouth corners, shoulders and hand position. No perpetual open mouth or blinking instead of acting. Hold reaction shots briefly. Use stable framing and intentional cuts; no continuous orbit. Keep faces and hands inside the frame, never push through a head. In shared shots project face and prop bounds at each frame; reposition or scale props before they cover eyes or mouths. Use a separate insert for a large clue. Keep rain fine and behind faces. For paired reactions keep both actors readable.
Stage an original visual mystery around the scheduled fact. Start mid-action on a specific clue. Show what the character expects, change one thing in view, cut to the evidence, then show their reaction and replay the clue with its explanation. No invented crime, copied character, dialogue, plot or branding. Do not force a twist unsupported by the science.
Keep a recognizable silhouette, wardrobe and scale. Compose a foreground edge, playable midground and detailed distant layer with motivated light and contact shadows. Track alongside the actor; cut on movement to a hand or prop insert, then an eyeline-matched reaction. Maintain screen direction. Show anticipation, grip, weight shift and release. Let eyes lead the head and fingers; avoid idle lip flapping during offscreen narration.
Style 1 caption override: sentence case white, dark narrow outline, 35px at 720 wide, no bouncing, colored word or opaque bar. Clear on silence and leave the clue unobstructed. Match actions to speech and any available sound cues; never claim an unproduced sound effect. Check every timed beat including the final frame.
RICK_DIRECTION
)"
  if ! grep -Eiq '16:9|long[- ]form|horizontal|1920x1080' "$PROMPT_FILE"; then
    CAMERA_LIB="$(dirname "$CATALOG")/templates/story_camera.js"
    PROMPT_TEXT+=$'\n'"$(cat <<'STORY_CAMERA'
Style 1 portrait cinematography: for each beat record the shot size, subject, moving action, camera landing point and light source in storyboard.camera. Show a real change between shots, not a loop of identical push-ins. For example, track a falling object down a continuous section of a building, cut to the landing and hold the reaction. Use a wide view when geography matters, an insert only when it exposes new evidence. Match action direction across cuts. Stop the camera before the payoff; allow a short still beat. Keep the camera still when movement adds nothing.
Use a location palette from the helper below. Repeat the hero accent across locations. Layer cool window light, warm practical lamps and local shadows. Paint seams, textile patterns, wood grain, hand-lettered signs or weathering where they tell us something. Keep fine detail out of face silhouettes. Express surprise with posture and brows before a spoken response. Avoid copy-pasted crowd poses, decorative particles, uniform saturation and filler narration. Use original settings and designs.
For Canvas2D inline this helper once in scene_full.html. Use storyCamera.shot with absolute seconds, timed beats and current critical bounds. Use layer depth 1 for interacting actors and props, .7 for distant scenery, 1.15 for foreground edges. Paint overscan beyond camera limits. Draw captions in screen space after restoring transforms. Use glow behind subjects at motivated light sources. Never import the helper at runtime.
STORY_CAMERA
)"
    PROMPT_TEXT+=$'\n'"$(cat <<'ACTING'
STYLE 1 performance pass, inside this same generation: narration should sound like someone noticing something, not a lecturer reading labels. Open with a specific action, then a surprising contrast. Let the character try, predict, get surprised and revise their idea. Use short spoken sentences and let one reaction play without narration. Show evidence before naming a concept. Separate hypotheses from established facts. Never invent an explanation for a twist.
Use multiple visual shots within a long narration beat. In the first five seconds cut from the action to a contrasting detail and a readable reaction. Do not park a presenter next to a diagram. In Canvas2D call storyCamera.detail for a real reaction close-up using just the animated head bounds, and again with kind 'insert' on the key object. Whole-cast bounds silently prevent close-ups. Cut directly between scales; alternate viewpoint (profile, over-shoulder, top-down or low angle) by redrawing the subject, not rotating the same flat image. Preserve screen direction. Move closer only when it adds information.
Use an anticipation pose, fast change and a held reaction with a new silhouette: gaze snaps first, asymmetric brows, eyelids widen, jaw changes shape, shoulders recoil, hand stops or reaches. Then settle. Never leave a character smiling through a surprise. Show the cause and reaction separately. Design organic silhouettes from tapered curves, jointed limbs, overlapping volumes and visible weight at contact. For animal and anatomy diagrams check proportions and recognizable landmarks; do not pretend floating circles, tubes or arbitrary rings are realistic models. Simplify honestly and label schematic views.
Use storyCamera.poseAt(t, [[time,x,y,tilt], ...]) for anticipation, reach, contact, overshoot and settle. Use storyCamera.limb for jointed reaches. Keep held props attached to the returned tip until release. Lock the planted foot in world coordinates while the hips travel. Turn the shoulder and shift weight before stepping. During an insert hide unrelated actors that would be cut off at the edge.
ACTING
)"
    PROMPT_TEXT+=$'\n'"$(cat "$CAMERA_LIB")"
  fi
fi
if [ "$STYLE_ID" = 6 ]; then
  PROMPT_TEXT+=$'\n'
  PROMPT_TEXT+="$(cat <<'MECHANISM'
STYLE 6 — Original 3D mechanism explainer. Keep the required output files and timing interface.
Start on a recognizable object already doing something surprising. No logo, empty establishing shot, generic question or list intro. Write one cause-and-effect story. For each narrated claim show the actual change, not an icon representing it. For example show rain dissolving minerals on a fractured rock, runoff carrying dissolved ions, then evaporation leaving those ions behind. Never depict dissolved salt as visible gold balls without explaining the magnification.
Build a coherent setting with detailed silhouettes, beveled edges, material variation, contact shadows and believable scale. No raw blocks for rocks, sphere clusters for organs, or black-on-black props. Light the visible face with a soft key, lifted fill and contrasting rim. Keep backgrounds quieter than the action.
Use an action close-up, a motivated cutaway or macro view revealing the mechanism, and a wider result. Move parts with weight and contact. A zoom on an unchanged object is not a new beat. Cut directly between locations; never pan through empty space. For each beat compute camera target and distance from the active object's world bounds and portrait FOV; keep critical action inside the safe frame at start, middle and end. Set visibility and poses from absolute time including the first frame. No blank lead-in or gaps between beats.
Write captions as complete short thought groups synced to speech, not arbitrary word pairs like "behind when". Keep every spoken word and protect the subject from overlays.
MECHANISM
)"
fi

if ! grep -Eiq '16:9|long[- ]form|horizontal|1920x1080' "$PROMPT_FILE"; then
  PROMPT_TEXT+=$'\nShorts use Andrew male narration. The renderer overlays Like, Subscribe and a bell during the last 2.6 seconds. Do not draw duplicate buttons or read a generic outro. Keep captions above y=1050 and key action clear of y=1060..1140 on a 720x1280 frame.'
fi
if ! grep -Eiq '16:9|long[- ]form|horizontal|1920x1080' "$PROMPT_FILE"; then
  PROMPT_TEXT+="$(cat <<'ACTION_BRIEF'

SHORTS SCRIPT AND MOTION PASS (same call): Start with an irreversible action, strange result or test the viewer can see in the first second. A specific verb beats a generic question. Keep the title true to what happened; an attempted second sale is not two completed sales. Give the subject a goal, show the obstacle, then pay off the opening with a visible consequence. Read the lines aloud mentally. Cut filler, repeat explanations and unsupported claims. Let a short silence carry a discovery. Finish the story before the automatic Subscribe pulse, but keep the action evolving under it.
For each beat give storyboard.action a timed sequence of distinct start, contact and result poses and implement them in renderAtTime. Example: a bidder pushes the envelope across felt, the other hand pins it, the bidder hesitates, the envelope slips away. For diagrams trace a force and show its effect; for objects show cause, motion and settling. Do not hold a talking portrait, a sign or a group tableau for an entire line. No fake motion via shaking, confetti, drifting backgrounds or slow zooms over a still. Use body motion, interaction and changes to the subject itself. Preserve meaningful short holds. Audit the opening and last seconds without captions; the scene must still tell the story.
ACTION_BRIEF
)"
fi
CMD=(
  /data/home/.local/bin/agy
  -p "$PROMPT_TEXT"
  --dangerously-skip-permissions
  --print-timeout 10m
  --add-dir /data/workspace/video-editor
  --add-dir "$JOB_DIR"
)
if [ "$STYLE_ID" = 1 ]; then
  CMD+=(--add-dir "$(dirname "$CATALOG")/templates")
fi
if [ -n "$MODEL_ARG" ]; then
  CMD+=(--model "$MODEL_ARG")
fi

RC=0
timeout --kill-after=15s 620s "${CMD[@]}" 2>&1 | tee "$JOB_DIR/agy_video.log" || RC=$?
if [ "$RC" -ne 0 ]; then
  if grep -qiE "quota|resource_exhausted|limit|authentication required|429" "$JOB_DIR/agy_video.log"; then
    echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH" >&2
    exit 10
  fi
fi
if [ "$RC" -eq 0 ]; then
  python3 /data/workspace/video-editor/generation_contract.py "$JOB_DIR" "$MODEL_ARG"
  if [[ "${PRESCHOOL_AUDIO:-0}" == 1 ]]; then
    timeout 360 /data/workspace/video-editor/.venv/bin/python /data/workspace/video-editor/preschool_audio.py "$JOB_DIR"
  elif [ "$STYLE_ID" = 1 ] && ! grep -Eiq '16:9|horizontal|long[- ]form' "$PROMPT_FILE"; then
    timeout 360 /data/workspace/video-editor/.venv/bin/python /data/workspace/video-editor/preschool_audio.py "$JOB_DIR" --portrait
  fi
fi
exit "$RC"
