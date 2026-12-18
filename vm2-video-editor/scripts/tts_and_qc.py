#!/usr/bin/env python3
"""
Shared TTS (edge-tts -> kokoro-onnx offline fallback) & Visual Frame QC helper for VM2.
"""
import asyncio
import json
import os
import re
import struct
import subprocess
import wave
from pathlib import Path

VOICE_PROFILES = {
    "shorts": ("en-US-AndrewMultilingualNeural", "+8%"),
    "kids": ("en-US-AnaNeural", "+2%"),
    "cohost": ("en-US-BrianMultilingualNeural", "+6%"),
}
KOKORO_MODEL = Path("/data/home/.cache/hyperframes/tts/models/kokoro-v1.0.onnx")
KOKORO_VOICES = Path("/data/home/.cache/hyperframes/tts/voices/voices-v1.0.bin")


def _parse_rate_to_speed(rate: str) -> float:
    m = re.match(r"^\s*([+-]?\d+)\s*%\s*$", str(rate or "+12%"))
    if not m:
        return 1.12
    return max(0.75, min(1.5, 1.0 + int(m.group(1)) / 100.0))


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def _write_wav_from_f32(samples, sr: int, wav_path: Path) -> None:
    import numpy as np
    arr = np.clip(samples, -1.0, 1.0)
    pcm = (arr * 32767.0).astype(np.int16).tobytes()
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm)


def _proportional_words(text: str, total_dur: float) -> list[dict]:
    tokens = [t for t in text.strip().split() if t]
    if not tokens:
        return []
    weights = [max(2, len(re.sub(r"\W+", "", t)) + 1) for t in tokens]
    tot_w = float(sum(weights))
    usable = max(0.2, total_dur - 0.08)
    t_cur = 0.04
    words = []
    for tok, w in zip(tokens, weights):
        dur_w = usable * (w / tot_w)
        st = round(t_cur, 3)
        en = round(t_cur + dur_w, 3)
        words.append({"text": tok, "start": st, "end": en})
        t_cur += dur_w
    return words


async def _try_edge_tts(text: str, tmp_mp3: Path, voice: str, rate: str) -> list[dict] | None:
    import edge_tts
    voices = [voice, "en-US-AndrewMultilingualNeural", "en-US-AvaMultilingualNeural"]
    for attempt in range(2):
        v = voices[min(attempt, len(voices) - 1)]
        audio = bytearray()
        words = []
        try:
            comm = edge_tts.Communicate(text, voice=v, rate=rate, boundary="WordBoundary")
            async for ch in comm.stream():
                if ch["type"] == "audio":
                    audio.extend(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append({
                        "text": ch["text"],
                        "start": ch["offset"] / 1e7,
                        "end": (ch["offset"] + ch["duration"]) / 1e7,
                    })
            if len(audio) > 800 and words:
                tmp_mp3.write_bytes(bytes(audio))
                return words
        except Exception as e:
            print(f"EDGE_TTS_FAIL_{attempt+1} ({v}): {e}", flush=True)
            await asyncio.sleep(1.0)
    return None


async def synthesize_tts_with_fallback(
    text: str,
    out_audio_path: Path,
    words_json_path: Path | None = None,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+8%",
    target_sr: int = 24000,
) -> tuple[float, list[dict], str]:
    """Generate audio + word boundaries via edge-tts, falling back automatically to offline kokoro-onnx."""
    out_audio_path = Path(out_audio_path)
    out_audio_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = out_audio_path.with_suffix(".edge_tmp.mp3")
    words = await _try_edge_tts(text, tmp_mp3, voice, rate)

    if words and tmp_mp3.exists():
        engine = "edge-tts"
        if out_audio_path.suffix.lower() == ".wav":
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", str(target_sr), "-ac", "1", str(out_audio_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            tmp_mp3.unlink(missing_ok=True)
        else:
            os.replace(tmp_mp3, out_audio_path)
        dur = _ffprobe_duration(out_audio_path)
    else:
        tmp_mp3.unlink(missing_ok=True)
        engine = "kokoro-onnx"
        from kokoro_onnx import Kokoro
        if not KOKORO_MODEL.exists() or not KOKORO_VOICES.exists():
            raise RuntimeError(f"Missing Kokoro assets at {KOKORO_MODEL}")
        kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
        speed = _parse_rate_to_speed(rate)
        k_voice = "af_bella" if "ana" in voice.lower() else ("af_heart" if any(k in voice.lower() for k in ("ava", "aria", "emma", "jenny", "af_")) else "am_michael")
        samples, sr = kokoro.create(text, voice=k_voice, speed=speed, lang="en-us")
        tmp_wav = out_audio_path.with_suffix(".kokoro_tmp.wav")
        _write_wav_from_f32(samples, sr, tmp_wav)
        if out_audio_path.suffix.lower() == ".wav":
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_wav), "-ar", str(target_sr), "-ac", "1", str(out_audio_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(out_audio_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        tmp_wav.unlink(missing_ok=True)
        dur = _ffprobe_duration(out_audio_path)
        words = _proportional_words(text, dur)

    if words_json_path:
        Path(words_json_path).write_text(json.dumps(words, indent=2))
    print(f"TTS_ENGINE={engine} dur={dur:.2f}s words={len(words)} out={out_audio_path.name}", flush=True)
    return dur, words, engine


def qc_verify_mp4(mp4_path: Path, check_visual: bool = True, expected_size: tuple[int, int] = (1080, 1920)) -> dict:
    """Validate streams, 1080x1920 size, duration match, and NON-BLACK top-72% visual frames."""
    mp4_path = Path(mp4_path)
    if not mp4_path.exists() or mp4_path.stat().st_size < 50_000:
        raise RuntimeError(f"QC_FAIL: missing or tiny MP4: {mp4_path}")

    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4_path)],
        text=True,
    )
    info = json.loads(raw)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v or not a:
        raise RuntimeError(f"QC_FAIL: missing video or audio stream in {mp4_path}")
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    ew, eh = expected_size
    if w != ew or h != eh:
        raise RuntimeError(f"QC_FAIL: expected {ew}x{eh}, got {w}x{h}")

    vdur = float(v.get("duration") or info["format"].get("duration") or 0)
    adur = float(a.get("duration") or vdur)
    if vdur < 2.0 or abs(vdur - adur) > 1.0:
        raise RuntimeError(f"QC_FAIL: bad duration v={vdur:.2f}s a={adur:.2f}s")

    visual_stats = []
    if check_visual:
        import math
        for frac in (0.15, 0.50, 0.85):
            ts = max(0.2, vdur * frac)
            tmp_gray = mp4_path.parent / f".qc_{int(frac*100)}.gray"
            # Crop top 72% (exclude bottom captions zone) and downsample to 180x230 for instant check
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path),
                    "-frames:v", "1", "-vf", "crop=iw:ih*0.72:0:0,scale=180:230",
                    "-f", "rawvideo", "-pix_fmt", "gray", str(tmp_gray),
                ],
                check=True,
            )
            b = tmp_gray.read_bytes()
            tmp_gray.unlink(missing_ok=True)
            avg = sum(b) / len(b)
            var = sum((x - avg) ** 2 for x in b) / len(b)
            std = math.sqrt(var)
            spread = max(b) - min(b)
            visual_stats.append({"t": round(ts, 2), "avg": round(avg, 1), "std": round(std, 1), "spread": spread})

        # Fail if ALL sampled frames look blank/solid color (std < 5.0 and spread < 25)
        if all(s["std"] < 5.0 and s["spread"] < 25 for s in visual_stats):
            raise RuntimeError(f"VISUAL_QC_FAIL: Solid/blank frame above captions! stats={visual_stats}")

    return {"size": mp4_path.stat().st_size, "w": w, "h": h, "duration": round(vdur, 2), "visual": visual_stats}
