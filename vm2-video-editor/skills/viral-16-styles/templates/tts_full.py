import asyncio
import json
import math
import os
import struct
import subprocess
import wave
import edge_tts

SR = 24000
os.makedirs("tts_beats", exist_ok=True)

def get_duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]).decode().strip()
    return float(out)

async def gen_beat(idx, text, voice, rate):
    import sys
    from pathlib import Path as _P
    sys.path.insert(0, str(_P(__file__).resolve().parent))
    from tts_helper import synth_beat
    return await synth_beat(f"tts_beats/beat_{idx}.wav", text, voice, rate, SR)

async def main():
    with open("script_full.json", "r", encoding="utf-8") as f:
        script = json.load(f)

    voice = script.get("voice", "en-US-AndrewMultilingualNeural")
    rate = script.get("rate", "+8%")
    beats = script["beats"]

    beat_timings = []
    all_words = []
    concat_list = []
    cursor = 0.0

    for idx, b in enumerate(beats):
        wav_path, dur, words = await gen_beat(idx, b["text"], voice, rate)
        concat_list.append(wav_path)
        for w in words:
            all_words.append({
                "word": w["word"],
                "start": round(cursor + w["local_start"], 3),
                "end": round(cursor + w["local_end"], 3),
            })
        beat_timings.append({
            "id": b["id"],
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "text": b["text"],
        })
        cursor += dur

    total_duration = round(cursor, 3)

    # Concatenate all beat WAVs seamlessly with exact duration match
    with open("tts_beats/concat.txt", "w", encoding="utf-8") as f:
        for p in concat_list:
            f.write(f"file '{os.path.abspath(p).replace(chr(92), '/')}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "tts_beats/concat.txt",
        "-c", "copy", "audio_full.wav"
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Generate clean whoosh & pop SFX synced to exact beat transitions
    n_samples = int(total_duration * SR) + SR
    buf = [0.0] * n_samples

    def add_whoosh(t_sec, dur=0.26, amp=0.22):
        start_i = int(t_sec * SR)
        length = int(dur * SR)
        for k in range(length):
            idx = start_i + k
            if 0 <= idx < n_samples:
                u = k / length
                env = math.sin(math.pi * u) ** 1.5
                freq = 170 + 720 * math.sin(math.pi * u)
                buf[idx] += math.sin(2 * math.pi * freq * (k / SR)) * 0.55 * env * amp

    def add_pop(t_sec, dur=0.08, amp=0.26):
        start_i = int(t_sec * SR)
        length = int(dur * SR)
        for k in range(length):
            idx = start_i + k
            if 0 <= idx < n_samples:
                u = k / length
                env = math.exp(-u * 19.0)
                freq = 540 + 460 * (1.0 - u)
                buf[idx] += math.sin(2 * math.pi * freq * (k / SR)) * env * amp

    for i, bt in enumerate(beat_timings):
        if i > 0:
            add_whoosh(max(0.0, bt["start"] - 0.10))
        add_pop(bt["start"] + 0.35)

    with wave.open("sfx_full.wav", "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        raw = bytearray()
        for s in buf:
            clamped = max(-1.0, min(1.0, s))
            raw.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(raw)

    subprocess.run([
        "ffmpeg", "-y", "-i", "audio_full.wav", "-i", "sfx_full.wav",
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.7[s];[v][s]amix=inputs=2:duration=first:dropout_transition=0[out]",
        "-map", "[out]", "audio_full_mixed.wav"
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    with open("timings_full.json", "w", encoding="utf-8") as f:
        json.dump({
            "duration": total_duration,
            "beats": beat_timings,
            "words": all_words,
        }, f, indent=2)

    print(f"Generated audio_full_mixed.wav & timings_full.json (duration={total_duration:.2f}s, beats={len(beat_timings)}, words={len(all_words)})")

if __name__ == "__main__":
    asyncio.run(main())
